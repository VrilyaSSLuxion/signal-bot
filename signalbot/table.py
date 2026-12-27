"""Tabelle mit waagerechten und senkrechten Linien, Farbe je Zelle, Sortieren per Klick und Rechtsklick-Menü."""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, ttk

CARD, HEAD, LINE, SELECT = "#1b2130", "#232b3d", "#36415a", "#2f4470"
GRID = "#4a587a"  # Linien der Tabellen
TEXT, DIM, GREEN, RED, BLUE = "#e8ecf4", "#8b96ab", "#22b573", "#e5484d", "#4c8dff"
FONT = "Segoe UI"


class Table(tk.Frame):
    """columns: [(Schlüssel, Titel, Breite, dehnbar)].

    Eine Zeile ist {"id": ..., "z": {Schlüssel: (Text, Farbe) oder (Text, Farbe, Sortierwert)}}, dazu wahlweise
    "titel": True (Zwischenüberschrift), "summe": True (bleibt unten) und "balken": {Schlüssel: (Long, Short)}.
    """

    def __init__(self, parent, columns, on_click=None, on_double=None, menu=None, sort=None, row_height=26, bold=()):
        super().__init__(parent, bg=GRID)
        self.columns, self.on_click, self.on_double, self.menu = list(columns), on_click, on_double, menu
        self.sort_by, self.sort_down = sort or (None, False)
        self.row_height, self.bold = row_height, set(bold)
        self.rows: list[dict] = []
        self.shown: list[dict] = []
        self.selected = None
        self.fonts = {b: tkfont.Font(family=FONT, size=10 if row_height > 24 else 9, weight="bold" if b else "normal") for b in (0, 1)}
        self.fits: dict[tuple, str] = {}
        self.head = tk.Canvas(self, height=row_height, bg=HEAD, highlightthickness=0, cursor="hand2")
        self.body = tk.Canvas(self, bg=CARD, highlightthickness=0, height=row_height)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.body.yview)
        self.body.configure(yscrollcommand=bar.set, yscrollincrement=row_height)
        bar.pack(side="right", fill="y")
        self.head.pack(fill="x", padx=1, pady=(1, 0))
        self.body.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        self.head.bind("<Button-1>", self._sort_click)
        self.body.bind("<Configure>", lambda _: self.draw())
        self.body.bind("<Button-1>", self._click)
        self.body.bind("<Double-Button-1>", self._double)
        self.body.bind("<Button-3>", self._right)
        self.body.bind("<MouseWheel>", self._wheel)

    # ---------- Inhalt ----------
    def set_rows(self, rows: list[dict]) -> None:
        if rows != self.rows:
            self.rows = rows
            self.draw()

    def selected_ids(self) -> list:
        return [self.selected] if any(r["id"] == self.selected for r in self.shown) else []

    def _ordered(self) -> list[dict]:
        if self.sort_by is None:
            return self.rows

        def value(r):
            cell = r["z"].get(self.sort_by, ("", TEXT))
            v = cell[2] if len(cell) > 2 else cell[0]
            empty = v is None or v in ("", "–")
            return empty, v
        rows = [r for r in self.rows if not r.get("titel") and not r.get("summe")]
        filled = [r for r in rows if not value(r)[0]]
        number = all(isinstance(value(r)[1], (int, float)) for r in filled)
        filled.sort(key=lambda r: value(r)[1] if number else str(value(r)[1]).lower(), reverse=self.sort_down)
        return filled + [r for r in rows if value(r)[0]] + [r for r in self.rows if r.get("summe")]  # Leeres nach unten

    # ---------- Zeichnen ----------
    def _edges(self) -> list[int]:
        width = max(self.body.winfo_width(), 50)
        spare, flex = width - sum(c[2] for c in self.columns), sum(c[3] for c in self.columns)
        edges = [0]
        for _, _, w, stretch in self.columns:
            edges.append(edges[-1] + w + (max(spare, 0) * stretch // flex if flex else 0))
        return edges

    def _fit(self, text: str, width: int, bold: bool) -> str:
        """Zu langen Text mit … kürzen."""
        key = (text, width, bold)
        if key not in self.fits:
            if len(self.fits) > 5000:
                self.fits.clear()
            f, t = self.fonts[bold], text
            if f.measure(t) > width:
                while t and f.measure(t + "…") > width:
                    t = t[:-1]
                t += "…"
            self.fits[key] = t
        return self.fits[key]

    def draw(self) -> None:
        h, edges, b = self.row_height, self._edges(), self.body
        self.shown, top = self._ordered(), b.yview()[0]
        total = max(len(self.shown) * h, 1)
        self.head.delete("all")
        for i, (key, title, _, _) in enumerate(self.columns):
            mark = (" ▼" if self.sort_down else " ▲") if key == self.sort_by else ""
            self.head.create_text(edges[i] + 8, h / 2, anchor="w", text=self._fit(title + mark, edges[i + 1] - edges[i] - 10, True),
                                  fill=TEXT if mark else DIM, font=self.fonts[1])
            self.head.create_line(edges[i + 1] - 1, 0, edges[i + 1] - 1, h, fill=GRID)
        self.head.create_line(0, h - 1, edges[-1], h - 1, fill=GRID)
        b.delete("all")
        b.configure(scrollregion=(0, 0, edges[-1], total))
        for n, r in enumerate(self.shown):
            y = n * h
            back = SELECT if r["id"] == self.selected and r["id"] is not None else HEAD if r.get("titel") or r.get("summe") else None
            if back:
                b.create_rectangle(0, y, edges[-1], y + h, fill=back, width=0)
            for i, (key, *_) in enumerate(self.columns):
                x0, x1 = edges[i], edges[i + 1]
                if key in r.get("balken", {}):
                    self._ratio(x0 + 6, y + 4, x1 - 7, y + h - 5, *r["balken"][key])
                elif cell := r["z"].get(key):
                    bold = key in self.bold or bool(r.get("titel")) or bool(r.get("summe"))
                    room = edges[-1] - x0 - 12 if r.get("titel") else x1 - x0 - 12
                    b.create_text(x0 + 8, y + h / 2, anchor="w", text=self._fit(str(cell[0]), room, bold), fill=cell[1],
                                  font=self.fonts[bold])
            b.create_line(0, y + h - 1, edges[-1], y + h - 1, fill=GRID)
        for x in edges[1:]:
            b.create_line(x - 1, 0, x - 1, len(self.shown) * h, fill=GRID)
        b.yview_moveto(top)

    def _ratio(self, x0, y0, x1, y1, up: int, down: int) -> None:
        b, y = self.body, (y0 + y1) / 2
        if not up + down:
            b.create_text(x0 + 2, y, anchor="w", text="gerade kein Signal", fill=DIM, font=self.fonts[0])
            return
        m = x0 + (x1 - x0) * up / (up + down)
        share = round(100 * up / (up + down))
        if up:
            b.create_rectangle(x0, y0, m, y1, fill=GREEN, width=0)
            b.create_text(x0 + 6, y, anchor="w", text=f"{share} % Long" if m - x0 > 80 else f"{share} %", fill="white", font=self.fonts[1])
        if down:
            b.create_rectangle(m, y0, x1, y1, fill=RED, width=0)
            b.create_text(x1 - 6, y, anchor="e", text=f"{100 - share} % Short" if x1 - m > 80 else f"{100 - share} %", fill="white",
                          font=self.fonts[1])

    # ---------- Maus ----------
    def _hit(self, e) -> tuple[dict | None, str | None]:
        n, edges = int(self.body.canvasy(e.y) // self.row_height), self._edges()
        col = next((c[0] for i, c in enumerate(self.columns) if edges[i] <= e.x < edges[i + 1]), None)
        row = self.shown[n] if 0 <= n < len(self.shown) and not self.shown[n].get("titel") else None
        return row, col

    def _sort_click(self, e) -> None:
        edges = self._edges()
        key = next((c[0] for i, c in enumerate(self.columns) if edges[i] <= e.x < edges[i + 1]), None)
        if key is None:
            return
        if key == self.sort_by and self.sort_down:  # dritter Klick: wieder die gewohnte Reihenfolge
            self.sort_by, self.sort_down = None, False
        elif key == self.sort_by:
            self.sort_down = True
        else:
            self.sort_by, self.sort_down = key, False
        self.draw()

    def _click(self, e) -> None:
        row, col = self._hit(e)
        if row:
            self.selected = row["id"]
            self.draw()
            if self.on_click:
                self.on_click(row["id"], col)

    def _double(self, e) -> None:
        row, _ = self._hit(e)
        if row and self.on_double:
            self.on_double(row["id"])

    def _right(self, e) -> None:
        row, _ = self._hit(e)
        if not row or not self.menu:
            return
        self.selected = row["id"]
        self.draw()
        m = tk.Menu(self, tearoff=0, bg=HEAD, fg=TEXT, activebackground=BLUE, activeforeground="white", font=(FONT, 10))
        for entry in self.menu(row["id"]):
            m.add_separator() if entry is None else m.add_command(label=entry[0], command=entry[1])
        m.tk_popup(e.x_root, e.y_root)

    def _wheel(self, e) -> str:
        if len(self.shown) * self.row_height > self.body.winfo_height():
            self.body.yview_scroll(-e.delta // 120, "units")
        return "break"
