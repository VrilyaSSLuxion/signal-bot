"""Statuszeile oben im Bedienfenster: welcher Stream gerade gelesen wird und wie weit der Durchlauf ist. Ein Klick öffnet die Übersicht."""
from __future__ import annotations

import time
import tkinter as tk
from tkinter import font as tkfont

from .stil import AMBER, BG, CARD, DIM, EDGE, FONT, GOLD, GREEN, LINE, TEXT
from .table import Hint, Table


def span(seconds: float) -> str:
    return "unter 1 min" if seconds < 50 else f"{seconds / 60:.0f} min" if seconds < 5400 else f"{seconds / 3600:.1f} Std.".replace(".", ",", 1)


def clock(ts: float) -> str:
    return time.strftime("%H:%M", time.localtime(ts))


def lines(d: dict, now: float) -> tuple[str, str, float]:
    """Obere Zeile, untere Zeile und Anteil 0 bis 1 für den Balken."""
    n, done = d["n"], len(d["fertig"])
    top = f"Pause, weiter um {clock(d['weiter'])}" if d["weiter"] and d["weiter"] > now else (
        f"Liest Stream {d['jetzt'][0]}: {d['jetzt'][1]}" if d["jetzt"] else "Öffnet die nächsten Streams")
    if not n:
        return top, f"Alle {len(d['offen'])} Streams bleiben dauernd offen", 1.0
    left = f"   ·   noch etwa {span(d['rest'])}" if d["rest"] is not None and done < n else ""
    return top, f"Durchlauf {d['heute'] + 1} heute   ·   {done} von {n} Streams{left}", done / n


class Progress(tk.Canvas):
    def __init__(self, parent, root):
        super().__init__(parent, width=120, height=42, bg=BG, highlightthickness=0, cursor="hand2")
        self.root, self.data, self.win, self.dots = root, None, None, 0
        self.fonts = tkfont.Font(family=FONT, size=10, weight="bold"), tkfont.Font(family=FONT, size=9)
        self.bind("<Button-1>", lambda _: self.open())
        self.bind("<Configure>", lambda _: self.draw())
        Hint((self,), lambda: "\n".join([*lines(self.data, time.time())[:2], "Anklicken zeigt alle Streams und die letzten Durchläufe"]) if self.data else "")
        self.beat()

    def set(self, data: dict | None) -> None:
        self.data = data if data and "fertig" in data else None
        self.draw()
        if self.win is not None and self.win.winfo_exists():
            self.fill()

    def beat(self) -> None:
        self.dots = (self.dots + 1) % 4
        self.draw()
        self.after(500, self.beat)

    def _short(self, text: str, f: tkfont.Font, room: int) -> str:
        if f.measure(text) <= room:
            return text
        while text and f.measure(text + "…") > room:
            text = text[:-1]
        return text.rstrip() + "…"

    def draw(self) -> None:
        self.delete("all")
        wide = self.winfo_width()
        if not self.data or wide < 150:
            return
        top, under, share = lines(self.data, time.time())
        big, small = self.fonts
        text = self._short(top, big, wide - big.measure(" ...") - 4)
        self.create_text(2, 8, anchor="w", text=text + ("" if text.startswith("Pause") else " " + "." * self.dots), fill=GOLD, font=big)
        self.create_rectangle(2, 18, wide - 2, 24, fill=LINE, outline="")
        if share > 0:
            self.create_rectangle(2, 18, 2 + (wide - 4) * share, 24, fill=GREEN, outline="")
        self.create_text(2, 34, anchor="w", text=self._short(under, small, wide - 4), fill=DIM, font=small)

    # ---------- Übersicht ----------
    def open(self) -> None:
        if self.win is not None and self.win.winfo_exists():
            self.win.destroy()
            return
        if not self.data:
            return
        self.win = w = tk.Toplevel(self.root, bg=BG)
        w.title("Durchläufe der Streams")
        w.geometry(f"860x{min(720, w.winfo_screenheight() - 160)}+{self.root.winfo_rootx() + 260}+{self.root.winfo_rooty() + 70}")
        w.bind("<Escape>", lambda _: w.destroy())
        self.head = tk.Label(w, bg=BG, fg=GOLD, font=(FONT, 14, "bold"), anchor="w")
        self.head.pack(fill="x", padx=14, pady=(10, 0))
        self.sub = tk.Label(w, bg=BG, fg=TEXT, font=(FONT, 10), anchor="w", justify="left")
        self.sub.pack(fill="x", padx=14, pady=(2, 8))
        row = tk.Frame(w, bg=BG)
        row.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        right = tk.Frame(row, width=282, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        right.pack(side="right", fill="y", padx=(10, 0))
        right.pack_propagate(False)
        left = tk.Frame(row, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        left.pack(side="left", fill="both", expand=True)
        self.now = Table(left, [("nr", "Nr.", 50, False), ("name", "Stream", 250, True), ("stand", "In diesem Durchlauf", 190, False)], bold=("name",), row_height=23)
        self.now.pack(fill="both", expand=True)
        self.old = Table(right, [("von", "Beginn", 95, False), ("dauer", "Dauer", 85, False), ("n", "Streams", 70, False)], row_height=23)
        self.old.pack(fill="both", expand=True)
        w.after(80, lambda: w.winfo_exists() and self.fill())

    def fill(self) -> None:
        d = self.data
        if not d:
            self.head.config(text="Der Bot läuft gerade nicht")
            return
        now = time.time()
        top, under, _ = lines(d, now)
        self.head.config(text=top)
        self.sub.config(text=f"{under}\nBegonnen um {clock(d['start'])}. {len(d['fest'])} Streams mit schnellen Signalen bleiben immer offen und zählen hier nicht mit." if d["n"] else under)
        current = d["jetzt"][1] if d["jetzt"] else ""

        def state(name):
            if name == current:
                return 0, "wird gerade gelesen", GOLD
            if name in d["laden"]:
                return 1, "lädt", AMBER
            if name in d["fest"]:
                return 4, "immer offen", DIM
            if name in d["fertig"]:
                return 5, f"✔ fertig um {clock(d['fertig'][name])}", GREEN
            return (2, "offen, kommt gleich", AMBER) if name in d["offen"] else (3, "kommt noch", TEXT)
        rows = sorted(((state(n), nr, n) for n, nr in d["nummern"].items()), key=lambda x: (x[0][0], -d["fertig"].get(x[2], 0), x[1]))
        self.now.set_rows([{"id": nr, "z": {"nr": (str(nr), TEXT, nr), "name": (n, TEXT), "stand": (s[1], s[2])}} for s, nr, n in rows])
        self.old.set_rows([{"id": r["bis"], "z": {"von": (time.strftime("%d.%m. %H:%M", time.localtime(r["von"])), TEXT, r["von"]),
                                                  "dauer": (span(r["bis"] - r["von"]), TEXT, r["bis"] - r["von"]), "n": (str(r["n"]), DIM, r["n"])}} for r in reversed(d["runden"])])
