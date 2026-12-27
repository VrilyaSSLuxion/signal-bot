"""Was ist je Markt ein normaler Spread? Liest die Kurse der letzten 7 Tage aus MetaTrader und schreibt state/spread.json.

Läuft als eigenes Programm im Hintergrund, der Bot startet es alle paar Stunden:  python -m signalbot.spread
"""
from __future__ import annotations

import math
import time

import MetaTrader5 as mt5
import numpy as np

from . import mt5_bridge as mt
from .common import SPREAD_FILE, load_config, write_json

DAYS = 7
STEP = 3600       # jede Stunde eine Stichprobe
TICKS = 300


def advice(normal: float, usual: float) -> int:
    """Ab hier ist der Spread zu hoch: über dem, was in 95 % der Zeit gilt, und mindestens ein Zehntel über normal."""
    return int(math.floor(max(usual, 1.1 * normal))) + 1


def measure(symbol: str) -> dict | None:
    info, tick = mt5.symbol_info(symbol), mt5.symbol_info_tick(symbol)
    if not info or not tick or not tick.time:
        return None
    every, hours = [], {}
    offset = round((tick.time - time.time()) / 3600) * 3600 if abs(tick.time - time.time()) < 43200 else 0
    for start in range(int(tick.time) - DAYS * 86400, int(tick.time), STEP):
        t = mt5.copy_ticks_from(symbol, start, TICKS, mt5.COPY_TICKS_INFO)
        if t is None or not len(t):
            continue
        t = t[(t["time"] < start + STEP) & (t["bid"] > 0) & (t["ask"] > 0)]  # Markt zu: die nächsten Kurse kommen erst viel später
        if len(t):
            points = np.round((t["ask"] - t["bid"]) / info.point)
            every.append(points)
            hours.setdefault(time.localtime(start - offset).tm_hour, []).append(points)
    if not every:
        return None
    points = np.concatenate(every)
    normal, usual = float(np.median(points)), float(np.percentile(points, 95))
    return {"normal": round(normal), "meist": round(usual), "hoch": round(float(points.max())), "vorschlag": advice(normal, usual),
            "werte": len(points), "stunden": {h: round(float(np.median(np.concatenate(p)))) for h, p in sorted(hours.items())}}


def main() -> None:
    cfg = load_config()
    mt.connect(cfg)
    write_json(SPREAD_FILE, {"ts": time.time(), "maerkte": {s: m for s in cfg["symbols"] if (m := measure(s))}})
    mt5.shutdown()


if __name__ == "__main__":
    main()
