"""Einführung ins Programm: Rundgang mit hellem Feld und Sprechblase, Einrichtung mit Auswahlkarten, Hilfe zum Nachschlagen."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from PIL import ImageTk

from .bild import button
from .common import STATE_DIR, read_json, write_json
from .levels import DEFAULTS, LIMITS, coin
from .stil import BG, CARD, DIM, EDGE, FONT, GOLD, GREEN, HEAD, LINE, RED, TEXT, paint
from .themen import BY_KEY, TOPICS, Topic, canvas, page
from .vorschau import draw, market

SEEN_FILE = STATE_DIR / "einfuehrung.json"   # damit die Begrüßung nur einmal kommt
HOLE = "#010203"                             # diese Farbe ist im Schleier durchsichtig, der Klick geht durch
WIDE, TALL = 1040, 640                       # Fenster der Einrichtung
FRACTIONS = ("risiko_usd", "risiko", "crv", "atr.sl", "atr.tp", "prozent.sl", "prozent.tp")  # hier sind Kommazahlen erlaubt


class Guide:
    """Hängt am Bedienfenster p. Es läuft immer höchstens eines: Rundgang, Einrichtung oder Hilfe."""

    def __init__(self, p):
        self.p, self.root = p, p.root
        self.win: tk.Toplevel | None = None          # Hilfe, Einrichtung oder Begrüßung
        self.shade: tk.Toplevel | None = None
        self.bubble: tk.Toplevel | None = None
        self.steps: list[Topic] = []
        self.i, self.job, self.last, self.spot = 0, None, None, (0, 0)
        self.after_tour = None
        self.root.bind("<Configure>", lambda e: e.widget is self.root and self.place(), add="+")
        self.root.bind("<Unmap>", lambda e: e.widget is self.root and self._hide(True), add="+")
        self.root.bind("<Map>", lambda e: e.widget is self.root and self._hide(False), add="+")

    # ---------- Fenster ----------
    def _window(self, title: str, w: int, h: int) -> tk.Toplevel:
        if self.win is not None and self.win.winfo_exists():
            self.win.destroy()
        self.win = win = tk.Toplevel(self.root, bg=BG)
        win.title(title)
        h = min(h, win.winfo_screenheight() - 120)
        x = self.root.winfo_rootx() + max(0, (self.root.winfo_width() - w) // 2)
        win.geometry(f"{w}x{h}+{x}+{max(10, self.root.winfo_rooty() + 40)}")
        win.transient(self.root)
        win.bind("<Escape>", lambda _: win.destroy())
        return win

    def first_start(self) -> None:
        if not read_json(SEEN_FILE, {}).get("gesehen"):
            write_json(SEEN_FILE, {"gesehen": True})
            self.welcome()

    def welcome(self) -> None:
        w = self._window("Willkommen", 700, 400)
        tk.Label(w, text="Willkommen beim Signal-Bot", bg=BG, fg=GOLD, font=(FONT, 20, "bold")).pack(anchor="w", padx=26, pady=(22, 6))
        tk.Label(w, bg=BG, fg=TEXT, font=(FONT, 11), justify="left", wraplength=640, text=(
            "Der Bot liest Handelssignale aus YouTube-Livestreams und handelt sie auf einem Demo-Konto. Ich zeige dir, was die Funktionen bewirken.")).pack(anchor="w", padx=26)
        box = tk.Frame(w, bg=BG)
        box.pack(fill="both", expand=True, padx=20, pady=14)
        short = sum(t.short for t in TOPICS)
        for title, under, cmd in (("Einrichtung mit Bildern", "Frage für Frage einstellen, wie du es haben willst. Zu jeder Auswahl siehst du ein Vorschaubild.", self.setup),
                                  ("Kurzer Rundgang", f"Das Wichtigste in {short} Schritten", lambda: self.tour(short=True)),
                                  ("Ganzer Rundgang", f"Jede Funktion, {len(TOPICS)} Schritte", self.tour)):
            self._card(box, title, under, False, cmd).pack(fill="x", pady=4, padx=6)
        button(w, "Später", w.destroy).pack(side="right", padx=26, pady=(0, 16))
        tk.Label(w, text="Das alles findest du jederzeit oben beim Fragezeichen.", bg=BG, fg=DIM, font=(FONT, 9)).pack(side="left", padx=26, pady=(0, 16))

    @staticmethod
    def _card(parent, title: str, under: str, on: bool, cmd) -> tk.Frame:
        """Auswahlkarte, die ganze Fläche ist anklickbar."""
        f = tk.Frame(parent, bg=HEAD if on else CARD, highlightthickness=2, highlightbackground=GOLD if on else EDGE, padx=14, pady=7, cursor="hand2")
        a = tk.Label(f, text=("✔  " if on else "") + title, bg=f["bg"], fg=GOLD if on else TEXT, font=(FONT, 11, "bold"), anchor="w")
        a.pack(fill="x")
        parts = [f, a]
        if under:
            b = tk.Label(f, text=under, bg=f["bg"], fg=TEXT if on else DIM, font=(FONT, 9), anchor="w", justify="left", wraplength=620)
            b.pack(fill="x")
            parts.append(b)
        for x in parts:
            x.bind("<Button-1>", lambda _: f.after_idle(cmd))
        return f

    # ---------- Hilfe zum Nachschlagen ----------
    def help(self, key: str = "") -> None:
        self.end()
        w = self._window("Hilfe", 1020, 720)
        top = tk.Frame(w, bg=BG)
        top.pack(fill="x", padx=16, pady=(14, 8))
        tk.Label(top, text="Was macht was?", bg=BG, fg=GOLD, font=(FONT, 16, "bold")).pack(side="left")
        for title, cmd in (("Einrichtung", self.setup), ("Ganzer Rundgang", self.tour), ("Kurzer Rundgang", lambda: self.tour(short=True))):
            button(top, title, cmd).pack(side="right", padx=(8, 0))
        body = tk.Frame(w, bg=BG)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        left = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=EDGE, width=350)
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        line = tk.Frame(left, bg=CARD)
        line.pack(fill="x", padx=10, pady=8)
        tk.Label(line, text="Suchen", bg=CARD, fg=DIM, font=(FONT, 9)).pack(side="left")
        self.search = tk.Entry(line, bg=LINE, fg=TEXT, insertbackground=TEXT, relief="flat", font=(FONT, 10))
        self.search.pack(side="left", fill="x", expand=True, padx=(8, 0), ipady=3)
        self.search.bind("<KeyRelease>", lambda _: self._fill_list())
        self.list = t = ttk.Treeview(left, show="tree", selectmode="browse")
        bar = ttk.Scrollbar(left, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=bar.set)
        t.column("#0", width=300)
        t.tag_configure("kopf", foreground=GOLD, font=(FONT, 9, "bold"))
        bar.pack(side="right", fill="y")
        t.pack(fill="both", expand=True, padx=(6, 0), pady=(0, 6))
        t.bind("<<TreeviewSelect>>", lambda _: t.selection() and t.selection()[0] in BY_KEY and self._explain(BY_KEY[t.selection()[0]]))
        self.right = tk.Frame(body, bg=CARD, highlightthickness=1, highlightbackground=EDGE, padx=20, pady=14)
        self.right.pack(side="left", fill="both", expand=True, padx=(12, 0))
        self._fill_list(key or "weiter")

    def _fill_list(self, key: str = "") -> None:
        t, word = self.list, self.search.get().strip().lower()
        t.delete(*t.get_children())
        for x in sorted(TOPICS, key=lambda x: [y.group for y in TOPICS].index(x.group)):
            if word and word not in f"{x.title} {x.text} {x.group}".lower():
                continue
            if not t.exists("g" + x.group):
                t.insert("", "end", iid="g" + x.group, text=x.group, open=True, tags=("kopf",))
            t.insert("g" + x.group, "end", iid=x.key, text=x.title)
        if key and t.exists(key):
            t.selection_set(key)
            t.see("g" + BY_KEY[key].group)
            t.see(key)

    def _explain(self, x: Topic) -> None:
        for c in self.right.winfo_children():
            c.destroy()
        self._content(self.right, x, 560)
        button(self.right, "Zeig mir, wo das ist", lambda: self.tour([x], after=lambda: self.help(x.key))).pack(anchor="w", pady=(14, 0))

    def _content(self, parent, x: Topic, wide: int) -> tk.Label | None:
        """Überschrift, Text, Zeichnung und was gerade eingestellt ist. Gibt die Zeile mit der Einstellung zurück."""
        back = parent["bg"]
        tk.Label(parent, text=x.title, bg=back, fg=GOLD, font=(FONT, 14, "bold"), anchor="w", justify="left", wraplength=wide).pack(fill="x")
        tk.Label(parent, text=x.text, bg=back, fg=TEXT, font=(FONT, 10), anchor="w", justify="left", wraplength=wide).pack(fill="x", pady=(6, 0))
        if x.art:
            c = canvas(parent, back)
            c.pack(anchor="w", pady=(10, 0))
            x.art(c, self.p)
        if not x.now:
            return None
        now = tk.Label(parent, text=self._now(x), bg=back, fg=GREEN, font=(FONT, 10, "bold"), anchor="w", justify="left", wraplength=wide)
        now.pack(fill="x", pady=(10, 0))
        return now

    def _now(self, x: Topic) -> str:
        return f"Jetzt eingestellt: {x.now(self.p)}"

    # ---------- Rundgang ----------
    def tour(self, steps: list[Topic] | None = None, short: bool = False, after=None) -> None:
        self.end()
        if self.win is not None and self.win.winfo_exists():
            self.win.destroy()
        p = self.p
        self.steps, self.i, self.after_tour = steps or [t for t in TOPICS if t.short or not short], 0, after
        # danach soll das Fenster aussehen wie vorher
        self.before = (set(p.folded), p.before_big, p.tabs.select(), p.trade_tabs.select())
        self.shade = s = tk.Toplevel(self.root, bg="black")
        s.withdraw()
        s.title("Rundgang")  # sonst heißt es wie das Bedienfenster, und ein zweiter Start holt das falsche nach vorn
        s.overrideredirect(True)
        s.transient(self.root)
        s.attributes("-alpha", 0.66)
        s.attributes("-transparentcolor", HOLE)
        self.veil = tk.Canvas(s, bg="black", highlightthickness=0)
        self.veil.pack(fill="both", expand=True)
        self.bubble = b = tk.Toplevel(self.root, bg=GOLD)
        b.title("Rundgang")
        b.withdraw()  # erst zeigen, wenn der Platz feststeht, sonst blitzt sie oben links auf
        b.overrideredirect(True)
        b.transient(self.root)
        for key, cmd in (("<Escape>", self.end), ("<Right>", lambda: self.go(1)), ("<Return>", lambda: self.go(1)), ("<Left>", lambda: self.go(-1))):
            b.bind(key, lambda _, c=cmd: c())
        self.show()

    def go(self, way: int) -> None:
        if not self.steps:
            return
        if self.i + way >= len(self.steps):
            self.end()
        elif self.i + way >= 0:
            self.i += way
            self.show()

    def end(self) -> None:
        if self.shade is None:
            return
        if self.job:
            self.root.after_cancel(self.job)
        for w in (self.shade, self.bubble):
            w.destroy()
        self.shade = self.bubble = self.job = self.last = None
        self.steps = []
        p, (folded, big, tab, trade) = self.p, self.before
        for k in p.sections:
            p.fold(k, k in folded, store=False)
        if big is not None:  # „groß“ war an
            p.area.rowconfigure(p.sections["einstellungen"]["zeile"], weight=int("einstellungen" not in folded))
        p.tabs.select(tab)
        p.trade_tabs.select(trade)
        after, self.after_tour = self.after_tour, None
        if after:
            after()

    def _open_place(self, x: Topic) -> None:
        """Den Bereich und den Reiter aufmachen, um den es geht."""
        p, shut = self.p, {"einstellungen"}
        if x.tab and x.tab not in p.sections:
            book, side = page(p, x.tab)
            book.select(side)
            if book is p.tabs:
                shut = {"maerkte"}
        for k in p.sections:
            if (k in p.folded) != (k in shut):
                p.fold(k, k in shut, store=False)

    def show(self) -> None:
        x, n, b = self.steps[self.i], len(self.steps), self.bubble
        self._open_place(x)
        for c in b.winfo_children():
            c.destroy()
        f = tk.Frame(b, bg=CARD, padx=18, pady=12)
        f.pack(padx=2, pady=2)
        if n > 1:
            tk.Label(f, text=f"Schritt {self.i + 1} von {n}", bg=CARD, fg=DIM, font=(FONT, 9)).pack(anchor="w")
            bar = tk.Canvas(f, width=470, height=5, bg=LINE, highlightthickness=0)
            bar.pack(anchor="w", pady=(3, 8))
            bar.create_rectangle(0, 0, 470 * (self.i + 1) / n, 5, fill=GOLD, outline="")
        self.now = self._content(f, x, 470)
        row = tk.Frame(f, bg=CARD)
        row.pack(fill="x", pady=(14, 0))
        last = self.i == n - 1
        button(row, ("Zurück zur Hilfe" if self.after_tour else "Fertig") if last else "Weiter  →", lambda: self.go(1), GOLD).pack(side="right")
        if self.i:
            button(row, "←  Zurück", lambda: self.go(-1)).pack(side="right", padx=8)
        if not last:
            stop = tk.Label(row, text="Rundgang beenden", bg=CARD, fg=DIM, font=(FONT, 9, "underline"), cursor="hand2")
            stop.pack(side="left")
            stop.bind("<Button-1>", lambda _: b.after_idle(self.end))
        self.last = None
        self.root.update_idletasks()
        self.place()
        if b.state() == "withdrawn":
            self.shade.deiconify()
            b.deiconify()
            self.root.update_idletasks()
            self.place()
        b.lift()
        b.focus_force()
        if self.job:
            self.root.after_cancel(self.job)
        self.job = self.root.after(60, self._follow)

    def _follow(self) -> None:
        """Die Einstellung kann man im hellen Feld gleich ändern, und Tabellen wachsen: beides nachziehen."""
        if self.shade is None:
            return
        if self.now is not None and self.now["text"] != (text := self._now(self.steps[self.i])):
            self.now.config(text=text)
        self.place()
        self.job = self.root.after(400, self._follow)

    def target(self) -> tuple[int, int, int, int] | None:
        """Das helle Feld auf dem Bildschirm: links, oben, rechts, unten."""
        x = self.steps[self.i]
        boxes = [(w.winfo_rootx(), w.winfo_rooty(), w.winfo_rootx() + w.winfo_width(), w.winfo_rooty() + w.winfo_height())
                 for w in (x.find(self.p) if x.find else []) if w.winfo_ismapped() and w.winfo_width() > 1]
        if not boxes:
            return None
        return min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes)

    def _sits(self, x0: int, y0: int, w: int) -> bool:
        s, b = self.shade, self.bubble
        return (s.winfo_rootx(), s.winfo_rooty(), s.winfo_width()) == (x0, y0, w) and (b.winfo_rootx(), b.winfo_rooty()) == self.spot

    def place(self) -> None:
        if self.shade is None or self.root.state() == "iconic":
            return
        r, b = self.root, self.bubble
        x0, y0, w, h = r.winfo_rootx(), r.winfo_rooty(), r.winfo_width(), r.winfo_height()
        b.update_idletasks()
        bw, bh, hit = b.winfo_reqwidth(), b.winfo_reqheight(), self.target()
        if (now := (x0, y0, w, h, bw, bh, hit)) == self.last and self._sits(x0, y0, w):
            return  # Windows verwirft die Lage manchmal, solange ein Fenster noch aufgeht. Deshalb zählt, wo beide wirklich sind
        self.last = now
        self.shade.geometry(f"{w}x{h}+{x0}+{y0}")
        self.veil.delete("all")
        gap = 14
        if hit is None:
            bx, by = x0 + (w - bw) // 2, y0 + (h - bh) // 2
        else:
            left, top, right, low = hit
            left, top, right, low = max(left - 5, x0 + 2), max(top - 5, y0 + 2), min(right + 5, x0 + w - 2), min(low + 5, y0 + h - 2)
            self.veil.create_rectangle(left - x0, top - y0, right - x0, low - y0, fill=HOLE, outline=GOLD, width=3)
            mid = (left + right - bw) // 2
            if low + gap + bh <= y0 + h:
                bx, by = mid, low + gap
            elif top - gap - bh >= y0:
                bx, by = mid, top - gap - bh
            elif right + gap + bw <= x0 + w:
                bx, by = right + gap, (top + low - bh) // 2
            elif left - gap - bw >= x0:
                bx, by = left - gap - bw, (top + low - bh) // 2
            else:  # kein Platz daneben: in die Ecke, in der am wenigsten steht
                bx, by = right - bw - 30, low - bh - 20
        bx = max(x0 + 8, min(bx, x0 + w - bw - 8))
        by = max(y0 + 8, min(by, y0 + h - bh - 8))
        self.spot = bx, by
        b.geometry(f"{bw}x{bh}+{bx}+{by}")

    def _hide(self, gone: bool) -> None:
        for w in (self.shade, self.bubble):
            if w is not None:
                w.withdraw() if gone else w.deiconify()
        if not gone:
            self.last = None
            self.place()

    # ---------- Einrichtung ----------
    def setup(self) -> None:
        """Fragt die wichtigsten Einstellungen ab, zu jeder Auswahl ein Bild. Gespeichert wird erst am Ende mit „Übernehmen“."""
        from . import panel as P  # erst hier, panel lädt dieses Modul
        self.end()
        p = self.p

        def turn(d):
            return {v: k for k, v in d.items()}
        yes_no = {True: "ja", False: "nein"}
        self.names = {"min_streams": turn(P.TRIGGERS), "limit": turn(P.LATE), "vorher": turn(P.BEFORE), "sl_tp": turn(P.MODES), "tp_regel": turn(P.TP_RULES), "tp_teile": turn(P.TP_PARTS),
                      "groesse": turn(P.SIZES), "mehrfach": yes_no, "ausgleich": yes_no, "ea_handeln": yes_no, "kerzen": yes_no, "melden": yes_no, "martingale": {True: "an", False: "aus"}}
        self.old = {"min_streams": P.TRIGGERS[p.trigger.get()], "limit": P.LATE[p.limit.get()], "vorher": P.BEFORE[p.before_entry.get()], "sl_tp": P.MODES[p.mode.get()],
                    "tp_regel": P.TP_RULES[p.tp_rule.get()], "tp_teile": P.TP_PARTS[p.parts.get()], "groesse": P.SIZES[p.size.get()],
                    "symbole": tuple(k for k, v in p.markets.items() if v.get()),
                    **{k: var.get() for k, var in self._switches().items()},
                    **{k: p.entries[k].get() for k in ("markt_bis", "limit_min", "risiko_usd", "risiko", "max_trades", "crv", "atr.sl", "atr.tp", "prozent.sl", "prozent.tp")}}
        self.new = dict(self.old)
        self._window("Einrichtung", WIDE, TALL)
        self._page(0)

    def _switches(self) -> dict[str, tk.BooleanVar]:
        p = self.p
        return {"mehrfach": p.multi, "martingale": p.mart, "melden": p.alert, "ausgleich": p.adjust, "ea_handeln": p.ea_trade, "kerzen": p.candles}

    # (Schlüssel, Frage, Erklärung, ((Wert, Name, Text), ...), ((Zahlenfeld, davor, dahinter, nur bei diesen Werten), ...))
    QUESTIONS = (
        ("symbole", "Welche Märkte soll der Bot handeln?", "Klick an, was er lesen und handeln soll. Gold und Silber sind am Wochenende geschlossen.", (), ()),
        ("min_streams", "Wann soll ein Signal zählen?", "Mehrere Streams vom selben Betreiber zählen nur einmal.", (
            (1, "Jeder Stream einzeln", "Jedes neue Signal wird ein Trade. Viele Trades."),
            (2, "Mindestens 2 Streams einig", "Zwei Betreiber müssen kurz nacheinander dieselbe Richtung melden."),
            (3, "Mindestens 3 Streams einig", "Noch strenger, noch weniger Trades. Bis 6 geht es in den Einstellungen.")), ()),
        ("limit", "Einstieg: Der Kurs ist schon weiter als im Stream. Und jetzt?", "Bis der Bot ein Signal liest, ist der Kurs oft schon am Einstieg vorbei. Die Bilder zeigen einen Kauf, bei Short ist alles gespiegelt.", (
            ("limit", "Limit-Order am Einstieg", "Warten, bis der Kurs zurückkommt. Guter Preis, aber mancher Trade kommt nie zustande."),
            ("markt", "Sofort zum Marktpreis", "Gleich einsteigen. Immer dabei, aber teurer als im Stream."),
            ("nah", "Nah dran: Markt, sonst Limit", "Sofort, solange der Kurs noch nah am Einstieg ist. Sonst warten.")),
         (("markt_bis", "Grenze für „nah dran“", "% des Weges bis Take-Profit 1", ("nah",)), ("limit_min", "Eine wartende Order bleibt", "Minuten liegen", ("limit", "nah")))),
        ("vorher", "Einstieg: Der Kurs ist noch nicht am Einstieg. Und jetzt?", "Der Stream will zum Beispiel erst kaufen, wenn der Kurs höher steht als jetzt.", (
            ("markt", "Sofort zum Marktpreis", "Gleich einsteigen, günstiger als im Stream. Der Kurs kann aber auch noch in die falsche Richtung laufen."),
            ("stop", "Stop-Order am Einstieg", "Warten, bis der Kurs den Einstieg wirklich erreicht. Läuft er vorher zum Stop-Loss, gibt es keinen Trade.")),
         (("limit_min", "Eine wartende Order bleibt", "Minuten liegen", ("stop",)),)),
        ("ausgleich", "Der Stream zeigt andere Kurse als dein Broker. Anpassen?", "Viele Streams zeigen Binance oder eine andere Börse. Den Unterschied misst der Bot am Kurs und an den Kerzen im Bild, der Name der Börse ist egal.", (
            (True, "Ja, an meinen Broker anpassen", "Einstieg, Stop-Loss und Take-Profit wandern um den gemessenen Unterschied mit."),
            (False, "Nein, genau wie im Stream", "Die Zahlen bleiben, wie sie sind, auch wenn dein Broker etwas höher oder tiefer steht.")), ()),
        ("sl_tp", "Wo sollen Stop-Loss und Take-Profit liegen?", "", (
            ("stream", "Genau vom Stream, sonst Bot", "Die Zahlen aus dem Stream. Fehlen sie, rechnet der Bot selbst."),
            ("bot", "Bot lernt selbst (ATR)", "Abstand nach der üblichen Kerzengröße. Der Bot probiert auf Papier aus, was besser läuft."),
            ("atr", "Meine ATR-Werte", "Deine eigenen Abstände, gemessen in Kerzengrößen."),
            ("prozent", "Meine Prozent-Werte", "Fester Abstand in Prozent vom Kurs.")),
         (("atr.sl", "Stop-Loss", "x Kerzengröße", ("atr",)), ("atr.tp", "Take-Profit", "x Kerzengröße", ("atr",)),
          ("prozent.sl", "Stop-Loss", "% vom Kurs", ("prozent",)), ("prozent.tp", "Take-Profit", "% vom Kurs", ("prozent",)))),
        ("tp_regel", "Wie weit soll das Ziel mindestens weg sein?", "Chance-Risiko 1 : 1,5 heißt: Das Ziel ist anderthalbmal so weit weg wie der Stop-Loss.", (
            ("stream", "So lassen", "Das Ziel bleibt dort, wo es nach der letzten Frage liegt."),
            ("fest", "Immer genau dieses Verhältnis", "Der Bot setzt das Ziel selbst, das Ziel vom Stream zählt nicht."),
            ("mindestens", "Mindestens dieses Verhältnis", "Nur wenn das Ziel zu nah ist, schiebt der Bot es weiter weg.")),
         (("crv", "Chance-Risiko  1 :", "so viel mal so weit weg wie der Stop-Loss", ("fest", "mindestens")),)),
        ("tp_teile", "Der Stream nennt mehrere Ziele. Wie aufteilen?", "An jedem Ziel wird ein Teil mit Gewinn geschlossen.", (
            ("drittel", "Je ein Drittel", "Gleichmäßig auf alle drei Ziele."),
            ("70", "70 %, 15 %, 15 %", "Das meiste schon beim ersten Ziel."),
            ("50", "50 %, 30 %, 20 %", "Die Hälfte beim ersten Ziel."),
            ("tp1", "Alles bei TP1", "Der ganze Trade endet beim ersten Ziel.")), ()),
        ("groesse", "Wie groß soll ein Trade sein?", "Gemeint ist, was ein Trade kostet, wenn er den Stop-Loss trifft. Bei schnellen Sprüngen kann es mehr werden.", (
            ("usd", "Festes Risiko in USD", "Jeder Trade riskiert denselben Betrag."),
            ("risiko", "Risiko in % vom Konto", "Der Betrag wächst und schrumpft mit dem Konto."),
            ("lot", "Feste Lotgröße", "Deine Werte aus „Märkte und Lot“. Der Verlust ist jedes Mal verschieden.")),
         (("risiko_usd", "Festes Risiko", "USD je Trade", ("usd",)), ("risiko", "Risiko", "% vom Konto je Trade", ("risiko",)), ("max_trades", "Höchstens", "Trades zugleich", ()))),
        ("mehrfach", "Neues Signal, aber vom selben Stream läuft schon ein Trade?", "", (
            (True, "Auch handeln", "Beide Trades laufen nebeneinander. Das Risiko verdoppelt sich dann."),
            (False, "Auslassen", "Je Stream und Markt immer nur ein Trade.")), ()),
        ("martingale", "Nach einem Verlust größer weitermachen (Martingale)?",
         "Vorsicht: Das bringt viele kleine Gewinne, aber eine Pechsträhne wird sehr teuer. Faktor und Grenzen stehen in den Einstellungen.", (
             (False, "Nein, immer gleich groß", "Jeder Trade hat die normale Größe."),
             (True, "Ja, nach Verlust größer", "Der nächste Trade dieses Streams wird größer, nach einem Gewinn wieder normal.")), ()),
        ("ea_handeln", "Trades von fremden Trading-Bots mithandeln?", "Manche Streams zeigen keinen Indikator, sondern die Trades eines fremden Trading-Bots.", (
            (True, "Ja, mithandeln", "Ihre Trades kommen auch auf dein Demo-Konto."),
            (False, "Nein, nur auf Papier", "Der Bot rechnet nur mit, damit du siehst, ob es sich lohnt.")), ()),
        ("kerzen", "Woran soll der Bot erkennen, dass ein Stream wirklich live ist?", "Manche Streams zeigen alte Aufzeichnungen. Die sollen nicht gehandelt werden.", (
            (True, "Kerzen, Uhr und Kurs", "Zuerst vergleicht er das Kerzenmuster mit den echten Kerzen. Geht das nicht, zählen Uhr und Kurs."),
            (False, "Nur Uhr und Kurs", "So wie früher. Streams ohne Uhr und ohne Kurs im Bild gelten dann als unsicher.")), ()),
        ("melden", "Bei jedem neuen Signal ein kleines Fenster zeigen?", "", (
            (True, "Ja", "Es kommt rechts unten, mit Knöpfen für das Bild und für YouTube."),
            (False, "Nein", "Nachlesen kannst du alles oben unter „Meldungen“.")), ()),
    )

    def _page(self, i: int) -> None:
        w, n = self.win, len(self.QUESTIONS) + 1
        for c in w.winfo_children():
            c.destroy()
        self.fields, self.pictures = {}, []
        tk.Label(w, text=f"Schritt {i + 1} von {n}", bg=BG, fg=DIM, font=(FONT, 9)).pack(anchor="w", padx=26, pady=(14, 2))
        bar = tk.Canvas(w, width=WIDE - 52, height=6, bg=LINE, highlightthickness=0)
        bar.pack(anchor="w", padx=26)
        bar.create_rectangle(0, 0, (WIDE - 52) * (i + 1) / n, 6, fill=GOLD, outline="")
        foot = tk.Frame(w, bg=BG)
        foot.pack(side="bottom", fill="x", padx=26, pady=14)
        self.error = tk.Label(foot, bg=BG, fg=RED, font=(FONT, 10, "bold"))
        self.error.pack(side="left")
        if i == n - 1:
            return self._summary(foot, i)
        key, title, under, options, fields = self.QUESTIONS[i]
        tk.Label(w, text=title, bg=BG, fg=GOLD, font=(FONT, 16, "bold"), anchor="w", justify="left", wraplength=WIDE - 60).pack(fill="x", padx=26, pady=(10, 0))
        if under:
            tk.Label(w, text=under, bg=BG, fg=TEXT, font=(FONT, 10), anchor="w", justify="left", wraplength=WIDE - 60).pack(fill="x", padx=26, pady=(2, 0))
        box = tk.Frame(w, bg=BG)
        box.pack(padx=20, pady=(10, 0))

        def choose(v):
            if key == "symbole":  # mehrere auf einmal
                have = self.new[key]
                self.new[key] = tuple(x for x in self.p.markets if (x in have) != (x == v))
            elif self._read():
                self.new[key] = v
            else:
                return
            self._page(i)
        if key == "symbole":
            for k, sym in enumerate(self.p.markets):
                self._tile(box, lambda sym=sym: market(sym, sym in self.new[key]), coin(sym), "", sym in self.new[key], lambda v=sym: choose(v)).grid(row=k // 4, column=k % 4, padx=6, pady=6, sticky="nsew")
        cols, scale = {2: (2, 1.5), 4: (2, 1.0)}.get(len(options), (3, 1.0))
        for k, (value, name, text) in enumerate(options):
            usual = value == (DEFAULTS[key]["an"] if key == "martingale" else DEFAULTS[key])
            self._tile(box, lambda v=value: draw(key, v, self.new, scale), name + ("  (Standard)" if usual else ""), text, self.new[key] == value, lambda v=value: choose(v),
                       side=len(options) == 4, wide=456 if scale > 1 else 304).grid(row=k // cols, column=k % cols, padx=6, pady=6, sticky="nsew")
        if options and self.new[key] not in [o[0] for o in options]:
            tk.Label(w, text=f"Jetzt eingestellt: {self.names[key][self.new[key]]}", bg=BG, fg=GREEN, font=(FONT, 10, "bold")).pack(anchor="w", padx=26, pady=4)
        rows = tk.Frame(w, bg=BG)
        rows.pack(anchor="w", padx=26, pady=(8, 0))
        for name, before, after, only in fields:
            if only and self.new[key] not in only:
                continue
            line = tk.Frame(rows, bg=BG)
            line.pack(anchor="w", pady=2)
            tk.Label(line, text=before, bg=BG, fg=TEXT, font=(FONT, 10), width=24, anchor="w").pack(side="left")
            e = tk.Entry(line, width=8, bg=LINE, fg=TEXT, insertbackground=TEXT, relief="flat", font=(FONT, 11), justify="center")
            e.insert(0, self.new[name])
            e.pack(side="left", padx=6, ipady=3)
            e.bind("<KeyRelease>", lambda _: self._read(quiet=True) and self._redraw())
            tk.Label(line, text=after, bg=BG, fg=DIM, font=(FONT, 10)).pack(side="left")
            self.fields[name] = e
        button(foot, "Weiter  →", lambda: self._read() and self._page(i + 1), GOLD).pack(side="right")
        if i:
            button(foot, "←  Zurück", lambda: self._read() and self._page(i - 1)).pack(side="right", padx=8)
        if self.new != self.old:
            button(foot, "Zum Ende", lambda: self._read() and self._page(n - 1)).pack(side="right", padx=8)
        button(foot, "Abbrechen", w.destroy).pack(side="right", padx=8)

    def _tile(self, parent, picture, title: str, text: str, on: bool, cmd, side: bool = False, wide: int = 304) -> tk.Frame:
        """Auswahlkarte mit Vorschaubild, wie bei den Karten auf GitHub. side = Text rechts neben dem Bild."""
        f = tk.Frame(parent, bg=HEAD if on else CARD, highlightthickness=3, highlightbackground=GOLD if on else EDGE, cursor="hand2")
        pic = tk.Label(f, bg=f["bg"], bd=0)
        pic.pack(side="left" if side else "top", padx=4, pady=4)
        words = tk.Frame(f, bg=f["bg"])
        words.pack(side="left" if side else "top", fill="both", expand=True, padx=(8, 8), pady=(8 if side else 0, 6))
        room = 148 if side else wide - 12
        a = tk.Label(words, text=("✔  " if on else "") + title, bg=f["bg"], fg=GOLD if on else TEXT, font=(FONT, 11, "bold"), anchor="w", justify="left", wraplength=room)
        a.pack(fill="x")
        parts = [f, pic, words, a]
        if text:
            b = tk.Label(words, text=text, bg=f["bg"], fg=TEXT if on else DIM, font=(FONT, 9), anchor="w", justify="left", wraplength=room)
            b.pack(fill="x", pady=(2, 0))
            parts.append(b)
        for x in parts:
            x.bind("<Button-1>", lambda _: f.after_idle(cmd))
        self.pictures.append((pic, picture))
        self._paint(pic, picture)
        return f

    @staticmethod
    def _paint(label: tk.Label, picture) -> None:
        label.photo = ImageTk.PhotoImage(picture(), master=label)  # festhalten, sonst verschwindet das Bild
        label.config(image=label.photo)

    def _redraw(self) -> None:
        for label, picture in self.pictures:
            self._paint(label, picture)

    def _read(self, quiet: bool = False) -> bool:
        """Zahlenfelder der Seite übernehmen, falls gültig. quiet: beim Tippen noch nicht meckern."""
        if not self.new["symbole"]:
            self.error.config(text="Bitte mindestens einen Markt anklicken.")
            return False
        for name, e in self.fields.items():
            (lo, hi), part = LIMITS[name], name in FRACTIONS
            try:
                v = float(e.get().replace(",", "."))
                good = lo <= v <= hi and (v == int(v) or part)
            except ValueError:
                good = False
            if not good:
                if not quiet:
                    self.error.config(text=f"Bitte eine {'' if part else 'ganze '}Zahl von {lo:g} bis {hi:g} eingeben.".replace("0.", "0,"))
                    e.focus_set()
                return False
            self.new[name] = e.get().strip()
        self.error.config(text="")
        return True

    TITLES = {"symbole": "Märkte", "min_streams": "Signal auslösen", "limit": "Kurs schon weiter", "markt_bis": "Grenze für „nah dran“ (%)", "vorher": "Kurs noch davor", "limit_min": "Wartende Order bleibt (Minuten)",
              "ausgleich": "An den Broker anpassen", "sl_tp": "SL und TP", "atr.sl": "Stop-Loss (x ATR)", "atr.tp": "Take-Profit (x ATR)", "prozent.sl": "Stop-Loss (%)", "prozent.tp": "Take-Profit (%)",
              "tp_regel": "Take-Profit-Regel", "crv": "Chance-Risiko 1 :", "tp_teile": "Bei TP1, TP2, TP3", "groesse": "Tradegröße", "risiko_usd": "Risiko je Trade (USD)", "risiko": "Risiko je Trade (%)",
              "max_trades": "Trades zugleich", "mehrfach": "Mehrere Trades je Stream", "martingale": "Martingale", "ea_handeln": "Fremde Trading-Bots mithandeln", "kerzen": "Kerzen vergleichen",
              "melden": "Kleines Fenster bei Signalen"}

    def _summary(self, foot, i: int) -> None:
        w = self.win
        changed = [k for k in self.TITLES if self.new[k] != self.old[k]]
        tk.Label(w, text="Das wird geändert" if changed else "Du hast nichts geändert", bg=BG, fg=GOLD, font=(FONT, 15, "bold")).pack(anchor="w", padx=26, pady=(12, 4))
        tk.Label(w, bg=BG, fg=TEXT, font=(FONT, 10), justify="left", wraplength=700, text=(
            "Erst mit „Übernehmen“ gilt es, dann aber sofort, auch für den laufenden Bot. Ob er selbst handelt, schaltest du nur oben mit dem Knopf „Demo-Trades“.")
            if changed else "Alles bleibt, wie es ist.").pack(anchor="w", padx=26, pady=(0, 10))
        box = tk.Frame(w, bg=CARD, highlightthickness=1, highlightbackground=EDGE, padx=14, pady=8)
        if changed:
            box.pack(fill="x", padx=26)
        size_, gap = (9, 0) if len(changed) > 16 else (10, 2)  # viele Änderungen: enger, damit alles ins Fenster passt
        for r, k in enumerate(changed):
            def name(v):
                return ", ".join(x.removesuffix("USD") for x in v) if k == "symbole" else self.names[k][v] if k in self.names else v
            for c, (text, color) in enumerate(((self.TITLES[k], DIM), (name(self.old[k]), TEXT), ("→", DIM), (name(self.new[k]), GREEN))):
                tk.Label(box, text=text, bg=CARD, fg=color, font=(FONT, size_), anchor="w", justify="left", wraplength=330).grid(row=r, column=c, sticky="w", padx=(0, 16), pady=gap)
        if changed:
            button(foot, "Übernehmen", self.apply, GREEN).pack(side="right")
        button(foot, "←  Zurück", lambda: self._page(i - 1)).pack(side="right", padx=8)
        button(foot, "Nichts ändern" if changed else "Schließen", w.destroy).pack(side="right", padx=8)

    def apply(self) -> None:
        """In die Felder des Bedienfensters eintragen und wie von Hand speichern. Nur was wirklich geändert wurde."""
        p, n = self.p, self.names
        diff = {k: v for k, v in self.new.items() if v != self.old[k]}
        for key, box in (("min_streams", p.trigger), ("limit", p.limit), ("vorher", p.before_entry), ("sl_tp", p.mode), ("tp_regel", p.tp_rule), ("tp_teile", p.parts), ("groesse", p.size)):
            if key in diff:
                box.set(n[key][diff[key]])
        for key, var in self._switches().items():
            if key in diff:
                var.set(diff[key])
        for sym, var in p.markets.items():
            if "symbole" in diff:
                var.set(sym in diff["symbole"])
        for key, e in p.entries.items():
            if key in diff:
                e.delete(0, "end")
                e.insert(0, diff[key])
        p.toggle_martingale() if "martingale" in diff else p.save()
        for c in self.win.winfo_children():
            c.destroy()
        good = p.valid
        tk.Label(self.win, text="Gespeichert" if good else "Noch nicht gespeichert", bg=BG, fg=GOLD, font=(FONT, 18, "bold")).pack(anchor="w", padx=26, pady=(30, 6))
        tk.Label(self.win, bg=BG, fg=TEXT, font=(FONT, 11), justify="left", wraplength=690, text=(
            "Der Bot arbeitet ab jetzt damit. Ändern kannst du alles jederzeit in den Einstellungen.") if good else
            "In den Einstellungen ist noch ein Feld rot markiert. Erst wenn es stimmt, wird alles gespeichert.").pack(anchor="w", padx=26)
        row = tk.Frame(self.win, bg=BG)
        row.pack(anchor="w", padx=26, pady=20)
        button(row, "Kurzer Rundgang", lambda: self.tour(short=True), GOLD).pack(side="left")
        button(row, "Schließen", self.win.destroy).pack(side="left", padx=10)


def help_button(p, parent) -> tk.Button:
    b = p._button(parent, "?", lambda: p.guide.help(), LINE)
    b.config(padx=11)
    paint(b, LINE)
    return b
