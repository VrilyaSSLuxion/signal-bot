"""Fenster für Bilder: mit Plus und Minus, Mausrad oder „Einpassen“ vergrößern, mit der Maus verschieben."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .stil import BG, FONT, HEAD, LINE, TEXT, paint

STEPS = (25, 33, 40, 50, 60, 75, 90, 100, 125, 150, 175, 200, 250, 300)


def button(parent, text: str, cmd, color: str = LINE) -> tk.Button:
    b = tk.Button(parent, text=text, command=cmd, relief="flat", font=(FONT, 10, "bold"), padx=12, pady=3, cursor="hand2", borderwidth=0, highlightthickness=1)
    paint(b, color)
    return b


class Zoom(tk.Toplevel):
    """Oben eine Leiste mit − % + Einpassen, darunter das Bild. self.tools und self.foot sind Platz für mehr."""

    def __init__(self, parent, title: str, percent: int | None = None):
        super().__init__(parent, bg=BG)
        self.title(title)
        self.img, self.photo, self.percent = None, None, percent or 100
        self.fit = percent is None  # eingepasst, bis der Nutzer selbst vergrößert
        bar = tk.Frame(self, bg=HEAD, padx=8, pady=5)
        bar.pack(side="top", fill="x")
        self.head = tk.Label(bar, bg=HEAD, fg=TEXT, font=(FONT, 11, "bold"), anchor="w")
        self.head.pack(side="left")
        for text, cmd in (("Einpassen", self.fit_in), ("+", lambda: self.step(1))):
            button(bar, text, cmd).pack(side="right", padx=3)
        self.shown = tk.Label(bar, bg=HEAD, fg=TEXT, font=(FONT, 10, "bold"), width=6)
        self.shown.pack(side="right")
        button(bar, "−", lambda: self.step(-1)).pack(side="right", padx=3)
        self.tools = tk.Frame(bar, bg=HEAD)
        self.tools.pack(side="right", padx=10)
        self.foot = tk.Frame(self, bg=BG)
        self.foot.pack(side="bottom", fill="x")
        box = tk.Frame(self, bg=BG)
        box.pack(fill="both", expand=True)
        self.canvas = c = tk.Canvas(box, bg=BG, highlightthickness=0, cursor="fleur")
        down, right = ttk.Scrollbar(box, orient="vertical", command=c.yview), ttk.Scrollbar(box, orient="horizontal", command=c.xview)
        c.configure(yscrollcommand=down.set, xscrollcommand=right.set)
        down.pack(side="right", fill="y")
        right.pack(side="bottom", fill="x")
        c.pack(side="left", fill="both", expand=True)
        c.bind("<ButtonPress-1>", lambda e: c.scan_mark(e.x, e.y))
        c.bind("<B1-Motion>", lambda e: c.scan_dragto(e.x, e.y, gain=1))
        c.bind("<MouseWheel>", lambda e: self.step(1 if e.delta > 0 else -1))
        c.bind("<Configure>", lambda _: self.fit and self.draw())
        for key, way in (("<plus>", 1), ("<KP_Add>", 1), ("<minus>", -1), ("<KP_Subtract>", -1)):
            self.bind(key, lambda e, w=way: None if isinstance(e.widget, tk.Entry) else self.step(w))
        self.bind("<Escape>", lambda _: self.destroy())

    def open_at(self, w: int, h: int, x: int | None = None) -> None:
        """Fenstergröße in Bildpunkten, aber nie größer als der Bildschirm."""
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        w, h = min(w, sw - 40), min(h, sh - 110)
        self.geometry(f"{w}x{h}+{max(0, sw - w - 30) if x is None else x}+20")

    def set_image(self, img) -> None:
        """img = Bild wie von cv2 (BGR), None = kein Bild."""
        self.img = img
        self.draw()

    def say(self, text: str) -> None:
        self.img = self.photo = None
        self.canvas.delete("all")
        self.canvas.configure(scrollregion=(0, 0, 1, 1))
        self.canvas.xview_moveto(0)
        self.canvas.yview_moveto(0)
        self.canvas.create_text(20, 20, anchor="nw", text=text, fill=TEXT, font=(FONT, 12))

    def fit_in(self) -> None:
        self.fit = True
        self.draw()

    def step(self, way: int) -> None:
        now, self.fit = self.percent, False
        self.percent = next((s for s in (STEPS if way > 0 else STEPS[::-1]) if (s - now) * way > 0.5), now)
        self.draw()

    def draw(self) -> None:
        if self.img is None:
            return
        import cv2  # erst hier, das Bedienfenster soll schnell starten
        h, w = self.img.shape[:2]
        c = self.canvas
        if self.fit and c.winfo_width() > 50:
            self.percent = max(10, 100 * min(c.winfo_width() / w, c.winfo_height() / h, 2))
        f, place = self.percent / 100, (c.xview()[0], c.yview()[0])
        img = self.img if abs(f - 1) < 0.005 else cv2.resize(self.img, None, fx=f, fy=f, interpolation=cv2.INTER_AREA if f < 1 else cv2.INTER_CUBIC)
        self.photo = tk.PhotoImage(master=self, data=cv2.imencode(".ppm", img)[1].tobytes())
        c.delete("all")
        c.create_image(max(0, (c.winfo_width() - img.shape[1]) // 2), max(0, (c.winfo_height() - img.shape[0]) // 2), anchor="nw", image=self.photo)
        c.configure(scrollregion=(0, 0, max(img.shape[1], c.winfo_width()), max(img.shape[0], c.winfo_height())))
        c.xview_moveto(place[0])
        c.yview_moveto(place[1])
        self.shown.config(text=f"{self.percent:.0f} %")
