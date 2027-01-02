"""Misst, wie viel Internet die Streams gerade brauchen, wie viel die Leitung schon geschafft hat und über welches Netz es läuft."""
from __future__ import annotations

import ctypes
import re
import statistics
import subprocess
import threading
import time
from collections import deque

import pythoncom
import pywintypes
import win32api
import win32com.client
import win32pdh

from .browser import PROFILE
from .common import NET_FILE, read_json, write_json

QUERY_LIMITED = 0x1000
STEP = 8          # so viele Sekunden umfasst eine Messung mindestens
USUAL = 0.72      # Mbit/s je Stream in 720p, gemessen am 27.12.2026 mit 19 Streams. Gilt, bis genug eigene Messungen da sind
SAFE = 0.8        # nur so viel der Leitung verplanen, damit die Bilder scharf bleiben


PHONE = re.compile(r"(?i)galaxy|iphone|android|pixel|redmi|xiaomi|\bpoco\b|oneplus|\boppo\b|huawei|honor|motorola|handy|hot ?spot")  # so heißen Handys als WLAN
NETWORKS = "{DCB00C01-570F-4A9B-8D69-199FDBA5723B}"  # Netzwerkliste von Windows


class _Adapter(ctypes.Structure):  # Anfang von MIB_IF_ROW2, der Rest wird nicht gebraucht
    _fields_ = [("luid", ctypes.c_ulonglong), ("index", ctypes.c_ulong), ("guid", ctypes.c_ubyte * 16), ("alias", ctypes.c_wchar * 257),
                ("text", ctypes.c_wchar * 257), ("length", ctypes.c_ulong), ("address", ctypes.c_ubyte * 64), ("mtu", ctypes.c_ulong),
                ("type", ctypes.c_ulong), ("rest", ctypes.c_ubyte * 400)]


def adapter() -> tuple[int, str]:
    """(Nummer, WLAN | Kabel | leer) des Anschlusses, über den es ins Internet geht. Es wird dabei nichts gesendet."""
    index, row = ctypes.c_ulong(), _Adapter()
    if ctypes.windll.iphlpapi.GetBestInterface(0x08080808, ctypes.byref(index)):
        return 0, ""
    row.index = index.value
    if ctypes.windll.iphlpapi.GetIfEntry2(ctypes.byref(row)):
        return index.value, ""
    return index.value, {71: "WLAN", 6: "Kabel"}.get(row.type, "")


def networks() -> list[str]:
    """Namen aller Netze, die gerade Internet haben, so wie Windows sie nennt."""
    pythoncom.CoInitialize()
    return sorted(n.GetName() for n in win32com.client.Dispatch(NETWORKS).GetNetworks(1) if n.IsConnectedToInternet)


class Network:
    """Welches Netz ist verbunden? Sind es mehrere, zählt das, über das der PC wirklich ins Internet geht."""

    def __init__(self):
        self.name, self.kind, self.seen = "", "", None

    def look(self) -> bool:
        """True, wenn das Netz gewechselt hat."""
        before = self.name
        try:
            (index, self.kind), names = adapter(), networks()
        except (pywintypes.error, pythoncom.com_error, OSError, AttributeError):
            return False
        if (index, names) != self.seen:
            self.seen = index, names
            self.name = names[0] if len(names) == 1 else ""
            if len(names) > 1:
                threading.Thread(target=self._ask, args=(index, self.seen), daemon=True).start()
        return self.name != before

    def _ask(self, index: int, seen: tuple) -> None:
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command", f"[Console]::OutputEncoding=[Text.Encoding]::UTF8; (Get-NetConnectionProfile -InterfaceIndex {index}).Name"],
                                 capture_output=True, text=True, encoding="utf-8", timeout=30, creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            return
        if out and self.seen is seen:
            self.name = out.splitlines()[0]


class _Io(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in ("ops_r", "ops_w", "ops_o", "read", "written", "other")]


class Meter:
    """Der Edge des Bots lädt alles über einen einzigen Prozess. Deshalb gibt es nur den Durchschnitt je Stream."""

    def __init__(self):
        self.pid = 0
        self.searching = False
        self.last: tuple[int, float, int] | None = None  # (Prozess, Zeit, Bytes)
        self.mine: deque = deque(maxlen=8)               # letzte Messungen, geglättet rund eine Minute
        self.total: deque = deque(maxlen=8)
        self.each: deque = deque(maxlen=60)              # Verbrauch je Stream
        self.network = Network()
        self.peaks: dict[str, float] = {k: v for k, v in read_json(NET_FILE, {}).items() if "|" in k}  # "Stunde|Netz" -> höchste Geschwindigkeit des ganzen PCs
        self.saved = 0.0
        self.running = 0                                 # so viele liefen zuletzt gleichzeitig scharf
        try:  # englische Namen, sonst hängt es an der Sprache von Windows
            self.query = win32pdh.OpenQuery()
            self.counter = win32pdh.AddEnglishCounter(self.query, r"\Network Interface(*)\Bytes Received/sec")
            win32pdh.CollectQueryData(self.query)
        except (pywintypes.error, AttributeError):
            self.query = None

    def _search(self) -> None:
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command",
                                  "Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { "
                                  f"$_.CommandLine -like '*{PROFILE}*' -and $_.CommandLine -like '*NetworkService*' }} | "
                                  "ForEach-Object ProcessId"], capture_output=True, text=True, timeout=30,
                                 creationflags=subprocess.CREATE_NO_WINDOW).stdout.split()
            self.pid = int(out[0]) if out else 0
        except (OSError, ValueError, subprocess.TimeoutExpired):
            self.pid = 0
        finally:
            self.searching = False

    def _bytes(self) -> int | None:
        if not self.pid:
            return None
        try:
            h = win32api.OpenProcess(QUERY_LIMITED, False, self.pid)
        except pywintypes.error:
            return None
        io = _Io()
        ok = ctypes.windll.kernel32.GetProcessIoCounters(ctypes.c_void_p(int(h)), ctypes.byref(io))
        h.Close()
        return io.read if ok else None

    def _pc(self) -> float | None:
        """Mbit/s des ganzen PCs seit dem letzten Aufruf. Der größte Adapter zählt, sonst zählt ein VPN doppelt."""
        if self.query is None:
            return None
        try:
            win32pdh.CollectQueryData(self.query)
            values = win32pdh.GetFormattedCounterArray(self.counter, win32pdh.PDH_FMT_DOUBLE)
            return max(values.values(), default=0.0) * 8 / 1e6
        except pywintypes.error:
            return None

    def measure(self, streams: int) -> None:
        """Bei jeder Statusanzeige aufrufen. streams = so viele laufen gerade scharf, 0 = nicht vergleichbar."""
        now, self.running = time.time(), streams or self.running
        if self.last and now - self.last[1] < STEP:
            return
        if self.network.look():  # anderes Netz, andere Geschwindigkeit: die alten Messungen zählen nicht mehr
            self.mine.clear()
            self.total.clear()
        pid, count = self.pid, self._bytes()
        if count is None:
            self.last = (0, now, 0)
            if not self.searching:
                self.searching = True
                threading.Thread(target=self._search, daemon=True).start()
        else:
            if self.last and self.last[0] == pid and count >= self.last[2]:
                speed = (count - self.last[2]) * 8 / (now - self.last[1]) / 1e6
                self.mine.append(speed)
                if streams:
                    self.each.append(speed / streams)
            self.last = (pid, now, count)
        if (pc := self._pc()) is not None:
            self.total.append(pc)
            hour = f"{time.strftime('%Y%m%d%H')}|{self.network.name}"
            if pc > self.peaks.get(hour, 0):
                self.peaks[hour] = round(pc, 1)
        if now - self.saved > 300:
            self.saved = now
            by_net: dict[str, list] = {}
            for k, v in sorted(self.peaks.items()):
                by_net.setdefault(k.split("|", 1)[1], []).append((k, v))
            self.peaks = dict(x for items in by_net.values() for x in items[-24:])  # je Netz die letzten 24 Stunden, in denen es lief
            write_json(NET_FILE, self.peaks)

    def report(self) -> dict:
        """bot, pc: Mbit/s jetzt. je_stream: Durchschnitt. spitze: höchster Wert der letzten 24 Stunden in diesem Netz. reicht: Schätzung.
        netz, art, handy: das verbundene Netz. netze: höchster Wert je Netz, auch von früher."""
        name, since = self.network.name, time.strftime("%Y%m%d%H", time.localtime(time.time() - 86400))
        out = {"bot": statistics.mean(self.mine) if self.mine else None, "pc": statistics.mean(self.total) if self.total else None,
               "je_stream": statistics.median(self.each) if len(self.each) > 4 else None,
               "spitze": max((v for h, v in self.peaks.items() if h >= since and h.split("|", 1)[1] == name), default=None)}
        out = {k: v if v is None else round(v, 2) for k, v in out.items()}
        if out["spitze"]:
            others = max(0.0, (out["pc"] or 0) - (out["bot"] or 0))
            out["reicht"] = max(self.running, int((SAFE * out["spitze"] - others) / max(out["je_stream"] or USUAL, 0.3)))
        best: dict[str, float] = {}
        for k, v in self.peaks.items():
            if net := k.split("|", 1)[1]:
                best[net] = max(v, best.get(net, 0))
        return out | {"netz": name, "art": self.network.kind, "handy": bool(PHONE.search(name)), "netze": best}
