"""Neue Signale erkennen und über Streams, Betreiber und Zeitebenen abstimmen."""
from __future__ import annotations

import statistics
from dataclasses import dataclass, field

from .chart_reader import ChartSignal

TF_MINUTES = {"M1": 1, "M5": 5, "M15": 15, "M30": 30, "H1": 60, "H4": 240}
ORDER = list(TF_MINUTES)
AWAY = 90   # so viele Sekunden nicht gelesen: ein anderes Signal kann schon in der Zwischenzeit erschienen sein
BAR = 0.015  # so breit ist eine Kerze höchstens, als Anteil am Chart


@dataclass
class Vote:
    stream: str
    operator: str
    timeframe: str
    symbol: str
    direction: str
    ts: float
    entry: float | None = None
    sl: float | None = None
    tp: float | None = None
    tps: list[float] = field(default_factory=list)     # alle Take-Profits des Streams
    bild: str = ""                                     # Screenshot
    erkannt: dict = field(default_factory=dict)        # woran der Stream als live erkannt wurde und woraus das Signal gelesen ist


@dataclass
class Decision:
    symbol: str
    direction: str
    timeframe: str
    streams: list[str]
    weight_share: float
    entry: float | None = None
    sl: float | None = None
    tp: float | None = None
    sl_all: list[float] = field(default_factory=list)  # alle SL/TP1 der zustimmenden Streams
    tp_all: list[float] = field(default_factory=list)
    lead: str = ""                                     # bester zustimmender Stream
    pairs: list[tuple] = field(default_factory=list)   # (Stream, SL, TP1) der zustimmenden, bester Stream zuerst
    targets: dict[str, list[float]] = field(default_factory=dict)  # Stream -> alle seine Take-Profits
    bild: str = ""
    erkannt: dict = field(default_factory=dict)


class SignalTracker:
    """Macht aus wiederholtem Ablesen ein einmaliges Ereignis.

    Was beim ersten Hinsehen schon im Chart steht, ist Bestand und kein neues Signal.
    Ein Wechsel zählt erst, wenn er zweimal hintereinander gleich gelesen wurde.
    """

    def __init__(self, forget_seconds: float = 900):
        self.forget = forget_seconds
        self.warm_up = 120
        self.state: dict[tuple[str, str], dict] = {}
        self.late = 0.0  # so alt kann das zuletzt bestätigte Signal höchstens sein, 0 = eben erst erschienen

    @staticmethod
    def _same(a: ChartSignal, b: ChartSignal) -> bool:
        if a.direction != b.direction:
            return False
        if a.kind == b.kind == "tabelle":  # offene Position: Nachkaufen ändert den Einstieg, ist aber kein neues Signal
            return True
        if a.entry and b.entry:
            return abs(a.entry - b.entry) / b.entry < 0.0005
        return True

    @staticmethod
    def _older(sig: ChartSignal, known: ChartSignal) -> bool:
        """Neue Schilder stehen immer rechts vom letzten. Eins weiter links heißt nur: das neueste wurde übersehen."""
        signs = ("schild", "pfeil")
        return sig.kind in signs and known.kind in signs and sig.position < known.position - 0.02

    @staticmethod
    def _back_again(sig: ChartSignal, before: tuple | None, now: float, stream: str) -> bool:
        """Ist das wieder das Schild von vorhin, das einige Minuten nicht lesbar war? Es wandert mit dem Chart nach links."""
        if not before or sig.direction != before[0].direction or sig.kind != before[0].kind:
            return False
        drift = (now - before[1]) / 60 / TF_MINUTES.get(stream.rpartition("|")[2], 1) * BAR
        return before[0].position - drift - 0.05 <= sig.position <= before[0].position + 0.02

    def update(self, stream: str, symbol: str, sig: ChartSignal | None, now: float) -> bool:
        """True, wenn sig ein neues, bestätigtes Signal ist."""
        key = (stream, symbol)
        st = self.state.get(key)
        if st and now - st["seen"] > self.forget:  # zu lange nichts gelesen -> wieder Bestand
            st = self.state.pop(key) and None
        if sig is None:
            return False
        if st is None:
            self.state[key] = {"sig": sig, "seen": now, "pending": None, "born": now}
            return False
        if (gap := now - st.get("read", st["seen"])) > AWAY:  # Stream war zwischendurch nicht offen
            st["gap"], st["back"], st["moved"] = gap, now, True
        st["read"] = now  # gelesen, auch wenn nur ein älteres Schild zu sehen war
        signs = sig.kind in ("schild", "pfeil")
        st["edge"] = max(st.get("edge", st["sig"].position), sig.position) if signs else 0.0
        if signs and not self._same(sig, st["sig"]) and self._back_again(sig, st.get("davor"), now, stream):
            self.state[key] = {"sig": sig, "seen": now, "pending": None, "born": now}  # war nur eine Weile nicht lesbar
            return False
        if st.get("moved") and signs and not self._same(sig, st["sig"]):
            # Der Chart ist weitergelaufen. Neu kann nur sein, was fast ganz rechts steht
            minutes = TF_MINUTES.get(stream.rpartition("|")[2], 1)
            if sig.position < st["edge"] - (st["gap"] / 60 / minutes + 2) * BAR:
                st["seen"] = now
                if now - st["back"] > 300:  # steht dauerhaft so da: Ausschnitt geändert, neuer Bestand
                    self.state[key] = {"sig": sig, "seen": now, "pending": None, "born": now}
                return False
        elif self._older(sig, st["sig"]) and not self._same(sig, st["sig"]):
            if now - st["seen"] > 300:  # 5 Minuten nur noch dieses: Ausschnitt geändert, neuer Bestand
                self.state[key] = {"sig": sig, "seen": now, "pending": None, "born": now, "davor": (st["sig"], st["seen"])}
            return False
        st["seen"] = now
        if self._same(sig, st["sig"]):
            if sig.entry or sig.kind in ("schild", "pfeil"):
                st["sig"] = sig  # auch die Lage: Schilder wandern mit dem Chart nach links
            st["pending"] = None
            st["moved"] = False
            return False
        if sig.kind in ("schild", "pfeil") and now - st["born"] < self.warm_up:
            st["sig"] = sig  # gleich nach dem Öffnen: das neueste Schild wurde beim ersten Lesen nur übersehen
            return False
        if st["pending"] is None or not self._same(sig, st["pending"]):
            st["pending"] = sig
            st["late"] = st["gap"] if "back" in st and now - st["back"] < AWAY else 0.0
            return False
        for k in ("entry", "sl", "tp"):  # beim zweiten Lesen verpasste Werte vom ersten übernehmen
            if getattr(sig, k) is None:
                setattr(sig, k, getattr(st["pending"], k))
        if sig.tp == st["pending"].tp and len(st["pending"].tps) > len(sig.tps):
            sig.tps = st["pending"].tps
        st["sig"], st["pending"], st["moved"] = sig, None, False
        self.late = st["late"]
        return True


def level_variants(d: Decision, price: float) -> dict[str, tuple[float, float]]:
    """SL/TP aus den Streams. stream: 1:1 vom besten zustimmenden Stream, der beides nennt. Dazu Mitte (Median), eng (nächster SL, nächstes TP), weit (fernster SL, fernstes TP).

    Es zählen nur Level, die vom aktuellen Kurs aus noch auf der richtigen Seite liegen.
    """
    sign = 1 if d.direction == "long" else -1
    sls = sorted((s for s in d.sl_all if sign * (price - s) > 0), key=lambda s: abs(price - s))
    tps = sorted((t for t in d.tp_all if sign * (t - price) > 0), key=lambda t: abs(price - t))
    if not sls or not tps:
        return {}
    exact = next(((sl, tp) for _, sl, tp in d.pairs if sl in sls and tp in tps), None)
    out = {"stream": exact} if exact else {}
    out |= {"mitte": (statistics.median(sls), statistics.median(tps))}
    if len(sls) > 1 or len(tps) > 1:
        out |= {"eng": (sls[0], tps[0]), "weit": (sls[-1], tps[-1])}
    return out


def _median(values):
    vals = [v for v in values if v is not None]
    return statistics.median(vals) if vals else None


class Voting:
    """Abgestimmt wird nur innerhalb einer Zeitebene und ihrer direkten Nachbarin (z. B. M1+M5)."""

    def __init__(self, cfg: dict):
        c = cfg["consensus"]
        self.valid_candles = c["valid_candles"]
        self.min_operators = c["min_streams"]
        self.min_share = c["min_weight_share"]
        self.veto_share = c["veto_share"]
        self.cooldown = c["cooldown_seconds"]
        self.votes: dict[tuple[str, str, str], Vote] = {}
        self._cooldown_until: dict[str, float] = {}

    def add(self, vote: Vote) -> None:
        self.votes[(vote.stream, vote.symbol, vote.timeframe)] = vote

    def evaluate(self, watching: list[dict], weights: dict[str, float], now: float) -> Decision | None:
        """watching: lesbare Streams [{stream, operator, timeframe, symbol}]"""
        self.votes = {k: v for k, v in self.votes.items()
                      if now - v.ts <= self.valid_candles * TF_MINUTES[v.timeframe] * 60}
        for symbol in sorted({w["symbol"] for w in watching}):
            if now < self._cooldown_until.get(symbol, 0):
                continue
            for i in range(len(ORDER) - 1):
                d = self._window(symbol, ORDER[i:i + 2], watching, weights)
                if d:
                    self._cooldown_until[symbol] = now + self.cooldown
                    self.votes = {k: v for k, v in self.votes.items() if v.symbol != symbol}
                    return d
        return None

    def _window(self, symbol, tfs, watching, weights) -> Decision | None:
        # Betreiber zählen einmal, mit ihrem besten Stream
        total: dict[str, float] = {}
        for w in watching:
            if w["symbol"] == symbol and w["timeframe"] in tfs:
                total[w["operator"]] = max(total.get(w["operator"], 0), weights[w["stream"]])
        by_op: dict[str, list[Vote]] = {}
        for v in self.votes.values():
            if v.symbol == symbol and v.timeframe in tfs and v.operator in total:
                by_op.setdefault(v.operator, []).append(v)
        sides: dict[str, list[Vote]] = {"long": [], "short": []}
        for votes in by_op.values():
            if len({v.direction for v in votes}) == 1:  # widerspricht sich ein Betreiber selbst: Enthaltung
                sides[votes[0].direction].append(max(votes, key=lambda v: v.ts))
        whole = sum(total.values())
        for direction, other in (("long", "short"), ("short", "long")):
            pro = sides[direction]
            if len(pro) < self.min_operators:
                continue
            share = sum(total[v.operator] for v in pro) / whole
            con = sum(total[v.operator] for v in sides[other])
            against = con / (con + share * whole)  # Anteil unter den neuen Signalen, stille Streams zählen nicht
            if share >= self.min_share and against < self.veto_share:
                return Decision(symbol, direction, max((v.timeframe for v in pro), key=ORDER.index),
                                sorted(v.stream for v in pro), round(share, 3),
                                _median(v.entry for v in pro), _median(v.sl for v in pro),
                                _median(v.tp for v in pro),
                                sorted(v.sl for v in pro if v.sl), sorted(v.tp for v in pro if v.tp),
                                min(pro, key=lambda v: (-weights[v.stream], -v.ts)).stream,
                                [(v.stream, v.sl, v.tp) for v in
                                 sorted(pro, key=lambda v: (-weights[v.stream], -v.ts)) if v.sl and v.tp],
                                {v.stream: v.tps for v in pro if v.tps},
                                min(pro, key=lambda v: (-weights[v.stream], -v.ts)).bild,
                                min(pro, key=lambda v: (-weights[v.stream], -v.ts)).erkannt)
        return None
