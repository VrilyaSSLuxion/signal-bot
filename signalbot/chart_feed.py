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
        self.shown = ""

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

    def dashboard(self, entries: list[dict], message: str) -> None:
        """Die letzten Signale für das Dashboard in MT5: eine Zeile je Signal, das neueste oben."""
        def num(v) -> str:
            return f"{v:.10g}" if v else ""
        rows = ["M;" + message.replace(";", ",").replace("\n", " ")]
        for e in reversed(entries):
            state = (("Stop" if e.get("weg") == "stop" else "Limit") if e["status"] == "wartet" else "in MT5" if e["demo"] and e["status"] == "läuft" else e["status"] if e["demo"] else
                     {"läuft": "offen", "ausgelassen": "kein Trade"}.get(e["status"], e["status"]))
            fields = ("S", e["id"], int(e["ts"]), "+".join(str(n) for n in e["nr"]), " + ".join(e["streams"]), e["symbol"], e["richtung"], num(e["entry"]), num(e["sl"]),
                      *(num(t) for t in ((e.get("tps") or [e["tp"]]) + [None, None])[:3]), state, int(e["status"] in ("läuft", "wartet") and (e["demo"] or e["status"] == "wartet")))
            rows.append(";".join(str(f).replace(";", ",") for f in fields))
        text = "\n".join(rows) + "\n"
        if text != self.shown:
            try:
                (self.dir / "dashboard.csv").write_text(text, encoding="utf-8")
                self.shown = text
            except OSError:
                pass  # MT5 liest gerade, beim nächsten Durchgang wieder

    def orders(self) -> list[dict]:
        """Klicks im Dashboard von MT5: {"id", "weg", "ts"}. Jede Datei wird genau einmal gelesen und dann gelöscht."""
        out = []
        for file in sorted(self.dir.glob("auftrag_*.csv")):
            try:
                p = file.read_text(encoding="ascii", errors="replace").strip().split(";")
                file.unlink()
                out.append({"ts": float(p[0]), "id": int(p[1]), "weg": p[2]})
            except (OSError, ValueError, IndexError) as e:
                log.warning("Auftrag aus MT5 nicht lesbar: %s", e)
        return out

    def status(self, trading: bool, paused: bool, readings: dict) -> None:
        ok = sum(r["stand"] == "gelesen" for r in readings.values())
        mode = "PAUSE" if paused else "DEMO-TRADES AN" if trading else "nur messen"
        try:
            (self.dir / "status.csv").write_text(f"{int(time.time())};{mode};{ok};{len(readings)}\n", encoding="utf-8")
        except OSError:
            pass  # Indikator liest gerade, beim nächsten Durchgang wieder
