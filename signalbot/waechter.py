"""Sind die Streams wirklich noch live? Neue Links auf demselben Kanal finden und Bescheid geben, wenn einer fehlt.

Läuft im Hintergrund, liest nur öffentliche Seiten von YouTube. Die Liste ändert der Bot erst danach in der Hauptschleife."""
from __future__ import annotations

import logging
import time
from concurrent.futures import ThreadPoolExecutor

from .common import STATE_DIR, read_json, write_json
from .pool import brake, check, live_videos
from .titel import alike, frames, markets

log = logging.getLogger("signalbot")
WATCH_FILE = STATE_DIR / "streams_live.json"
TELL_AFTER = 20 * 60     # so lange darf ein Stream weg sein, bevor eine Meldung kommt
TELL_AGAIN = 24 * 3600
REMEMBER = 6 * 3600       # bremst YouTube, gilt ein Stream noch so lange als live, wie er zuletzt bestätigt war. Gehandelt wird dann nur, wenn Kerzen, Uhr oder Kurs im Bild stimmen
ERROR_MIN = 4            # nach einem Fehler nicht sofort wieder fragen, sonst sperrt YouTube („Too Many Requests“)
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
        self.told = 0.0
        self.last: dict[str, dict] = {}                          # letztes Ergebnis der Online-Prüfung

    def run(self, pool: list[dict], online_min: float, offline_min: float, everything: bool = False) -> dict:
        """{"ok": Ergebnisse aller Streams, "neu": {Nummer: neue Video-ID}, "meldungen": [Text]}. Fragt nur, wer dran ist."""
        now, due = time.time(), []
        for s in pool:
            key, old = str(s["nr"]), self.last.get(str(s["nr"]))
            wait = 60 * (online_min if old and old["status"] == "online" else offline_min if old and old["status"] == "offline" else ERROR_MIN)
            if everything or not old or old["url"] != s["url"] or now - old["geprueft"] >= wait - 15:
                due.append(s)
        was = brake.active()
        with ThreadPoolExecutor(2) as ex:  # nicht alle auf einmal, sonst bremst YouTube
            for r in ex.map(check, due):
                self.last[str(r["nr"])] = self._remembered(r, now) if r["status"] == "fehler" else r | {"geprueft": now}
        self.last = {k: v for k, v in self.last.items() if k in {str(s["nr"]) for s in pool}}
        # immer die Felder aus der Liste nehmen, der Nutzer kann sie seit der letzten Prüfung geändert haben
        results = [{**{k: v for k, v in self.last[str(s["nr"])].items() if k in ("status", "video", "info", "kanal_id", "geprueft", "vermutet")}, **s} for s in pool]
        new, notes = self._follow(results, {str(s["nr"]) for s in due}, now)
        if brake.active() and not was and now - self.told > 6 * 3600:
            self.told = now
            notes.append(f"YouTube bremst gerade die Live-Prüfung, nächster Versuch um {time.strftime('%H:%M', time.localtime(brake.until))}. "
                         "Die Streams laufen weiter. Gehandelt wird nur, wenn Kerzen, Uhr oder Kurs im Bild stimmen")
        write_json(WATCH_FILE, self.state)
        return {"ok": results, "neu": new, "meldungen": notes, "gefragt": len(due)}

    def _remembered(self, r: dict, now: float) -> dict:
        """YouTube bremst: Was vor Kurzem noch live war, gilt weiter als live. „geprueft“ bleibt die alte Zeit, damit vor jedem Signal neu geprüft wird."""
        st = self.state.get(str(r["nr"]), {})
        video = r["url"][-11:] if "watch?v=" in r["url"] else st.get("video")
        if brake.step and video and st.get("url") == r["url"] and "weg" not in st and now - st.get("online", 0) < REMEMBER:
            return r | {"status": "online", "video": video, "geprueft": st["online"], "vermutet": True}
        return r | {"geprueft": now}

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
            if r.get("vermutet"):
                continue  # nichts Neues erfahren
            if r["status"] == "online":
                if st.pop("gemeldet", None):
                    notes.append(f"Stream {r['nr']} ({r['name']}) ist wieder live")
                st |= {"titel": r.get("info", ""), "online": r.get("geprueft", now), "video": r.get("video")}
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
