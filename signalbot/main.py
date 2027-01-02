"""Hauptschleife: Streams beobachten -> neue Signale -> Abstimmung -> messen (oder Demo-Trade) -> lernen.

Start:    BOT_STARTEN.bat (Bedienfenster) oder .\\.venv\\Scripts\\python.exe -m signalbot.main
Orders:   nur wenn der Schalter "Demo-Trades" im Bedienfenster an ist, und nur auf Demo-Konten
Pause:    Datei state/PAUSED anlegen (oder MCP-Tool pause_bot), Beobachten und Lernen laufen weiter
Beenden:  Strg+C
Neustart: alle paar Stunden von selbst (Einstellung), das erledigt signalbot.starter
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import threading
import time
from collections import deque

import cv2
import numpy as np

import win32api
import win32event
import win32process
import winerror

from . import mt5_bridge as mt
from .browser import INNER, VIDEO, StreamBrowser
from .chart_reader import ChartSignal, read_charts, sharpness
from .chart_feed import ChartFeed
from .common import MESSAGE_FILE, ORDER_DIR, SHARP_FILE
from .common import (FRESH_FILE, HISTORY_FILE, PAUSE_FILE, PREVIEW_DIR, PREVIEW_FILE, RELOAD_FILE, RESTART_CODE, ROUNDS_FILE, SIGNALS_LOG, STATUS_FILE, STOP_FILE, TRADES_FILE, WATCH_LOG, append_jsonl,
                     load_config, load_switches, read_json, setup_logging, write_json)
from . import kerzen
from .learner import Learner, SLTPBandit
from .common import PICTURE_DIR, QUALITY_FILE, ROOT, SPREAD_FILE
from .levels import chain, next_ladder, coin, fmt, in_hours, is_own, own_variants, shares, trade_magic, with_ratio
from .netz import Meter
from .pool import POOL_FILE, all_streams, check, load_pool, save_streams
from .runde import Rounds
from .waechter import Watcher
from .voting import TF_MINUTES, Decision, SignalTracker, Vote, Voting, level_variants

log = setup_logging()
SHADOW_ARM = "1.5x1.5"
SHADOW_MAX_AGE = 24 * 3600
BLIND_SECONDS = 3 * 3600    # so lange ohne erkennbaren Chart, dann gibt es eine Meldung
REOPEN_SECONDS = 120       # eingefrorene Streams frühestens in diesem Abstand neu laden, sonst nach der Einstellung "stall"
SILENT_SECONDS = 600       # so lange kein lesbares Signal: neu laden, danach jedes Mal doppelt so lange warten
FIX_SECONDS = 90           # Abstand zwischen zwei Versuchen, ein unscharfes Bild wieder scharf zu bekommen
FIX_AT_ONCE = 3            # so viele Bilder je Durchgang reparieren
FIX_TRIES = 3              # 720p wählen, neu laden, noch einmal 720p. Erst danach liegt es am Internet
ROTATE_READS = 3           # so oft gelesen, dann ist der Nächste dran
ROTATE_SECONDS = 150       # oder nach dieser Zeit ohne Ergebnis
OLD_SECONDS = 180          # geht die Uhr im Stream mehr nach, ist er nicht live
CANDLE_FRESH = 3           # Minuten: so viel darf im Chart fehlen, dann sind die neuesten Kerzen da
CANDLE_OLD = 6             # ab so vielen Minuten (und 6 Kerzen) ist das Bild alt
CANDLE_RETRY = 600         # so lange warten, bis die Kerzen wieder im ganzen Bild gesucht werden
CANDLE_FINE = 1e-4     # nur wenn ein Bildpunkt höchstens 0,01 % vom Kurs ist, taugen die Kerzen auch für den Kursunterschied
ORDER_WAYS = ("", "limit", "stop")  # sofort, Limit-Order, Stop-Order
PRICE_OK = 0.004           # so nah am echten Kurs ist es derselbe Chart. Andere Börsen weichen etwa 0,1 % ab
PRICE_BAD = 0.006          # weiter weg und trotzdem in Bewegung: vermutlich eine alte Aufzeichnung
PROBES = 6                 # so oft muss ein Stream auch verkleinert richtig gelesen werden, dann reicht ihm 480p
PROBE_SECONDS = 40         # Abstand zwischen diesen Proben, jede kostet Rechenzeit
SPREAD_HOURS = 6           # so oft wird der normale Spread neu gemessen
PICTURE_DAYS = 30          # so lange bleiben die Screenshots der Signale liegen
LOW_MEMORY_SECONDS = 600   # so lange zu wenig Speicher: frisch starten, höchstens alle sechs Stunden
FROZEN_TRIES = 4           # danach macht ein eingefrorener Stream Platz für einen wartenden
PARK_SECONDS = 900         # und wird nach dieser Pause wieder versucht (ohne wartende: in diesem Abstand)
LOADING_SECONDS = 75       # so lange darf eine Seite laden, dann neu öffnen
HEAL_SECONDS = 120         # Abstand zwischen zwei Rettungsversuchen
LOAD_AT_ONCE = 4           # so viele Seiten laden gleichzeitig, sonst blockieren sie sich bei langsamem Internet
MIN_STREAMS_OPEN = 5       # so viele bleiben auch bei schlechtem Internet offen
START_STREAMS = 10         # so viele zuerst, weitere nur solange die Bilder scharf bleiben
RAISE_SECONDS = 180        # läuft so lange alles rund, werden zwei Streams mehr probiert
LOWER_PAUSE = 600          # nach dem Verringern so lange nicht wieder erhöhen
SHARP = 0.11               # darunter hat YouTube das Bild verkleinert, weil das Internet nicht reicht
BLUR_SHARE = 0.3           # sind so viele unscharf, bleiben weniger Streams offen
MIN_DISK_GB = 2            # darunter warnen: ist die Festplatte voll, kann nichts mehr gespeichert werden
ROTATE_FREE_GB = 1.5       # beim Durchschalten reicht für die ersten fünf Fenster weniger, sonst bliebe alles stehen
MIN_FREE_GB = 3            # so viel Speicher muss frei sein, sonst keine weiteren Fenster
MIN_MOTION_PERCENT = 0.01  # gemessen: laufende Streams ab 0,06 %, eingefrorene 0,0000 %


def free_memory_gb() -> float:
    return win32api.GlobalMemoryStatusEx()["AvailPageFile"] / 2 ** 30


class Bot:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.risk = cfg["risk"]
        self.learner = Learner(cfg)
        self.tracker = SignalTracker()
        self.voting = Voting(cfg)
        self.trades = {"open": [], "closed": [], "shadow": [], "verlauf": [], "limit": [], "vergleich": [], **read_json(TRADES_FILE, {})}
        for kind in ("gemeinsam", "einzel"):  # ältere Einträge ohne laufende Nummer
            for i, e in enumerate((e for e in self.trades["verlauf"] if e["art"] == kind), 1):
                e.setdefault("id", i)
        self.signals: list[dict] = []         # letzte neue Signale, für die Meldung im Bedienfenster
        self.last_disk_note = 0.0
        self.streams: dict[str, dict] = {}    # Name -> Eintrag aus streams.yaml, nur offene
        self.progress: dict[str, dict] = {}   # Name -> Vergleichsbild und Zeiten für die Einfrier-Erkennung
        self.seen: dict[tuple, float] = {}    # (Stream, Symbol, Zeitebene) -> zuletzt lesbar
        self.readings: dict[str, dict] = {}   # Name -> letzter Stand, für Status und MCP
        self.browser: StreamBrowser | None = None
        self.messages: list[dict] = read_json(STATUS_FILE, {}).get("meldungen", [])  # Hinweise für das Bedienfenster
        self.warned: set[str] = set()
        self.covered: dict[str, float] = {}   # Name -> seit wann ein YouTube-Hinweis im Weg ist
        self.loading: dict[str, float] = {}   # Name -> seit wann die Seite lädt
        self.last_heal = self.last_status = 0.0
        self.last_memory_note = 0.0
        self.last_preview = 0.0
        self.pool_stamp = self.next_check = self.last_net_note = 0.0
        self.queue: list[dict] = []           # online, aber noch nicht offen
        self.limit = START_STREAMS            # so viele Streams schafft das Internet, passt sich selbst an
        self.sharp: dict[str, float] = {}     # Name -> Bildschärfe beim letzten Lesen
        self.rank: dict[str, int] = {}        # Name -> Platz in der Reihenfolge, vorn = wichtiger
        self.blur: dict[str, tuple] = {}      # Name -> (Versuche, wann zuletzt), um ein unscharfes Bild zu verbessern
        self.soft: set[str] = set()           # Streams, die auch mit gutem Internet nicht schärfer senden
        self.silent: dict[str, tuple] = {}    # Name -> (seit wann kein Signal lesbar, wie oft schon neu geladen)
        self.reads: dict[str, int] = {}       # Name -> wie oft seit dem Öffnen gelesen, fürs Durchschalten
        self.visited: dict[str, float] = {}   # Name -> wann er beim Durchschalten zuletzt dran war
        self.rounds = Rounds(read_json(ROUNDS_FILE, []))  # Durchläufe beim Durchschalten, für die Statuszeile
        self.reading = ""                     # Stream, der gerade gelesen wird
        self.kept: dict[str, dict] = {}       # Name -> was beim letzten Mal zu lesen war, für die Anzeige beim Durchschalten
        self.tight = False                    # Speicher oder Festplatte voll, gerade geht kein weiteres Fenster auf
        self.sharp_job: dict | None = None    # gerade laufende Aufnahme in 1080p
        self.sharp_state: dict = {}
        self.net = Meter()
        self.info: dict[str, dict] = {}       # Heatmap- und Orderbuch-Streams: nur online oder nicht, der Bot öffnet sie nicht
        self.candle_fit: dict[tuple, dict] = {}  # (Name, Symbol, Zeitebene) -> wo die Kerzen zuletzt im Bild lagen
        self.live: dict[str, dict] = {}       # Name -> ist der Stream wirklich live? Uhr und Kurs im Bild geprüft
        self.basis: dict[tuple, deque] = {}   # (Stream, Symbol) -> Kursunterschied zum Broker, gelesen am laufenden Kurs
        self.candle_basis: dict[tuple, deque] = {}  # dasselbe aus der Lage der Kerzen, für Streams ohne lesbaren Kurs
        self.quality: dict[str, dict] = read_json(QUALITY_FILE, {})  # Name -> Proben, ob 480p reicht
        self.low: dict[str, float] = {}       # Name -> seit wann auf 480p gestellt
        self.last_probe = 0.0
        self.spread_job: subprocess.Popen | None = None
        self.spreads: dict[str, dict] = read_json(SPREAD_FILE, {}).get("maerkte", {})
        self.last_spread = 0.0
        for old in PICTURE_DIR.glob("*.jpg"):
            if time.time() - old.stat().st_mtime > PICTURE_DAYS * 86400:
                old.unlink(missing_ok=True)
        self.restart = False                  # True = Programm soll frisch starten
        self.started = time.time()
        self.low_since = 0.0
        self.parked: dict[str, float] = {}    # eingefrorene Streams, die Platz gemacht haben -> nächster Versuch
        self.good = 0                         # so viele Streams liefen vor der letzten Erhöhung scharf
        self.tries: dict[str, int] = {}       # Name -> wie oft die Seite hintereinander hing
        self.last_raise = self.last_wait_note = 0.0
        self.watcher = Watcher()
        self.offline: dict[str, dict] = {}    # Streams, die gerade nicht live sind, für die Anzeige
        self.told: dict[str, float] = {}      # schon gemeldete Probleme, höchstens einmal am Tag
        self.old_since: dict[str, float] = {} # seit wann ein Stream alt aussieht, bleibt beim Durchschalten erhalten
        self.blind: dict[str, tuple] = {}     # Streams ohne lesbaren Chart: (seit, wie oft angesehen)
        self.checking: dict | None = None     # laufende Online-Prüfung, leer bis sie fertig ist
        self.last_watch: tuple | None = None
        self.last_new: dict[tuple, float] = {}  # (Stream, Symbol, Zeitebene) -> wann das letzte neue Signal kam
        self.changing: set[str] = set()       # Streams, die ihre Zeitebene selbst wechseln
        self.last_decision: dict | None = None
        self.feed: ChartFeed | None = None
        self.switches = load_switches(cfg)
        self._apply_switches()

    def _apply_switches(self) -> bool:
        """Schalter aus dem Bedienfenster übernehmen. True, wenn sich die Märkte geändert haben."""
        new = load_switches(self.cfg)
        if new["handeln"] != self.switches["handeln"]:
            self._notify("Demo-Trades EIN" if new["handeln"] else "Demo-Trades AUS, nur messen")
        changed = new["symbole"] != self.switches["symbole"]
        magic_changed = new["magic"] != self.switches["magic"]
        self.switches = new
        self.cfg["trading"]["enabled"] = new["handeln"]
        self.cfg["watch"]["symbols"] = new["symbole"]
        self.voting.min_operators = max(2, new["min_streams"])
        self.tracker.forget = 7200 if new["durchschalten"] else 900  # reihum kommt jeder Stream nur ab und zu dran
        if magic_changed:
            self._check_magic()
        return changed

    def _check_magic(self) -> None:
        if mt.foreign_use(lambda m: is_own(self.switches, m)):
            self._notify(f"ACHTUNG: Magic Number {self.switches['magic']} benutzt schon ein anderer EA, bitte ändern")

    def _nr(self, stream: str) -> int:
        return self.streams.get(stream, {}).get("nr", 0)

    # ---------- Verlauf ----------
    def _remember(self, kind: str, symbol: str, direction: str, streams: list[str], price: float, sl: float,
                  tp: float, variant: str) -> dict:
        """Signal in den Verlauf schreiben. Ohne Order wird es auf Papier bis SL oder TP verfolgt."""
        last = max((x.get("id", 0) for x in self.trades["verlauf"] if x["art"] == kind), default=0)
        e = {"art": kind, "id": last + 1, "ts": time.time(), "symbol": symbol, "richtung": direction, "streams": streams,
             "nr": sorted(self._nr(s) for s in streams), "entry": price, "sl": sl, "tp": tp, "variante": variant,
             "demo": False, "status": "läuft"}
        self.trades["verlauf"].append(e)
        for x in [x for x in self.trades["verlauf"][:-500] if x["status"] not in ("läuft", "wartet")]:
            append_jsonl(HISTORY_FILE, x)  # Älteres auslagern, die Auswertung liest beides
            self.trades["verlauf"].remove(x)
        return e

    def _update_history(self) -> None:
        for e in self.trades["verlauf"]:
            if e["status"] != "läuft" or e["demo"] or not (q := mt.bid_ask(e["symbol"])):
                continue
            sign = 1 if e["richtung"] == "long" else -1
            price = q[0] if sign > 0 else q[1]
            if sign * (price - e["tp"]) >= 0:
                e["status"] = "TP"
            elif sign * (price - e["sl"]) <= 0:
                e["status"] = "SL"
            elif time.time() - e["ts"] > SHADOW_MAX_AGE:
                e["status"] = "abgelaufen"
            else:
                continue
            e |= {"ende": time.time(), "ende_preis": price,
                  "R": round(sign * (price - e["entry"]) / abs(e["entry"] - e["sl"]), 2)}

    def _notify(self, text: str) -> None:
        log.info("HINWEIS: %s", text)
        kind = ("warnung" if text.startswith(("ACHTUNG", "Nur ")) or "nicht ausgeführt" in text or "nicht möglich" in text else
                "trade" if text.startswith(("DEMO", "Trade", "Limit", "Stop-Order", "TP")) else "signal" if text.startswith("SIGNAL") else "technik")
        self._log_message(kind, text)
        self.messages = (self.messages + [{"ts": time.time(), "text": text}])[-30:]

    @staticmethod
    def _log_message(kind: str, text: str, **more) -> None:
        try:
            append_jsonl(MESSAGE_FILE, {"ts": time.time(), "art": kind, "text": text, **more})
        except OSError as e:
            log.warning("Meldung nicht gespeichert: %s", e)

    def _guard_windows(self) -> None:
        """Geschlossene Fenster neu öffnen, minimierte zurückholen (oder nur warnen, wenn der Schutz aus ist)."""
        for name in [n for n in self.streams if not self.browser.alive(n)] if self._enough_memory() else []:
            self._notify(f"Fenster wurde geschlossen, ich öffne es wieder: {name}")
            self._open(self.streams[name])
        if self.browser.visible != self.switches["sichtbar"]:
            self.browser.show(self.switches["sichtbar"])
        self.browser.keep_hidden()
        self.browser.return_focus()
        mini = self.browser.minimized()
        if mini and self.switches["fensterschutz"]:
            for name in mini:
                self.browser.restore(name)
            self._notify(f"{len(mini)} Fenster war(en) minimiert, ich habe sie wieder aufgeklappt")
        elif new := set(mini) - self.warned:
            self._notify(f"ACHTUNG: {len(new)} Fenster minimiert, diese Streams kann ich nicht lesen")
        self.warned = set(mini)

    # ---------- Streams ----------
    def _enough_memory(self, need: float = MIN_FREE_GB) -> bool:
        if (free := free_memory_gb()) >= need:
            return True
        if time.time() - self.last_memory_note > 1800:
            self.last_memory_note = time.time()
            self._notify(f"ACHTUNG: Speicher samt Auslagerungsdatei fast voll (noch {free:.1f} GB). Ich öffne keine weiteren Streams, "
                         "bitte andere Programme oder Browser-Tabs schließen. Was wie viel braucht: Kachel „Speicher“ anklicken")
        return False

    @staticmethod
    def _pc_full() -> str:
        """Bevor Windows die Auslagerungsdatei weiter vergrößert oder die Festplatte voll ist: keine weiteren Fenster."""
        if shutil.disk_usage(STATUS_FILE.parent).free < 2 * MIN_DISK_GB * 2 ** 30:
            return "wartet, Festplatte voll"
        m = win32api.GlobalMemoryStatusEx()
        return "wartet, Speicher voll" if m["AvailPageFile"] < 0.12 * m["TotalPageFile"] else ""

    def _reload_all(self) -> None:
        """Alle Fenster schließen, Edge des Bots neu starten und alles neu öffnen."""
        self.browser.restart()
        self.queue = list(self.streams.values()) + self.queue
        self.streams.clear()
        self.loading.clear()
        self.last_heal = self.last_raise = time.time()
        self._fill()

    def _fill(self) -> None:
        """Wartende Streams nach und nach öffnen: wenige laden gleichzeitig, und nur so viele, wie der PC schafft."""
        reason, now = "", time.time()
        if self.switches["durchschalten"]:
            fixed = self._fixed()
            self.queue.sort(key=lambda r: (r["name"] not in fixed, self.visited.get(r["name"], 0), self.rank.get(r["name"], 99)))
        while (ready := [r for r in self.queue if self.parked.get(r["name"], 0) <= now and self._due(r["name"], now)]) and not STOP_FILE.exists():
            if len(self.loading) >= LOAD_AT_ONCE:
                reason = "wartet, bis andere geladen sind"
            elif len(self.streams) >= self._places():
                reason = ("wartet, kommt beim Durchschalten dran" if self.switches["durchschalten"] else
                          "wartet, höchste Zahl erreicht" if self.limit >= self.switches["max_offen"] else "wartet, bis das Internet reicht")
            elif not self._enough_memory(ROTATE_FREE_GB if self.switches["durchschalten"] and len(self.streams) < MIN_STREAMS_OPEN else MIN_FREE_GB):
                reason = "wartet, Speicher voll"
            elif len(self.streams) >= MIN_STREAMS_OPEN and (full := self._pc_full()):
                reason = full
            else:
                self.queue.remove(ready[0])
                self.parked.pop(ready[0]["name"], None)
                self._open(ready[0])
                continue
            break
        self.tight = reason.endswith("voll")
        for r in self.queue:
            self.readings[r["name"]] = {"nr": r["nr"], "ts": now, "stand": self._next_turn(r["name"], now) or reason or "wartet"} | self.kept.get(r["name"], {})
            if (at := self.parked.get(r["name"], 0)) > now:
                self.readings[r["name"]]["stand"] = f"wartet, eingefroren, neuer Versuch {time.strftime('%H:%M', time.localtime(at))}"
        if reason.endswith(("reicht", "voll")) and not self.switches["durchschalten"] and time.time() - self.last_wait_note > 1800:
            self.last_wait_note = time.time()
            why = "Das Internet" if "Internet" in reason else "Die Festplatte" if "Festplatte" in reason else "Der Arbeitsspeicher"
            more = "Alle paar Minuten kommen zwei dazu, solange die Bilder scharf bleiben. " if why == "Das Internet" else ""
            self._notify(f"{why} reicht gerade für {len(self.streams)} Streams, {len(self.queue)} warten. {more}Es warten: Nr. "
                         + ", ".join(str(r["nr"]) for r in self.queue))

    def _commands(self) -> None:
        """Knöpfe des Bedienfensters: Streams neu laden und Miniaturbilder liefern. Dazu wartende Streams öffnen."""
        self._manual_orders()
        self._sharp_picture()
        self._fill()
        if RELOAD_FILE.exists():
            wanted = read_json(RELOAD_FILE, [])
            RELOAD_FILE.unlink(missing_ok=True)
            if "alle" in wanted:
                self._notify("Alle Streams werden neu geladen")
                self._reload_all()
            for r in [r for r in self.streams.values() if r["nr"] in wanted]:
                log.info("Wird neu geladen: %s", r["name"])
                self._open(r)
            for r in [r for r in self.queue if r["nr"] in wanted][:LOAD_AT_ONCE]:
                self._prefer(r)
        p, now = read_json(PREVIEW_FILE, {}), time.time()
        if now - p.get("ts", 0) > 10 or now - self.last_preview < 3:
            return
        self.last_preview = now
        PREVIEW_DIR.mkdir(exist_ok=True)
        for name, r in self.streams.items():
            if (img := self.browser.window_image(name)) is not None:
                x0, y0, x1, y1 = VIDEO
                video = img[y0:y1, x0:x1] if (img.shape[1], img.shape[0]) == INNER else img
                self._write_png(f"{r['nr']}", cv2.resize(video, (248, 140), interpolation=cv2.INTER_AREA))
                if p.get("gross") == r["nr"]:
                    self._write_png("gross", cv2.resize(video, (1280, 720), interpolation=cv2.INTER_AREA))
            else:
                (PREVIEW_DIR / f"{r['nr']}.png").unlink(missing_ok=True)

    def _places(self) -> int:
        """So viele Streams dürfen gerade offen sein: was das Internet schafft, höchstens die Einstellung."""
        return min(self.limit, self.switches["max_offen"])

    def _fixed(self) -> set[str]:
        """Beim Durchschalten bleiben einige Streams immer offen: M1 zuerst, deren Signale wären nach Minuten zu alt."""
        frames = {r["name"]: r.get("timeframe") for r in [*self.streams.values(), *self.queue] if r["name"] not in self.parked}
        many = min(self.switches["fest"], self._places() - 1)
        return set(sorted(frames, key=lambda n: (self.rank.get(n, 99) >= 0 and frames[n] != "M1", self.rank.get(n, 99)))[:max(0, many)])

    def _due(self, name: str, now: float) -> bool:
        """Ist ein wartender Stream wieder dran? Ohne Durchschalten immer."""
        return (not self.switches["durchschalten"] or now - self.visited.get(name, 0) >= 60 * self.switches["pruefen"]
                or name in self._fixed())

    def _next_turn(self, name: str, now: float) -> str:
        if not self.switches["durchschalten"] or name not in self.visited:
            return ""
        wait = self.visited[name] + 60 * self.switches["pruefen"] - now
        return (f"wartet, geprüft {time.strftime('%H:%M', time.localtime(self.visited[name]))}, "
                + (f"wieder in {max(1, round(wait / 60))} min" if wait > 0 else "gleich wieder dran"))

    def _finished(self, name: str, now: float) -> bool:
        """Hat ein reihum geöffneter Stream gezeigt, was er zeigen kann? Steht ein neues Signal an, wird es noch bestätigt."""
        if now - self.progress[name]["opened"] > ROTATE_SECONDS or self.reads.get(name, 0) >= ROTATE_READS:
            return True
        charts = self.readings.get(name, {}).get("charts", {})
        waiting = any(s.get("pending") for k, s in self.tracker.state.items() if k[0].startswith(name + "|"))
        needed = 1 if name in self.visited else 2  # beim ersten Mal zweimal lesen, ein Schild kann übersehen werden
        return self.reads.get(name, 0) >= needed and not waiting and bool(charts) and all("richtung" in c for c in charts.values())

    def _rotate(self) -> None:
        """Durchschalten: fertig gelesene Streams machen Platz für den, der am längsten nicht dran war."""
        now = time.time()
        waiting = sum(self.parked.get(r["name"], 0) <= now and self._due(r["name"], now) for r in self.queue)
        fixed = self._fixed()
        for name in [n for n in self.streams if n not in fixed]:
            full = len(self.streams) >= self._places() or (self.tight and len(self.streams) >= MIN_STREAMS_OPEN)
            if waiting <= 0 or not full:
                return
            if self._finished(name, now):
                r, seen = self.streams[name], self.readings.get(name, {})
                if "charts" in seen:
                    self.kept[name] = {k: seen[k] for k in ("charts", "live") if k in seen}
                self.rounds.mark(name, self.progress[name]["opened"], now)
                self._drop(name, keep=True)
                self.visited[name] = now
                self.queue.append(r)
                waiting -= 1

    def _prefer(self, r: dict, by_user: bool = True) -> None:
        """Ein wartender Stream soll jetzt laufen: ist kein Platz, macht der unwichtigste offene Platz."""
        if not self._enough_memory():
            return
        self.queue.remove(r)
        self.parked.pop(r["name"], None)
        if by_user:
            self.rank[r["name"]] = -1
        if len(self.streams) >= self._places():
            last = self.streams[max(self.streams, key=lambda n: self.rank.get(n, 99))]
            self._drop(last["name"])
            self.queue.append(last)
        log.info("Vorgezogen: %s", r["name"])
        self._open(r)

    @staticmethod
    def _write_png(name: str, img: np.ndarray) -> None:
        tmp = PREVIEW_DIR / f"{name}.tmp"
        tmp.write_bytes(cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 3])[1].tobytes())
        try:
            tmp.replace(PREVIEW_DIR / f"{name}.png")
        except OSError:
            pass  # das Bedienfenster liest gerade, beim nächsten Mal wieder

    def _heal(self) -> None:
        """Seiten, die nicht fertig laden oder abgestürzt sind, neu öffnen. Hängen viele, Edge ganz neu starten.

        Hängt es öfter, ist das Internet zu langsam: dann bleiben weniger Streams offen und die übrigen warten."""
        now = time.time()
        self.tries = {n: c for n, c in self.tries.items() if n in self.loading}  # inzwischen geladen: vergessen
        rotating = self.switches["durchschalten"]
        if rotating:
            self._rotate()
        while len(self.streams) > self.switches["max_offen"]:  # Einstellung wurde verkleinert
            self._pause_last()
        known = [n for n in self.streams if n in self.sharp and n not in self.soft and n not in self.low and now - self.progress[n]["opened"] > 45]
        blurred = [n for n in known if self.sharp[n] < SHARP]
        self.blur = {n: v for n, v in self.blur.items() if n in blurred or n not in known}  # wieder scharf: vergessen
        hopeless = [n for n in blurred if self.blur.get(n, (0, 0))[0] >= FIX_TRIES]
        fixable = [n for n in blurred if n not in hopeless and now - self.blur.get(n, (0, 0))[1] > FIX_SECONDS]
        # Erst reparieren: gemessen wurden im schwankenden WLAN fast alle Bilder klein, mit gewähltem 720p blieben sie scharf
        still = [n for n in blurred if self.blur.get(n, (0, now))[0] and now - self.blur[n][1] > FIX_SECONDS / 2]
        too_many = len(still) > BLUR_SHARE * len(known) and len(self.streams) > MIN_STREAMS_OPEN
        if not (too_many and now - self.last_raise > RAISE_SECONDS):
            for name in fixable[:FIX_AT_ONCE]:
                self._sharpen(name, now, reload=len(blurred) <= BLUR_SHARE * len(known))  # Neuladen kostet viel Leitung
        self._save_data(now, rotating)
        calm = not self.loading or rotating  # beim Durchschalten lädt immer etwas
        if now - self.last_raise > RAISE_SECONDS and known and calm:
            if too_many:
                most = len(blurred) > 0.6 * len(known)
                less = int(min(self.limit, len(self.streams)) * (0.6 if most else 0.75))
                before = self.good if self.good < len(self.streams) and not most else 0  # nur der letzte Versuch war zu viel
                self.limit = max(MIN_STREAMS_OPEN, less, before)
                self.good = 0
                while len(self.streams) > self.limit:
                    self._pause_last()
                self.blur.clear()  # mit mehr Platz in der Leitung werden die übrigen jetzt einzeln wieder scharf gemacht
                self.last_raise = now + LOWER_PAUSE - RAISE_SECONDS if len(blurred) < len(known) else now
                log.info("%d von %d Bildern unscharf (%s), Internet zu langsam: nur noch %d Streams", len(blurred), len(known),
                         ", ".join(blurred), self.limit)
            elif hopeless:  # fast alle anderen sind scharf: dieser Stream sendet so, das liegt nicht an der Leitung
                log.info("Senden von sich aus unscharf: %s", ", ".join(hopeless))
                self.soft.update(hopeless)
            elif not blurred and self.queue and len(self.streams) >= self.limit < self.switches["max_offen"]:
                self.last_raise = now
                self.good = len(self.streams)
                self.limit += 2
        for r in [r for r in self.queue if self.parked.get(r["name"], now) < now]:  # Pause um: eingefrorenen wieder probieren
            del self.parked[r["name"]]
            if not rotating and any(self.rank.get(n, 99) > self.rank.get(r["name"], 99) for n in self.streams):
                self._prefer(r, by_user=False)
        stuck = [n for n, since in self.loading.items() if n in self.streams and now - since > LOADING_SECONDS]
        if not stuck or now - self.last_heal < HEAL_SECONDS or not self._enough_memory():
            return
        self.last_heal = self.last_raise = now
        if len(stuck) > 2 and len(stuck) >= len(self.streams) / 2:
            self.limit = max(MIN_STREAMS_OPEN, len(self.streams) * 2 // 3)
            self._notify(f"{len(stuck)} Streams hängen, ich lade nacheinander neu, höchstens {self.limit} zugleich")
            self._reload_all()
        else:
            for name in stuck:
                self.tries[name] = self.tries.get(name, 0) + 1
                self.visited[name] = now  # beim Durchschalten hinten anstellen
                self.rounds.mark(name, self.progress[name]["opened"], now)
                if self.tries[name] > 1 and len(self.streams) > MIN_STREAMS_OPEN:  # wieder: Platz machen, später probieren
                    r = self.streams[name]
                    self._drop(name)
                    self.queue.append(r)
                    self.limit = max(MIN_STREAMS_OPEN, len(self.streams))
                    log.info("Hängt wieder, wartet jetzt: %s", name)
                else:
                    log.info("Seite hängt, wird neu geladen: %s", name)
                    self._open(self.streams[name])

    def _pause_last(self) -> None:
        """Den unwichtigsten offenen Stream schließen, er wartet dann wieder."""
        r = self.streams[max(self.streams, key=lambda n: self.rank.get(n, 99))]
        self._drop(r["name"])
        self.queue.append(r)
        self.queue.sort(key=lambda r: self.rank.get(r["name"], 99))

    def _sharpen(self, name: str, now: float, reload: bool) -> None:
        """Unscharfes Bild: YouTube bleibt nach einer kurzen Störung oft auf kleiner Auflösung hängen."""
        tries = self.blur.get(name, (0, 0))[0]
        if tries == 1 and reload:
            log.info("%s: Bild immer noch unscharf, wird neu geladen", name)
            self._open(self.streams[name])
        else:
            done = self.browser.set_quality(name)
            self.browser.return_focus()
            log.info("%s: Bild unscharf, 720p %s", name, "gewählt" if done else "ließ sich nicht wählen")
        self.blur[name] = (tries + 1, now)

    def _probe_quality(self, name: str, frame: np.ndarray, prices: dict, found: dict) -> None:
        """Reicht diesem Stream 480p? Das Bild verkleinern, noch einmal lesen und vergleichen. Das kostet kein Internet."""
        q, now = self.quality.setdefault(name, {"gut": 0, "alle": 0}), time.time()
        if "stufe" in q or now - self.last_probe < PROBE_SECONDS or self.sharp[name] < SHARP or not any(found.values()) or (
                self.switches["durchschalten"] and name not in self._fixed()):
            return
        self.last_probe, s = now, self.streams[name]
        small = cv2.resize(cv2.resize(frame, (854, 480), interpolation=cv2.INTER_AREA), frame.shape[1::-1], interpolation=cv2.INTER_LINEAR)
        again, _ = read_charts(small, s["charts"], self.cfg["symbols"], s.get("bereiche"), s.get("art"), prices, s.get("zoom", 2.0))

        def key(x):
            return x and (x.direction, x.entry, x.sl, x.tp, x.tps)
        q["alle"] += 1
        q["gut"] += all(key(again.get(k)) == key(v) for k, v in found.items() if v)
        if q["alle"] - q["gut"] >= 2:
            q["stufe"] = 720
        elif q["alle"] >= PROBES:
            q["stufe"] = 480 if q["alle"] == q["gut"] else 720
        if "stufe" in q:
            log.info("%s: %dp reicht (%d von %d Proben mit 480p richtig gelesen)", name, q["stufe"], q["gut"], q["alle"])
        write_json(QUALITY_FILE, self.quality)

    def _save_data(self, now: float, rotating: bool) -> None:
        """Einen dauerhaft offenen Stream auf 480p stellen, wenn ihm das reicht."""
        if rotating:  # wenige Fenster, da lohnt sich Sparen nicht: 480p macht die Screenshots unlesbar
            return
        for name in [n for n in self.streams if n not in self.low and n not in self.loading]:
            if self.quality.get(name, {}).get("stufe") == 480 and now - self.progress[name]["opened"] > 90 and now > self.quality[name].get("ab", 0):
                done = self.browser.set_quality(name, "480P")
                if done:
                    self.low[name] = now
                else:
                    self.quality[name]["ab"] = now + 600  # Werbung im Weg: später noch einmal
                other = next((n for n in self.streams if n not in self.low and n not in self.loading), None)
                if done and other:  # YouTube merkt sich die letzte Wahl für neue Fenster, dort soll 720p stehen
                    self.browser.set_quality(other)
                self.browser.return_focus()
                log.info("%s: 480p %s", name, "gewählt, das spart Internet" if done else "ließ sich nicht wählen")
                return

    def _back_to_720(self, name: str) -> None:
        self.low.pop(name, None)
        self.quality[name]["stufe"] = 720
        write_json(QUALITY_FILE, self.quality)
        self.browser.set_quality(name)
        self.browser.return_focus()
        log.info("%s: mit 480p nicht mehr lesbar, wieder 720p", name)

    def _drop(self, name: str, keep: bool = False) -> None:
        """Fenster schließen. keep = die gelesenen Signale merken, weil der Stream gleich wieder dran ist."""
        self.browser.close(name)
        for d in (self.streams, self.readings, self.loading, self.progress, self.covered, self.tries, self.sharp, self.blur, self.reads, self.silent, self.live, self.low):
            d.pop(name, None)
        if not keep:
            self.kept.pop(name, None)
            self._forget(name)

    def _refresh_streams(self) -> None:
        """Online-Prüfung im Hintergrund, damit langsames Internet das Lesen und Handeln nicht aufhält."""
        if self.checking is None:
            if time.time() >= self.next_check or POOL_FILE.stat().st_mtime != self.pool_stamp:
                self.pool_stamp = POOL_FILE.stat().st_mtime
                self.checking = {}
                threading.Thread(target=self._check_pool, args=(self.checking,), daemon=True).start()
        elif self.checking:
            done, self.checking = self.checking, None
            self.next_check = time.time() + 60  # der Wächter fragt dann nur die, die dran sind
            if "ok" not in done:
                log.warning("Online-Prüfung fehlgeschlagen: %s", done["fehler"])
                return
            for text in done["meldungen"]:
                self._notify(text)
            if done["neu"]:
                self._new_links(done["neu"])
            if done["gefragt"] or done["neu"]:
                self.offline = self.watcher.offline(done["ok"])
                self._apply_pool(done["ok"])

    @staticmethod
    def _new_links(new: dict[int, str]) -> None:
        """Ein Kanal hat auf einen neuen Livestream gewechselt: Link in der Liste ändern, alles andere bleibt."""
        streams = all_streams()
        for s in streams:
            if s["nr"] in new:
                log.info("Neuer Link für Stream %d: %s", s["nr"], new[s["nr"]])
                s["url"] = f"https://www.youtube.com/watch?v={new[s['nr']]}"
        save_streams(streams)

    def _tell(self, key: str, text: str) -> None:
        """Ein Problem melden, dasselbe höchstens einmal am Tag."""
        if time.time() - self.told.get(key, 0) > 86400:
            self.told[key] = time.time()
            self._notify("ACHTUNG: " + text)

    def _confirmed_live(self, name: str) -> bool:
        """Direkt vor einem Signal: Sagt YouTube jetzt, dass genau dieses Video live ist? Eine Aufzeichnung wird nie gehandelt.

        Antwortet YouTube nicht, muss die Uhr oder der Kurs im Bild gerade gestimmt haben."""
        r, now = self.streams[name], time.time()
        if now - r.get("geprueft", 0) < 120:
            return True
        st = self.live.get(name, {})
        if st.get("art") == "Kerzen" and st.get("frisch") and now - st.get("ts", 0) < 120:
            return True  # die neuesten echten Kerzen sind im Bild, das kann keine Aufzeichnung. YouTube wird dafür nicht gefragt
        answer = check(r, 8)
        if answer["status"] == "online" and answer.get("video") == r.get("video"):
            r["geprueft"] = now
            return True
        if answer["status"] == "fehler":
            return st.get("art") in ("Uhr", "Kurs", "Kerzen") and now - st.get("ts", 0) < 300
        self.next_check = 0.0
        self.watcher.last.pop(str(r["nr"]), None)  # gleich richtig prüfen und einen neuen Link suchen
        return False

    def _check_pool(self, box: dict) -> None:
        try:
            box |= self.watcher.run(load_pool(), self.cfg["watch"]["recheck_minutes"], self.switches["offline_min"])
        except Exception as e:
            box["fehler"] = str(e)

    def _apply_pool(self, results: list[dict]) -> None:
        self.info = {r["name"]: {"nr": r["nr"], "status": r["status"]} for r in results if r.get("kategorie") == "info"}
        results = [r for r in results if r.get("kategorie") != "info"]
        closed = mt.closed_markets(self.cfg["symbols"])
        wanted = set(self.cfg["watch"]["symbols"]) - closed
        failed = sum(r["status"] == "fehler" for r in results)
        if results and failed >= len(results) / 2 and time.time() - self.last_net_note > 1800:
            self.last_net_note = time.time()
            self._notify(f"ACHTUNG: Internet sehr langsam, {failed} von {len(results)} Streams nicht prüfbar. "
                         "Bitte andere Videos oder Downloads beenden, am besten LAN-Kabel oder 5-GHz-WLAN")
        for name in set(self.readings) - {r["name"] for r in results}:
            log.info("Aus der Liste genommen: %s", name)
            self._drop(name)
        before, self.queue = {r["name"]: r for r in self.queue}, []
        first = {}  # Betreiber -> sein erster Stream. Reicht es nicht für alle, warten Zweitstreams und die ohne Handelschance
        for r in results:
            first.setdefault((r.get("betreiber"), tuple(r["charts"][:1])), r["nr"])
        order = sorted(results, key=lambda r: (r.get("kategorie") == "ea" and not self.switches["ea_handeln"], self._too_expensive(r), first[r.get("betreiber"), tuple(r["charts"][:1])] != r["nr"], r["nr"]))
        self.rank = {r["name"]: i for i, r in enumerate(order)}
        for r in order:
            name = r["name"]
            if not wanted & set(r["charts"]):  # nicht gewählt oder Markt zu: Fenster sparen
                r["status"] = "offline"
            if r["status"] == "online":
                old = self.streams.get(name)
                if old and old["video"] == r["video"]:
                    if any(old.get(k) != r.get(k) for k in ("charts", "timeframe", "art", "bereiche", "zoom")):
                        self._forget(name)
                        self.changing.discard(name)
                    self.streams[name] = r
                elif old:  # derselbe Stream hat eine neue Video-Adresse
                    self._open(r)
                else:
                    self.queue.append(r)
            elif r["status"] == "offline" and name in self.readings:
                log.info("Offline, nicht gewählt oder Markt zu: %s", name)
                self._drop(name)
            elif r["status"] == "fehler":  # Netzproblem: offenen Stream einfach weiterlaufen lassen
                log.warning("Online-Prüfung %s: %s", name, r["info"])
                if name in before:
                    self.queue.append(before[name])

    def _too_expensive(self, r: dict) -> bool:
        """True, wenn in keinem Markt des Streams der Spread gerade einen Trade zulässt."""
        for sym in set(r["charts"]) & set(self.cfg["watch"]["symbols"]):
            q, a = mt.bid_ask(sym), mt.atr(sym, self.risk["atr_period"], "M15")
            most = self._max_spread(sym)
            if q and a and 100 * (q[1] - q[0]) / (1.5 * a) <= self.switches["max_spread"] and not (most and mt.spread_points(sym) > most):
                return False
        return True

    def _max_spread(self, sym: str) -> int:
        """Spreadfilter in Punkten: gemessener Vorschlag oder der eigene Wert. 0 = aus."""
        own = self.switches["spreads"].get(sym, 0)
        return self.spreads.get(sym, {}).get("vorschlag", own) if self.switches["spread_auto"] else own

    def _measure_spreads(self) -> None:
        """Alle paar Stunden im Hintergrund den normalen Spread messen."""
        now = time.time()
        if self.spread_job and self.spread_job.poll() is not None:
            self.spread_job, self.spreads = None, read_json(SPREAD_FILE, {}).get("maerkte", {})
        if self.spread_job is None and now - self.last_spread > 1800 and now - read_json(SPREAD_FILE, {}).get("ts", 0) > SPREAD_HOURS * 3600:
            self.last_spread = now
            self.spread_job = subprocess.Popen([sys.executable, "-m", "signalbot.spread"], cwd=ROOT, creationflags=(
                subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS))

    def _open(self, r: dict) -> None:
        try:
            self.browser.open(r["name"], r["video"])
        except Exception as e:
            log.warning("Öffnen fehlgeschlagen %s: %s", r["name"], str(e).splitlines()[0])
            self.browser.close(r["name"])
            self.streams.pop(r["name"], None)
            return
        self.streams[r["name"]] = r
        self.sharp.pop(r["name"], None)
        self.reads.pop(r["name"], None)
        self.low.pop(r["name"], None)
        self.loading[r["name"]] = time.time()
        now, old = time.time(), self.progress.get(r["name"], {})
        self.progress[r["name"]] = {"frame": old.get("frame") if old.get("frozen") else None, "since": now,
                                    "opened": now, "frozen": old.get("frozen", False),
                                    "tries": old.get("tries", 0)}
        log.info("Offen: %s", r["name"])

    def _forget(self, name: str) -> None:
        """Was danach im Chart steht, ist erst einmal Bestand und kein neues Signal."""
        for key in [k for k in self.tracker.state if k[0].startswith(name + "|")]:
            del self.tracker.state[key]

    def _moving(self, name: str, frame: np.ndarray, now: float) -> bool:
        """False, solange der Stream eingefroren ist. Er bleibt offen und wird weiter geprüft."""
        p = self.progress[name]
        if p["frame"] is None or p["frame"].shape != frame.shape or 100 * np.mean(cv2.absdiff(frame, p["frame"]) > 40) > MIN_MOTION_PERCENT:
            if p["frozen"] and p["frame"] is not None:
                log.info("%s: läuft wieder", name)
                p["frozen"], p["tries"] = False, 0
                self._forget(name)
            p["frame"], p["since"] = frame, now
        elif now - p["since"] > self.switches["stall"]:
            if not p["frozen"]:
                log.info("%s: EINGEFROREN, zählt nicht mit, wird weiter geprüft", name)
                p["frozen"] = True
            if now - p["opened"] > self._retry_after(p):  # vielleicht hängt nur unser Fenster
                p["tries"] += 1
                r = self.streams[name]
                if p["tries"] > FROZEN_TRIES and any(q["name"] not in self.parked for q in self.queue):
                    log.info("%s: bleibt eingefroren, macht Platz für einen wartenden Stream", name)
                    self._drop(name)
                    self.queue.append(r)
                    self.parked[name] = now + PARK_SECONDS
                else:
                    log.info("%s: eingefroren, Versuch %d", name, p["tries"])
                    self._open(r)
        return not p["frozen"]

    def _retry_after(self, p: dict) -> int:
        """Sekunden bis zum nächsten Neuladen eines eingefrorenen Streams."""
        return max(REOPEN_SECONDS, self.switches["stall"]) if p["tries"] <= FROZEN_TRIES else PARK_SECONDS

    def _candles(self, name: str, info: dict, prices: dict, now: float) -> tuple[int, int] | None:
        """Kerzen im Bild mit den echten vergleichen: (so viele der neuesten fehlen, Minuten je Kerze). None = nicht sicher zu erkennen."""
        fixed, out = self.streams.get(name, {}).get("timeframe", "auto"), []
        for sym, i in info.items():
            tf = i.get("tf") or (fixed if fixed != "auto" and name not in self.changing else None)
            part = i.pop("teil", None)
            if not part or not tf or not prices.get(sym):
                continue
            seen = self.candle_fit.setdefault((name, sym, tf), {"lage": None, "versuch": 0.0})
            full = now - seen["versuch"] > CANDLE_RETRY  # die ganze Suche dauert ein paar Sekunden
            if not (full or seen["lage"]) or not (bars := mt.candles(sym, tf, kerzen.BARS)):
                continue
            try:
                r = kerzen.compare(*part, np.array(bars), prices[sym], seen["lage"], full)
            except (ValueError, IndexError) as e:
                log.warning("%s: Kerzen nicht vergleichbar: %s", name, e)
                r = None
            if full:
                seen["versuch"] = now
            if kerzen.fits(r):
                if not seen["lage"]:
                    log.info("%s %s %s: Kerzen erkannt (%.2f, Zufall %.2f), es fehlen %d", name, sym, tf, r["wert"], r["zufall"], r["fehlt"])
                seen["lage"] = {k: r[k] for k in ("breite", "dy", "size", "zufall")}
                out.append((r["fehlt"], TF_MINUTES[tf]))
                if r["fehlt"] <= 1 and r["fein"] < CANDLE_FINE * prices[sym] and abs(r["versatz"]) < PRICE_OK * prices[sym] and (q := mt.bid_ask(sym)):
                    # Kerzen im MetaTrader zeigen den Verkaufskurs, gerechnet wird überall mit der Mitte
                    self.candle_basis.setdefault((name, sym), deque(maxlen=15)).append(r["versatz"] + (q[1] - q[0]) / 2)
            elif full:
                seen["lage"] = None
        return min(out, key=lambda o: o[0] * o[1]) if out else None

    def _is_live(self, name: str, info: dict, prices: dict, now: float) -> bool:
        """Zeigt der Stream den Chart von jetzt? Zuerst zählen die Kerzen, dann die Uhr im Bild, dann der laufende Kurs.

        Zeitzonen sind egal. Ist beides nicht lesbar, gilt der Stream weiter, die Anzeige sagt dann "unbekannt"."""
        st = self.live.setdefault(name, {"art": "", "schlecht": 0, "falsch": [], "geladen": 0.0})
        lags = [i["uhr"] for i in info.values() if i.get("uhr") is not None]
        offs = {}
        for sym, i in info.items():
            if i.get("kurs") and prices.get(sym):
                offs[sym] = (i["kurs"] - prices[sym]) / prices[sym]
                if abs(offs[sym]) < PRICE_OK:
                    self.basis.setdefault((name, sym), deque(maxlen=15)).append(prices[sym] - i["kurs"])
        same = any(abs(o) < PRICE_OK for o in offs.values())
        use = self.switches["kerzen"]  # abgeschaltet zählen nur Uhr und Kurs
        candles = self._candles(name, info, prices, now) if use else None
        if not use and st["art"] == "Kerzen":
            st["art"] = ""
        gap = candles[0] * candles[1] if candles else None
        clock_ok = any(abs(v) <= OLD_SECONDS for v in lags)
        fresh, old = bool(candles) and (gap <= CANDLE_FRESH or candles[0] <= 1), bool(candles) and candles[0] >= 6 and gap >= CANDLE_OLD
        st["pruefung"] = {"kerzen": "aus" if not use else "nein" if not candles else "passt" if fresh else "falsch" if old else "unklar",
                          "uhr": "nein" if not lags else "passt" if clock_ok else "falsch", "kurs": "nein" if not offs else "passt" if same else "falsch"}
        if fresh:  # die neuesten Kerzen sind da, die Zeitzone im Bild ist egal
            st["schlecht"], st["falsch"] = 0, []
            self.old_since.pop(name, None)
            st |= {"art": "Kerzen", "ts": now, "frisch": gap <= CANDLE_FRESH}
            return True
        if old and not clock_ok:
            bad, text = True, f"im Bild fehlen die letzten {candles[0]} Kerzen, es ist etwa {gap} Minuten alt"
        elif lags:
            lag = min(lags, key=abs)
            half_hours = abs(lag - round(lag / 1800) * 1800) < 120  # dann ist eher die Zeitzone falsch gelesen
            bad = abs(lag) > OLD_SECONDS and not (half_hours and same)
            text = f"Uhr im Bild {abs(lag) / 60:.0f} Minuten {'zurück' if lag > 0 else 'voraus'}"
        else:
            # Ein einzelner falscher Kurs kann eine alte Kerze unter dem Mauszeiger sein. Eine Aufzeichnung bewegt sich
            wrong = {i["kurs"] for s, i in info.items() if s in offs and abs(offs[s]) > PRICE_BAD}
            near = any(i.get("nah") for i in info.values())  # irgendwo im Bild steht der echte Kurs von jetzt
            by_clock = st["art"] in ("Uhr", "Kerzen") and now - st.get("ts", 0) < 1800  # die Uhr war vorhin richtig, das zählt mehr
            st["falsch"] = [] if same or near or by_clock else (st["falsch"] + [v for v in wrong if v not in st["falsch"]])[-9:]
            bad = len(st["falsch"]) >= 4
            text = f"Kurs im Bild {100 * max(offs.values(), key=abs):+.1f} % daneben" if bad and offs else "Kurs passt nicht"
        if not bad:
            st["schlecht"] = 0
            self.old_since.pop(name, None)
            if lags or same:
                st |= {"art": "Uhr" if lags else "Kurs", "ts": now}
            return True
        st["schlecht"] += 1
        if st["schlecht"] >= 2:  # einmal kann ein Lesefehler sein, auch dann wird dieses Bild nicht benutzt
            if st["art"] != "alt":
                log.info("%s: NICHT LIVE, %s, zählt nicht mit", name, text)
            st |= {"art": "alt", "text": text}
            self._forget(name)
        return False

    def _picture(self, name: str, sym: str, tf: str, sig: ChartSignal, frame: np.ndarray, now: float) -> str:
        """Screenshot zum Signal: Bild des Streams, oben die Werte, das Signal ist eingekreist."""
        img, (h, w) = frame.copy(), frame.shape[:2]
        if sig.spot:
            x, amber = int(sig.spot[0] * w), (32, 160, 240)
            if sig.spot[1] is None:  # nur die Lage von links nach rechts ist bekannt
                for y0, y1 in ((0, 46), (h - 1, h - 47)):
                    cv2.arrowedLine(img, (x, y0), (x, y1), amber, 4, cv2.LINE_AA, tipLength=0.4)
            else:
                cv2.ellipse(img, (x, int(sig.spot[1] * h)), (75, 30), 0, 0, 360, amber, 3, cv2.LINE_AA)
        color = (115, 181, 34) if sig.direction == "long" else (77, 72, 229)
        bar = np.full((40, w, 3), color, np.uint8)
        values = "   ".join(f"{k} {fmt(v)}" for k, v in [("Einstieg", sig.entry), ("SL", sig.sl), *((f"TP{i}", t) for i, t in enumerate(sig.tps or [sig.tp], 1))] if v)
        text = f"{sig.direction.upper()} {sym} {tf}   {time.strftime('%d.%m.%Y %H:%M:%S', time.localtime(now))}   Stream {self._nr(name)}   {values}"
        cv2.putText(bar, text.encode("ascii", "replace").decode(), (12, 27), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1, cv2.LINE_AA)
        file = f"{time.strftime('%Y%m%d-%H%M%S', time.localtime(now))}_{self._nr(name)}_{sym}.jpg"
        try:
            PICTURE_DIR.mkdir(exist_ok=True)
            (PICTURE_DIR / file).write_bytes(cv2.imencode(".jpg", np.vstack([bar, img]), [cv2.IMWRITE_JPEG_QUALITY, 90])[1].tobytes())
        except OSError as e:
            log.warning("Screenshot nicht gespeichert: %s", e)
            return ""
        return file

    def _sharp_picture(self) -> None:
        """Auf Wunsch noch ein Bild vom Stream in 1080p, in einem eigenen Fenster. Immer nur ein Schritt je Durchgang."""
        key, now, job = "#scharf", time.time(), self.sharp_job
        if job is None:
            w = read_json(SHARP_FILE, {})
            if not w:
                return
            SHARP_FILE.unlink(missing_ok=True)
            s = next((s for s in all_streams() if s["nr"] == w.get("nr")), None)
            if not s or now - w.get("ts", 0) > 60 or not re.fullmatch(r"[\w.-]+\.jpg", w.get("bild", "")):
                return
            self.sharp_job = job = {"bild": w["bild"], "start": now, "next": now + 12, "stufe": 0, "nr": s["nr"], "name": s["name"]}
            self.sharp_state = {"bild": w["bild"], "stand": "Stream wird in 1080p geöffnet, das dauert etwa 30 Sekunden ..."}
            try:
                self.browser.open(key, s["url"][-11:])
            except RuntimeError as e:
                self.sharp_job, self.sharp_state = None, {"bild": w["bild"], "stand": f"Ging nicht: {e}", "ende": True}
            return
        if now < job["next"]:
            return
        text = ""
        if not self.browser.alive(key) or now - job["start"] > 120:
            text = "Ging nicht: Werbung, kein 1080p, oder der Stream läuft gerade nicht. Bitte später noch einmal."
        elif job["stufe"] == 0:
            job["next"] = now + 6
            self.browser.shrink(key)  # die Klicks ins Menü passen nur zur üblichen Fenstergröße
            time.sleep(0.7)
            if self.browser.set_quality(key, "1080P"):
                self.browser.grow(key)
                job |= {"stufe": 1, "next": now + 10}
        elif (img := self.browser.big_frame(key)) is not None:
            bar = np.full((44, img.shape[1], 3), (80, 21, 74), np.uint8)
            cv2.putText(bar, f"Stream {job['nr']}   neu aufgenommen {time.strftime('%d.%m.%Y %H:%M:%S')}".encode("ascii", "replace").decode(), (12, 30),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (83, 196, 246), 2, cv2.LINE_AA)
            file = job["bild"].removesuffix(".jpg") + "_scharf.jpg"
            (PICTURE_DIR / file).write_bytes(cv2.imencode(".jpg", np.vstack([bar, img]), [cv2.IMWRITE_JPEG_QUALITY, 93])[1].tobytes())
            text = "fertig"
        else:
            job["next"] = now + 3
        if text:
            if self.browser.alive(key) and job["stufe"]:  # YouTube merkt sich die Wahl für neue Fenster, dort soll 720p stehen
                self.browser.shrink(key)
                time.sleep(1.5)
                self.browser.set_quality(key)
            self.browser.close(key)
            self.browser.return_focus()
            self.sharp_job, self.sharp_state = None, {"bild": job["bild"], "stand": text, "ende": True}

    def _offset(self, name: str, sym: str) -> float:
        """Um so viel liegt der Broker über (plus) oder unter dem Kurs des Streams. 0 = unbekannt oder ausgeschaltet."""
        for seen in (self.basis.get((name, sym), ()), self.candle_basis.get((name, sym), ())):
            if self.switches["ausgleich"] and len(seen) >= 3:
                return statistics.median(seen)
        return 0.0

    def _read_stream(self, name: str, closed: set[str]) -> None:
        s, now = self.streams[name], time.time()
        frame = self.browser.frame(name)
        if frame is None and self.browser.is_covered:
            self.readings[name] = {"nr": s["nr"], "stand": "YouTube-Hinweis verdeckt das Bild", "ts": now}
            self._forget(name)
            if name not in self.covered:
                self.covered[name] = now
                self._notify(f"YouTube-Hinweis über dem Bild, bitte „Streams zeigen“ anschalten und wegklicken: {name}")
            elif now - self.covered[name] > 120:  # vielleicht ist er nach neuem Laden weg
                self.covered[name] = now + 1800
                self._open(s)
            return
        if frame is not None:
            self.covered.pop(name, None)
        if frame is None:
            since = self.loading.setdefault(name, now)
            self.readings[name] = {"nr": s["nr"], "stand": "Seite lädt" if now - since < LOADING_SECONDS
                                   else "Seite hängt, wird neu geladen", "ts": now} | self.kept.get(name, {})
            return
        self.loading.pop(name, None)
        if not self._moving(name, frame, now):
            if p := self.progress.get(name):
                wait = max(0, p["opened"] + self._retry_after(p) - now)
                self.readings[name] = {"nr": s["nr"], "stand": f"eingefroren, neuer Versuch in {wait / 60:.0f} min", "ts": now}
            return
        self.sharp[name] = sharpness(frame)
        prices = {sym: sum(q) / 2 for sym in self.cfg["symbols"] if (q := mt.bid_ask(sym))}
        found, info = read_charts(frame, s["charts"], self.cfg["symbols"], s.get("bereiche"), s.get("art"), prices,
                                  s.get("zoom", 2.0))
        if not self._is_live(name, info, prices, now):
            st = self.live[name]
            self.readings[name] = {"nr": s["nr"], "stand": "nicht live: " + st["text"] if st["art"] == "alt" else "Kerzen, Uhr oder Kurs werden geprüft",
                                   "ts": now, "live": st["art"]}
            if st["art"] == "alt" and now - self.old_since.setdefault(name, now) > 600:
                self._tell(f"alt{name}", f"Stream {s['nr']} ({name}) zeigt vielleicht eine Aufzeichnung: {st['text']}. Er wird nicht gehandelt, bitte ansehen")
            if st["art"] == "alt" and now - st["geladen"] > 900:  # vielleicht hängt nur unser Fenster hinterher
                st["geladen"] = now
                self._open(s)
            return
        fixed = None if s["timeframe"] == "auto" else s["timeframe"]
        if any(i["tf"] and i["tf"] != fixed for i in info.values()):
            self.changing.add(name)  # dann gilt nur noch, was wirklich in der Kopfzeile steht
        if name in self.changing:
            fixed = None
        shown = {}
        for sym, sig in found.items():
            tf = info[sym]["tf"] or fixed
            if info[sym].get("leer"):  # Position geschlossen: die nächste ist wieder ein neues Signal
                self.tracker.update(f"{name}|{tf}", sym, ChartSignal(sym, "leer", "tabelle"), now)
            shown[sym] = {"tf": tf, "wechselt": name in self.changing, "grund": info[sym]["grund"]}
            if sig:
                shown[sym] |= {"richtung": sig.direction, "art": sig.kind, "entry": sig.entry, "sl": sig.sl,
                               "tp": sig.tp, "neu": self.last_new.get((name, sym, tf))}
            elif self.sharp[name] < SHARP and info[sym]["grund"] != "keine offene Position":
                shown[sym]["grund"] = "Bild unscharf, Internet zu langsam"
            if not sig or tf not in TF_MINUTES or sym in closed or sym not in self.cfg["watch"]["symbols"]:
                continue
            self.seen[(name, sym, tf)] = now
            if self.tracker.update(f"{name}|{tf}", sym, sig, now):
                if not self._confirmed_live(name):
                    self._notify(f"ACHTUNG: Signal von Stream {s['nr']} ({name}) nicht benutzt: YouTube bestätigt nicht, dass er gerade live ist")
                    self._forget(name)
                    break
                self.last_new[(name, sym, tf)] = shown[sym]["neu"] = now
                late, up = self.tracker.late, self._offset(name, sym)
                bild = self._picture(name, sym, tf, sig, frame, now)
                entry, sl, tp = (v and v + up for v in (sig.entry, sig.sl, sig.tp))
                if up:
                    log.info("%s: Broker liegt %+.6g neben dem Stream, Einstieg, SL und TP verschoben", name, up)
                if up and sl and tp:
                    self._compare(sym, sig.direction, name, sl, tp, up, now)
                self._on_signal(Vote(name, s["betreiber"], tf, sym, sig.direction, now, entry, sl, tp, [t + up for t in sig.tps], bild,
                                     {**self.live[name].get("pruefung", {}), "art": self.live[name]["art"], "lesen": sig.kind, "versatz": up,
                                      "youtube": "passt" if now - s.get("geprueft", 0) < 150 else "nein"}), late)
        self.reads[name] = self.reads.get(name, 0) + 1
        good = any("richtung" in c for c in shown.values())
        if name in self.low and not good and now - self.low[name] > 30 and self.quality.get(name, {}).get("stufe") == 480:
            self.quality[name]["leer"] = self.quality[name].get("leer", 0) + 1
            if self.quality[name]["leer"] >= 5:
                self._back_to_720(name)
        elif good:
            self.quality.get(name, {}).pop("leer", None)
            if name in self.streams and name not in self.low:
                self._probe_quality(name, frame, prices, found)
        empty = any(i["grund"] in ("keine offene Position", "gerade nicht in der Liste") for i in info.values())
        self._watch_silence(name, good or empty, now)
        self._watch_blind(s, good or empty or any(i.get("tf") or i.get("kurs") for i in info.values()), now)
        self.readings[name] = {"nr": s["nr"], "stand": "gelesen" if good else "kein Signal erkennbar (evtl. Werbung)",
                               "ts": now, "charts": shown, "live": self.live[name]["art"]}

    def _watch_blind(self, s: dict, chart: bool, now: float) -> None:
        """Stundenlang kein Chart zu erkennen, obwohl der Stream live ist: vielleicht zeigt er jetzt etwas anderes."""
        if chart:
            self.blind.pop(s["name"], None)
            return
        since, looks = self.blind.get(s["name"], (now, 0))
        self.blind[s["name"]] = (since, looks + 1)
        if now - since > BLIND_SECONDS and looks >= 10:
            self._tell(f"blind{s['name']}", f"Stream {s['nr']} ({s['name']}) lässt sich seit {(now - since) / 3600:.0f} Stunden nicht lesen. Bitte ansehen, ob dort noch der Chart läuft")

    def _watch_silence(self, name: str, good: bool, now: float) -> None:
        """Lange kein lesbares Signal: vielleicht hängt Werbung oder ein Hinweis fest, dann hilft neu laden."""
        if good:
            self.silent.pop(name, None)
            return
        since, tries = self.silent.setdefault(name, (now, 0))
        if now - since > SILENT_SECONDS * 2 ** min(tries, 4):
            log.info("%s: %d Minuten kein Signal lesbar, wird neu geladen", name, (now - since) // 60)
            self.silent[name] = (now, tries + 1)
            self._open(self.streams[name])

    # ---------- Signale ----------
    def _on_signal(self, v: Vote, late: float = 0.0) -> None:
        """late = so viele Sekunden kann das Signal schon alt sein, weil der Stream nicht offen war."""
        if late:
            log.info("Später entdeckt, höchstens %.0f Minuten alt", late / 60)
        log.info("NEUES SIGNAL %s: %s %s %s entry=%s sl=%s tp=%s", v.stream, v.timeframe, v.direction,
                 v.symbol, v.entry, v.sl, v.tp)
        append_jsonl(SIGNALS_LOG, {**vars(v), "spaet": round(late), "mt5_ts": mt.server_time(v.symbol)})
        self.feed.vote(v)
        if late <= 60 * self.switches["nachholen"]:
            self.voting.add(v)
        if self.cfg["learning"]["shadow_trades"] and late <= 60 * self.switches["nachholen"]:
            self._open_shadow(v)
        entry = None
        if self.switches["min_streams"] == 1:
            levels = bool(v.sl and v.tp)
            entry = self._on_decision(Decision(v.symbol, v.direction, v.timeframe, [v.stream], 1.0, v.entry, v.sl, v.tp,
                                       [v.sl] if v.sl else [], [v.tp] if v.tp else [], v.stream,
                                       [(v.stream, v.sl, v.tp)] if levels else [], {v.stream: v.tps}, v.bild, v.erkannt), v.ts, late)
        if entry and entry["demo"]:
            result = f"Demo-Trade offen, {entry['lot']:g} Lot"
        elif entry and entry["status"] == "wartet":
            result = f"{'Stop' if entry.get('weg') == 'stop' else 'Limit'}-Order bei {fmt(entry['entry'])}, {entry['lot']:g} Lot"
        elif entry:
            result = "Kein Trade: " + entry.get("hinweis", "nur messen")
        else:
            result = "Zählt als Stimme"
        self.signals = (self.signals + [{
            "ts": v.ts, "nr": self._nr(v.stream), "stream": v.stream, "symbol": v.symbol, "richtung": v.direction,
            "entry": entry["entry"] if entry else v.entry, "sl": entry["sl"] if entry else v.sl,
            "tp": entry["tp"] if entry else v.tp, "ergebnis": result, "bild": v.bild, "id": entry["id"] if entry else 0}])[-30:]
        x = self.signals[-1]
        self._log_message("signal", f"{v.direction.upper()} {coin(v.symbol)}, Stream {x['nr']} {v.stream}: Einstieg {fmt(x['entry'])}, SL {fmt(x['sl'])}, TP {fmt(x['tp'])}. {result}",
                          nr=x["nr"], id=x["id"], bild=v.bild)

    def _open_shadow(self, v: Vote) -> None:
        q, a = mt.bid_ask(v.symbol), mt.atr(v.symbol, self.risk["atr_period"], v.timeframe)
        if q is None or a is None:
            return
        price = q[1] if v.direction == "long" else q[0]  # mit Spread, wie ein echter Einstieg
        sl, tp = SLTPBandit.levels(SHADOW_ARM, v.direction, price, a)
        self.trades["shadow"].append({"stream": v.stream, "symbol": v.symbol, "direction": v.direction,
                                      "price": price, "sl": sl, "tp": tp, "ts": time.time()})
        self._remember("einzel", v.symbol, v.direction, [v.stream], price, sl, tp, SHADOW_ARM).update(bild=v.bild, erkannt=v.erkannt)

    def _paper_decision(self, d: Decision) -> None:
        """Jede SL/TP-Variante derselben Abstimmung auf Papier mitlaufen lassen, um sie fair zu vergleichen."""
        q, a = mt.bid_ask(d.symbol), mt.atr(d.symbol, self.risk["atr_period"], d.timeframe)
        if q is None or a is None:
            return
        price = q[1] if d.direction == "long" else q[0]
        variants = {arm: SLTPBandit.levels(arm, d.direction, price, a) for arm in self.learner.sltp.arms}
        own = {n: (sl, tp) for n, sl, tp in self._own(d, price).values()}
        for arm, (sl, tp) in (variants | level_variants(d, price) | own).items():
            self.trades["shadow"].append({"arm": arm, "symbol": d.symbol, "direction": d.direction,
                                          "price": price, "sl": sl, "tp": tp, "ts": time.time()})

    def _update_shadows(self) -> None:
        still_open = []
        for s in self.trades["shadow"]:
            q = mt.bid_ask(s["symbol"])
            if q is None:
                still_open.append(s)
                continue
            long_ = s["direction"] == "long"
            price = q[0] if long_ else q[1]
            hit_tp = price >= s["tp"] if long_ else price <= s["tp"]
            hit_sl = price <= s["sl"] if long_ else price >= s["sl"]
            if hit_tp or hit_sl:
                if "arm" in s:  # Abstimmung: Ergebnis in Vielfachen des Risikos
                    r = (1 if long_ else -1) * (price - s["price"]) / abs(s["price"] - s["sl"])
                    self.learner.sltp.update(s["symbol"], s["arm"], r)
                    log.info("Abstimmung auf Papier %s, SL/TP-Variante %s: %.2f R", s["symbol"], s["arm"], r)
                else:
                    self.learner.streams.update(s["stream"], win=hit_tp)
                    log.info("Schatten-Trade %s %s: %s", s["stream"], s["symbol"], "WIN" if hit_tp else "LOSS")
            elif time.time() - s["ts"] < SHADOW_MAX_AGE:
                still_open.append(s)
        self.trades["shadow"] = still_open

    def _compare(self, symbol: str, direction: str, stream: str, sl: float, tp: float, up: float, now: float) -> None:
        """Hilft der Kursausgleich? Dasselbe Signal auf Papier mit und ohne ihn, Einstieg jeweils zum Kurs von jetzt."""
        if not (q := mt.bid_ask(symbol)):
            return
        sign = 1 if direction == "long" else -1
        price, e = q[1] if sign > 0 else q[0], {"ts": now, "symbol": symbol, "richtung": direction, "stream": stream, "up": up}
        for key, a, b in (("mit", sl, tp), ("ohne", sl - up, tp - up)):
            ok = sign * (price - a) > 0 and sign * (b - price) > 0  # sonst gäbe es gar keinen Trade: Ergebnis 0
            e[key] = {"price": price, "sl": a, "tp": b, "R": None if ok else 0.0}
        self.trades["vergleich"] = (self.trades["vergleich"] + [e])[-1000:]

    def _update_compare(self) -> None:
        for e in self.trades["vergleich"]:
            if all(e[k]["R"] is not None for k in ("mit", "ohne")) or not (q := mt.bid_ask(e["symbol"])):
                continue
            sign = 1 if e["richtung"] == "long" else -1
            price = q[0] if sign > 0 else q[1]
            for x in (e["mit"], e["ohne"]):
                if x["R"] is None and (sign * (price - x["tp"]) >= 0 or sign * (price - x["sl"]) <= 0 or time.time() - e["ts"] > SHADOW_MAX_AGE):
                    x["R"] = round(sign * (price - x["price"]) / abs(x["price"] - x["sl"]), 2)

    def _risk(self) -> float:
        """Risiko je Trade als Anteil am Konto. Fester Betrag: umgerechnet auf den Kontostand von jetzt."""
        if self.switches["groesse"] == "usd":
            equity = mt.account().get("equity", 0)
            return self.switches["risiko_usd"] / equity if equity > 0 else 0.0
        return self.switches["risiko"] / 100

    def _lot(self, symbol: str) -> float | None:
        return self.switches["lots"].get(symbol, 0.01) if self.switches["groesse"] == "lot" else None

    def _example(self, sym: str) -> dict | None:
        """Was ein Trade mit den jetzigen Einstellungen bedeuten würde, für das Bedienfenster."""
        s = self.switches
        q, a = mt.bid_ask(sym), mt.atr(sym, self.risk["atr_period"], "M15")
        if not q or not a:
            return None
        d = Decision(sym, "long", "M15", [], 1.0)
        own = self._own(d, q[1])
        _, sl, tp = own[s["sl_tp"]] if s["sl_tp"] in own else ("", *SLTPBandit.levels("1.5x1.5", "long", q[1], a))
        tp = with_ratio(s, "long", q[1], sl, tp)
        return {"symbol": sym, "kurs": q[1], "spread": q[1] - q[0], "sl_abstand": q[1] - sl, "tp_abstand": tp - q[1],
                "geschaetzt": s["sl_tp"] not in own,
                "punkte": mt.spread_points(sym), **mt.size(sym, q[1] - sl, self._risk(), self._lot(sym))}

    # ---------- Demo-Trades ----------
    def _own(self, d: Decision, price: float) -> dict[str, tuple[str, float, float]]:
        c = self.switches["atr"]
        return own_variants(self.switches, d.direction, price, mt.atr(d.symbol, c["periode"], c["tf"]))

    def _levels(self, d: Decision, price: float, a: float) -> tuple[str, float, float]:
        s = self.switches
        arm, sl, tp = self._base_levels(d, price, a)
        if s["tp_regel"] == "stream":
            return arm, sl, tp
        if s["sl_tp"] == "stream" and arm != "stream" and d.sl and (d.sl < price) == (d.direction == "long"):
            arm, sl = "stream", d.sl  # der Stream nennt nur den SL, das reicht hier: der TP wird ausgerechnet
        return f"{arm} CRV {s['crv']:g}", sl, with_ratio(s, d.direction, price, sl, tp)

    def _base_levels(self, d: Decision, price: float, a: float) -> tuple[str, float, float]:
        arm, levels, own = self.switches["sl_tp"], level_variants(d, price), self._own(d, price)
        if arm in own:
            return own[arm]
        if arm in levels:
            return arm, *levels[arm]
        arm = self.learner.sltp.choose(d.symbol)  # "bot", oder die Streams nennen keine brauchbaren Werte
        return arm, *SLTPBandit.levels(arm, d.direction, price, a)

    def _on_decision(self, d: Decision, now: float, late: float = 0.0) -> dict | None:
        log.info("ABSTIMMUNG: %s", d)
        q, a = mt.bid_ask(d.symbol), mt.atr(d.symbol, self.risk["atr_period"], d.timeframe)
        if q is None or a is None:
            log.warning("Kein Kurs für %s, Abstimmung verfällt", d.symbol)
            return None
        market = price = q[1] if d.direction == "long" else q[0]
        arm, sl, tp = self._levels(d, price, a)
        way = ""  # leer = sofort, "limit" oder "stop" = wartende Order am Einstieg des Streams, sonst der Grund für keinen Trade
        if d.entry and abs(d.entry - price) / price <= self.risk["max_entry_deviation"]:
            if way := "limit" if self._wants_limit(d, sum(q) / 2) else "stop" if self._wants_stop(d, q) else "":
                price = d.entry
                arm, sl, tp = self._levels(d, price, a)
        if not way and late > 60 * self.switches["nachholen"] and (not d.entry or self.switches["limit"] != "limit"):
            way = f"Signal zu alt (bis {late / 60:.0f} min)"
        goals = self._targets(d, arm, sl, tp, price, q[1] - q[0])
        if late and way in ORDER_WAYS and (hit := self._over(d, sum(q) / 2, sl, goals[-1], late)):
            way = f"{hit} war schon erreicht"
        append_jsonl(SIGNALS_LOG, {"abstimmung": vars(d), "ts": now, "mt5_ts": mt.server_time(d.symbol),
                                   "preis": price, "variante": arm, "sl": sl, "tp": tp})
        self.feed.decision(d, price, sl, tp)
        self.last_decision = {"ts": now, "symbol": d.symbol, "richtung": d.direction, "preis": price, "sl": sl,
                              "tp": tp, "variante": arm, "streams": d.streams}
        text = f"SIGNAL {d.direction} {coin(d.symbol)}: Einstieg {fmt(price)}, SL {fmt(sl)}, TP {fmt(tp)}"
        if len(d.streams) > 1:
            self._notify(text)
        else:  # einzelne Streams melden oft, da reicht der Hinweis beim Trade
            log.info("%s (%s)", text, d.lead)
        if late <= 600:  # beim Durchschalten sind Signale ein paar Minuten alt, auf Papier zählt ohnehin der Kurs von jetzt
            self._paper_decision(d)  # läuft immer mit, daraus lernt der Bot
        entry = self._remember("gemeinsam", d.symbol, d.direction, d.streams, price, sl, tp, arm)
        entry |= {"bild": d.bild, "erkannt": d.erkannt}
        if len(goals) > 1:
            entry["tps"] = goals
        if way not in ORDER_WAYS:
            entry["hinweis"] = way
            entry |= {"status": "ausgelassen", "ende": now}  # auch auf Papier nicht verfolgen, der Verlauf ist schon bekannt
            log.info("%s: %s übersprungen", way, d.symbol)
        else:
            self._execute(d, price, arm, sl, goals, entry, market if way else None, way)
            if way and entry["status"] == "läuft":  # Order nicht gesetzt: auf Papier gäbe es keinen ehrlichen Einstieg
                entry |= {"status": "ausgelassen", "ende": now}
        return entry

    @staticmethod
    def _over(d: Decision, mid: float, sl: float, tp: float, late: float) -> str:
        """Ist ein später entdecktes Signal schon vorbei? "SL", "TP" oder leer.

        late ist nur die längste mögliche Zeit: Beim Durchschalten kann das Signal auch erst eben gekommen sein. Der Kurs der
        letzten Minuten war dann vor dem Signal und zählt nicht, da gilt nur der Kurs von jetzt."""
        sign = 1 if d.direction == "long" else -1
        if sign * (mid - sl) <= 0:
            return "SL"
        if sign * (mid - tp) >= 0:
            return "TP"
        if late <= 600 or not d.entry:  # ohne Einstieg vom Stream sind SL und TP vom Kurs von jetzt aus gerechnet
            return ""
        return mt.touched(d.symbol, late, d.direction, sl, tp)

    def _wants_limit(self, d: Decision, mid: float) -> bool:
        """Ist der Kurs schon weiter als der Einstieg des Streams: dort eine Limit-Order, oder gleich zum Marktpreis?"""
        sign, mode = 1 if d.direction == "long" else -1, self.switches["limit"]
        if sign * (mid - d.entry) <= 0:
            return False  # Kurs ist besser als im Stream
        if mode == "limit" or (d.tp and sign * (mid - d.tp) >= 0):  # TP1 ist schon erreicht: jetzt nicht mehr hinterherlaufen
            return True
        return mode == "nah" and bool(d.tp) and (mid - d.entry) / (d.tp - d.entry) > self.switches["markt_bis"] / 100

    def _wants_stop(self, d: Decision, q: tuple[float, float]) -> bool:
        """Der Kurs ist noch nicht am Einstieg des Streams: dort eine Stop-Order? Weniger als einen Spread davor lohnt das Warten nicht."""
        gap = d.entry - q[1] if d.direction == "long" else q[0] - d.entry
        return self.switches["vorher"] == "stop" and gap > q[1] - q[0]

    def _targets(self, d: Decision, arm: str, sl: float, tp: float, price: float, spread: float) -> list[float]:
        """Alle Take-Profits, auf die die Position verteilt wird. Nur wenn SL und TP genau vom Stream kommen."""
        if arm == "stream" and self.switches["tp_teile"] != "tp1":
            lead = next((s for s, a, b in d.pairs if (a, b) == (sl, tp)), "")
            goals = d.targets.get(lead, [])[:3]
            if len(goals) > 1 and goals[0] == tp:
                # ein Ziel, das nicht einmal den Spread weit weg ist, ist schon so gut wie erreicht: sein Anteil geht an die anderen
                far = [g for g in goals if (g - price if d.direction == "long" else price - g) > spread]
                return far or goals[-1:]
        return [tp]

    def _place(self, d: Decision, sl: float, goals: list[float], lot: float | None, risk: float, distance: float, order) -> dict:
        """Eine Order je Take-Profit, alle zusammen mit dem eingestellten Risiko. order(tp, lot, risiko) schickt sie ab.

        Rückgabe wie bei einer einzelnen Order, dazu "teile" mit den einzelnen Nummern."""
        if len(goals) == 1:
            return order(goals[0], lot, risk)
        volume = mt.size(d.symbol, distance, risk, lot)["volume"]
        parts = [(tp, v) for tp, v in zip(goals, mt.split(d.symbol, volume, shares(self.switches, len(goals)))) if v > 0]
        if len(parts) < 2:  # zu klein zum Teilen
            return order(goals[0], lot, risk)
        done, error = [], ""
        for tp, v in parts:
            res = order(tp, v, risk)
            if "error" in res:
                error = res["error"]
                break
            done.append({**res, "tp": tp})
        if not done:
            return {"error": error}
        if error:
            self._notify(f"Nur {len(done)} von {len(parts)} Teilen von {coin(d.symbol)} ausgeführt: {error}")
        volume = round(sum(x["volume"] for x in done), 8)
        return done[0] | {"volume": volume, "risk_money": sum(x["risk_money"] for x in done), "teile": done,
                          "price": sum(x["price"] * x["volume"] for x in done) / volume}

    @staticmethod
    def _tickets(t: dict) -> list[int]:
        return [p["position"] for p in t.get("teile", [t])]

    def _execute(self, d: Decision, price: float, arm: str, sl: float, goals: list[float], entry: dict, market: float | None = None, way: str = "limit") -> None:
        """market gesetzt = wartende Order (way: limit oder stop) bei price, der Kurs steht gerade bei market."""
        if not self.cfg["trading"]["enabled"]:
            log.info("Messmodus: %s %s wird nur auf Papier verfolgt", d.direction, d.symbol)
            return
        if PAUSE_FILE.exists():
            log.info("Pausiert: %s %s wird nicht gehandelt", d.direction, d.symbol)
            return
        if not self.switches["ea_handeln"] and all(self.streams.get(n, {}).get("kategorie") == "ea" for n in d.streams):
            entry["hinweis"] = "Trading-Bot, nur Papier"
            return
        off = {x["name"] for x in all_streams() if x.get("handeln") is False}
        if off.issuperset(d.streams):
            entry["hinweis"] = "Stream steht auf „nur Papier“"
            return
        if self.switches["stumm"] and all(self.learner.streams.muted(n) for n in d.streams):
            entry["hinweis"] = f"stummgeschaltet, nur {100 * self.learner.streams.weight(d.streams[0]):.0f} % Treffer"
            return
        if not in_hours(self.switches):
            entry["hinweis"] = "außerhalb der Handelszeit"
            return
        single = len(d.streams) == 1
        for t in [t for t in self.trades["limit"] if t["symbol"] == d.symbol and t["streams"] == d.streams]:
            if t["direction"] != d.direction or not self.switches["mehrfach"]:
                self._cancel_limit(t, "neues Signal")
        tickets = {n for t in self.trades["open"] for n in self._tickets(t)}  # auch Trades mit einer früheren Magic Number
        positions = [p for p in mt.positions() if p.ticket in tickets or is_own(self.switches, p.magic)]
        if single:  # jeder Stream darf je Markt einen eigenen Trade haben
            busy = any(t["symbol"] == d.symbol and t["streams"] == d.streams for t in self.trades["open"])
        else:
            busy = any(p.symbol == d.symbol for p in positions)
        busy = busy and not self.switches["mehrfach"]
        there = {p.ticket for p in positions}  # eine auf TP1 bis TP3 verteilte Position zählt als ein Trade
        count = sum(bool(there & set(self._tickets(t))) for t in self.trades["open"]) + len(there - tickets) + len(self.trades["limit"])
        if busy or count >= self.switches["max_trades"]:
            entry["hinweis"] = "schon ein Trade offen" if busy else "Höchstzahl offener Trades erreicht"
            log.info("%s: %s übersprungen", entry["hinweis"], d.symbol)
            return
        bid, ask = mt.bid_ask(d.symbol) or (0, 0)
        if (share := 100 * (ask - bid) / abs(price - sl)) > self.switches["max_spread"]:
            entry["hinweis"] = f"Spread zu groß ({share:.0f} % vom SL-Abstand)"
            log.info("%s: %s übersprungen", entry["hinweis"], d.symbol)
            return
        most, points = self._max_spread(d.symbol), mt.spread_points(d.symbol)
        if most and points > most:
            entry["hinweis"] = f"Spread {points} Punkte, erlaubt {most}"
            log.info("%s: %s übersprungen", entry["hinweis"], d.symbol)
            return
        if d.entry and abs(d.entry - price) / price > self.risk["max_entry_deviation"]:
            entry["hinweis"] = "Einstieg des Streams zu weit weg"
            log.info("Stream-Entry %s zu weit vom Kurs %s, übersprungen", d.entry, price)
            return
        lead = next((s for s, a, b in d.pairs if a == sl), d.lead)
        magic = trade_magic(self.switches, self._nr(lead))
        ladder, step, lot, risk = self._trade_size(d, abs(price - sl))
        if market is not None:
            self._place_limit(d, price, arm, sl, goals, entry, magic, ladder, step, lot, risk, way)
            return
        self._place_market(d, price, arm, sl, goals, entry, magic, ladder, step, lot, risk)

    def _place_market(self, d: Decision, price: float, arm: str, sl: float, goals: list[float], entry: dict, magic: int, ladder: int, step: int,
                      lot: float | None, risk: float) -> str:
        """Order zum Marktpreis. Rückgabe: Fehlertext oder leer."""
        comment = "SignalBot " + "+".join(f"S{n}" for n in entry["nr"])
        res = self._place(d, sl, goals, lot, risk, abs(price - sl), lambda tp, v, share: mt.place_market(
            d.symbol, d.direction, sl, tp, share, magic, self.cfg["mt5"]["deviation"], comment, v))
        if "error" in res:
            entry["hinweis"] = res["error"]
            self._notify(f"Trade {d.direction} {coin(d.symbol)} nicht ausgeführt: {res['error']}")
            return res["error"]
        self._notify(f"DEMO-Trade {d.direction} {coin(d.symbol)}, {res['volume']} Lot{f' auf {len(res["teile"])} Ziele' if "teile" in res else ''}{f' (Martingale Leiter {ladder}, Stufe {step + 1})' if step or ladder > 1 else ''}, Magic {magic}, Streams: {', '.join(d.streams)}")
        entry |= {"demo": True, "position": res["position"], "lot": res["volume"], "stufe": step, "stufen": self._steps(), "leiter": ladder, "magic": magic, "entry": res["price"]}
        entry.pop("hinweis", None)
        self.trades["open"].append({**res, "symbol": d.symbol, "direction": d.direction, "arm": arm,
                                    "magic": magic, "stufe": step, "leiter": ladder, "streams": d.streams, "sl": sl, "tp": goals[0], "ts": time.time()})
        return ""

    def _place_limit(self, d: Decision, price: float, arm: str, sl: float, goals: list[float], entry: dict, magic: int, ladder: int, step: int,
                     lot: float | None, risk: float, way: str = "limit") -> str:
        """Wartende Order am Einstieg: Limit, wenn der Kurs schon weiter ist, Stop, wenn er erst noch dorthin laufen muss."""
        name = "Stop-Order" if way == "stop" else "Limit-Order"
        comment = "SignalBot " + "+".join(f"S{n}" for n in entry["nr"])
        res = self._place(d, sl, goals, lot, risk, abs(price - sl), lambda tp, v, share: mt.place_limit(
            d.symbol, d.direction, price, sl, tp, share, magic, comment, v, self.switches["limit_min"], **({"stop": True} if way == "stop" else {})))
        if "error" in res:
            entry["hinweis"] = res["error"]
            self._notify(f"{name} {d.direction} {coin(d.symbol)} nicht möglich: {res['error']}")
            return res["error"]
        self._notify(f"{name} {d.direction} {coin(d.symbol)} bei {fmt(price)}, {res['volume']} Lot, Streams: {', '.join(d.streams)}")
        entry |= {"status": "wartet", "weg": way, "order": res["order"], "lot": res["volume"], "stufe": step, "stufen": self._steps(), "leiter": ladder, "magic": magic}
        entry.pop("hinweis", None)
        self.trades["limit"].append({**res, "weg": way, "symbol": d.symbol, "direction": d.direction, "arm": arm, "magic": magic, "stufe": step, "leiter": ladder,
                                     "streams": d.streams, "sl": sl, "tp": goals[0], "ts": time.time()})
        return ""

    def _manual_orders(self) -> None:
        """Aufträge aus dem Bedienfenster: der Nutzer hat bei einem Signal selbst auf „In MT5“ geklickt."""
        todo = []
        for file in sorted(ORDER_DIR.glob("*.json")) if ORDER_DIR.exists() else []:
            todo.append(read_json(file, {}))
            file.unlink(missing_ok=True)  # zuerst weg damit: ein Auftrag darf nie zweimal ausgeführt werden
        for o in self.feed.orders() if self.feed else []:  # Klick im Dashboard von MT5: mit den Werten des Signals
            e = next((e for e in self.trades["verlauf"] if e["art"] == "gemeinsam" and e.get("id") == o["id"]), None)
            todo.append({**o, "art": "gemeinsam"} | ({"entry": e["entry"], "sl": e["sl"], "tps": e.get("tps") or [e["tp"]]} if e else {}))
        for o in todo:
            try:
                error = self._manual_order(o)
            except mt.NotDemoAccount:
                raise
            except Exception as e:
                log.exception("Auftrag fehlgeschlagen")
                error = f"Fehler: {str(e)[:80]}"
            if error:
                self._notify(f"ACHTUNG: Signal Nr. {o.get('id', '?')} nicht übertragen: {error}")
            else:
                self._log_message("trade", f"Signal Nr. {o['id']} von dir übertragen, { {'limit': 'als Limit-Order', 'stop': 'als Stop-Order'}.get(o.get('weg'), 'zum Marktpreis')}")
            write_json(TRADES_FILE, self.trades)

    def _manual_order(self, o: dict) -> str:
        """Ein Signal so übertragen, wie es im Fenster stand. Rückgabe: Grund, warum es nicht geht, oder leer."""
        if not 0 <= time.time() - o.get("ts", 0) < 60:
            return "der Auftrag war zu alt, bitte noch einmal klicken"
        e = next((e for e in self.trades["verlauf"] if e["art"] == o.get("art") and e.get("id") == o.get("id")), None)
        if e is None:
            return "das Signal ist nicht mehr in der Liste"
        if e["status"] in ("läuft", "wartet") and (e["demo"] or e["status"] == "wartet"):
            return "es ist schon in MT5"
        if PAUSE_FILE.exists():
            return "der Bot ist pausiert"
        if not (q := mt.bid_ask(e["symbol"])) or e["symbol"] in mt.closed_markets(self.cfg["symbols"]):
            return "der Markt ist gerade zu"
        if len(self.trades["open"]) + len(self.trades["limit"]) >= self.switches["max_trades"]:
            return "die Höchstzahl offener Trades ist erreicht"
        sign, way, sl = (1 if e["richtung"] == "long" else -1), o.get("weg"), float(o["sl"])
        if way not in ("markt", "limit", "stop"):
            return "unbekannte Order-Art"
        waits = way != "markt"
        now = q[1] if sign > 0 else q[0]
        price, goals = float(o["entry"]) if waits else now, [float(t) for t in o["tps"]][:3]
        if way == "limit" and sign * (now - price) <= 0:
            return "der Kurs ist schon besser als der Einstieg, bitte zum Marktpreis oder als Stop-Order"
        if way == "stop" and sign * (now - price) >= 0:
            return "der Kurs ist schon über den Einstieg hinaus, bitte als Limit-Order oder zum Marktpreis"
        if waits and abs(now - price) / now > 0.05:
            return "der Einstieg liegt über 5 % vom Kurs weg"
        if not sign * (price - sl) > 0:
            return "der Stop-Loss liegt auf der falschen Seite vom Kurs"
        goals = sorted((t for t in goals if sign * (t - price) > 0), key=lambda t: abs(t - price))
        if not goals:
            return "der Take-Profit ist schon erreicht oder liegt auf der falschen Seite"
        d = Decision(e["symbol"], e["richtung"], "M15", e["streams"], 1.0, lead=e["streams"][0], bild=e.get("bild", ""))
        if e["status"] != "läuft":  # Papier-Ergebnis stehen lassen, der echte Trade bekommt eine eigene Zeile
            bild, e = e.get("bild", ""), self._remember("gemeinsam", e["symbol"], e["richtung"], e["streams"], price, sl, goals[0], e["variante"])
            e["bild"] = bild
        elif e["art"] != "gemeinsam":
            bild, e = e.get("bild", ""), self._remember("gemeinsam", e["symbol"], e["richtung"], e["streams"], price, sl, goals[0], e["variante"])
            e["bild"] = bild
        ladder, step, lot, risk = self._trade_size(d, abs(price - sl))
        before = {k: e.get(k) for k in ("sl", "tp", "tps", "entry")}
        e |= {"sl": sl, "tp": goals[0], "hand": True}
        e["tps"] = goals
        place = (lambda *a: self._place_limit(*a, way)) if waits else self._place_market
        error = place(d, price, e["variante"], sl, goals, e, trade_magic(self.switches, e["nr"][0] if e["nr"] else 0), ladder, step,
                      float(o["lot"]) if o.get("lot") else lot, risk)
        if error:
            e |= {k: v for k, v in before.items() if v is not None}
            if before["tps"] is None:
                e.pop("tps", None)
            e.pop("hand", None)
        elif waits:
            e["entry"] = price
        return error
    def _cancel_limit(self, t: dict, why: str) -> None:
        """Löschen. Ob das geklappt hat oder die Order noch schnell ausgeführt wurde, sieht _check_limits danach."""
        t["grund"] = why
        for p in t.get("teile", [t]):
            mt.cancel_order(p["order"])

    def _check_limits(self) -> None:
        """Limit- und Stop-Orders: ausgeführt -> normaler Trade. Abgelaufen, TP schon erreicht oder Handelszeit vorbei -> weg."""
        waiting = []
        for t in self.trades["limit"]:
            parts = t.get("teile", [t])
            states = [mt.order_state(p["order"]) for p in parts]
            names = {s[0] for s in states}
            entry = next((e for e in self.trades["verlauf"] if e.get("order") == t["order"]), {})
            if "offen" in names and names <= {"offen", "weg"}:
                done = [{**p, "position": n, "price": x} for p, (s, n, x) in zip(parts, states) if s == "offen"]
                volume = round(sum(p["volume"] for p in done), 8)
                price = sum(p["price"] * p["volume"] for p in done) / volume
                t = {k: v for k, v in t.items() if k not in ("order", "grund", "teile")} | {
                    "position": done[0]["position"], "price": price, "volume": volume, "ts": time.time()}
                if len(parts) > 1:
                    t |= {"teile": done, "risk_money": sum(p["risk_money"] for p in done)}
                self.trades["open"].append(t)
                entry |= {"status": "läuft", "demo": True, "position": t["position"], "entry": price, "lot": volume}
                self._notify(f"{'Stop' if t.get('weg') == 'stop' else 'Limit'}-Order ausgeführt: {t['direction']} {coin(t['symbol'])}, {volume} Lot bei {fmt(price)}")
            elif names == {"weg"}:
                entry |= {"status": "ausgelassen", "ende": time.time(), "hinweis": ("Stop" if t.get("weg") == "stop" else "Limit") + "-Order gelöscht: " + t.get("grund", "Zeit abgelaufen")}
            elif time.time() - t["ts"] < 3 * 86400:  # nach Tagen immer noch unklar: vergessen
                waiting.append(t)
                q, sign = mt.bid_ask(t["symbol"]), 1 if t["direction"] == "long" else -1
                last = parts[-1].get("tp", t["tp"])  # erst wenn auch das letzte Ziel erreicht ist, ist das Signal vorbei
                if "wartet" in names and q and sign * ((q[0] if sign > 0 else q[1]) - last) >= 0:
                    self._cancel_limit(t, "TP schon erreicht")
                elif "wartet" in names and q and t.get("weg") == "stop" and sign * ((q[0] if sign > 0 else q[1]) - t["sl"]) <= 0:
                    self._cancel_limit(t, "SL schon erreicht")  # der Kurs ist ohne Einstieg in die falsche Richtung gelaufen
                elif "wartet" in names and not in_hours(self.switches):
                    self._cancel_limit(t, "Handelszeit vorbei")
        self.trades["limit"] = waiting

    def _steps(self) -> int:
        """Größen je Martingale-Leiter, die normale mitgezählt. 0 = Martingale aus."""
        m = self.switches["martingale"]
        return m["stufen"] + 1 if m["an"] else 0

    def _trade_size(self, d: Decision, sl_distance: float) -> tuple[int, int, float | None, float]:
        """(Martingale-Leiter, Stufe, Lot oder None, Risiko-Anteil). Über der Verlustgrenze wird nur die Erhöhung gekürzt."""
        lot, risk, m = self._lot(d.symbol), self._risk(), self.switches["martingale"]
        active = self.trades.get("open", []) + [t for t in self.trades.get("limit", []) if "grund" not in t]
        ladder, step = next_ladder(self.switches, self.trades["closed"], active, d.symbol, d.streams)
        if not step:
            return ladder, 0, lot, risk
        factor = m["faktor"] ** step
        s = mt.size(d.symbol, sl_distance, risk * factor, lot and lot * factor)
        share = 100 * s["verlust"] / s["equity"] if s["equity"] else 0
        if share > m["max_verlust"]:
            log.info("Martingale Stufe %d gekürzt: %.1f %% Verlust wären mehr als %.1f %%", step, share, m["max_verlust"])
            factor = max(1.0, factor * m["max_verlust"] / share)
        return ladder, step, lot and lot * factor, risk * factor

    def _check_closed(self) -> None:
        still_open = []
        for t in self.trades["open"]:
            parts = t.get("teile", [t])
            ends = [mt.closed_result(p["position"]) for p in parts]
            mine = [e for e in self.trades["verlauf"] if e.get("position") == t["position"]]
            hits = sum(x is not None and x["grund"] == "TP" for x in ends)
            if None in ends:
                still_open.append(t)
                if hits > t.get("ziele", 0):
                    t["ziele"] = hits
                    for e in mine:
                        e["ziele"] = hits
                    self._notify(f"TP{hits} erreicht: {t['direction']} {coin(t['symbol'])}, {sum(x['pnl'] for x in ends if x):+.2f}, der Rest läuft weiter")
                continue
            pnl, last = sum(x["pnl"] for x in ends), max(ends, key=lambda x: x["ts"])
            r = pnl / t["risk_money"] if t["risk_money"] else 0.0
            rest = next((x["grund"] for x in ends if x["grund"] != "TP"), "TP")  # der Rest kann auch vor dem TP1 am SL gewesen sein
            why = f"TP{hits}, Rest {rest}" if 0 < hits < len(ends) else last["grund"]
            for e in mine:
                e |= {"status": why, "ende": last["ts"], "ende_preis": last["preis"], "geld": round(pnl, 2), "R": round(r, 2)}
            self.trades["closed"].append({**t, "pnl": pnl, "R": round(r, 3), "closed_ts": time.time()})
            self._notify(f"Trade geschlossen {t['direction']} {t['symbol']}: {pnl:.2f} ({r:.2f} R), {why}")
        self.trades["open"] = still_open

    # ---------- Schleife ----------
    def _cycle(self) -> None:
        closed = mt.closed_markets(self.cfg["symbols"])
        for name in list(self.streams):
            self._commands()
            if STOP_FILE.exists():
                break
            if name not in self.streams:  # gerade beim Neuladen verloren gegangen
                continue
            self.reading = name
            try:
                self._read_stream(name, closed)
            except Exception:
                log.exception("Lesefehler bei %s", name)
            if time.time() - self.last_status > 5:
                self._write_status()  # Anzeige auch während eines langen Durchgangs frisch halten
        now, learner = time.time(), self.learner.streams
        weights = learner.weights(self.streams)
        self.seen = {k: ts for k, ts in self.seen.items() if now - ts < 900}
        watching = [{"stream": n, "operator": self.streams[n]["betreiber"], "timeframe": tf, "symbol": sym}
                    for n, sym, tf in self.seen
                    if n in self.streams and not (self.switches["stumm"] and learner.muted(n)) and sym not in closed]
        state = (tuple(sorted(tuple(w.values()) for w in watching)), int(now // 300))
        if state != self.last_watch:  # bei jeder Änderung und spätestens alle 5 Minuten
            append_jsonl(WATCH_LOG, {"ts": now, "lesbar": watching})
            self.last_watch = state
        single = self.switches["min_streams"] == 1  # dann hat jedes Signal schon für sich gezählt
        decision = None if single else self.voting.evaluate(watching, weights, now)
        if decision:
            self._on_decision(decision, now)
        self._check_limits()
        self._check_closed()
        self._update_shadows()
        self._update_compare()
        self._update_history()
        self.learner.save()
        write_json(TRADES_FILE, self.trades)
        self.feed.dashboard([e for e in self.trades["verlauf"] if e["art"] == "gemeinsam"][-30:], self.messages[-1]["text"] if self.messages else "")
        self.feed.status(self.cfg["trading"]["enabled"], PAUSE_FILE.exists(), self.readings)
        self._write_status()

    def _open_positions(self) -> list[dict]:
        """Offene Trades des Bots mit Lot und Floating, für das Bedienfenster."""
        there, out = {p.ticket: p for p in mt.positions()}, []
        for t in self.trades["open"]:
            if ps := [there[n] for n in self._tickets(t) if n in there]:
                out.append({"position": t["position"], "symbol": t["symbol"], "richtung": t["direction"], "lot": round(sum(p.volume for p in ps), 8),
                            "floating": round(sum(p.profit + p.swap for p in ps), 2), "streams": t["streams"], "ts": t["ts"]})
        return out

    def _round(self) -> dict:
        """Statuszeile: welcher Stream wird gelesen, wie weit ist der Durchlauf, wann geht es weiter."""
        now, rotating = time.time(), self.switches["durchschalten"]
        fixed = self._fixed() if rotating else set(self.streams)
        number = {r["name"]: r["nr"] for r in [*self.streams.values(), *self.queue]}
        turn = {n for n in number if n not in fixed and self.parked.get(n, 0) <= now}
        busy = [n for n in self.streams if n in turn]
        for n in busy:
            if n not in self.loading and self._finished(n, now):
                self.rounds.mark(n, self.progress[n]["opened"], now)
        if self.rounds.update(turn, now):
            write_json(ROUNDS_FILE, self.rounds.past)
        rest = [60 * self.switches["pruefen"] + self.visited[r["name"]] for r in self.queue if r["name"] in turn and r["name"] in self.visited]
        idle = bool(turn) and all(self.rounds.used.get(n) == self.progress[n]["opened"] for n in busy) and not any(
            self._due(r["name"], now) for r in self.queue if r["name"] in turn)
        return {"jetzt": [number.get(self.reading, 0), self.reading] if self.reading in self.streams else None, "heute": self.rounds.today(now),
                "start": self.rounds.start, "n": len(turn), "fertig": {n: ts for n, ts in self.rounds.done.items() if n in turn}, "rest": self.rounds.left(turn, now),
                "laden": [n for n in self.streams if n in self.loading], "offen": list(self.streams), "fest": sorted(fixed & number.keys()),
                "nummern": number, "weiter": min(rest) if idle and rest else None, "runden": self.rounds.past[-30:]}

    def _write_status(self) -> None:
        self.last_status = time.time()
        disk = shutil.disk_usage(STATUS_FILE.parent).free / 2 ** 30
        if disk < MIN_DISK_GB and time.time() - self.last_disk_note > 1800:
            self.last_disk_note = time.time()
            self._notify(f"ACHTUNG: Festplatte fast voll, nur noch {disk:.1f} GB frei. Bitte Platz schaffen")
        closed = mt.closed_markets(self.cfg["symbols"])
        weights = self.learner.streams.weights(self.streams)
        ready = [n for n in self.streams if n in self.sharp and n not in self.loading]
        self.net.measure(len(ready) if len(ready) > 3 and all(self.sharp[n] >= SHARP or n in self.soft or n in self.low for n in ready) else 0)
        write_json(STATUS_FILE, {"ts": time.time(), "pids": [os.getpid(), *self.browser.pids()], "scharf": self.sharp_state, "handelszeit": in_hours(self.switches), "limits": len(self.trades["limit"]),
                                 "internet": self.net.report() | {"offen": len(self.streams), "grenze": self._places(), "warten": len(self.queue)},
                                 "info": self.info, "offline": self.offline, "offline_min": self.switches["offline_min"], "spreads": self.spreads, "sparsam": len(self.low),
                                 "abweichung": {s: statistics.median(v) for s in self.cfg["symbols"] if (v := [
                                     statistics.median(d) for (n, x), d in self.basis.items() if x == s and len(d) >= 3])},
                                 "runde": self._round(), "gestartet": self.started, "konto": mt.account(), "meldungen": self.messages,
                                 "fensterschutz": self.switches["fensterschutz"],
                                 "symbole": self.cfg["watch"]["symbols"], 
                                 "beispiele": {s: e for s in self.cfg["symbols"] if (e := self._example(s))},
                                 "speicher_frei": round(free_memory_gb(), 1),
                                 "stimmen": [vars(v) for v in self.voting.votes.values()],
                                 "noetig": self.switches["min_streams"],
                                 "letzte_abstimmung": self.last_decision, "trading": self.cfg["trading"]["enabled"],
                                 "paused": PAUSE_FILE.exists(), "weights": weights,
                                 "markt_zu": sorted(closed), "streams": self.readings,
                                 "open_trades": len(self.trades["open"]), "positionen": self._open_positions(),
                                 "signale": self.signals, "platte_frei": round(disk, 1),
                                 "open_shadows": len(self.trades["shadow"])})

    def _time_to_restart(self) -> bool:
        """Nach der eingestellten Zeit oder bei dauerhaft vollem Speicher frisch starten. Offene Trades behalten SL und TP."""
        now, hours = time.time(), self.switches["neustart"]
        tight = free_memory_gb() < MIN_FREE_GB or self._pc_full() == "wartet, Speicher voll"
        self.low_since = (self.low_since or now) if tight else 0.0
        why = ("regelmäßiger Neustart" if hours and now - self.started > hours * 3600 else
               "Speicher voll" if hours and tight and now - self.low_since > LOW_MEMORY_SECONDS and now - self.started > 6 * 3600 else "")
        if FRESH_FILE.exists():
            FRESH_FILE.unlink(missing_ok=True)
            why = "von Hand"
        if why and not self.restart:
            self.restart = True
            self._notify(f"Programm startet frisch ({why}), dauert etwa zwei Minuten")
            self._write_status()
        return self.restart

    def run(self, minutes: float | None = None) -> None:
        for attempt in range(60):  # kurze Aussetzer von Internet oder MetaTrader abwarten, bis 10 Minuten
            try:
                mt.connect(self.cfg)
                break
            except mt.NotDemoAccount:
                raise
            except RuntimeError as e:
                if attempt == 59 or STOP_FILE.exists():
                    raise
                log.warning("%s. Neuer Versuch in 10 Sekunden", e)
                time.sleep(10)
        log.info("Demo-Konto bestätigt. Modus: %s", "HANDELN" if self.cfg["trading"]["enabled"] else "nur messen")
        self.feed = ChartFeed(mt.common_files())
        lines = MESSAGE_FILE.read_text(encoding="utf-8").splitlines() if MESSAGE_FILE.exists() else [
            json.dumps({"art": "technik", **x}, ensure_ascii=False) for x in self.messages]
        if len(lines) > 4000 or not MESSAGE_FILE.exists():
            MESSAGE_FILE.write_text("".join(x + "\n" for x in lines[-3000:]), encoding="utf-8")
        self._check_magic()
        self.browser = StreamBrowser()
        self.browser.visible = self.switches["sichtbar"]
        start, errors = time.time(), 0
        try:
            while not STOP_FILE.exists() and not self._time_to_restart() and (minutes is None or time.time() - start < minutes * 60):
                try:
                    if self._apply_switches():
                        self.next_check = 0.0
                    self._refresh_streams()
                    self._cycle()
                    for _ in range(self.cfg["watch"]["loop_seconds"]):
                        if STOP_FILE.exists():
                            break
                        self._guard_windows()
                        self._commands()
                        time.sleep(1)
                    self._heal()
                    self._measure_spreads()
                    errors = 0
                except mt.NotDemoAccount:
                    raise  # Schutz: ohne Demo-Konto sofort Schluss
                except Exception as e:  # ein einzelner Fehler beendet den Bot nicht, viele hintereinander schon
                    errors += 1
                    log.exception("Fehler im Durchgang (%d hintereinander)", errors)
                    if errors >= 10:
                        raise
                    if errors == 1:
                        self._notify(f"Kurzer Fehler, der Bot läuft weiter: {str(e)[:80]}")
                    time.sleep(3)
        except KeyboardInterrupt:
            log.info("Beendet")
        finally:
            if self.restart:
                self.browser.restart()  # auch Edge ganz beenden, das gibt den Speicher frei
            self.browser.stop()
            STOP_FILE.unlink(missing_ok=True)
            log.info("Bot beendet, Fenster geschlossen")


if __name__ == "__main__":
    mutex = win32event.CreateMutex(None, False, "signalbot_251126")
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        raise SystemExit("Der Bot läuft schon.")
    ap = argparse.ArgumentParser()
    ap.add_argument("--minuten", type=float, help="nach so vielen Minuten von selbst beenden")
    ap.add_argument("--vom-starter", action="store_true", help="nur für signalbot.starter")
    args = ap.parse_args()
    if not args.vom_starter:
        STOP_FILE.unlink(missing_ok=True)
    win32process.SetPriorityClass(win32api.GetCurrentProcess(), win32process.BELOW_NORMAL_PRIORITY_CLASS)
    bot = Bot(load_config())
    bot.run(args.minuten)
    raise SystemExit(RESTART_CODE if bot.restart else 0)
