"""Kurs von jetzt neben dem Screenshot: große Zahl, Abstand zu Einstieg, SL und TP, und ein kleiner Chart, der jede Sekunde nachzieht.

Liest nur aus MetaTrader 5, handelt nie. Läuft in einem eigenen Thread des Bedienfensters, der Bot wartet also nicht darauf."""
from __future__ import annotations

import threading
import time
import tkinter as tk

from .common import STATUS_FILE, read_json
from .levels import coin, fmt as price
from .stil import AMBER, BG, CARD, DIM, EDGE, FONT, GOLD, GREEN, GRID, HEAD, LINE, RED, TEXT, paint

FRAMES = ("M1", "M5", "M15", "H1")
CANDLES = 70
WIDTH = 430


class LivePrices:
    """Holt Kurs und Kerzen, aber nur solange ein Signal-Fenster offen ist. MT5 wird nie gestartet: ohne laufenden Bot gibt es keinen Kurs."""

    def __init__(self, path: str | None):
        self.path = path
        self.wanted: tuple[str, str] | None = None
        self.until = 0.0
        self.data: dict[tuple[str, str], dict] = {}
        self.thread: threading.Thread | None = None

    def ask(self, symbol: str, frame: str) -> dict | None:
        """Sagt dem Thread, was gebraucht wird, und gibt das Letzte zurück, was er geholt hat."""
        self.wanted, self.until = (symbol, frame), time.time() + 5
        if self.thread is None or not self.thread.is_alive():
            self.thread = threading.Thread(target=self._work, daemon=True)
            self.thread.start()
        return self.data.get((symbol, frame))

    def _work(self) -> None:
        import MetaTrader5 as mt5
        ready = False
        try:
            while time.time() < self.until:
                if not ready:
                    alive = time.time() - read_json(STATUS_FILE, {}).get("ts", 0) < 120
                    ready = alive and bool(mt5.initialize(self.path) if self.path else mt5.initialize())
                if ready and (got := self._read(mt5, *self.wanted)):
                    self.data[self.wanted] = got
                elif ready and mt5.terminal_info() is None:
                    ready = False
                time.sleep(1.0)
        finally:
            if ready:
                mt5.shutdown()

    @staticmethod
    def _read(mt5, symbol: str, frame: str) -> dict | None:
        t = mt5.symbol_info_tick(symbol)
        bars = mt5.copy_rates_from_pos(symbol, getattr(mt5, "TIMEFRAME_" + frame), 0, CANDLES)
        if not t or not t.bid or bars is None or not len(bars):
            return None
        b = mt5.symbol_info_tick("BTCUSD")  # Bitcoin handelt immer, daran sieht man, wie weit die Uhr vom Broker abweicht
        shift = round(((b or t).time - time.time()) / 1800) * 1800
        return {"bid": t.bid, "ask": t.ask, "zeit": t.time - shift, "geholt": time.time(),
                "kerzen": [(int(x["time"]) - shift, float(x["open"]), float(x["high"]), float(x["low"]), float(x["close"])) for x in bars]}


def distance(now: float, long_: bool, entry: float | None, sl: float | None, goal: float | None) -> tuple[str, str]:
    """(Satz, Farbe): Wo steht der Kurs, gemessen am Signal?"""
    if not entry:
        return "", DIM
    side = 1 if long_ else -1
    gone = (now - entry) * side
    if sl and (now - sl) * side <= 0:
        return "Stop-Loss ist schon erreicht", RED
    if goal and (goal - now) * side <= 0:
        return "Take-Profit 1 ist schon erreicht", AMBER
    where = f"{price(abs(now - entry))} {'über' if now > entry else 'unter'} dem Einstieg"
    if gone >= 0 and goal and goal != entry:
        return f"{where}: {100 * gone / abs(goal - entry):.0f} % vom Weg bis TP1", GREEN
    if gone < 0 and sl and sl != entry:
        return f"{where}: {100 * -gone / abs(entry - sl):.0f} % vom Weg bis zum SL", RED
    return where, DIM


def touched(bars: list, since: float, long_: bool, sl: float | None, goal: float | None) -> str:
    """Was der Kurs seit dem Signal schon berührt hat. Zählt nur ganze Kerzen danach, sonst wäre die Zeit vor dem Signal dabei."""
    later = [b for b in bars if b[0] >= since]
    hit = lambda v, up: bool(v) and any(b[2] >= v if up else b[3] <= v for b in later)
    names = [n for n, v, up in (("Stop-Loss", sl, not long_), ("Take-Profit 1", goal, long_)) if hit(v, up)]
    return f"Seit dem Signal war der Kurs schon am {' und am '.join(names)}" if names else ""


class LiveChart(tk.Frame):
    """Rechts neben dem Screenshot. show() bekommt die Werte aus den Feldern, also auch geänderte."""

    def __init__(self, parent, prices: LivePrices, symbol: str, long_: bool, signal_ts: float, frame: str = "M5"):
        super().__init__(parent, bg=CARD, width=WIDTH, highlightthickness=2, highlightbackground=EDGE)
        self.pack_propagate(False)
        self.prices, self.symbol, self.long, self.signal_ts = prices, symbol, long_, signal_ts
        self.frame = frame if frame in FRAMES else "M5"
        self.last, self.drawn, self.levels = 0.0, None, {}
        top = tk.Frame(self, bg=HEAD, padx=10, pady=4)
        top.pack(fill="x")
        tk.Label(top, text=f"{coin(symbol)} jetzt", bg=HEAD, fg=GOLD, font=(FONT, 11, "bold")).pack(side="left")
        self.buttons = {}
        for f in reversed(FRAMES):
            b = tk.Button(top, text=f, relief="flat", font=(FONT, 9, "bold"), padx=7, pady=0, cursor="hand2", borderwidth=0, highlightthickness=1, command=lambda x=f: self.choose(x))
            b.pack(side="right", padx=2)
            self.buttons[f] = b
        self.number = tk.Label(self, text="–", bg=CARD, fg=TEXT, font=(FONT, 26, "bold"))
        self.number.pack(anchor="w", padx=12, pady=(6, 0))
        self.where = tk.Label(self, bg=CARD, fg=DIM, font=(FONT, 11, "bold"), anchor="w", justify="left", wraplength=WIDTH - 30)
        self.where.pack(fill="x", padx=12)
        self.past = tk.Label(self, bg=CARD, fg=AMBER, font=(FONT, 9, "bold"), anchor="w", justify="left", wraplength=WIDTH - 30)
        self.past.pack(fill="x", padx=12)
        self.small = tk.Label(self, bg=CARD, fg=DIM, font=(FONT, 9), anchor="w")
        self.small.pack(fill="x", padx=12, pady=(0, 4))
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.canvas.bind("<Configure>", lambda _: self.draw())
        self.choose(self.frame)

    def choose(self, frame: str) -> None:
        self.frame = frame
        for f, b in self.buttons.items():
            paint(b, GOLD if f == frame else LINE)
        self.drawn = None
        self.canvas.delete("all")

    def show(self, entry: float | None, sl: float | None, goals: list[float]) -> None:
        self.levels = {"Einstieg": entry, "SL": sl, **{f"TP{i}": g for i, g in goals}}
        d = self.prices.ask(self.symbol, self.frame)
        if d is None or time.time() - d["geholt"] > 15:
            self.number.config(text="–", fg=DIM)
            self.where.config(text="Kurs kommt gleich ... Der Bot muss laufen.", fg=DIM)
            self.small.config(text="")
            self.past.config(text="")
            return
        now, old = d["bid"], time.time() - d["zeit"] > 300
        color = DIM if old else TEXT if not self.last or now == self.last else GREEN if now > self.last else RED
        if now != self.last or old:
            self.number.config(text=price(now), fg=color)
        self.last = now
        text, tint = distance(now, self.long, entry, sl, goals[0][1] if goals else None)
        self.where.config(text=text, fg=tint)
        self.past.config(text=touched(d["kerzen"], self.signal_ts, self.long, sl, goals[0][1] if goals else None))
        self.small.config(text=f"Markt ist zu, letzter Kurs {time.strftime('%d.%m. %H:%M', time.localtime(d['zeit']))}" if old else
                          f"Verkauf {price(d['bid'])}   Kauf {price(d['ask'])}   Stand {time.strftime('%H:%M:%S', time.localtime(d['geholt']))}")
        self.drawn = d
        self.draw()

    def draw(self) -> None:
        d, c = self.drawn, self.canvas
        w, h = c.winfo_width(), c.winfo_height()
        if not d or w < 80 or h < 80:
            return
        c.delete("all")
        bars, now = d["kerzen"], d["bid"]
        low, high = min(b[3] for b in bars), max(b[2] for b in bars)
        span = (high - low) or abs(now) * 0.001
        # Einstieg, SL und TP mit ins Bild nehmen, aber nur, solange die Kerzen dadurch nicht zu flach werden
        for v in sorted((v for v in self.levels.values() if v), key=lambda v: abs(v - now)):
            a, b = min(low, v), max(high, v)
            if b - a <= 3 * span:
                low, high = a, b
        pad = (high - low) * 0.05
        low, high = low - pad, high + pad
        right = w - 66

        def y(v: float) -> float:
            return 4 + (high - v) / (high - low) * (h - 24)
        step = (right - 8) / CANDLES
        for i in range(1, 5):
            v = low + (high - low) * i / 5
            c.create_line(0, y(v), right, y(v), fill=GRID, dash=(1, 4))
        start = bars[0][0]
        seconds = bars[1][0] - start if len(bars) > 1 else 60
        for i, (t, o, hi, lo, cl) in enumerate(bars):
            x = 4 + (i + CANDLES - len(bars)) * step
            color = GREEN if cl >= o else RED
            c.create_line(x + step / 2, y(hi), x + step / 2, y(lo), fill=color)
            c.create_rectangle(x + 1, y(max(o, cl)), x + max(2, step - 1), max(y(min(o, cl)), y(max(o, cl)) + 1), fill=color, outline=color)
            if t <= self.signal_ts < t + seconds:
                c.create_line(x + step / 2, 0, x + step / 2, h - 18, fill=GOLD, dash=(3, 3))
                c.create_text(min(max(x, 24), right - 24), h - 9, text="Signal", fill=GOLD, font=(FONT, 8, "bold"))
        for i in (0, len(bars) // 2):
            x = 4 + (i + CANDLES - len(bars)) * step
            if abs(bars[i][0] - self.signal_ts) < 14 * seconds:
                continue  # dort steht schon „Signal“
            c.create_text(x + 2, h - 9, text=time.strftime("%H:%M", time.localtime(bars[i][0])), fill=DIM, font=(FONT, 8), anchor="w")
        marks = []  # (Höhe, Text, Farbe): Schilder rechts, die sich nicht überdecken sollen
        for name, v in self.levels.items():
            if not v:
                continue
            color = TEXT if name == "Einstieg" else RED if name == "SL" else GREEN
            if low <= v <= high:
                c.create_line(0, y(v), right, y(v), fill=color, dash=(5, 3))
                marks.append([y(v), name, color])
            else:
                marks.append([8 if v > high else h - 30, f"{name} {'↑' if v > high else '↓'}", color])
        c.create_line(0, y(now), right, y(now), fill=GOLD)
        marks.sort(key=lambda m: m[0])
        for a, b in zip(marks, marks[1:]):
            b[0] = max(b[0], a[0] + 15)
        for a, b in zip(marks[::-1], marks[-2::-1]):
            a[0] = min(a[0], h - 26)
            b[0] = min(b[0], a[0] - 15)
        for at, text, color in marks:
            c.create_text(right + 5, at, text=text, fill=color, font=(FONT, 9, "bold"), anchor="w")
        c.create_rectangle(right - 64, y(now) - 9, right, y(now) + 9, fill=GOLD, outline=GOLD)
        c.create_text(right - 32, y(now), text=price(now), fill=BG, font=(FONT, 8, "bold"))
