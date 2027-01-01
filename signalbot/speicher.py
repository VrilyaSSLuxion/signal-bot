"""Wie voll ist der Arbeitsspeicher, und welches Programm braucht wie viel? Nur lesen, ohne fremde Prozesse zu öffnen."""
from __future__ import annotations

import ctypes
import struct

import win32api

GB = 2 ** 30
NAMES = {"firefox": "Firefox", "tradingview": "TradingView", "msedge": "Edge (ohne Bot)", "msedgewebview2": "Edge-Bausteine von Windows", "claude": "Claude", "terminal64": "MetaTrader 5",
         "python": "Python (ohne Bot)", "pythonw": "Python (ohne Bot)", "node": "Node", "chrome": "Chrome", "msmpeng": "Windows-Virenschutz", "svchost": "Windows-Dienste", "dwm": "Windows-Oberfläche",
         "explorer": "Windows-Explorer", "memory compression": "Windows, zusammengepackter Speicher"}


def processes() -> list[dict]:
    """Alle Prozesse mit einem einzigen Aufruf: {"pid", "eltern", "name", "ram", "belegt"} in Byte."""
    call, size = ctypes.windll.ntdll.NtQuerySystemInformation, 2 ** 20
    while True:
        buf, need = ctypes.create_string_buffer(size), ctypes.c_ulong()
        status = call(5, buf, size, ctypes.byref(need)) & 0xFFFFFFFF
        if status != 0xC0000004:  # Puffer zu klein
            break
        size = need.value + 2 ** 18
    if status:
        raise OSError(f"NtQuerySystemInformation {status:#x}")
    out, pos, base, raw = [], 0, ctypes.addressof(buf), buf.raw
    while True:
        step, = struct.unpack_from("<I", raw, pos)
        ram, = struct.unpack_from("<q", raw, pos + 8)
        length, = struct.unpack_from("<H", raw, pos + 56)
        text, = struct.unpack_from("<Q", raw, pos + 64)
        pid, parent = struct.unpack_from("<QQ", raw, pos + 80)
        private, = struct.unpack_from("<Q", raw, pos + 200)
        name = raw[text - base:text - base + length].decode("utf-16-le", "replace") if text else ""
        if pid:
            out.append({"pid": pid, "eltern": parent, "name": name.removesuffix(".exe"), "ram": ram, "belegt": private})
        if not step:
            return out
        pos += step


def totals() -> dict:
    """In GB. "gesamt" = Arbeitsspeicher und Auslagerungsdatei zusammen, erst wenn das voll ist, stürzen Programme ab."""
    m = win32api.GlobalMemoryStatusEx()
    return {"ram": m["TotalPhys"] / GB, "ram_frei": m["AvailPhys"] / GB, "gesamt": m["TotalPageFile"] / GB, "gesamt_frei": m["AvailPageFile"] / GB}


def by_program(bot_pids=()) -> list[dict]:
    """Je Programm: {"name", "anzahl", "ram", "belegt"} in GB, das größte zuerst. bot_pids und alles, was davon abstammt, heißt „Signal-Bot“."""
    procs = processes()
    mine, grew = {p["pid"] for p in procs} & set(bot_pids), True
    while grew:
        new = {p["pid"] for p in procs if p["eltern"] in mine} - mine
        mine |= new
        grew = bool(new)
    groups: dict[str, dict] = {}
    for p in procs:
        name = "Signal-Bot mit Stream-Fenstern" if p["pid"] in mine else NAMES.get(p["name"].lower(), p["name"])
        g = groups.setdefault(name, {"name": name, "anzahl": 0, "ram": 0.0, "belegt": 0.0, "bot": p["pid"] in mine})
        g["anzahl"] += 1
        g["ram"] += p["ram"] / GB
        g["belegt"] += p["belegt"] / GB
    return sorted(groups.values(), key=lambda g: -g["belegt"])
