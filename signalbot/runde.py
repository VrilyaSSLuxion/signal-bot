"""Zählt die Durchläufe beim Durchschalten: wie viele Streams schon dran waren, wie lange es noch dauert, wann die Runde voll ist."""
from __future__ import annotations

import time

KEEP = 300  # so viele fertige Runden bleiben gespeichert


class Rounds:
    """Ein Besuch = ein Stream wurde geöffnet und fertig gelesen. Jeder Besuch zählt einmal, auch wenn das Fenster danach offen bleibt."""

    def __init__(self, old: list[dict] | None = None) -> None:
        self.past: list[dict] = list(old or [])[-KEEP:]
        self.start = 0.0
        self.done: dict[str, float] = {}   # Name -> wann in dieser Runde fertig
        self.used: dict[str, float] = {}   # Name -> Öffnungszeit des Besuchs, der schon gezählt ist

    def mark(self, name: str, opened: float, now: float) -> None:
        if self.used.get(name) != opened:
            self.used[name] = opened
            self.done.setdefault(name, now)

    def update(self, names: set[str], now: float) -> bool:
        """names = alle Streams, die reihum dran sind. True, wenn gerade eine Runde voll geworden ist."""
        self.start = self.start or now
        if not names or not names <= self.done.keys():
            return False
        self.past = [*self.past, {"von": round(self.start), "bis": round(now), "n": len(names)}][-KEEP:]
        self.start, self.done = now, {}
        return True

    def today(self, now: float) -> int:
        day = time.localtime(now)[:3]
        return sum(time.localtime(r["bis"])[:3] == day for r in self.past)

    def left(self, names: set[str], now: float) -> float | None:
        """Geschätzte Sekunden bis zum Ende der Runde, None = noch keine Schätzung möglich."""
        rest, n = len(names - self.done.keys()), len(names & self.done.keys())
        last = self.past[-1] if self.past and now - self.past[-1]["bis"] < 6 * 3600 else None
        if last:
            return rest * (last["bis"] - last["von"]) / max(1, last["n"])
        return rest * (now - self.start) / n if n >= 3 else None
