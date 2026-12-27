"""Lernkomponenten:
- StreamLearner: Beta-Verteilung je Stream (Trefferquote mit Vergessensfaktor)
- SLTPBandit: Thompson Sampling über (ATR-Multiplikator, Chance-Risiko) je Symbol
"""
from __future__ import annotations

import math
import random

from .common import LEARNER_FILE, read_json, write_json


class StreamLearner:
    def __init__(self, cfg: dict, data: dict):
        lc = cfg["learning"]
        self.a0, self.b0 = lc["prior_alpha"], lc["prior_beta"]
        self.decay = lc["decay"]
        self.mute_below, self.mute_min = lc["mute_below"], lc["mute_min_samples"]
        self.s = data  # stream_id -> {"a":, "b":, "n":}

    def _get(self, sid: str) -> dict:
        return self.s.setdefault(sid, {"a": self.a0, "b": self.b0, "n": 0})

    def update(self, sid: str, win: bool) -> None:
        st = self._get(sid)
        # Vergessen: zurück Richtung Prior ziehen, dann neues Ergebnis addieren
        st["a"] = self.a0 + self.decay * (st["a"] - self.a0) + (1 if win else 0)
        st["b"] = self.b0 + self.decay * (st["b"] - self.b0) + (0 if win else 1)
        st["n"] += 1

    def weight(self, sid: str) -> float:
        st = self._get(sid)
        return st["a"] / (st["a"] + st["b"])

    def muted(self, sid: str) -> bool:
        st = self._get(sid)
        return st["n"] >= self.mute_min and self.weight(sid) < self.mute_below

    def weights(self, ids) -> dict[str, float]:
        return {i: round(self.weight(i), 4) for i in ids}


class SLTPBandit:
    def __init__(self, cfg: dict, data: dict):
        lc = cfg["learning"]
        self.arms = [f"{k}x{rr}" for k in lc["sl_atr_mults"] for rr in lc["rr_ratios"]]
        self.d = data  # symbol -> arm -> {"n":, "mean":, "m2":}

    def _stats(self, symbol: str, arm: str) -> dict:
        return self.d.setdefault(symbol, {}).setdefault(arm, {"n": 0, "mean": 0.0, "m2": 0.0})

    def choose(self, symbol: str) -> str:
        arms = self.arms
        best, best_draw = arms[0], -math.inf
        for arm in arms:
            st = self._stats(symbol, arm)
            n = st["n"]
            # Prior: Mittelwert 0 R, Streuung 1 R; mit mehr Daten -> schmalere Verteilung
            var = (st["m2"] / (n - 1)) if n > 1 else 1.0
            draw = random.gauss(st["mean"] if n else 0.0, math.sqrt(max(var, 0.05) / (n + 1)))
            if draw > best_draw:
                best, best_draw = arm, draw
        return best

    def update(self, symbol: str, arm: str, r_multiple: float) -> None:
        st = self._stats(symbol, arm)  # Welford
        st["n"] += 1
        delta = r_multiple - st["mean"]
        st["mean"] += delta / st["n"]
        st["m2"] += delta * (r_multiple - st["mean"])

    @staticmethod
    def levels(arm: str, direction: str, price: float, atr: float) -> tuple[float, float]:
        k, rr = (float(x) for x in arm.split("x"))
        sign = 1 if direction == "long" else -1
        return price - sign * k * atr, price + sign * k * rr * atr

    def summary(self) -> dict:
        out = {}
        for sym, arms in self.d.items():
            ranked = sorted(((a, s) for a, s in arms.items() if s["n"]), key=lambda x: -x[1]["mean"])
            out[sym] = [{"arm": a, "trades": s["n"], "avg_R": round(s["mean"], 3)} for a, s in ranked]
        return out


class Learner:
    def __init__(self, cfg: dict):
        data = read_json(LEARNER_FILE, {"streams": {}, "sltp": {}})
        self.streams = StreamLearner(cfg, data["streams"])
        self.sltp = SLTPBandit(cfg, data["sltp"])
        self._data = data

    def save(self) -> None:
        write_json(LEARNER_FILE, self._data)
