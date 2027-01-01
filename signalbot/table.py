"""Tabelle mit Linien, Farbe je Zelle, Sortieren per Klick, Rechtsklick-Menü und Spalten, die sich mit der Maus ziehen lassen."""
from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont, ttk

from .common import WIDTHS_FILE, read_json, write_json
from .stil import BLUE, CARD, DIM, FONT, GOLD, GREEN, GRID, HEAD, LINE, REAL, RED, SELECT, TEXT

GRIP = 5        # so nah am Strich zwischen zwei Spalten lässt er sich ziehen
SMALLEST = 28   # schmaler wird keine Spalte


def tip_window(parent, text: str, x: int, y: int) -> tk.Toplevel:
    """Kleines Fenster mit dem ganzen Text neben der Maus."""
    t = tk.Toplevel(parent)
    t.overrideredirect(True)
    t.attributes("-topmost", True)
    tk.Label(t, text=text, bg=HEAD, fg=TEXT, font=(FONT, 10), padx=9, pady=5, wraplength=620, justify="left", highlightthickness=1, highlightbackground=GOLD).pack()
    t.update_idletasks()
    t.geometry(f"+{min(x + 12, t.winfo_screenwidth() - t.winfo_reqwidth() - 8)}+{min(y + 18, t.winfo_screenheight() - t.winfo_reqheight() - 50)}")
    return t


class Hint:
    """Zeigt zu einem oder mehreren Feldern den ganzen Text, solange die Maus darauf bleibt."""

    def __init__(self, widgets, text) -> None:
        self.text, self.job, self.win = text, None, None
        for w in widgets:
            w.bind("<Enter>", self._enter, add="+")
            w.bind("<Leave>", self._leave, add="+")

    def _enter(self, e) -> None:
        self._leave(e)
        self.job = e.widget.after(350, lambda: self._show(e))

    def _show(self, e) -> None:
        self.job = None
        if text := self.text():
            self.win = tip_window(e.widget, text, e.x_root, e.y_root)

    def _leave(self, e) -> None:
        if self.job:
            e.widget.after_cancel(self.job)
        if self.win is not None:
            self.win.destroy()
        self.job = self.win = None


class Table(tk.Frame):
    """columns: [(Schlüssel, Titel, Breite, dehnbar)].

    Eine Zeile ist {"id": ..., "z": {Schlüssel: (Text, Farbe) oder (Text, Farbe, Sortierwert)}}, dazu wahlweise
    "titel": True (Zwischenüberschrift), "echt": True (hervorgehoben mit goldenem Streifen), "summe": True (bleibt unten) und "balken": {Schlüssel: (Long, Short)}.

    Der Strich zwischen zwei Spalten im Kopf lässt sich ziehen, Doppelklick darauf passt die Spalte an den Text an.
    Mit name merkt sich das Programm die Breiten. Gekürzter Text erscheint ganz, wenn die Maus darauf bleibt.
    """

    def __init__(self, parent, columns, on_click=None, on_double=None, menu=None, sort=None, row_height=26, bold=(), name=""):
        super().__init__(parent, bg=GRID)
        self.columns, self.on_click, self.on_double, self.menu = list(columns), on_click, on_double, menu
        self.sort_by, self.sort_down = sort or (None, False)
        self.row_height, self.bold = row_height, set(bold)
        self.rows: list[dict] = []
        self.shown: list[dict] = []
        self.selected = None
        self.fonts = {b: tkfont.Font(family=FONT, size=10 if row_height > 24 else 9, weight="bold" if b else "normal") for b in (0, 1)}
        self.fits: dict[tuple, str] = {}
        self.name, self.drag = name, None  # drag = (Spalte, Mausposition, Breite am Anfang)
        saved = read_json(WIDTHS_FILE, {}).get(name, {}) if name else {}
        keys = [c[0] for c in self.columns]
        self.widths: dict[str, int] = {k: max(SMALLEST, int(saved.get(k, next(c[2] for c in self.columns if c[0] == k)))) for k in keys} if set(saved) & set(keys) else {}  # leer = von selbst
        self.tip, self.tip_cell, self.tip_job = None, None, None
        self.head = tk.Canvas(self, height=row_height, bg=HEAD, highlightthickness=0, cursor="hand2")
        self.body = tk.Canvas(self, bg=CARD, highlightthickness=0, height=row_height)
        bar = ttk.Scrollbar(self, orient="vertical", command=self.body.yview)
        self.body.configure(yscrollcommand=bar.set, yscrollincrement=row_height)
        bar.pack(side="right", fill="y")
        self.head.pack(fill="x", padx=1, pady=(1, 0))
        self.body.pack(fill="both", expand=True, padx=1, pady=(0, 1))
        self.side = ttk.Scrollbar(self, orient="horizontal", command=self._sideways)
        self.body.configure(xscrollcommand=self._side_moved)
        self.head.bind("<Button-1>", self._head_press)
        self.head.bind("<B1-Motion>", self._head_drag)
        self.head.bind("<ButtonRelease-1>", self._head_release)
        self.head.bind("<Double-Button-1>", self._head_double)
        self.head.bind("<Button-3>", self._head_menu)
        self.head.bind("<Motion>", self._head_hover)
        self.head.bind("<Leave>", lambda _: self._hide_tip())
        self.body.bind("<Motion>", self._hover)
        self.body.bind("<Leave>", lambda _: self._hide_tip())
        self.body.bind("<Shift-MouseWheel>", lambda e: (self.body.xview_scroll(-e.delta // 120, "units"), "break")[1])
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
        if self.widths:  # selbst gezogen: genau diese Breiten, die letzte Spalte füllt den Rest
            for key, *_ in self.columns:
                edges.append(edges[-1] + self.widths[key])
            if self.drag is None:
                edges[-1] = max(edges[-1], width)
            return edges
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
        self.head.configure(scrollregion=(0, 0, edges[-1], h))
        wide = edges[-1] > max(b.winfo_width(), 50)
        if wide and not self.side.winfo_manager():
            self.side.pack(side="bottom", fill="x", before=self.head)
        elif not wide and self.side.winfo_manager():
            self.side.pack_forget()
        for n, r in enumerate(self.shown):
            y = n * h
            back = SELECT if r["id"] == self.selected and r["id"] is not None else HEAD if r.get("titel") or r.get("summe") else REAL if r.get("echt") else None
            if back:
                b.create_rectangle(0, y, edges[-1], y + h, fill=back, width=0)
            if r.get("echt"):
                b.create_rectangle(0, y, 4, y + h - 1, fill=GOLD, width=0)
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
        n, edges, x = int(self.body.canvasy(e.y) // self.row_height), self._edges(), self.body.canvasx(e.x)
        col = next((c[0] for i, c in enumerate(self.columns) if edges[i] <= x < edges[i + 1]), None)
        row = self.shown[n] if 0 <= n < len(self.shown) and not self.shown[n].get("titel") else None
        return row, col

    # ---------- Spalten ziehen ----------
    def _sideways(self, *args) -> None:
        self.body.xview(*args)

    def _side_moved(self, first, last) -> None:
        self.side.set(first, last)
        self.head.xview_moveto(first)

    def _grip(self, e) -> int | None:
        """Nummer der Spalte, deren rechter Strich unter der Maus liegt."""
        x = self.head.canvasx(e.x)
        return next((i for i, edge in enumerate(self._edges()[1:]) if abs(x - edge) <= GRIP), None)

    def _freeze(self) -> None:
        """Alle Breiten so festhalten, wie sie gerade zu sehen sind, sonst würden sich beim Ziehen andere Striche mitbewegen."""
        edges = self._edges()
        self.widths = {c[0]: edges[i + 1] - edges[i] for i, c in enumerate(self.columns)}

    def _save_widths(self) -> None:
        if self.name:
            stored = read_json(WIDTHS_FILE, {})
            stored.pop(self.name, None)
            write_json(WIDTHS_FILE, stored | ({self.name: self.widths} if self.widths else {}))

    def _head_press(self, e) -> None:
        i = self._grip(e)
        if i is None:
            self._sort_click(e)
            return
        self._freeze()
        self.drag = (self.columns[i][0], self.head.canvasx(e.x), self.widths[self.columns[i][0]])

    def _head_drag(self, e) -> None:
        if self.drag:
            key, start, width = self.drag
            self.widths[key] = max(SMALLEST, int(width + self.head.canvasx(e.x) - start))
            self.draw()

    def _head_release(self, _) -> None:
        if self.drag:
            self.drag = None
            self._save_widths()
            self.draw()

    def _head_double(self, e) -> None:
        """Doppelklick auf den Strich: so breit wie der längste Wert in der Spalte. Der Titel darf dabei gekürzt werden."""
        i = self._grip(e)
        if i is None:
            self._sort_click(e)  # schneller zweiter Klick auf den Titel: weiter sortieren
            return
        key, title = self.columns[i][0], self.columns[i][1]
        self._freeze()
        texts = [(str(r["z"][key][0]), key in self.bold or bool(r.get("summe"))) for r in self.rows if not r.get("titel") and r["z"].get(key)]
        self.widths[key] = min(900, max([SMALLEST] + [self.fonts[b].measure(t) + 20 for t, b in texts])) if texts else self.fonts[1].measure(title + " ▼") + 18
        self.drag = None
        self._save_widths()
        self.draw()

    def reset_widths(self) -> None:
        self.widths = {}
        self._save_widths()
        self.draw()

    def _head_menu(self, e) -> None:
        m = tk.Menu(self, tearoff=0, bg=HEAD, fg=TEXT, activebackground=BLUE, activeforeground="black", font=(FONT, 10))
        m.add_command(label="Spalten zurücksetzen", command=self.reset_widths)
        m.tk_popup(e.x_root, e.y_root)

    # ---------- Ganzer Text unter der Maus ----------
    def _head_hover(self, e) -> None:
        grip = self._grip(e) is not None
        self.head.config(cursor="sb_h_double_arrow" if grip else "hand2")
        edges, x = self._edges(), self.head.canvasx(e.x)
        i = next((i for i in range(len(self.columns)) if edges[i] <= x < edges[i + 1]), None)
        cell = None if grip or i is None else ("kopf", self.columns[i][0])
        if cell == self.tip_cell:
            return
        self._hide_tip()
        if cell and self._fit(title := self.columns[i][1], edges[i + 1] - edges[i] - 10, True) != title:
            self.tip_cell = cell
            self.tip_job = self.after(350, lambda: self._show_tip(title, e.x_root, e.y_root))

    def _hover(self, e) -> None:
        row, col = self._hit(e)
        cell = (row["id"], col) if row and col else None
        if cell == self.tip_cell:
            return
        self._hide_tip()
        if cell is None or col in row.get("balken", {}) or not (value := row["z"].get(col)):
            return
        text, edges, i = str(value[0]), self._edges(), [c[0] for c in self.columns].index(col)
        if self._fit(text, edges[i + 1] - edges[i] - 12, col in self.bold or bool(row.get("summe"))) == text:
            return
        self.tip_cell = cell
        self.tip_job = self.after(350, lambda: self._show_tip(text, e.x_root, e.y_root))

    def _show_tip(self, text: str, x: int, y: int) -> None:
        self.tip_job, self.tip = None, tip_window(self, text, x, y)

    def _hide_tip(self) -> None:
        if self.tip_job:
            self.after_cancel(self.tip_job)
        if self.tip is not None:
            self.tip.destroy()
        self.tip = self.tip_job = self.tip_cell = None

    def _sort_click(self, e) -> None:
        edges, x = self._edges(), self.head.canvasx(e.x)
        key = next((c[0] for i, c in enumerate(self.columns) if edges[i] <= x < edges[i + 1]), None)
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
