"""Schreibt Signale in eine Datei, die der MT5-Indikator SignalBot_Anzeige im Chart zeichnet."""
from __future__ import annotations

import logging
import time
from pathlib import Path

from . import mt5_bridge as mt
from .voting import Decision, Vote

log = logging.getLogger("signalbot")


class ChartFeed:
    def __init__(self, common_files: str):
        self.dir = Path(common_files) / "signalbot"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _add(self, symbol: str, *fields) -> None:
        text = ";".join(str(f if f is not None else 0).replace(";", ",") for f in fields)
        try:
            with open(self.dir / f"{symbol}.csv", "a", encoding="utf-8") as f:
                f.write(text + "\n")
        except OSError as e:
            log.warning("Anzeige im Chart nicht aktualisiert: %s", e)

    def vote(self, v: Vote) -> None:
        price = mt.mid_price(v.symbol)
        self._add(v.symbol, "STREAM", mt.server_time(v.symbol), v.direction, price, v.sl, v.tp,
                  f"{v.stream} ({v.timeframe})")

    def decision(self, d: Decision, price: float, sl: float, tp: float) -> None:
        self._add(d.symbol, "SIGNAL", mt.server_time(d.symbol), d.direction, price, sl, tp, " + ".join(d.streams))

    def status(self, trading: bool, paused: bool, readings: dict) -> None:
        ok = sum(r["stand"] == "gelesen" for r in readings.values())
        mode = "PAUSE" if paused else "DEMO-TRADES AN" if trading else "nur messen"
        try:
            (self.dir / "status.csv").write_text(f"{int(time.time())};{mode};{ok};{len(readings)}\n", encoding="utf-8")
        except OSError:
            pass  # Indikator liest gerade, beim nächsten Durchgang wieder
