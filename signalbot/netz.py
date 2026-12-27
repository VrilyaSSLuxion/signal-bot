"""Misst, wie viel Internet die Streams gerade brauchen und wie viel die Leitung schon geschafft hat."""
from __future__ import annotations

import ctypes
import statistics
import subprocess
import threading
import time
from collections import deque

import pywintypes
import win32api
import win32pdh

from .browser import PROFILE
from .common import NET_FILE, read_json, write_json

QUERY_LIMITED = 0x1000
STEP = 8          # so viele Sekunden umfasst eine Messung mindestens
USUAL = 0.72      # Mbit/s je Stream in 720p, gemessen am 27.12.2026 mit 19 Streams. Gilt, bis genug eigene Messungen da sind
SAFE = 0.8        # nur so viel der Leitung verplanen, damit die Bilder scharf bleiben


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
        self.peaks: dict[str, float] = read_json(NET_FILE, {})  # Stunde -> höchste Geschwindigkeit des ganzen PCs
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
            hour = time.strftime("%Y%m%d%H")
            if pc > self.peaks.get(hour, 0):
                self.peaks[hour] = round(pc, 1)
        if now - self.saved > 300:
            self.saved = now
            self.peaks = dict(sorted(self.peaks.items())[-24:])
            write_json(NET_FILE, self.peaks)

    def report(self) -> dict:
        """bot, pc: Mbit/s jetzt. je_stream: Durchschnitt. spitze: höchster Wert der letzten 24 Stunden. reicht: Schätzung."""
        out = {"bot": statistics.mean(self.mine) if self.mine else None, "pc": statistics.mean(self.total) if self.total else None,
               "je_stream": statistics.median(self.each) if len(self.each) > 4 else None,
               "spitze": max((v for h, v in self.peaks.items() if h >= time.strftime("%Y%m%d%H", time.localtime(time.time() - 86400))),
                             default=None)}
        out = {k: v if v is None else round(v, 2) for k, v in out.items()}
        if out["spitze"]:
            others = max(0.0, (out["pc"] or 0) - (out["bot"] or 0))
            out["reicht"] = max(self.running, int((SAFE * out["spitze"] - others) / max(out["je_stream"] or USUAL, 0.3)))
        return out
