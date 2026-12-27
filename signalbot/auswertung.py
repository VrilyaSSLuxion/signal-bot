"""Rechnen für die Reiter Historie, Beste Handelszeiten und Auswertung. Keine Anzeige, keine Trades."""
from __future__ import annotations

import datetime as dt
import json

from .common import HISTORY_FILE

DAYS = ("Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag")
MONTHS = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")
_old: dict = {"stand": None, "liste": []}


def _group(items, key) -> dict:
    out: dict = {}
    for x in items:
        out.setdefault(key(x), []).append(x)
    return out


def period_key(ts: float, span: str) -> str:
    d = dt.datetime.fromtimestamp(ts)
    if span == "woche":
        year, week, _ = d.isocalendar()
        return f"{year}-{week:02}"
    return d.strftime("%Y-%m" if span == "monat" else "%Y-%m-%d")


def period_name(key: str, span: str) -> str:
    if span == "woche":
        year, week = map(int, key.split("-"))
        first = dt.date.fromisocalendar(year, week, 1)
        return f"{first:%d.%m.} – {first + dt.timedelta(6):%d.%m.}"
    if span == "monat":
        return f"{MONTHS[int(key[5:]) - 1]} {key[:4]}"
    d = dt.date.fromisoformat(key)
    return f"{DAYS[d.weekday()][:2]} {d:%d.%m.%Y}"


def by_period(closed: list[dict], span: str) -> dict[str, list[dict]]:
    """Ein Trade zählt zu dem Tag, an dem er geschlossen wurde."""
    return _group(closed, lambda x: period_key(x["closed_ts"], span))


def by_stream(closed: list[dict]) -> dict[str, list[dict]]:
    return _group(closed, lambda x: " + ".join(x["streams"]))


def by_clock(items: list[dict], mode: str) -> dict[int, list[dict]]:
    """Nach der Zeit des Einstiegs: Stunde 0 bis 23 oder Wochentag 0 bis 6."""
    def key(x):
        d = dt.datetime.fromtimestamp(x["ts"])
        return d.hour if mode == "stunde" else d.weekday()
    return _group(items, key)


def clock_name(key: int, mode: str) -> str:
    return f"{key:02} – {(key + 1) % 24:02} Uhr" if mode == "stunde" else DAYS[key]


def summary(values: list[float]) -> dict:
    won, lost = sum(v > 0 for v in values), sum(v < 0 for v in values)
    return {"n": len(values), "gut": won, "schlecht": lost, "quote": 100 * won / len(values) if values else 0.0, "summe": sum(values)}


def last_days(closed: list[dict], n: int) -> list[float | None]:
    """Ergebnis der letzten n Kalendertage, heute zuletzt. None = kein Trade."""
    groups, today = by_period(closed, "tag"), dt.date.today()
    days = [(today - dt.timedelta(i)).isoformat() for i in range(n - 1, -1, -1)]
    return [sum(x["pnl"] for x in groups[d]) if d in groups else None for d in days]


def losing_days(closed: list[dict]) -> int:
    """So viele Handelstage in Folge endeten zuletzt im Minus. Tage ohne Trade zählen nicht."""
    n = 0
    for _, xs in sorted(by_period(closed, "tag").items(), reverse=True):
        if sum(x["pnl"] for x in xs) >= 0:
            break
        n += 1
    return n


def paper(trades: dict) -> list[dict]:
    """Alle fertigen Einzelsignale auf Papier: jedes Signal jedes Streams mit gleichem SL und TP, darum gut vergleichbar."""
    try:
        if (stamp := HISTORY_FILE.stat().st_mtime) != _old["stand"]:
            lines = HISTORY_FILE.read_text(encoding="utf-8").splitlines()
            _old["liste"], _old["stand"] = [json.loads(x) for x in lines if x.endswith("}")], stamp
    except OSError:
        _old["liste"] = []
    return [e for e in _old["liste"] + trades.get("verlauf", []) if e["art"] == "einzel" and e["status"] in ("TP", "SL", "abgelaufen") and "R" in e]
