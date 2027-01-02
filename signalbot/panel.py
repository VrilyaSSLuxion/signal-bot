"""Bedienfenster: Bot starten/beenden, Demo-Trades schalten, Markt wählen, Streams und Hinweise sehen."""
from __future__ import annotations

import math
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

import win32api
import win32con
import win32event
import win32gui
import winerror

from .common import ROOT, VERSION, STATE_DIR, STATUS_FILE, STOP_FILE, TRADES_FILE, load_config, load_switches, read_json, write_json
from .common import FRESH_FILE, PREVIEW_DIR, PREVIEW_FILE, RELOAD_FILE, SWITCH_FILE
from .levels import LIMITS, TIMEFRAMES, clock, coin, fmt as price, market_group
from .bild import Tabs, Zoom
from .einfuehrung import Guide, help_button
from .fortschritt import Progress
from .pool import POOL_FILE, all_streams, check, clean_url, next_nr, save_streams
from .stil import AMBER, BAD, BG, BLUE, CARD, DIM, EDGE, FONT, GOLD, GREEN, HEAD, LINE, RED, TEXT, paint
from .table import Hint, Table
from .views import EA_TITLE, GROUPS, HISTORY, INFO_TITLE, LIVE_TITLE, MARKET_COLUMNS, NAMES, STREAM_COLUMNS, SYMBOLS, Views, fits, ratio

TRIGGERS = {"Jeder Stream einzeln": 1, **{f"Mindestens {n} Streams einig": n for n in range(2, 7)}}
PYTHON = str(ROOT / ".venv" / "Scripts" / "python.exe")
NO_WINDOW = subprocess.CREATE_NO_WINDOW
READ_FILE = STATE_DIR / "meldungen_gelesen.json"  # bis wann der Nutzer die Meldungen gesehen hat
LAYOUT_FILE = STATE_DIR / "fenster.json"  # welche Bereiche zugeklappt sind
SETTINGS_HEIGHT = 262
MENU_HINT = "Rechtsklick = Menü"
TITLE = f"Signal-Bot {VERSION}"
WHOLE = {"atr.periode", "magic", "max_trades", "max_spread", "martingale.stufen", "neustart", "max_offen", "stall", "nachholen", "limit_min", "fest", "pruefen", "markt_bis", "offline_min"}


MODES = {"Genau vom Stream, sonst Bot": "stream", "Bot lernt selbst (ATR)": "bot", "Meine ATR-Werte": "atr", "Meine Prozent-Werte": "prozent",
         "Streams: Mitte": "mitte", "Streams: eng": "eng", "Streams: weit": "weit"}
TP_RULES = {"so wie oben gewählt": "stream", "fest 1 : x": "fest", "mindestens 1 : x": "mindestens"}
SIZES = {"Festes Risiko in USD": "usd", "Risiko in % vom Konto": "risiko", "Feste Lotgröße": "lot"}

BEFORE = {"sofort zum Marktpreis": "markt", "Stop-Order am Einstieg": "stop"}  # Kurs noch nicht am Einstieg
LATE = {"Limit-Order am Einstieg": "limit", "sofort zum Marktpreis": "markt", "nah dran: Markt, sonst Limit": "nah"}
TP_PARTS = {"je ein Drittel": "drittel", "70 %, 15 %, 15 %": "70", "50 %, 30 %, 20 %": "50", "alles bei TP1": "tp1"}
KINDS = {"Signal-Stream": "signal", "Live-Trading (Mensch)": "live", "Trading-Bot (EA)": "ea", "Heatmap / Orderbuch": "info"}


def _tidy(self) -> None:
    """Wie tkinter.Misc.destroy, aber ein schon gelöschter Tcl-Befehl ist kein Fehler. Sonst bleibt das Fenster halb abgebaut stehen."""
    for name in self._tclCommands or []:
        try:
            self.tk.deletecommand(name)
        except tk.TclError:
            pass
    self._tclCommands = None


tk.Misc.destroy = _tidy


class Dot(tk.Canvas):
    """Pulsierender Punkt links oben. Er pulsiert, solange der Bot läuft, und steht genau auf halber Höhe der Buchstaben."""

    def __init__(self, parent):
        super().__init__(parent, width=30, height=34, bg=BG, highlightthickness=0)
        self.color, self.alive = DIM, False
        self.halo, self.core = self.create_oval(0, 0, 0, 0, width=0), self.create_oval(0, 0, 0, 0, width=0)
        self.beat()

    def set(self, color: str, alive: bool) -> None:
        self.color, self.alive = color, alive

    def beat(self) -> None:
        wave = (1 - math.cos(time.time() * 2 * math.pi / 1.8)) / 2 if self.alive else 0  # 0 bis 1, ein Schlag dauert 1,8 Sekunden
        x, y = 15, 18.5  # die Großbuchstaben sitzen etwas unter der Mitte der Zeile
        rgb = [int(self.color[i:i + 2], 16) for i in (1, 3, 5)]
        back = [int(BG[i:i + 2], 16) for i in (1, 3, 5)]
        faint = "#" + "".join(f"{int(b + (c - b) * 0.45 * (1 - wave)):02x}" for c, b in zip(rgb, back))
        for item, r, fill in ((self.halo, 6 + 8 * wave, faint), (self.core, 6 + 1.2 * wave, self.color)):
            self.coords(item, x - r, y - r, x + r, y + r)
            self.itemconfig(item, fill=fill)
        self.after(50 if self.alive else 400, self.beat)


def is_ea(stream: dict) -> bool:
    return stream.get("kategorie") == "ea"


class Panel(Views):
    def __init__(self):
        self.cfg = load_config()
        s = load_switches(self.cfg)
        self.last_msg = time.time()
        self.proc: subprocess.Popen | None = None
        self.launching = 0.0
        self.last_signal = time.time()
        self.popups: list[tk.Toplevel] = []
        self.market: str | None = None  # gewählter Markt, None = alle
        self.kind: str | None = None    # None = alle Streams, "signal" oder "ea"
        self.before_big: set | None = None
        self.info_nr: set[int] = set()
        self.trades: dict = {}
        self.history_stamp = 0.0
        self.ea_nr: set[int] = set()
        self.ea_stamp = 0.0
        self.stream_charts: dict[int, list] = {}
        self.memory_win: tk.Toplevel | None = None
        self.memory_ts = 0.0
        self.signal_win: Tabs | None = None   # Fenster mit einem Tab je Signal
        self.live_prices = None               # Kurs von jetzt für dieses Fenster
        self.price_job = None
        self.live_nr: set[int] = set()
        self.messages: list[dict] = []        # aus meldungen.jsonl, das neueste zuletzt
        self.messages_stamp = 0.0
        self.messages_win: tk.Toplevel | None = None
        self.message_kind = ""
        self.read_until = read_json(READ_FILE, {}).get("ts", 0.0)
        self.pending: str | None = None
        self.root = r = tk.Tk()
        r.title(TITLE)
        r.configure(bg=BG)
        r.geometry(f"1560x{min(r.winfo_screenheight() - 165, 960)}+20+5")
        r.minsize(1500, 740)
        self._style()

        top = tk.Frame(r, bg=BG)
        top.pack(fill="x", padx=18, pady=(14, 4))
        self.dot = Dot(top)
        self.dot.pack(side="left")
        self.state = tk.Label(top, bg=BG, fg=TEXT, font=(FONT, 17, "bold"), anchor="w")
        self.state.pack(side="left", padx=8)
        self.stop_btn = self._button(top, "■  Beenden", self.stop, RED)
        self.stop_btn.pack(side="right")
        self.start_btn = self._button(top, "▶  Starten", self.start, GREEN)
        self.start_btn.pack(side="right", padx=(0, 8))
        self.help_btn = help_button(self, top)
        self.help_btn.pack(side="right", padx=(0, 8))
        Hint((self.help_btn,), lambda: "Hilfe, Rundgang und Einrichtung")
        self.backtest_btn = self._button(top, "Backtest", self.backtest, LINE)
        self.backtest_btn.pack(side="right", padx=(0, 8))
        self.bell = self._button(top, "Meldungen", self.open_messages, LINE)
        self.bell.pack(side="right", padx=(8, 8))
        self.trade_btn = self._button(top, "", self.toggle_trading, LINE)
        self.trade_btn.pack(side="right", padx=8)
        self.progress = Progress(top, self.root)
        self.progress.pack(side="left", fill="x", expand=True, padx=(18, 10))

        tiles = tk.Frame(r, bg=BG)
        tiles.pack(fill="x", padx=12, pady=6)
        self.tiles, self.tile_titles = {}, {}
        for key, title in (("konto", "Demo-Konto"), ("heute", "Gewinn heute"), ("floating", "Floating"), ("trades", "Offene Trades"),
                           ("long", "Long / Short"), ("streams", "Livestreams"), ("netz", "Internet"), ("speicher", "Speicher ▸"), ("letzter", "Letzter Trade"),
                           ("signal", "Letztes Signal ▸")):
            c = tk.Frame(tiles, bg=CARD, padx=8, pady=3, highlightthickness=2, highlightbackground=EDGE)
            c.pack(side="left", fill="both", expand=True, padx=3)
            self.tile_titles[key] = tk.Label(c, text=title, bg=CARD, fg=DIM, font=(FONT, 9))
            self.tile_titles[key].pack(anchor="w")
            row = tk.Frame(c, bg=CARD)
            row.pack(anchor="w")
            self.tiles[key] = tk.Label(row, text="–", bg=CARD, fg=TEXT, font=(FONT, 12, "bold"))
            self.tiles[key].pack(side="left")
            if key == "long":  # Long grün und Short rot, deshalb zwei Felder
                self.short_label = tk.Label(row, bg=CARD, fg=RED, font=(FONT, 12, "bold"))
                self.short_label.pack(side="left", padx=(8, 0))
            Hint((c, self.tile_titles[key], row, self.tiles[key], *([self.short_label] if key == "long" else [])), lambda k=key: self._tile_text(k))
        self.last_signal_text = self.net_name = ""
        self.tiles["signal"].config(cursor="hand2")
        self.tiles["signal"].bind("<Button-1>", lambda _: self.view_last_signal())
        self.tiles["speicher"].config(cursor="hand2")
        self.tiles["speicher"].bind("<Button-1>", lambda _: self.open_memory())

        area = tk.Frame(r, bg=BG)
        area.pack(fill="both", expand=True, padx=16, pady=(2, 8))
        area.columnconfigure(0, weight=1)
        self.area, self.sections = area, {}
        self.folded = set(read_json(LAYOUT_FILE, {"zu": ["einstellungen"]}).get("zu", []))
        self.markets_back = self.folded == {"maerkte"}  # beim Schließen der Einstellungen die Märkte wieder zeigen

        body, _ = self._section("maerkte", "MÄRKTE")
        self.markets_table = Table(body, MARKET_COLUMNS, name="maerkte", on_click=lambda sym, _: self.choose_market(sym), row_height=22,
                                   bold=("markt", "floating", "heute", "gesamt"))
        self.markets_table.pack(fill="both", expand=True)

        body, tools = self._section("streams", "LIVESTREAMS", grow=True, width=124)  # schmal, daneben stehen viele Knöpfe
        self.chips = {}

        def small(title, cmd, color, **where):
            b = self._button(tools, title, cmd, color)
            b.config(font=(FONT, 9, "bold"), padx=6, pady=1)
            b.pack(**where)
            return b
        order = [None, *(x for g in GROUPS for x in (g, *(s for s in SYMBOLS if market_group(s) == g)))]  # Alle | Krypto, seine Coins | Forex, Gold und Silber
        for sym in order:
            self.chips[sym] = small(GROUPS.get(sym) or coin(sym) if sym else "Alle", lambda x=sym: self.choose_market(x), LINE, side="left", padx=(9 if sym in GROUPS else 0, 3))
        self.kind_buttons = self._choices(tools, {None: "Alle Arten", "signal": "Signale", "live": "Live-Trading", "ea": "EA-Bots", "info": "Heatmaps"}, self.choose_kind)
        tools.winfo_children()[-1].config(bg=HEAD)
        for b in self.kind_buttons.values():
            b.config(padx=6)
            b.pack_configure(padx=(0, 3))
        b = small("↻ Mit Problem", self.reload_problems, BLUE, side="right", padx=(4, 0))
        Hint((b,), lambda: "Alle Streams mit einem Problem neu laden")
        b = small("↻ Markierten", self.reload_selected, BLUE, side="right", padx=(4, 0))
        Hint((b,), lambda: "Den markierten Stream neu laden")
        self.tool_note = tk.Label(tools, bg=HEAD, fg=DIM, font=(FONT, 9), anchor="w",
                                  text=MENU_HINT)
        self.tool_note.pack(side="left", fill="x", expand=True, padx=(6, 0))
        self.tool_note.bind("<Configure>", lambda e: self.tool_note["text"] in ("", MENU_HINT) and self.tool_note.config(text=MENU_HINT if e.width > 120 else ""))  # kein halbes Wort
        Hint((self.tool_note,), lambda: self.tool_note["text"])  # lange Meldungen ganz zeigen
        self.table = Table(body, STREAM_COLUMNS, name="streams", on_click=self.click_stream, on_double=lambda i: self.view(i[0]), menu=self.stream_menu,
                           row_height=24, bold=("name", "signal"))
        self.table.pack(fill="both", expand=True)

        body, head = self._section("einstellungen", "EINSTELLUNGEN")
        self.summary = tk.Label(head, bg=HEAD, fg=DIM, font=(FONT, 9))
        self.summary.pack(side="left", padx=10)
        self.tabs = tabs = ttk.Notebook(body, height=SETTINGS_HEIGHT)
        tabs.pack(fill="both", expand=True)
        page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Einstellungen")
        self._settings(page, s)
        self._markets_tab(tabs, s)
        self._times_and_net(tabs, s)
        self._streams_tab(tabs)
        self._rating_tab(tabs)
        self._preview_tab(tabs)

        body, _ = self._section("trades", "TRADES UND SIGNALE", grow=True)
        trades = ttk.Notebook(body, height=70)
        trades.pack(fill="both", expand=True)
        self.trade_tabs, self.history = trades, {}
        for key, title in (("gemeinsam", "Trades und Signale"), ("einzel", "Einzelne Streams")):
            self.history[key] = t = Table(trades, HISTORY, name=key, on_click=lambda i, col, k=key: self.click_trade(k, i, col),
                                          on_double=lambda i, k=key: self.click_trade(k, i), menu=lambda i, k=key: self.trade_menu(k, i),
                                          row_height=24, bold=("status",))
            trades.add(t, text=title)
        self._history_tab(trades)
        self._times_tab(trades)
        self.guide = Guide(self)
        self.save()
        self.tick()

    # ---------- Bereiche mit Rahmen ----------
    def _section(self, key: str, title: str, grow: bool = False, width: int = 212) -> tuple[tk.Frame, tk.Frame]:
        """Umrahmter Bereich mit Kopfzeile zum Auf- und Zuklappen: (Inhalt, Platz in der Kopfzeile)."""
        n = len(self.sections)
        outer = tk.Frame(self.area, bg=CARD, highlightthickness=2, highlightbackground=EDGE)
        outer.grid(row=n, column=0, sticky="nsew", pady=3)
        head = tk.Frame(outer, bg=HEAD, padx=8, pady=3)
        head.pack(fill="x")
        place = tk.Frame(head, bg=HEAD, width=width, height=24)
        place.pack_propagate(False)
        place.pack(side="left")
        arrow = tk.Label(place, bg=HEAD, fg=TEXT, font=(FONT, 10, "bold"), cursor="hand2", width=2, anchor="w")
        arrow.pack(side="left")
        under = tk.Frame(place, bg=HEAD)
        under.pack(side="left")
        name = tk.Label(under, text=title, bg=HEAD, fg=GOLD, font=(FONT, 10, "bold"), cursor="hand2", pady=0, bd=0)
        name.pack()
        tk.Frame(under, bg=BLUE, height=2).pack(fill="x")  # Linie unter der Überschrift
        tools = tk.Frame(head, bg=HEAD)
        big = tk.Label(head, bg=HEAD, fg=BLUE, font=(FONT, 9, "bold"), cursor="hand2", text="groß")
        big.pack(side="right", padx=6)
        big.bind("<Button-1>", lambda _: self.only(key))
        tools.pack(side="left", fill="x", expand=True)
        body = tk.Frame(outer, bg=CARD)
        self.sections[key] = {"titel": title, "name": name, "pfeil": arrow, "inhalt": body, "zeile": n, "grow": grow, "gross": big}
        for w in (name, arrow):
            w.bind("<Button-1>", lambda _: self.fold(key, key not in self.folded))
        self.fold(key, key in self.folded, store=False)
        return body, tools

    def only(self, key: str) -> None:
        """Diesen Bereich allein über das ganze Fenster zeigen, noch einmal klicken: zurück."""
        if self.before_big is None:
            self.before_big = set(self.folded)
            wanted = set(self.sections) - {key}
        else:
            wanted, self.before_big = self.before_big, None
        for k in self.sections:
            self.fold(k, k in wanted, store=False)
        for k, x in self.sections.items():
            x["gross"].config(text="zurück" if self.before_big is not None and k == key else "groß")
        self.area.rowconfigure(self.sections["einstellungen"]["zeile"], weight=int(self.before_big is not None and key == "einstellungen"))

    def fold(self, key: str, closed: bool, store: bool = True) -> None:
        x = self.sections[key]
        (self.folded.add if closed else self.folded.discard)(key)
        x["pfeil"].config(text="▶" if closed else "▼")
        if closed:
            x["inhalt"].pack_forget()
        else:
            x["inhalt"].pack(fill="both", expand=True)
        self.area.rowconfigure(x["zeile"], weight=1 if x["grow"] and not closed else 0)
        if store and self.before_big is not None:  # von Hand umgestellt: „zurück“ gibt es dann nicht mehr
            self.before_big = None
            for y in self.sections.values():
                y["gross"].config(text="groß")
        if store and key == "einstellungen":  # beides offen ist zu eng: Märkte machen solange Platz
            if not closed and "maerkte" not in self.folded:
                self.markets_back = True
                self.fold("maerkte", True, store=False)
            elif closed and self.markets_back:
                self.markets_back = False
                self.fold("maerkte", False, store=False)
        elif store:
            self.markets_back = False
        if store:
            write_json(LAYOUT_FILE, {"zu": sorted(self.folded)})

    @staticmethod
    def _scroll_area(parent) -> tuple[tk.Canvas, tk.Frame]:
        """Rollbarer Bereich: (Canvas, Innenfläche). canvas.master einpacken."""
        outer = tk.Frame(parent, bg=LINE)
        canvas = tk.Canvas(outer, bg=CARD, highlightthickness=0)
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        bar.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)
        inner = tk.Frame(canvas, bg=LINE, padx=1, pady=1)
        item = canvas.create_window(0, 0, window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(item, width=e.width))
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=(0, 0, e.width, e.height)))

        def wheel(e):
            if inner.winfo_height() > canvas.winfo_height():
                canvas.yview_scroll(-e.delta // 120, "units")
        outer.bind("<Enter>", lambda _: canvas.bind_all("<MouseWheel>", wheel))
        outer.bind("<Leave>", lambda _: canvas.unbind_all("<MouseWheel>"))
        return canvas, inner

    # ---------- Reiter "Streams bearbeiten" ----------
    def _streams_tab(self, tabs) -> None:
        page = tk.Frame(tabs, bg=CARD, padx=8, pady=6)
        tabs.add(page, text="Streams bearbeiten")
        cols = (("nr", "Nr.", 35), ("an", "An", 35), ("name", "Name", 200), ("markt", "Markt", 80), ("tf", "Zeit", 45),
                ("url", "Link", 330))
        form = tk.Frame(page, bg=CARD)
        form.pack(side="right", fill="y", padx=(12, 0))
        self.pool_tree = t = ttk.Treeview(page, columns=[c for c, *_ in cols], show="headings", height=5)
        for c, title, width in cols:
            t.heading(c, text=title, anchor="w", command=lambda c=c: self.sort_pool(c))
            t.column(c, width=width, minwidth=30, anchor="w")
        self.pool_titles, self.pool_sort = {c: title for c, title, _ in cols}, ("name", False)
        bar = ttk.Scrollbar(page, orient="vertical", command=t.yview)
        t.configure(yscrollcommand=bar.set)
        t.tag_configure("aus", foreground=DIM)
        t.tag_configure("kopf", foreground=BLUE, font=(FONT, 9, "bold"))
        bar.pack(side="right", fill="y")
        t.pack(fill="both", expand=True)
        t.bind("<<TreeviewSelect>>", lambda _: self.pick_stream())
        t.bind("<ButtonRelease-1>", self.switch_stream)

        def text(row, title):
            tk.Label(form, text=title, bg=CARD, fg=DIM, font=(FONT, 9)).grid(row=row, column=0, sticky="w", pady=2)
            e = tk.Entry(form, bg=LINE, fg=TEXT, insertbackground=TEXT, relief="flat", font=(FONT, 10), width=62)
            e.grid(row=row, column=1, columnspan=7, sticky="ew", padx=4, pady=2, ipady=2)
            return e

        def choice(col, title, values, width):
            tk.Label(form, text=title, bg=CARD, fg=DIM, font=(FONT, 9)).grid(row=2, column=col, sticky="w")
            c = ttk.Combobox(form, values=values, state="readonly", width=width, font=(FONT, 9))
            c.grid(row=2, column=col + 1, sticky="w", padx=4, pady=2)
            return c
        self.f_url, self.f_name = text(0, "YouTube-Link"), text(1, "Name")
        coins = [coin(x) for x in SYMBOLS]
        self.f_m1 = choice(0, "Markt", coins, 10)
        self.f_m2 = choice(2, "2. Markt rechts daneben", ["–"] + coins, 10)
        self.f_tf = choice(4, "Zeitebene", ["auto"] + TIMEFRAMES, 6)
        self.f_on = tk.BooleanVar(value=True)
        tk.Checkbutton(form, text="benutzen", variable=self.f_on, bg=CARD, fg=TEXT, selectcolor=LINE, font=(FONT, 9),
                       activebackground=CARD, activeforeground=TEXT).grid(row=2, column=6, sticky="w")
        self.f_some = tk.BooleanVar()
        tk.Checkbutton(form, text="nur manchmal live (dann keine Meldung, wenn er fehlt)", variable=self.f_some, bg=CARD, fg=TEXT, selectcolor=LINE, font=(FONT, 9),
                       activebackground=CARD, activeforeground=TEXT).grid(row=3, column=5, columnspan=3, sticky="w")
        self.f_kind = ttk.Combobox(form, values=list(KINDS), state="readonly", width=19, font=(FONT, 9))
        self.f_kind.grid(row=2, column=7, sticky="w")
        buttons = tk.Frame(form, bg=CARD)
        buttons.grid(row=3, column=0, columnspan=5, sticky="w", pady=(4, 0))
        for title, cmd, color in (("Speichern", self.save_stream, GREEN), ("+ Neuer Stream", self.new_stream, BLUE),
                                  ("Löschen", self.delete_stream, RED), ("Neu laden", self.reload_one, LINE),
                                  ("Alle neu laden", self.reload_all, LINE)):
            b = self._button(buttons, title, cmd, color)
            b.config(font=(FONT, 9, "bold"), padx=10, pady=4)
            b.pack(side="left", padx=(0, 6))
        self.f_note = tk.Label(form, bg=CARD, fg=DIM, font=(FONT, 9), anchor="w", justify="left", wraplength=760)
        self.f_note.grid(row=4, column=0, columnspan=8, sticky="w", pady=(4, 0))
        self.edit_nr: int | None = None
        self.checked: list[tuple] = []
        self.fill_pool()

    def note(self, text: str, color: str = DIM) -> None:
        self.f_note.config(text=text, fg=color)

    def _tile_text(self, key: str) -> str:
        """Ganzer Inhalt einer Kachel für den Hinweis unter der Maus."""
        text = self.tiles[key]["text"] + (f"  {self.short_label['text']}" if key == "long" else "")
        if key == "signal" and self.last_signal_text:
            text = self.last_signal_text
        if key == "netz" and self.net_name:
            return f"Internet über {self.net_name}\n{text}"
        return f"{self.tile_titles[key]['text'].removesuffix(' ▸')}\n{text}"

    def sort_pool(self, col: str) -> None:
        """Klick auf einen Spaltentitel: aufsteigend, absteigend, wieder nach Namen."""
        old, down = self.pool_sort
        self.pool_sort = (col, False) if col != old else (col, True) if not down else ("name", False)
        self.fill_pool(self.edit_nr)

    def fill_pool(self, select: int | None = None) -> None:
        self.pool_tree.delete(*self.pool_tree.get_children())
        streams = all_streams()
        order, (col, down) = {"live": 1, "ea": 2, "info": 3}, self.pool_sort
        value = {"nr": lambda x: x["nr"], "an": lambda x: not x.get("aktiv", True), "markt": lambda x: "+".join(coin(c) for c in x["charts"]), "url": lambda x: x["url"],
                 "tf": lambda x: TIMEFRAMES.index(x["timeframe"]) if x["timeframe"] in TIMEFRAMES else 99, "name": lambda x: x["name"].lower()}[col]
        streams.sort(key=lambda x: x["name"].lower())
        streams.sort(key=value, reverse=down)
        streams.sort(key=lambda x: order.get(x.get("kategorie"), 0))  # die Gruppen bleiben zusammen
        for c, title in self.pool_titles.items():
            self.pool_tree.heading(c, text=title + ((" ▼" if down else " ▲") if c == col else ""))
        for x in streams:
            if (kind := x.get("kategorie")) in order and not self.pool_tree.exists("kopf" + kind):
                self.pool_tree.insert("", "end", iid="kopf" + kind, tags=("kopf",), values=("", "", {"ea": EA_TITLE, "live": LIVE_TITLE}.get(kind, INFO_TITLE), "", "", ""))
            on = x.get("aktiv", True)
            self.pool_tree.insert("", "end", iid=str(x["nr"]), tags=() if on else ("aus",), values=(
                x["nr"], "✔" if on else "–", x["name"], "+".join(coin(c) for c in x["charts"]), x["timeframe"], x["url"]))
        if select and self.pool_tree.exists(str(select)):
            self.pool_tree.selection_set(str(select))
            self.pool_tree.see(str(select))

    def _fill_form(self, x: dict) -> None:
        for e, v in ((self.f_url, x.get("url", "")), (self.f_name, x.get("name", ""))):
            e.delete(0, "end")
            e.insert(0, v)
        charts = [coin(c) for c in x.get("charts", ["BTCUSD"])]
        self.f_m1.set(charts[0])
        self.f_m2.set(charts[1] if len(charts) > 1 else "–")
        self.f_tf.set(x.get("timeframe", "auto"))
        self.f_on.set(x.get("aktiv", True))
        self.f_some.set(bool(x.get("zeitweise")))
        self.f_kind.set(next((k for k, v in KINDS.items() if v == x.get("kategorie")), "Signal-Stream"))

    def pick_stream(self) -> None:
        sel = self.pool_tree.selection()
        if sel and sel[0].isdigit() and int(sel[0]) != self.edit_nr:
            self.edit_nr = int(sel[0])
            self._fill_form(next(x for x in all_streams() if x["nr"] == self.edit_nr))
            self.note(f"Stream {self.edit_nr} wird bearbeitet.")

    def switch_stream(self, e) -> None:
        """Klick auf den Haken in der Spalte „An“: Stream sofort an- oder ausschalten."""
        nr = self.pool_tree.identify_row(e.y)
        if self.pool_tree.identify_column(e.x) != "#2" or not nr.isdigit():
            return
        streams = all_streams()
        x = next(x for x in streams if x["nr"] == int(nr))
        x["aktiv"] = not x.get("aktiv", True)
        save_streams(streams)
        self.fill_pool(x["nr"])
        self._fill_form(x)
        self.note(f"Stream {nr} ist jetzt {'AN' if x['aktiv'] else 'AUS, der Bot benutzt ihn nicht mehr'}.", GREEN if x["aktiv"] else AMBER)

    def new_stream(self) -> None:
        self.pool_tree.selection_remove(*self.pool_tree.selection())
        self.edit_nr = None
        self._fill_form({})
        self.f_url.focus_set()
        self.note("Neuer Stream: Link einfügen, Markt wählen, Speichern. Der Name darf leer bleiben. An und aus: in der Liste auf den Haken klicken.")

    def save_stream(self) -> None:
        url = clean_url(self.f_url.get())
        if not url:
            return self.note("Das ist kein gültiger YouTube-Link (Video, Livestream oder Kanal).", RED)
        nr, by_coin = self.edit_nr, {coin(x): x for x in SYMBOLS}
        charts = [by_coin[c.get()] for c in (self.f_m1, self.f_m2) if c.get() in by_coin]
        if len(set(charts)) != len(charts):
            return self.note("Bitte zwei verschiedene Märkte wählen oder den zweiten auf – stellen.", RED)
        new = {"name": self.f_name.get().strip(), "url": url, "charts": charts, "timeframe": self.f_tf.get(),
               "aktiv": self.f_on.get(), **({"zeitweise": True} if self.f_some.get() else {}), "kategorie": KINDS[self.f_kind.get()]}
        self.note("Prüfe den Link ...", AMBER)

        def work():  # Netzabfrage nicht in der Anzeige, sonst friert sie ein
            info = check(new)
            self.checked.append((nr, new, info))  # tick() speichert, denn nur der Haupt-Thread darf anzeigen
        threading.Thread(target=work, daemon=True).start()

    def _store_stream(self, nr: int | None, new: dict, info: dict) -> None:
        streams = all_streams()
        if any(x["url"] == new["url"] and x["nr"] != nr for x in streams):
            return self.note("Diesen Link gibt es schon in der Liste.", RED)
        old = next((x for x in streams if x["nr"] == nr), None)
        if old is None and (nr := next_nr(streams)) > 99:
            return self.note("Es sind höchstens 99 Streams möglich.", RED)
        channel = info.get("kanal", "")
        new["name"] = new["name"] or f"{channel or 'Stream'} {'+'.join(coin(c) for c in new['charts'])}"
        if any(x["name"] == new["name"] and x["nr"] != nr for x in streams):
            new["name"] += f" ({nr})"  # der Name muss eindeutig sein
        same = next((x for x in streams if channel and x.get("kanal") == channel), None)
        entry = {"nr": nr, **new, "kanal": channel or (old or {}).get("kanal", ""),
                 "betreiber": same["betreiber"] if same else (channel or new["name"]).lower()}
        if old and "handeln" in old:
            entry["handeln"] = old["handeln"]
        if old and (old["url"] == new["url"] or (channel and old.get("kanal") == channel)):
            entry["betreiber"] = old["betreiber"]
            if old["charts"] == new["charts"]:  # gleicher Bildaufbau: Leseeinstellungen behalten
                entry |= {k: old[k] for k in ("art", "bereiche", "zoom") if k in old}
        if is_ea(entry) and "art" not in entry:
            entry["art"] = "position"  # Trading-Bots zeigen ihre offenen Trades als Tabelle
        save_streams([x for x in streams if x["nr"] != nr] + [entry])
        self.edit_nr = nr
        self.fill_pool(nr)
        state = {"online": "Der Stream ist live.", "offline": "Er ist gerade NICHT live, der Bot sieht regelmäßig nach."}
        self.note(f"Gespeichert als Nr. {nr}. " + state.get(info["status"], f"Online-Prüfung ging nicht: {info['info']}"[:120]),
                  GREEN if info["status"] == "online" else AMBER)

    def delete_stream(self) -> None:
        x = next((x for x in all_streams() if x["nr"] == self.edit_nr), None)
        if not x:
            return self.note("Bitte zuerst einen Stream in der Liste anklicken.", AMBER)
        if messagebox.askyesno("Stream löschen?", f"Nr. {x['nr']}: {x['name']}\n\nAus der Liste löschen? Zum Pausieren "
                                                 "reicht es, den Haken bei „benutzen“ wegzunehmen."):
            save_streams([y for y in all_streams() if y["nr"] != x["nr"]])
            self.new_stream()
            self.fill_pool()

    def reload_one(self) -> None:
        if self.edit_nr is None:
            return self.note("Bitte zuerst einen Stream in der Liste anklicken.", AMBER)
        write_json(RELOAD_FILE, [self.edit_nr])
        self.note(f"Stream {self.edit_nr} wird neu geladen ...", AMBER)

    def reload_all(self) -> None:
        write_json(RELOAD_FILE, ["alle"])
        self.note("Alle Streams werden neu geladen. Das dauert etwa eine Minute ...", AMBER)

    # ---------- Reiter "Vorschau" ----------
    def _preview_tab(self, tabs) -> None:
        self.preview_page = tk.Frame(tabs, bg=CARD)
        tabs.add(self.preview_page, text="Vorschau")
        canvas, self.preview_grid = self._scroll_area(self.preview_page)
        canvas.master.pack(fill="both", expand=True)
        self.preview_grid.config(bg=CARD)
        self.thumbs: dict[int, tuple] = {}  # Nummer -> (Rahmen, Bild-Label, Text-Label)
        self.big: tk.Toplevel | None = None
        self.big_nr: int | None = None

    @staticmethod
    def _load_png(path, label: tk.Label) -> None:
        """Bild ins Label laden, wenn die Datei neu ist."""
        try:
            stamp = path.stat().st_mtime
            if stamp != getattr(label, "stamp", None):
                img = tk.PhotoImage(data=path.read_bytes())
                label.config(image=img)
                label.image, label.stamp = img, stamp
        except (OSError, tk.TclError):
            pass  # wird gerade geschrieben oder noch nicht da

    def show_preview(self, streams: dict) -> None:
        big = self.big is not None and self.big.winfo_exists()
        front = "einstellungen" not in self.folded and self.tabs.select() == str(self.preview_page) and self.root.state() != "iconic"
        if not front and not big:
            return
        write_json(PREVIEW_FILE, {"ts": time.time(), "gross": self.big_nr if big else None})
        if big:
            self.show_big(streams)
        by_nr = {r["nr"]: (name, r["stand"]) for name, r in streams.items()}
        for nr in set(self.thumbs) - set(by_nr):
            self.thumbs.pop(nr)[0].destroy()
        eas = self.ea_numbers()
        across = max(3, self.preview_grid.winfo_width() // 261)  # so viele Bilder passen nebeneinander
        for i, nr in enumerate(sorted(by_nr, key=lambda n: (n in eas, n))):
            if nr not in self.thumbs:
                box = tk.Frame(self.preview_grid, bg=LINE, padx=1, pady=1)
                pic = tk.Label(box, bg=BG, cursor="hand2")
                pic.pack()
                cap = tk.Label(box, bg=HEAD, fg=TEXT, font=(FONT, 8), anchor="w", width=34)
                cap.pack(fill="x")
                pic.bind("<Button-1>", lambda _, n=nr: self.open_big(n))
                self.thumbs[nr] = (box, pic, cap)
            box, pic, cap = self.thumbs[nr]
            name, stand = by_nr[nr]
            box.grid(row=i // across, column=i % across, padx=3, pady=3)
            cap.config(text=f"{nr}  {'EA: ' if nr in eas else ''}{name}"[:38], fg=GREEN if stand == "gelesen" else AMBER)
            self._load_png(PREVIEW_DIR / f"{nr}.png", pic)

    # ---------- Reiter "Märkte" ----------
    def _markets_tab(self, tabs, s: dict) -> None:
        page = tk.Frame(tabs, bg=CARD, padx=10, pady=8)
        tabs.add(page, text="Märkte und Lot")
        tk.Label(page, bg=CARD, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=1400, text=(
            "1 Lot ist bei jedem Coin verschieden groß. Deshalb hat jeder Markt seine eigene Lotgröße. "
            "Sie gilt nur bei „Feste Lotgröße“, sonst rechnet der Bot die Lot aus dem Risiko und dem SL-Abstand aus. "
            "Spread in Punkten wie in MetaTrader.")).grid(row=0, column=0, columnspan=11, sticky="w", pady=(0, 2))
        for c, t in enumerate(("Markt", "Lot", "Kurs", "Wert der Position", "Verlust beim SL", "Spread vom SL", "Nächster Trade", "Spread jetzt", "Normal", "Zu hoch ab", "Eigener Wert")):
            tk.Label(page, text=t, bg=HEAD, fg=DIM, font=(FONT, 9, "bold"), padx=8, pady=4, anchor="w").grid(
                row=1, column=c, sticky="ew", padx=(0, 1))
        self.market_rows = {}
        for i, sym in enumerate(SYMBOLS, 2):
            tk.Label(page, text=NAMES[sym], bg=CARD, fg=TEXT, font=(FONT, 10, "bold"), padx=8, anchor="w").grid(
                row=i, column=0, sticky="ew", pady=0)
            cell = tk.Frame(page, bg=CARD)
            cell.grid(row=i, column=1, sticky="w")
            self._entry(cell, f"lot.{sym}", s["lots"][sym])
            self.market_rows[sym] = []
            cell = tk.Frame(page, bg=CARD)
            cell.grid(row=i, column=10, sticky="w")
            self._entry(cell, f"spread.{sym}", s["spreads"][sym], "", "Punkte")
            for c in range(2, 10):
                lab = tk.Label(page, bg=CARD, fg=TEXT, font=(FONT, 10), padx=8, anchor="w")
                lab.grid(row=i, column=c, sticky="ew")
                self.market_rows[sym].append(lab)

        self.auto_spread = self._tick(self._plain(page, len(SYMBOLS) + 2), "Spreadfilter automatisch: ab „Zu hoch ab“ wird nicht gehandelt. "
                                      "Der Bot misst das aus den letzten 7 Tagen. Ohne Haken gilt „Eigener Wert“, 0 = aus.", s["spread_auto"])

    @staticmethod
    def _plain(page, row: int) -> tk.Frame:
        box = tk.Frame(page, bg=CARD)
        box.grid(row=row, column=0, columnspan=11, sticky="w", pady=(2, 0))
        return box

    def show_markets(self, d: dict) -> None:
        for sym, labels in self.market_rows.items():
            b = d.get("beispiele", {}).get(sym)
            closed = sym in d.get("markt_zu", [])
            m = d.get("spreads", {}).get(sym, {})
            limits = [f"{m['normal']} Punkte", f"{m['vorschlag']} Punkte"] if m else ["misst noch", "–"]
            if not b:
                texts = ["–"] * 6
            else:
                share = 100 * b["spread"] / b["sl_abstand"] if b["sl_abstand"] else 0
                texts = [price(b["kurs"]) + (" (zu)" if closed else ""), f"{b['wert']:,.0f} USD".replace(",", " "),
                         f"{b['verlust']:.2f} USD", f"{share:.0f} %", f"{b['volume']:g} Lot", f"{b.get('punkte', 0)} Punkte"]
            for lab, t in zip(labels, texts + limits):
                lab.config(text=t, fg=DIM if closed else TEXT)
            if b and not closed:
                labels[3].config(fg=RED if share > 50 else AMBER if share > 25 else GREEN)
                most = self.entries[f"spread.{sym}"].get().strip()
                most = m.get("vorschlag", 0) if self.auto_spread.get() else int(most) if most.isdigit() else 0
                labels[5].config(fg=RED if 0 < most < b.get("punkte", 0) else GREEN)

    def _entry(self, parent, key: str, value: float, before: str = "", after: str = "") -> None:
        if before:
            tk.Label(parent, text=before, bg=CARD, fg=DIM, font=(FONT, 9)).pack(side="left")
        e = tk.Entry(parent, width=9 if key == "magic" else 6, bg=LINE, fg=TEXT, insertbackground=TEXT, relief="flat",
                     font=(FONT, 10), justify="center")
        e.insert(0, f"{value:.8g}".replace(".", ","))
        e.bind("<KeyRelease>", lambda _: self.save_soon())
        e.pack(side="left", padx=4, ipady=2)
        if after:
            tk.Label(parent, text=after, bg=CARD, fg=DIM, font=(FONT, 9)).pack(side="left", padx=(0, 6))
        self.entries[key] = e

    def _style(self) -> None:
        st = ttk.Style(self.root)
        st.theme_use("clam")
        st.configure("TCombobox", fieldbackground=LINE, background=LINE, foreground=TEXT, arrowcolor=TEXT,
                     bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
        st.map("TCombobox", fieldbackground=[("readonly", LINE)], foreground=[("readonly", TEXT)],
               selectbackground=[("readonly", LINE)], selectforeground=[("readonly", TEXT)])
        for k, v in (("background", LINE), ("foreground", TEXT), ("selectBackground", BLUE)):
            self.root.option_add(f"*TCombobox*Listbox.{k}", v)

        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=25, borderwidth=0,
                     font=(FONT, 9))
        st.configure("Treeview.Heading", background=HEAD, foreground=DIM, relief="flat", font=(FONT, 9, "bold"))
        st.map("Treeview.Heading", background=[("active", HEAD)])
        st.map("Treeview", background=[("selected", LINE)])
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])  # ohne hellen Rahmen
        st.configure("TNotebook", background=BG, borderwidth=0, bordercolor=BG, lightcolor=BG, darkcolor=BG)
        st.configure("TNotebook.Tab", background=HEAD, foreground=DIM, padding=(12, 6), font=(FONT, 10), borderwidth=0,
                     bordercolor=BG, lightcolor=HEAD, darkcolor=HEAD)
        st.map("TNotebook.Tab", background=[("selected", CARD)], foreground=[("selected", GOLD)], lightcolor=[("selected", CARD)], bordercolor=[("selected", EDGE)])
        st.configure("TScrollbar", background=LINE, troughcolor=CARD, bordercolor=CARD, arrowcolor=DIM,
                     lightcolor=LINE, darkcolor=LINE)
        st.map("TScrollbar", background=[("disabled", CARD), ("active", DIM)])

    @staticmethod
    def _button(parent, text, cmd, color) -> tk.Button:
        b = tk.Button(parent, text=text, command=cmd, relief="flat", disabledforeground="#6d6078", font=(FONT, 10, "bold"), padx=14,
                      pady=6, cursor="hand2", borderwidth=0, highlightthickness=1)
        paint(b, color)
        return b

    # ---------- Bausteine für Einstellungen ----------
    @staticmethod
    def _group(parent, title: str) -> tk.Frame:
        g = tk.Frame(parent, bg=CARD, highlightthickness=1, highlightbackground=EDGE, padx=10, pady=3)
        g.pack(side="left", fill="both", expand=True, padx=4, pady=5)
        g.wide = True  # Haken nehmen die ganze Breite
        tk.Label(g, text=title, bg=CARD, fg=BLUE, font=(FONT, 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        return g

    @staticmethod
    def _line(g, text: str) -> tk.Frame:
        row = g.grid_size()[1]
        tk.Label(g, text=text, bg=CARD, fg=DIM, font=(FONT, 9)).grid(row=row, column=0, sticky="w", pady=1)
        box = tk.Frame(g, bg=CARD)
        box.grid(row=row, column=1, sticky="w", padx=4, pady=1)
        return box

    def _combo(self, g, text: str, values, current: str) -> ttk.Combobox:
        c = ttk.Combobox(self._line(g, text), values=list(values), state="readonly", width=26, font=(FONT, 9))
        c.set(current)
        c.bind("<<ComboboxSelected>>", lambda _: self.save())
        c.pack(side="left")
        return c

    def _tick(self, parent, text: str, on: bool, cmd=None) -> tk.BooleanVar:
        var = tk.BooleanVar(value=on)
        b = tk.Checkbutton(parent, text=text, variable=var, command=cmd or self.save, bg=CARD, fg=TEXT, selectcolor=LINE,
                           activebackground=CARD, activeforeground=TEXT, font=(FONT, 9), pady=0)
        if getattr(parent, "wide", False):
            b.grid(row=parent.grid_size()[1], column=0, columnspan=2, sticky="w")
        else:
            b.pack(side="left")
        return var

    # ---------- Schalter ----------
    def _settings(self, parent, s: dict) -> None:
        self.on = s["handeln"]
        self.entries: dict[str, tk.Entry] = {}
        entry, m, line, combo, tick = self._entry, s["martingale"], self._line, self._combo, self._tick

        def by_value(d, v):
            return next((k for k, x in d.items() if x == v), next(iter(d)))

        one, two, three = (self._group(parent, x) for x in ("Signale", "Stop-Loss und Take-Profit", "Tradegröße und Martingale"))
        box, self.markets = line(one, "Märkte"), {}
        for part in (SYMBOLS[:4], SYMBOLS[4:]):
            row = tk.Frame(box, bg=CARD)
            row.pack(anchor="w")
            for sym in part:
                self.markets[sym] = tick(row, coin(sym), sym in s["symbole"])
        self.trigger = combo(one, "Signal auslösen", TRIGGERS, by_value(TRIGGERS, s["min_streams"]))
        box = line(one, "Kurs schon weiter")
        self.limit = ttk.Combobox(box, values=list(LATE), state="readonly", width=29, font=(FONT, 9))
        self.limit.set(by_value(LATE, s["limit"]))
        self.limit.bind("<<ComboboxSelected>>", lambda _: self.save())
        self.limit.pack(side="left", padx=(0, 6))
        entry(box, "markt_bis", s["markt_bis"], "", "% = nah")
        self.before_entry = combo(one, "Kurs noch davor", BEFORE, by_value(BEFORE, s["vorher"]))
        self.multi = tick(one, "Mehrere Trades je Stream: neues Signal auch handeln, wenn schon einer offen ist", s["mehrfach"])
        self.ea_trade = tick(one, "Trading-Bots von anderen mithandeln (aus = nur Papier)", s["ea_handeln"])
        self.mute = tick(one, "Schwache Streams selbst stummschalten (unter 35 % Treffer)", s["stumm"])
        self.alert = tick(one, "Kleines Fenster bei jedem neuen Signal", s["melden"])
        row = tk.Frame(one, bg=CARD)
        row.grid(row=one.grid_size()[1], column=0, columnspan=2, sticky="w")
        self.guard = tick(row, "Fensterschutz", s["fensterschutz"])
        self.visible = tick(row, "Echte Stream-Fenster zeigen", False)  # immer unsichtbar beginnen

        self.mode = combo(two, "SL und TP", MODES, by_value(MODES, s["sl_tp"]))
        a = line(two, "ATR-Werte")
        self.atr_tf = ttk.Combobox(a, values=TIMEFRAMES, state="readonly", width=5, font=(FONT, 9))
        self.atr_tf.set(s["atr"]["tf"])
        self.atr_tf.bind("<<ComboboxSelected>>", lambda _: self.save())
        self.atr_tf.pack(side="left", padx=(0, 6))
        entry(a, "atr.periode", s["atr"]["periode"], "Periode")
        entry(a, "atr.sl", s["atr"]["sl"], "SL", "x")
        entry(a, "atr.tp", s["atr"]["tp"], "TP", "x")
        p = line(two, "Prozent-Werte")
        entry(p, "prozent.sl", s["prozent"]["sl"], "SL", "% vom Kurs")
        entry(p, "prozent.tp", s["prozent"]["tp"], "TP", "% vom Kurs")
        self.tp_rule = combo(two, "Take-Profit-Regel", TP_RULES, by_value(TP_RULES, s["tp_regel"]))
        entry(line(two, "Chance-Risiko"), "crv", s["crv"], "1 :", "(TP so viel mal so weit weg wie der SL)")
        self.parts = combo(two, "Bei TP1, TP2, TP3", TP_PARTS, by_value(TP_PARTS, s["tp_teile"]))
        self.adjust = tick(two, "Kursunterschied zwischen Stream und Broker ausgleichen", s["ausgleich"])
        self.example = tk.Label(two, bg=CARD, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=480)
        self.example.grid(row=8, column=0, columnspan=2, sticky="w")

        z = line(three, "Tradegröße")
        self.size = ttk.Combobox(z, values=list(SIZES), state="readonly", width=20, font=(FONT, 9))
        self.size.set(by_value(SIZES, s["groesse"]))
        self.size.bind("<<ComboboxSelected>>", lambda _: self.save())
        self.size.pack(side="left", padx=(0, 8))
        entry(z, "risiko_usd", s["risiko_usd"], "", "USD")
        entry(z, "risiko", s["risiko"], "", "%")
        g = line(three, "Grenzen")
        entry(g, "max_trades", s["max_trades"], "", "Trades zugleich")
        entry(g, "max_spread", s["max_spread"], "Spread bis", "% vom SL")
        n = line(three, "Magic Number")
        entry(n, "magic", s["magic"])
        self.magic_stream = tick(n, "Stream-Nr. anhängen", s["magic_stream"])
        self.mart_since = m["ab"]
        self.mart = tick(three, "Martingale: nach einem Verlust größer weiter. Jeder Trade zugleich hat seine eigene Leiter", m["an"], self.toggle_martingale)
        g = line(three, "   Faktor")
        entry(g, "martingale.faktor", m["faktor"], "x")
        entry(g, "martingale.stufen", m["stufen"], "höchstens", "Erhöhungen je Leiter")
        entry(line(three, "   Verlust-Grenze"), "martingale.max_verlust", m["max_verlust"], "", "% vom Konto je vergrößertem Trade")
        self.mart_note = tk.Label(three, bg=CARD, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=480)
        self.mart_note.grid(row=8, column=0, columnspan=2, sticky="w")

    # ---------- Reiter "Zeiten und Internet" ----------
    def _times_and_net(self, tabs, s: dict) -> None:
        page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Zeiten und Internet")
        entry, line = self._entry, self._line
        one, two, three = (self._group(page, x) for x in ("Zeiten", "Streams", "Internet jetzt"))
        self.hours_on = self._tick(one, "Nur zu bestimmten Zeiten handeln", s["zeit"]["an"])
        box, self.hours = line(one, "   Neue Trades"), {}
        for key, before in (("von", "von"), ("bis", "bis")):
            tk.Label(box, text=before, bg=CARD, fg=DIM, font=(FONT, 9)).pack(side="left")
            self.hours[key] = e = tk.Entry(box, width=7, bg=LINE, fg=TEXT, insertbackground=TEXT, relief="flat", font=(FONT, 10), justify="center")
            e.insert(0, s["zeit"][key])
            e.bind("<KeyRelease>", lambda _: self.save_soon())
            e.pack(side="left", padx=4, ipady=2)
        tk.Label(box, text="Uhr", bg=CARD, fg=DIM, font=(FONT, 9)).pack(side="left")
        self.hours_note = tk.Label(one, bg=CARD, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=400)
        self.hours_note.grid(row=3, column=0, columnspan=2, sticky="w")
        entry(line(one, "Frischer Neustart"), "neustart", s["neustart"], "alle", "Stunden (0 = nie)")
        tk.Label(one, bg=CARD, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=400, text=(
            "Der Neustart gibt Speicher frei und lädt alle Streams neu. Er kommt auch früher, wenn der Speicher lange voll ist. "
            "Offene Trades behalten Stop-Loss und Take-Profit.")).grid(row=5, column=0, columnspan=2, sticky="w")

        b = self._button(one, "Jetzt frisch starten", FRESH_FILE.touch, LINE)
        b.config(font=(FONT, 9, "bold"), padx=10, pady=2)
        b.grid(row=6, column=0, columnspan=2, sticky="w", pady=(4, 0))

        entry(line(two, "Höchstens offen"), "max_offen", s["max_offen"], "", "Streams gleichzeitig")
        entry(line(two, "Stream hängt"), "stall", s["stall"], "nach", "Sekunden Stillstand neu laden")
        self.rotate = self._tick(two, "Durchschalten: Streams reihum kurz öffnen, lesen, schließen (spart viel Speicher)", s["durchschalten"])
        box = line(two, "   Jeden Stream")
        entry(box, "pruefen", s["pruefen"], "alle", "Minuten prüfen,")
        entry(box, "fest", s["fest"], "", "bleiben immer offen (M1 zuerst)")
        entry(line(two, "Nicht live"), "offline_min", s["offline_min"], "alle", "Minuten nachsehen, ob der Stream wieder da ist")
        entry(line(two, "Signal gilt noch"), "nachholen", s["nachholen"], "", "Minuten, wenn der Stream keinen Einstieg nennt")
        entry(line(two, "   Limit-Order"), "limit_min", s["limit_min"], "bleibt", "Minuten liegen")
        tk.Label(two, bg=CARD, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=460, text=(
            "Ob Limit oder Markt, stellst du im Reiter „Einstellungen“ bei „Kurs schon weiter“ ein.")).grid(row=9, column=0, columnspan=2, sticky="w")
        self.candles = self._tick(two, "Kerzen vergleichen: Ist der Stream live? (aus = nur Uhr und Kurs im Bild)", s["kerzen"])
        self.net_note = tk.Label(three, bg=CARD, fg=TEXT, font=(FONT, 10), justify="left", anchor="nw", wraplength=440)
        self.net_note.grid(row=1, column=0, columnspan=2, sticky="nw")

    def show_net(self, d: dict) -> None:
        n = d.get("internet") or {}

        def mbit(v, digits=1):
            return "misst noch" if v is None else f"{v:.{digits}f} Mbit/s".replace(".", ",")
        self.net_name = n.get("netz") or ""
        short = self.net_name if len(self.net_name) < 17 else self.net_name[:15] + "…"
        self.tile_titles["netz"].config(text=f"Internet: {short}" if short else "Internet")
        if not n:
            self.tiles["netz"].config(text="–", fg=DIM)
            self.net_note.config(text="Der Bot läuft gerade nicht.")
            return
        enough = n.get("reicht")
        self.tiles["netz"].config(text=mbit(n["bot"]) + "", fg=TEXT)
        how = [x for x in ("Handy" if n.get("handy") else "", n.get("art") or "") if x]
        self.net_name += f" ({', '.join(how)})" if self.net_name and how else ""
        others = [f"{k} {v:.0f}".replace(".", ",") for k, v in sorted((n.get("netze") or {}).items(), key=lambda x: -x[1])]
        self.net_note.config(text="\n".join((
            f"Verbunden mit: {self.net_name or 'unbekannt'}",
            f"Alle Streams zusammen: {mbit(n['bot'])}",
            f"Ein Stream im Schnitt: {mbit(n['je_stream'], 2)}",
            f"Ganzer PC: {mbit(n['pc'])}",
            f"Höchster Wert in 24 Stunden: {mbit(n['spitze'])}",
            *([f"Höchster Wert je Netz in Mbit/s: {', '.join(others)}"] if len(others) > 1 else []),
            f"Das reicht für ungefähr {enough} Streams (Schätzung)" if enough is not None else "Wie viele gehen, wird noch gemessen",
            f"Gerade offen: {n['offen']} von höchstens {n['grenze']}, es warten {n['warten']}",
            f"Bildqualität: 720p, davon sparsam mit 480p: {d.get('sparsam', 0)}",
            f"Programm läuft seit {time.strftime('%d.%m. %H:%M', time.localtime(d.get('gestartet', 0)))}")))

    def toggle_martingale(self) -> None:
        if self.mart.get():
            self.mart_since = time.time()  # alte Verluste zählen nicht, es geht mit der normalen Größe los
        self.save()

    def show_martingale(self, b: dict | None) -> None:
        """Beispielreihe unter den Martingale-Feldern."""
        if not b or not b.get("volume") or not self.valid:
            self.mart_note.config(text="")
            return
        f, n, cap = (float(self.entries[f"martingale.{k}"].get().replace(",", ".")) for k in ("faktor", "stufen", "max_verlust"))
        top = max(1.0, cap / 100 * b["equity"] / b["verlust"]) if b["verlust"] else 1.0
        steps = [min(f ** i, top) for i in range(int(n) + 1)]
        loss = sum(steps) * b["verlust"]
        lots = " → ".join(f"{b['volume'] * x:.2f}" for x in steps)
        self.mart_note.config(fg=(RED if loss > .05 * b["equity"] else AMBER) if self.mart.get() else DIM, text=(
            f"{coin(b['symbol'])}: {lots} Lot. Verlieren alle, sind das etwa {-loss:.0f} USD ({100 * loss / b['equity']:.1f} % vom Konto)."))

    def save_soon(self) -> None:
        """Beim Tippen kurz warten, damit keine halb getippte Zahl gilt."""
        if self.pending:
            self.root.after_cancel(self.pending)
        self.pending = self.root.after(1200, self.save)

    def save(self) -> None:
        """Einstellungen speichern, der Bot übernimmt sie sofort. Ungültige Felder werden rot und nicht gespeichert."""
        self.root.attributes("-topmost", self.visible.get())  # sonst verdecken die Streams dieses Fenster
        self.pending = None
        values, ok = {}, True
        for key, e in self.entries.items():
            lo, hi = LIMITS[key.split(".")[0] if key.startswith(("lot.", "spread.")) else key]
            try:
                v = float(e.get().replace(",", "."))
                good = lo <= v <= hi and (v == int(v) or not (key in WHOLE or key.startswith("spread.")))
            except ValueError:
                good = False
            e.config(bg=LINE if good else BAD)
            ok &= good
            if good:
                values[key] = v
        hours = {k: clock(e.get()) for k, e in self.hours.items()}
        for k, e in self.hours.items():
            e.config(bg=LINE if hours[k] else BAD)
            ok &= bool(hours[k])
        self.valid = ok
        self.hours_note.config(text="Offene Trades laufen nach der Zeit normal weiter. Es gilt die Uhr dieses PCs." if all(hours.values()) else
                               "Bitte eine Uhrzeit wie 10:00 eingeben.", fg=DIM if all(hours.values()) else RED)
        self.trade_btn.config(text="Demo-Trades: AUTOMATISCH" if self.on else "Demo-Trades: AUF KNOPFDRUCK")
        paint(self.trade_btn, GREEN if self.on else LINE)
        if not ok:
            return
        write_json(SWITCH_FILE, {
            "handeln": self.on, "fensterschutz": self.guard.get(), "sichtbar": self.visible.get(),
            "symbole": [x for x, v in self.markets.items() if v.get()] or ["BTCUSD"],
            "mehrfach": self.multi.get(),
            "martingale": {"an": self.mart.get(), "ab": self.mart_since, "faktor": values["martingale.faktor"],
                           "stufen": int(values["martingale.stufen"]), "max_verlust": values["martingale.max_verlust"]},
            "min_streams": TRIGGERS[self.trigger.get()],
            "max_trades": int(values["max_trades"]), "max_spread": int(values["max_spread"]),
            "lots": {x: values[f"lot.{x}"] for x in SYMBOLS},
            "sl_tp": MODES[self.mode.get()], "tp_regel": TP_RULES[self.tp_rule.get()], "crv": values["crv"],
            "ea_handeln": self.ea_trade.get(), "melden": self.alert.get(), "stumm": self.mute.get(), "groesse": SIZES[self.size.get()],
            "risiko": values["risiko"], "risiko_usd": values["risiko_usd"],
            "spreads": {x: int(values[f"spread.{x}"]) for x in SYMBOLS}, "zeit": {"an": self.hours_on.get(), **hours},
            **{k: int(values[k]) for k in ("neustart", "max_offen", "stall", "nachholen", "limit_min", "fest", "pruefen", "markt_bis", "offline_min")},
            "durchschalten": self.rotate.get(), "spread_auto": self.auto_spread.get(),
            "tp_teile": TP_PARTS[self.parts.get()], "ausgleich": self.adjust.get(), "limit": LATE[self.limit.get()], "vorher": BEFORE[self.before_entry.get()], "kerzen": self.candles.get(),
            "magic": int(values["magic"]), "magic_stream": self.magic_stream.get(),
            "atr": {"tf": self.atr_tf.get(), "periode": int(values["atr.periode"]), "sl": values["atr.sl"],
                    "tp": values["atr.tp"]},
            "prozent": {"sl": values["prozent.sl"], "tp": values["prozent.tp"]}})

    def toggle_trading(self) -> None:
        self.save()
        if not self.on:
            if not self.valid:
                messagebox.showwarning("Eingabe prüfen", "Bitte zuerst die rot markierten Felder korrigieren.")
                return
            size = f"Risiko je Trade: {self.entries['risiko_usd'].get()} USD" if SIZES[self.size.get()] == "usd" else \
                f"Risiko je Trade: {self.entries['risiko'].get()} % des Kontos" if SIZES[self.size.get()] == "risiko" else "Feste Lotgröße je Markt: " + ", ".join(
                    f"{coin(x)} {self.entries[f'lot.{x}'].get()}" for x, v in self.markets.items() if v.get())
            if not messagebox.askyesno("Demo-Trades einschalten?",
                                       "Der Bot handelt dann selbst auf dem Demo-Konto.\n\n"
                                       f"{size}\nStop-Loss / Take-Profit: {self.mode.get()}\n"
                                       f"Take-Profit-Regel: {self.tp_rule.get().replace('x', self.entries['crv'].get())}\n"
                                       f"Signal: {self.trigger.get()}\n"
                                       f"Martingale: {'x ' + self.entries['martingale.faktor'].get() if self.mart.get() else 'aus'}\n"
                                       f"Höchstens {self.entries['max_trades'].get()} Trades gleichzeitig\n"
                                       f"Magic Number: {self.entries['magic'].get()}"
                                       f"{' + Stream-Nr.' if self.magic_stream.get() else ''}\n\nEinschalten?"):
                return
        self.on = not self.on
        self.save()

    # ---------- Bot ----------
    def start(self) -> None:
        STOP_FILE.unlink(missing_ok=True)
        self.visible.set(False)
        self.save()
        self.launching = time.time()
        out = open(STATE_DIR / "bot_ausgabe.txt", "w", encoding="utf-8")
        self.proc = subprocess.Popen([PYTHON, "-m", "signalbot.starter"], cwd=ROOT, stdout=out,
                                     stderr=subprocess.STDOUT, creationflags=NO_WINDOW)

    @staticmethod
    def stop() -> None:
        STOP_FILE.touch()

    def backtest(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("Backtest der aufgezeichneten Signale")
        t = tk.Text(win, width=100, height=34, font=("Consolas", 10))
        t.pack(fill="both", expand=True)
        t.insert("end", "Rechne ...")

        def work():
            p = subprocess.run([PYTHON, "-X", "utf8", "-m", "signalbot.backtest"], cwd=ROOT, capture_output=True,
                               text=True, encoding="utf-8", creationflags=NO_WINDOW)
            self.root.after(0, lambda: t.winfo_exists() and (t.delete("1.0", "end"),
                                                             t.insert("end", p.stdout or p.stderr[-2000:])))
        threading.Thread(target=work, daemon=True).start()

    # ---------- Anzeige ----------
    def popup(self, text: str, nr: int = 0, color: str = "", bild: str = "", entry: int = 0) -> None:
        """Kleines Hinweisfenster rechts unten. Bei einem Signal mit Knöpfen, um den Stream gleich anzusehen."""
        self.popups = [p for p in self.popups if p.winfo_exists()]
        while len(self.popups) >= 4:
            self.popups.pop(0).destroy()
        w, color = tk.Toplevel(self.root), color or ("#17804f" if text.startswith(("SIGNAL", "DEMO")) else "#5c2470")
        w.title("Meldung")
        w.overrideredirect(True)
        w.attributes("-topmost", True)
        w.configure(bg=color)
        top = tk.Frame(w, bg=color)
        top.pack(fill="x")
        x = w.cross = tk.Label(top, text="✕", bg=color, fg="#d9cfe0", font=(FONT, 12, "bold"), padx=11, pady=7, cursor="hand2")
        x.pack(side="right", anchor="n")
        x.bind("<Enter>", lambda e: x.config(fg="white", bg=RED))
        x.bind("<Leave>", lambda e: x.config(fg="#d9cfe0", bg=color))
        x.bind("<Button-1>", lambda e: w.destroy())
        tk.Label(top, text=text, bg=color, fg="white", font=(FONT, 11), wraplength=360, justify="left", padx=16, pady=10).pack(side="left", anchor="w")
        if nr:
            row = tk.Frame(w, bg=color)
            row.pack(anchor="w", padx=12, pady=(0, 10))
            for title, cmd in (*([("Screenshot / In MT5", lambda: self.show_trade("gemeinsam", entry) if entry else self.show_picture(bild, nr))] if bild else []), ("Ansehen", lambda: self.view(nr)), ("In YouTube öffnen", lambda: self.open_youtube(nr)),
                               ("Schließen", lambda: None)):
                b = self._button(row, title, lambda c=cmd: (c(), w.destroy()), HEAD)
                b.config(font=(FONT, 9, "bold"), padx=10, pady=3)
                b.pack(side="left", padx=4)
        self.popups.append(w)
        w.bind("<Destroy>", lambda e: e.widget is w and self.root.after_idle(self._stack_popups))
        self._stack_popups()
        w.after(30000 if nr else 20000, w.destroy)

    def _stack_popups(self) -> None:
        """Hinweise rechts unten lückenlos übereinander, auch nachdem einer weggeklickt wurde."""
        self.popups = [p for p in self.popups if p.winfo_exists()]
        used = 0
        for p in self.popups:
            p.update_idletasks()
            p.geometry(f"+{p.winfo_screenwidth() - p.winfo_reqwidth() - 20}+{p.winfo_screenheight() - p.winfo_reqheight() - 130 - used}")
            used += p.winfo_reqheight() + 8

    def choose_kind(self, kind: str | None) -> None:
        self.kind = kind
        self.refresh()

    def tick(self) -> None:
        try:
            while self.checked:
                self._store_stream(*self.checked.pop(0))
            self.refresh()
        except Exception as e:  # die Anzeige darf nie stehen bleiben
            self.state.config(text=f"Anzeigefehler: {e}"[:70])
            self.dot.set(RED, False)
        self.root.after(1500, self.tick)

    def bot_state(self, d: dict) -> tuple[str, str, bool]:
        age, dead = time.time() - d.get("ts", 0), self.proc and self.proc.poll() is not None
        if STOP_FILE.exists() and age < 90:
            return "Wird beendet ...", AMBER, True
        if not dead and age < 90 and d["ts"] > self.launching:
            if d["trading"] and not d.get("handelszeit", True):
                return f"Läuft, handelt wieder ab {self.hours['von'].get()} Uhr", BLUE, True
            return ("Läuft und handelt auf Demo", GREEN, True) if d["trading"] else ("Läuft, du überträgst selbst", BLUE, True)
        if self.proc and not dead:
            return "Startet, richtet die Streams ein ...", AMBER, True
        if dead and self.proc.returncode:
            lines = (STATE_DIR / "bot_ausgabe.txt").read_text(encoding="utf-8", errors="replace").strip().splitlines()
            return "Gestoppt: " + (lines[-1][:60] if lines else "unbekannter Fehler"), RED, False
        return "Aus", DIM, False

    def ea_numbers(self) -> set[int]:
        """Nummern der Streams, die fremde Trading-Bots zeigen. Neu gelesen nur, wenn sich die Liste ändert."""
        try:
            if (stamp := POOL_FILE.stat().st_mtime) != self.ea_stamp:
                pool = all_streams()
                self.ea_nr, self.ea_stamp = {x["nr"] for x in pool if is_ea(x)}, stamp
                self.info_nr = {x["nr"] for x in pool if x.get("kategorie") == "info"}
                self.live_nr = {x["nr"] for x in pool if x.get("kategorie") == "live"}
                self.stream_charts = {x["nr"]: x["charts"] for x in pool}
        except OSError:
            pass
        return self.ea_nr

    def show_signal(self, x: dict) -> None:
        long_ = x["richtung"] == "long"
        self.popup(f"{'▲ LONG' if long_ else '▼ SHORT'} {NAMES[x['symbol']]}   {time.strftime('%H:%M', time.localtime(x['ts']))}\n"
                   f"Stream {x['nr']}: {x['stream']}\n"
                   f"Einstieg {price(x['entry'])}, SL {price(x['sl'])}, TP {price(x['tp'])}\n"
                   + (f"Risk-Reward {ratio(x['entry'], x['sl'], x['tp'])}\n" if x["entry"] and x["sl"] and x["tp"] else "") + x["ergebnis"],
                   x["nr"], "#17804f" if long_ else "#b0333a", x.get("bild", ""), x.get("id", 0))

    def refresh(self) -> None:
        d = read_json(STATUS_FILE, {})
        text, color, active = self.bot_state(d)
        self.state.config(text=text)
        self.dot.set(color, active)
        self.progress.set(d.get("runde") if active else None)
        for b, on, color in ((self.start_btn, not active, GREEN), (self.stop_btn, active, RED)):
            b.config(state="normal" if on else "disabled")
            paint(b, color if on else LINE)

        rows = self.stream_rows(d) if active else []
        try:
            if (stamp := TRADES_FILE.stat().st_mtime) != self.history_stamp:
                self.trades, self.history_stamp = read_json(TRADES_FILE, {}), stamp
                self.show_profit()
                self.show_rating()
        except OSError:
            pass  # noch keine Trades
        self.table.set_rows([x for x in rows if self.kind in (None, x["art"]) and (x.get("titel") or fits(self.market, x["sym"]))])
        self._mark(self.kind_buttons, self.kind)
        self.show_net(d if active else {})
        self.show_memory(d if active else {})
        self.show_assets(d if active else {}, rows)
        positions = d.get("positionen", []) if active else []
        self.show_history({p["position"]: p["floating"] for p in positions}, {p["position"]: p["lot"] for p in positions})
        self.show_preview(d.get("streams", {}) if active else {})
        self.show_markets(d)

        k = d.get("konto", {})
        if k:
            self.tiles["konto"].config(text=f"{k['equity']:,.2f} {k['waehrung']}".replace(",", " "))
        streams = d.get("streams", {}) if active else {}
        read = sum(any("richtung" in c for c in x.get("charts", {}).values()) for x in streams.values())
        waiting = sum(x["stand"].startswith("wartet") for x in streams.values())
        self.tiles["streams"].config(text=f"{len(streams) - waiting} offen, {read}/{len(streams)} gelesen" if streams else "–")
        for x in d.get("signale", []):
            if x["ts"] > self.last_signal:
                self.last_signal = x["ts"]
                if self.alert.get():
                    self.show_signal(x)
        last = (d.get("signale") or [d.get("letzte_abstimmung")])[-1]
        self.tiles["signal"].config(
            text=f"{'▲' if last['richtung'] == 'long' else '▼'} {coin(last['symbol'])} "
                 f"{time.strftime('%H:%M', time.localtime(last['ts']))}" if last else "noch keins",
            fg=(GREEN if last["richtung"] == "long" else RED) if last else TEXT)
        self.last_signal_text = "" if not last else "\n".join(x for x in (
            f"{'LONG' if last['richtung'] == 'long' else 'SHORT'} {coin(last['symbol'])}, {time.strftime('%d.%m. %H:%M', time.localtime(last['ts']))}",
            "   ".join(f"{t} {price(last[k])}" for k, t in (("entry", "Einstieg"), ("preis", "Einstieg"), ("sl", "Stop-Loss"), ("tp", "Take-Profit")) if last.get(k)),
            f"Stream {last['nr']} {last['stream']}" if last.get("stream") else ", ".join(last.get("streams", [])), last.get("ergebnis", ""), "Anklicken öffnet das Signal") if x)

        chosen = [x for x, v in self.markets.items() if v.get()]
        first = "BTCUSD" if "BTCUSD" in chosen or not chosen else chosen[0]
        b = d.get("beispiele", {}).get(first) if active else None
        self.show_martingale(b)
        self.summary.config(text=f"{self.trigger.get()}   |   SL/TP: {self.mode.get()}   |   TP-Regel: {self.tp_rule.get()}   |   "
                                 f"{self.size.get() + (f" ({self.entries['risiko_usd'].get()})" if SIZES[self.size.get()] == "usd" else "")}   |   Martingale {'AN' if self.mart.get() else 'aus'}")
        if not self.valid:
            self.example.config(text="Rot markierte Werte sind ungültig und werden nicht übernommen.", fg=RED)
        elif b:
            share = 100 * b["verlust"] / b["equity"] if b["equity"] else 0
            t = (f"Beispiel {b['symbol']} bei {price(b['kurs'])}: SL {price(b['sl_abstand'])} weg, "
                 f"TP {price(b['tp_abstand'])} weg{' (ungefähr)' if b['geschaetzt'] else ''}. ")
            if b["volume"]:
                self.example.config(text=t + f"{b['volume']:g} Lot, Verlust beim SL {b['verlust']:.2f} = {share:.2f} % "
                                             "vom Konto.", fg=RED if share > 5 else DIM)
            else:
                self.example.config(text=t + f"Konto zu klein: schon {b['min_lot']:g} Lot riskiert "
                                             f"{b['verlust_min_lot']:.2f}. Trades werden ausgelassen.", fg=AMBER)
        else:
            self.example.config(text="")

        msgs = d.get("meldungen", [])
        for m in msgs:
            if m["ts"] > self.last_msg:
                self.last_msg = m["ts"]
                if not (self.alert.get() and m["text"].startswith("DEMO-Trade")):  # steht schon in der Signal-Meldung
                    names = {x["name"]: x["nr"] for x in all_streams()} if m["text"].startswith(("DEMO-Trade", "Limit-Order")) else {}
                    self.popup(m["text"], next((n for name, n in names.items() if name in m["text"]), 0))
        self.show_messages()
        self.watch_signal(d, active)

    def run(self) -> None:
        def on_close():
            if self.stop_btn["state"] != "disabled" and str(self.stop_btn["state"]) == "normal":
                a = messagebox.askyesnocancel("Schließen", "Den Bot auch beenden?\n\nNein = Bot läuft im Hintergrund weiter.")
                if a is None:
                    return
                if a:
                    self.stop()
            self.root.quit()
        self.root.protocol("WM_DELETE_WINDOW", on_close)
        self.root.after(1500, self.guide.first_start)
        self.root.mainloop()
        try:
            self.root.destroy()
        except tk.TclError:
            pass  # Tk stolpert manchmal beim Aufräumen. Das Programm endet trotzdem, sonst bliebe ein totes Fenster stehen


if __name__ == "__main__":
    mutex = win32event.CreateMutex(None, False, "signalbot_251126_fenster")
    if win32api.GetLastError() == winerror.ERROR_ALREADY_EXISTS:
        old = win32gui.FindWindow(None, TITLE)  # schon offen: nur nach vorn holen
        if old:
            win32gui.ShowWindow(old, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(old)
        raise SystemExit
    p = Panel()
    if "--start" in sys.argv:
        p.start()
    p.run()
