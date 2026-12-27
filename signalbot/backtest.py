"""Backtest der selbst aufgezeichneten Signale mit M1-Kursen aus MetaTrader 5.

Start: .\\.venv\\Scripts\\python.exe -m signalbot.backtest [--datei state/signals.jsonl]
Rechnet Spread mit ein. Trifft eine Kerze SL und TP zugleich, zählt der SL. Kommission und Slippage fehlen.
"""
from __future__ import annotations

import argparse
import copy
import json
import time
from bisect import bisect_right
from collections import defaultdict
from pathlib import Path

import MetaTrader5 as mt5
import numpy as np

from .common import SIGNALS_LOG, STATE_DIR, WATCH_LOG, load_config, load_switches
from .learner import SLTPBandit
from .levels import own_variants
from .mt5_bridge import TIMEFRAMES, connect
from .voting import TF_MINUTES, Vote, Voting, level_variants

MAX_MINUTES = 24 * 60


def read_lines(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()]


class Market:
    """M1-Kerzen eines Symbols ab dem ersten Signal, Zeiten in Serverzeit."""

    def __init__(self, symbol: str, first: float):
        mt5.symbol_select(symbol, True)
        self.symbol, self.point = symbol, mt5.symbol_info(symbol).point
        for _ in range(15):  # MT5 lädt ältere Kurse beim ersten Abruf erst nach
            self.bars = mt5.copy_rates_range(symbol, mt5.TIMEFRAME_M1, int(first) - 600, int(time.time()) + 86400)
            if self.bars is not None and len(self.bars):
                return
            time.sleep(1)
        raise RuntimeError(f"Keine M1-Kurse für {symbol}: {mt5.last_error()}")

    def atr(self, ts: float, timeframe: str, period: int) -> float | None:
        sec = TF_MINUTES[timeframe] * 60
        r = mt5.copy_rates_range(self.symbol, TIMEFRAMES[timeframe], int(ts) - sec * period * 6, int(ts))
        if r is None or len(r) < period + 1:
            return None
        r = r[-period - 1:]
        prev = r["close"][:-1]
        return float(np.mean(np.maximum(r["high"][1:], prev) - np.minimum(r["low"][1:], prev)))

    def entry(self, ts: float, direction: str) -> tuple[int, float] | None:
        i = int(np.searchsorted(self.bars["time"], ts))  # nächste Kerze nach dem Signal
        if i >= len(self.bars) or self.bars["time"][i] - ts > 600:
            return None
        b = self.bars[i]
        return i, float(b["open"] + (b["spread"] * self.point if direction == "long" else 0))

    def result(self, i: int, direction: str, price: float, sl: float, tp: float) -> float | None:
        """Ergebnis in R (Vielfache des Risikos), None wenn nach 24 Stunden noch offen."""
        b = self.bars[i:i + MAX_MINUTES]
        if direction == "long":
            hit_sl, hit_tp = b["low"] <= sl, b["high"] >= tp
        else:
            spread = b["spread"] * self.point
            hit_sl, hit_tp = b["high"] + spread >= sl, b["low"] + spread <= tp
        s = int(np.argmax(hit_sl)) if hit_sl.any() else len(b)
        t = int(np.argmax(hit_tp)) if hit_tp.any() else len(b)
        if s == t == len(b):
            return None
        return -1.0 if s <= t else abs(tp - price) / abs(price - sl)


def decisions(votes: list[dict], watch: list[dict], cfg: dict) -> list[tuple]:
    """Abstimmung mit den Einstellungen aus cfg nachspielen -> [(Decision, Serverzeit)]"""
    voting, times, out = Voting(cfg), [w["ts"] for w in watch], []
    for r in votes:
        voting.add(Vote(**{k: r[k] for k in Vote.__dataclass_fields__}))
        i = bisect_right(times, r["ts"] + 1) - 1
        readable = list(watch[i]["lesbar"]) if i >= 0 else []
        for v in voting.votes.values():  # wer gerade ein Signal gab, war sicher lesbar
            w = {"stream": v.stream, "operator": v.operator, "timeframe": v.timeframe, "symbol": v.symbol}
            if w not in readable:
                readable.append(w)
        d = voting.evaluate(readable, defaultdict(lambda: 0.5), r["ts"])
        if d:
            out.append((d, r["mt5_ts"]))
    return out


def table(title: str, rows: dict[str, list]) -> list[str]:
    out = [title, f"{'':34}{'Trades':>7}{'Treffer':>9}{'Schnitt R':>11}{'Summe R':>9}{'offen':>7}"]
    done = {k: [x for x in v if x is not None] for k, v in rows.items()}
    for k in sorted(rows, key=lambda k: -(np.mean(done[k]) if done[k] else -9)):
        r = done[k]
        stats = f"{len(r):7}{np.mean(np.array(r) > 0):9.0%}{np.mean(r):11.2f}{sum(r):9.1f}" if r else f"{0:7}" + " " * 29
        out.append(f"{k:34}{stats}{len(rows[k]) - len(r):7}")
    return out + [""]


def run(signals: Path, watch_file: Path) -> str:
    cfg = load_config()
    votes = [r for r in read_lines(signals) if "abstimmung" not in r and r.get("mt5_ts")]
    if not votes:
        return ("Noch keine Signale aufgezeichnet.\n\nDer Bot muss erst eine Weile laufen. Jedes neue Signal wird "
                "automatisch gespeichert\nund kann danach hier mit echten Kursen nachgerechnet werden.")
    connect(cfg)
    sw = load_switches(cfg)
    period = cfg["risk"]["atr_period"]
    markets = {s: Market(s, min(v["mt5_ts"] for v in votes if v["symbol"] == s)) for s in {v["symbol"] for v in votes}}
    arms = SLTPBandit(cfg, {}).arms
    out = [f"{len(votes)} Einzelsignale aufgezeichnet. R = Vielfaches des Risikos: +1 R gewinnt so viel, wie man riskiert.", ""]

    single = defaultdict(list)
    for v in votes:
        m = markets[v["symbol"]]
        e, a = m.entry(v["mt5_ts"], v["direction"]), m.atr(v["mt5_ts"], v["timeframe"], period)
        if e and a:
            single[v["stream"]].append(m.result(*e[:1], v["direction"], e[1], *SLTPBandit.levels("1.5x1.5", v["direction"], e[1], a)))
    out += table("JEDER STREAM ALLEIN (SL 1,5 ATR, TP 1,5-fach)", single)

    watch, by_rule = read_lines(watch_file), {}
    for n in (2, 3, 4):
        c = copy.deepcopy(cfg)
        c["consensus"]["min_streams"] = n
        rows = defaultdict(list)
        for d, ts in decisions(votes, watch, c):
            m = markets[d.symbol]
            e, a = m.entry(ts, d.direction), m.atr(ts, d.timeframe, period)
            if not e or not a:
                continue
            i, price = e
            own = own_variants(sw, d.direction, price, m.atr(ts, sw["atr"]["tf"], sw["atr"]["periode"]))
            for arm, (sl, tp) in ({x: SLTPBandit.levels(x, d.direction, price, a) for x in arms}
                                  | level_variants(d, price)
                                  | {f"DEINE {n}": (sl, tp) for n, sl, tp in own.values()}).items():
                rows[arm].append(m.result(i, d.direction, price, sl, tp))
        by_rule[n] = rows
        count = max((len(x) for x in rows.values()), default=0)
        if count:
            out += table(f"MINDESTENS {n} BETREIBER EINIG: {count} Abstimmungen, je SL/TP-Variante", rows)
        else:
            out += [f"MINDESTENS {n} BETREIBER EINIG: keine Abstimmung", ""]
    if max((len(x) for x in by_rule[2].values()), default=0) < 100:
        out.append("ACHTUNG: unter 100 Abstimmungen ist das Ergebnis noch Zufall, nicht danach einstellen.")
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--datei", type=Path, default=SIGNALS_LOG)
    ap.add_argument("--lesbar", type=Path, default=WATCH_LOG)
    o = ap.parse_args()
    text = run(o.datei, o.lesbar)
    (STATE_DIR / "backtest.txt").write_text(text, encoding="utf-8")
    print(text)
