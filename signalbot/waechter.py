"""Sind die Streams wirklich noch live? Neue Links auf demselben Kanal finden und Bescheid geben, wenn einer fehlt.

Läuft im Hintergrund, liest nur öffentliche Seiten von YouTube. Die Liste ändert der Bot erst danach in der Hauptschleife."""
from __future__ import annotations

import logging
import re
import time
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher

from .common import STATE_DIR, read_json, write_json
from .pool import check, live_videos

log = logging.getLogger("signalbot")
WATCH_FILE = STATE_DIR / "streams_live.json"
TELL_AFTER = 20 * 60     # so lange darf ein Stream weg sein, bevor eine Meldung kommt
TELL_AGAIN = 24 * 3600
ERROR_MIN = 4            # nach einem Fehler nicht sofort wieder fragen, sonst sperrt YouTube („Too Many Requests“)
MARKETS = {"BTC": r"BTC\w*|BITCOIN", "ETH": r"ETH\w*", "XAU": r"XAU\w*|GOLD", "XAG": r"XAG\w*|SILVER", "SOL": r"SOL|SOLUSD\w*|SOLANA", "XRP": r"XRP\w*|RIPPLE", "ADA": r"ADA|ADAUSD\w*|CARDANO",
           "DOGE": r"DOGE\w*", "FX": r"EUR\w*|GBP\w*|USDJPY|FOREX", "AKTIEN": r"NAS100|NASDAQ|SPY|TSLA|TESLA|NVDA|NVIDIA"}
NOISE = re.compile(r"\b(LIVE|TODAY|NOW|20\d\d|JANUARY|FEBRUARY|MARCH|APRIL|MAY|JUNE|JULY|AUGUST|SEPTEMBER|OCTOBER|NOVEMBER|DECEMBER|JAN|FEB|MAR|APR|JUN|JUL|AUG|SEP|OCT|NOV|DEC|\d{1,2}(ST|ND|RD|TH)?)\b")


def markets(title: str) -> set[str]:
    return {k for k, rx in MARKETS.items() if re.search(rf"\b(?:{rx})\b", title.upper())}


def frames(title: str) -> set[str]:
    """Zeitebenen im Titel: „5-Min“, „M5“ und „5 minute“ sind dasselbe."""
    t = title.upper()
    return ({f"M{n}" for n in re.findall(r"\b(\d{1,2})\s*-?\s*M(?:IN\w*)?\b", t)} | {f"M{n}" for n in re.findall(r"\bM(\d{1,2})\b", t)}
            | {f"H{n}" for n in re.findall(r"\b(\d)\s*-?\s*H(?:OURS?|R)?\b", t)} | {f"H{n}" for n in re.findall(r"\bH(\d)\b", t)})


def alike(a: str, b: str) -> float:
    a, b = (" ".join(re.findall(r"\w+", NOISE.sub(" ", t.upper()))) for t in (a, b))
    return SequenceMatcher(None, a, b).ratio()


def successor(title: str, found: list[tuple[str, str]], taken: set[str]) -> tuple[str | None, list[tuple[str, str]]]:
    """(neue Video-ID, wenn sie eindeutig ist, sonst None; passende Streams desselben Kanals)."""
    free = [(v, t) for v, t in found if v not in taken]
    fits = [(v, t) for v, t in free if markets(t) == markets(title) and frames(t) == frames(title)]
    good = [(v, t) for v, t in fits if alike(title, t) >= 0.6]
    sure = good[0][0] if len(good) == 1 and markets(title) else None
    return sure, good or fits or free


class Watcher:
    def __init__(self) -> None:
        self.state: dict[str, dict] = read_json(WATCH_FILE, {})  # Schlüssel: Nummer des Streams
        self.last: dict[str, dict] = {}                          # letztes Ergebnis der Online-Prüfung

    def run(self, pool: list[dict], online_min: float, offline_min: float, everything: bool = False) -> dict:
        """{"ok": Ergebnisse aller Streams, "neu": {Nummer: neue Video-ID}, "meldungen": [Text]}. Fragt nur, wer dran ist."""
        now, due = time.time(), []
        for s in pool:
            key, old = str(s["nr"]), self.last.get(str(s["nr"]))
            wait = 60 * (online_min if old and old["status"] == "online" else offline_min if old and old["status"] == "offline" else ERROR_MIN)
            if everything or not old or old["url"] != s["url"] or now - old["geprueft"] >= wait - 15:
                due.append(s)
        with ThreadPoolExecutor(5) as ex:
            for r in ex.map(check, due):
                self.last[str(r["nr"])] = r | {"geprueft": now}
        self.last = {k: v for k, v in self.last.items() if k in {str(s["nr"]) for s in pool}}
        # immer die Felder aus der Liste nehmen, der Nutzer kann sie seit der letzten Prüfung geändert haben
        results = [{**{k: v for k, v in self.last[str(s["nr"])].items() if k in ("status", "video", "info", "kanal_id", "geprueft")}, **s} for s in pool]
        new, notes = self._follow(results, {str(s["nr"]) for s in due}, now)
        write_json(WATCH_FILE, self.state)
        return {"ok": results, "neu": new, "meldungen": notes, "gefragt": len(due)}

    def _follow(self, results: list[dict], asked: set[str], now: float) -> tuple[dict, list[str]]:
        new, missing, notes = {}, [], []
        taken = {r.get("video") for r in results if r["status"] == "online"} | {r["url"][-11:] for r in results}
        broken_net = sum(r["status"] == "fehler" for r in results) >= max(2, len(results) / 2)
        for r in results:
            key = str(r["nr"])
            st = self.state.setdefault(key, {})
            if st.get("url") != r["url"]:  # neuer Link vom Nutzer: alles von vorn
                st.clear()
                st["url"] = r["url"]
            if r.get("kanal_id"):
                st["kanal_id"] = r["kanal_id"]
            if r["status"] == "online":
                if st.pop("gemeldet", None):
                    notes.append(f"Stream {r['nr']} ({r['name']}) ist wieder live")
                st |= {"titel": r.get("info", ""), "online": now}
                st.pop("weg", None)
                continue
            if r["status"] == "fehler" and broken_net:
                continue  # das liegt am Internet, nicht am Stream
            st.setdefault("weg", now)
            if key not in asked:
                continue
            options: list = []
            if r["status"] == "offline" and "watch?v=" in r["url"] and st.get("kanal_id"):
                try:
                    vid, options = successor(st.get("titel") or r.get("info", ""), live_videos(st["kanal_id"]), taken)
                except Exception as e:  # Seite nicht ladbar oder anders aufgebaut: beim nächsten Mal wieder
                    log.warning("Kanal von Stream %s nicht lesbar: %s", key, str(e)[:100])
                    vid = None
                if vid:
                    new[r["nr"]] = vid
                    taken.add(vid)
                    notes.append(f"Stream {r['nr']} ({r['name']}) hat einen neuen Link, ich habe ihn eingetragen: {dict(options).get(vid, '')[:70]}")
                    continue
            if not r.get("zeitweise") and now - st["weg"] >= TELL_AFTER and now - st.get("gemeldet", 0) >= TELL_AGAIN:
                st["gemeldet"] = now
                hint = f", dort läuft gerade: {options[0][1][:60]}" if options else ""
                missing.append(f"{r['nr']} {r['name']}" + (" (Seite nicht erreichbar)" if r["status"] == "fehler" else "") + hint)
        if missing:
            notes.append("ACHTUNG: Nicht mehr live: " + "; ".join(missing) + ". Bitte auf dem Kanal nachsehen und den neuen Link unter „Streams bearbeiten“ eintragen")
        return new, notes

    def offline(self, results: list[dict]) -> dict[str, dict]:
        """Für die Anzeige: wer gerade nicht live ist und seit wann."""
        return {r["name"]: {"nr": r["nr"], "seit": self.state.get(str(r["nr"]), {}).get("weg"), "zeitweise": bool(r.get("zeitweise")), "fehler": r["status"] == "fehler"}
                for r in results if r["status"] != "online" and r.get("kategorie") != "info"}
