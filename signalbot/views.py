"""Anzeigen des Bedienfensters: Tabelle je Markt, Streams, Trades, Gewinn pro Tag und das kleine Stream-Fenster."""
from __future__ import annotations

import re
import time
import tkinter as tk
import webbrowser

from . import auswertung as stats
from .common import PICTURE_DIR, PREVIEW_DIR, RELOAD_FILE, STATUS_FILE, read_json, write_json
from .levels import DEFAULTS, coin, fmt as price
from .pool import all_streams, save_streams
from .table import BLUE, CARD, DIM, FONT, GREEN, LINE, RED, TEXT, Table

BG, AMBER = "#12161f", "#f0a020"
SYMBOLS = sorted(DEFAULTS["lots"])
NAMES = {"ADAUSD": "ADA (Cardano)", "BTCUSD": "BTC (Bitcoin)", "DOGEUSD": "DOGE (Dogecoin)", "ETHUSD": "ETH (Ethereum)", "SOLUSD": "SOL (Solana)",
         "XAUUSD": "XAU (Gold)", "XRPUSD": "XRP (Ripple)"}
EA_TITLE = "TRADING-BOTS VON ANDEREN"
INFO_TITLE = "HEATMAP UND ORDERBUCH, NUR ZUM ANSEHEN"
PROBLEMS = ("eingefroren", "nicht live", "wartet", "unscharf", "Seite", "verdeckt")  # hier hilft vielleicht neu laden

# (Schlüssel, Titel, Breite, dehnbar)
STREAM_COLUMNS = (("nr", "Nr.", 45, 0), ("ok", "", 30, 0), ("name", "Stream", 220, 3), ("markt", "Markt", 82, 0), ("live", "Live", 72, 0), ("tf", "Zeit", 62, 0),
                  ("signal", "Signal", 90, 0), ("entry", "Einstieg", 95, 1), ("sl", "Stop-Loss", 95, 1), ("tp", "Take-Profit", 95, 1),
                  ("stand", "Stand", 215, 3), ("sehen", "Ansehen", 88, 0), ("neu", "Neu laden", 88, 0))
MARKET_COLUMNS = (("markt", "Markt", 130, 0), ("balken", "Long / Short", 260, 4), ("up", "Long", 55, 0), ("down", "Short", 55, 0),
                  ("offen", "Offen", 55, 0), ("lot", "Lot offen", 75, 0), ("floating", "Floating", 95, 1), ("heute", "Heute", 95, 1),
                  ("n", "Trades heute", 95, 0), ("gesamt", "Insgesamt", 95, 1), ("letzter", "Letzter Trade", 170, 1))
HISTORY = (("id", "Nr.", 45, 0), ("auf", "Auf", 95, 0), ("signal", "Signal", 75, 0), ("markt", "Markt", 82, 0), ("entry", "Einstieg", 85, 1),
           ("sl", "Stop-Loss", 85, 1), ("tp", "Take-Profit", 85, 1), ("crv", "Chance-Risiko", 100, 0), ("stream", "Stream", 170, 3),
           ("art", "Art", 165, 1), ("status", "Ergebnis", 165, 2), ("zu", "Zu", 95, 0), ("bild", "Screenshot", 88, 0), ("sehen", "Ansehen", 80, 0))


def is_today(ts: float | None) -> bool:
    return bool(ts) and time.strftime("%Y%m%d", time.localtime(ts)) == time.strftime("%Y%m%d")


def money(v: float | None) -> tuple:
    """Betrag als Zelle: (Text, Farbe, Sortierwert)."""
    if v is None:
        return "–", DIM, None
    return f"{v:+.2f}", GREEN if v > 0 else RED if v < 0 else DIM, v


def last_trade(e: dict | None, with_coin: bool) -> tuple:
    if not e:
        return "–", DIM, None
    long_ = e["richtung"] == "long"
    when = time.strftime("%H:%M" if is_today(e["ts"]) else "%d.%m. %H:%M", time.localtime(e["ts"]))
    return f"{'▲' if long_ else '▼'} {coin(e['symbol']) + ' ' if with_coin else ''}{when}", GREEN if long_ else RED, e["ts"]


class Views:
    """Teil des Bedienfensters (Panel): nur Anzeigen und ihre Klicks."""

    # ---------- Stream in klein oder groß ansehen ----------
    def view(self, nr: int, small: bool = True) -> None:
        if not nr:
            return
        if self.big is None or not self.big.winfo_exists():
            self.big = tk.Toplevel(self.root, bg=BG)
            self.big.attributes("-topmost", True)
            row = tk.Frame(self.big, bg=BG)
            row.pack(side="bottom", fill="x")
            self.big_label = tk.Label(self.big, bg=BG)
            self.big_label.pack(fill="both", expand=True)
            for title, cmd, color in (("Größer / kleiner", lambda: self._size_big(not self.big_small), LINE),
                                      ("↻  Neu laden", lambda: self.reload([self.big_nr]), BLUE),
                                      ("In YouTube öffnen", lambda: self.open_youtube(self.big_nr), LINE)):
                b = self._button(row, title, cmd, color)
                b.config(font=(FONT, 9, "bold"), padx=10, pady=3)
                b.pack(side="left", padx=4, pady=4)
        if nr != self.big_nr:
            (PREVIEW_DIR / "gross.png").unlink(missing_ok=True)
        self.big_nr = nr
        self.big.title(f"Stream {nr}: {self.stream_entry(nr).get('name', '')}, nur Ansicht")
        self._size_big(small)
        self.big.lift()

    def open_big(self, nr: int) -> None:
        self.view(nr, small=False)

    def _size_big(self, small: bool) -> None:
        self.big_small = small
        w, h = (640, 398) if small else (1280, 758)
        x = self.root.winfo_screenwidth() - w - 30 if small else 60
        self.big.geometry(f"{w}x{h}+{x}+40")
        self.big_label.stamp = None

    def show_big(self, streams: dict) -> None:
        stand = next((r["stand"] for r in streams.values() if r["nr"] == self.big_nr), None)
        path, is_open = PREVIEW_DIR / "gross.png", bool(stand) and not stand.startswith("wartet")
        try:
            if is_open and path.exists():
                if (stamp := path.stat().st_mtime) != getattr(self.big_label, "stamp", None):
                    img = tk.PhotoImage(data=path.read_bytes())
                    img = img.subsample(2) if self.big_small else img
                    self.big_label.config(image=img, text="")
                    self.big_label.image, self.big_label.stamp = img, stamp
                return
        except (OSError, tk.TclError):
            return  # wird gerade geschrieben
        self.big_label.config(image="", fg=DIM, font=(FONT, 12), text="Bild kommt gleich ..." if is_open else
                              "Dieser Stream ist gerade nicht geöffnet.\n„Neu laden“ holt ihn nach vorn.")

    def show_picture(self, file: str) -> None:
        """Screenshot, der beim Signal gemacht wurde, in einem eigenen Fenster."""
        import cv2  # erst hier, das Fenster soll schnell starten
        import numpy as np
        try:
            img = cv2.imdecode(np.frombuffer((PICTURE_DIR / file).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        except OSError:
            self.popup("Der Screenshot ist nicht mehr da. Bilder werden nach 30 Tagen gelöscht.")
            return
        scale = min(1.0, (self.root.winfo_screenwidth() - 60) / img.shape[1], (self.root.winfo_screenheight() - 130) / img.shape[0])
        if scale < 1:
            img = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        if self.picture is None or not self.picture.winfo_exists():
            self.picture = tk.Toplevel(self.root, bg=BG)
            self.picture.bind("<Escape>", lambda _: self.picture.destroy())
            self.picture_label = tk.Label(self.picture, bg=BG)
            self.picture_label.pack()
        self.picture_label.image = tk.PhotoImage(data=cv2.imencode(".png", img, [cv2.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes())
        self.picture_label.config(image=self.picture_label.image)
        self.picture.title("Screenshot vom Signal")
        self.picture.geometry("+30+20")
        self.picture.lift()
        self.picture.focus_force()

    def view_last_signal(self) -> None:
        if signals := read_json(STATUS_FILE, {}).get("signale"):
            self.view(signals[-1]["nr"])

    # ---------- Streams: Menü und Knöpfe ----------
    @staticmethod
    def stream_entry(nr: int) -> dict:
        return next((x for x in all_streams() if x["nr"] == nr), {})

    def open_youtube(self, nr: int) -> None:
        if url := self.stream_entry(nr).get("url"):
            webbrowser.open(url)

    def reload(self, numbers: list[int]) -> None:
        if numbers := sorted(set(numbers)):
            write_json(RELOAD_FILE, numbers)
        self.tool_note.config(text=("Lädt neu: Nr. " + ", ".join(map(str, numbers)) if len(numbers) < 4 else f"{len(numbers)} laden neu") if numbers else "Kein Stream mit Problem", fg=AMBER)

    def reload_selected(self) -> None:
        if ids := self.table.selected_ids():
            self.reload([ids[0][0]])
        else:
            self.tool_note.config(text="Erst Zeile anklicken", fg=AMBER)

    def reload_problems(self) -> None:
        self.reload([r["id"][0] for r in self.table.rows if r["id"] and any(p in r["z"]["stand"][0] for p in PROBLEMS)])

    def click_stream(self, row_id: tuple, col: str) -> None:
        if col == "neu":
            self.reload([row_id[0]])
        elif col == "sehen":
            (self.open_youtube if row_id[0] in self.info_nr else self.view)(row_id[0])

    def copy(self, text: str) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(text)

    def edit_stream(self, nr: int) -> None:
        self.fold("einstellungen", False)
        self.tabs.select(next(t for t in self.tabs.tabs() if self.tabs.tab(t, "text") == "Streams bearbeiten"))
        self.fill_pool(nr)

    def pause_stream(self, nr: int) -> None:
        save_streams([{**x, "aktiv": False} if x["nr"] == nr else x for x in all_streams()])
        self.fill_pool()
        self.tool_note.config(text=f"Stream {nr} pausiert. Wieder an: Reiter „Auswertung“ oder Haken „benutzen“", fg=AMBER)

    def stream_menu(self, row_id: tuple) -> list:
        nr = row_id[0]
        if nr in self.info_nr:
            return [("In YouTube öffnen", lambda: self.open_youtube(nr)), ("Link kopieren", lambda: self.copy(self.stream_entry(nr).get("url", ""))),
                    ("Bearbeiten", lambda: self.edit_stream(nr)), ("Pausieren", lambda: self.pause_stream(nr))]
        return [("Mini-Ansicht", lambda: self.view(nr)), ("Große Ansicht", lambda: self.view(nr, small=False)),
                ("In YouTube öffnen", lambda: self.open_youtube(nr)), ("↻  Neu laden", lambda: self.reload([nr])), None,
                ("Link kopieren", lambda: self.copy(self.stream_entry(nr).get("url", ""))),
                ("Bearbeiten", lambda: self.edit_stream(nr)), ("Pausieren", lambda: self.pause_stream(nr))]

    def trade_entry(self, kind: str, trade_id: int) -> dict:
        return next((e for e in self.trades.get("verlauf", []) if e["art"] == kind and e.get("id") == trade_id), {})

    def trade_streams(self, kind: str, trade_id: int) -> list[int]:
        return [nr for nr in self.trade_entry(kind, trade_id).get("nr", []) if nr]

    def click_trade(self, kind: str, trade_id: int, col: str = "sehen") -> None:
        if col == "bild" and (file := self.trade_entry(kind, trade_id).get("bild")):
            self.show_picture(file)
        elif col in ("sehen", "status") and (numbers := self.trade_streams(kind, trade_id)):
            self.view(numbers[0])

    def trade_menu(self, kind: str, trade_id: int) -> list:
        file = self.trade_entry(kind, trade_id).get("bild")
        first = [("Screenshot vom Signal", lambda: self.show_picture(file)), None] if file else []
        return first + [(f"Stream {nr}: {what}", lambda f=f, n=nr: f(n)) for nr in self.trade_streams(kind, trade_id)
                for what, f in (("Mini-Ansicht", self.view), ("In YouTube öffnen", self.open_youtube))]

    def choose_market(self, sym: str | None) -> None:
        self.market = None if sym == "gesamt" else sym
        self.history_stamp = 0.0  # auch Trades und Gewinne neu zeigen
        self.refresh()

    # ---------- Tabelle der Streams ----------
    def stream_rows(self, d: dict) -> list[dict]:
        out, watched, eas = [], d.get("symbole", []), self.ea_numbers()

        def head(art, title):
            if not any(x["art"] == art for x in out):
                out.append({"id": None, "sym": "", "art": art, "titel": True, "z": {"nr": (title, BLUE)}})
        for name, r in sorted(d.get("streams", {}).items(), key=lambda x: (x[1].get("nr") in eas, x[1].get("nr", 0))):
            nr = r.get("nr", 0)
            if nr in eas:
                head("ea", EA_TITLE)
            charts = {k: v for k, v in r.get("charts", {}).items() if k in watched}
            for sym, c in (charts or {k: {} for k in sorted(self.stream_charts.get(nr, [])) if k in watched} or {"": {}}).items():
                out.append({"id": (nr, sym), "sym": sym, "art": "ea" if nr in eas else "signal",
                            "z": self._stream_cells(name, nr, sym, c, r["stand"], r.get("live"))})
        for name, r in sorted(d.get("info", {}).items(), key=lambda x: x[1]["nr"]):
            head("info", INFO_TITLE)
            on, sym, none = r["status"] == "online", (self.stream_charts.get(r["nr"]) or [""])[0], ("–", DIM)
            out.append({"id": (r["nr"], sym), "sym": sym, "art": "info", "z": {
                "nr": (str(r["nr"]), TEXT, r["nr"]), "ok": ("●", GREEN if on else DIM), "name": (name, TEXT if on else DIM), "markt": (coin(sym), TEXT),
                "live": none, "tf": none, "signal": none, "entry": none, "sl": none, "tp": none, "neu": none, "sehen": ("YouTube", BLUE),
                "stand": ("online, öffnet sich in YouTube" if on else "gerade nicht online", DIM)}})
        return out

    @staticmethod
    def _stream_cells(name: str, nr: int, sym: str, c: dict, state: str, live: str | None = None) -> dict:
        tf = (c.get("tf") or "?") + (" ↻" if c.get("wechselt") else "") if c else ""
        z = {"nr": (str(nr), TEXT, nr), "name": (name, TEXT), "markt": (coin(sym), TEXT), "tf": (tf, TEXT if "richtung" in c else DIM),
             "live": {"Uhr": ("✔ Uhr", GREEN), "Kurs": ("✔ Kurs", GREEN), "alt": ("✖ alt", RED)}.get(live, ("?", DIM)),
             "sehen": ("ansehen", BLUE), "neu": ("neu laden", BLUE)}
        if "richtung" not in c:
            stand = c.get("grund") or state
            icon, color = (("❄", BLUE) if "froren" in stand else ("✖", RED) if "verdeckt" in stand or "nicht live" in stand or "passen nicht" in stand
                           or "widersprechen" in stand else ("…", AMBER))
            none = ("–", DIM)
            return z | {"ok": (icon, color), "signal": none, "entry": none, "sl": none, "tp": none, "stand": (stand, color)}
        long_ = c["richtung"] == "long"
        new = c.get("neu") and time.time() - c["neu"] < 3600
        note = f"NEU um {time.strftime('%H:%M', time.localtime(c['neu']))}" if new else "gelesen, älteres Signal"
        if tf.startswith(("D1", "W1", "H2", "H12", "M3 ", "M45", "?")):
            note = "Zeitebene zählt nicht mit" if tf[0] != "?" else "Zeitebene unklar, zählt nicht"
        return z | {"ok": ("✔", GREEN), "signal": ("▲ LONG" if long_ else "▼ SHORT", GREEN if long_ else RED),
                    "entry": (price(c["entry"]), TEXT, c["entry"]), "sl": (price(c["sl"]), RED if c["sl"] else DIM, c["sl"]),
                    "tp": (price(c["tp"]), GREEN if c["tp"] else DIM, c["tp"]), "stand": (note, AMBER if new else DIM)}

    # ---------- je Markt ----------
    def facts(self, d: dict, rows: list[dict], sym: str | None) -> dict:
        """Alles zu einem Markt, sym=None: alle Märkte zusammen."""
        def mine(items):
            return [x for x in items if sym in (None, x["symbol"])]
        open_, done = mine(d.get("positionen", [])), mine(self.trades.get("closed", []))
        opened = mine(e for e in self.trades.get("verlauf", []) if e["art"] == "gemeinsam" and e.get("demo"))
        today = [x["pnl"] for x in done if is_today(x["closed_ts"])]
        sides = [r["z"]["signal"][0] for r in rows if not r.get("titel") and sym in (None, r["sym"])]
        return {"up": sum(x.endswith("LONG") for x in sides), "down": sum(x.endswith("SHORT") for x in sides), "offen": len(open_),
                "lot": round(sum(x["lot"] for x in open_), 2), "floating": sum(x["floating"] for x in open_) if open_ else None,
                "heute": sum(today) if today else None, "n": len(today), "gesamt": sum(x["pnl"] for x in done) if done else None,
                "letzter": opened[-1] if opened else None}

    def show_assets(self, d: dict, rows: list[dict]) -> None:
        """Tabelle je Markt und die Kacheln oben. Ist ein Markt gewählt, gelten die Kacheln nur für ihn."""
        table = []
        for sym in [*sorted(d.get("symbole") or SYMBOLS), None]:
            f = self.facts(d, rows, sym)
            z = {"markt": (NAMES[sym] if sym else "Gesamt", TEXT), "offen": (str(f["offen"] or "–"), TEXT, f["offen"]),
                 "lot": (f"{f['lot']:g}" if f["lot"] else "–", TEXT, f["lot"]), "floating": money(f["floating"]), "heute": money(f["heute"]),
                 "n": (str(f["n"] or "–"), TEXT, f["n"]), "gesamt": money(f["gesamt"]), "letzter": last_trade(f["letzter"], not sym)}
            if sym:
                z |= {"up": (f"▲ {f['up']}", GREEN, f["up"]), "down": (f"▼ {f['down']}", RED, f["down"])}
                table.append({"id": sym, "z": z, "balken": {"balken": (f["up"], f["down"])}})
            else:
                table.append({"id": "gesamt", "z": z, "summe": True})
        chosen = self.market or "gesamt"
        if self.markets_table.selected != chosen:
            self.markets_table.selected = chosen
            self.markets_table.rows = []  # Markierung neu zeichnen
        self.markets_table.set_rows(table)
        if (height := self.markets_table.row_height * len(table)) != int(self.markets_table.body["height"]):
            self.markets_table.body.config(height=height)

        f, k, about = self.facts(d, rows, self.market), d.get("konto", {}), f" {coin(self.market)}" if self.market else ""
        for key, title in (("heute", "Gewinn heute"), ("floating", "Floating"), ("trades", "Offene Trades"), ("letzter", "Letzter Trade"),
                           ("long", "Long / Short")):
            self.tile_titles[key].config(text=title + about)
        today = f["heute"] or 0.0
        base = k.get("guthaben", 0) - (self.facts(d, rows, None)["heute"] or 0.0)  # Kontostand heute früh
        self.tiles["heute"].config(text=f"{today:+.2f} USD" + (f"  ({100 * today / base:+.2f} %)" if base else ""), fg=money(today)[1])
        self.tiles["floating"].config(text=f"{f['floating'] or 0:+.2f} USD", fg=money(f["floating"] or 0.0)[1])
        self.tiles["trades"].config(text=f"{f['offen']}  ({f['lot']:g} Lot)" if f["offen"] else "0")
        text, color, _ = last_trade(f["letzter"], not self.market)
        self.tiles["letzter"].config(text=text, fg=color)
        self.tiles["long"].config(text=f"▲ {f['up']}", fg=GREEN)
        self.short_label.config(text=f"▼ {f['down']}", fg=RED)
        for sym, b in self.chips.items():
            b.config(bg=BLUE if sym == self.market else LINE)

    # ---------- Reiter "Historie" ----------
    def _bar(self, page) -> tk.Frame:
        bar = tk.Frame(page, bg=CARD, pady=3)
        bar.pack(fill="x")
        return bar

    def _choices(self, bar, names: dict, cmd, side="left") -> dict:
        """Reihe von Knöpfen, von denen einer gewählt ist: {Schlüssel: Knopf}."""
        out, box = {}, tk.Frame(bar, bg=CARD)
        box.pack(side=side, padx=6)
        for key, title in names.items():
            out[key] = b = self._button(box, title, lambda k=key: cmd(k), LINE)
            b.config(font=(FONT, 9, "bold"), padx=10, pady=1)
            b.pack(side="left", padx=(0, 4))
        return out

    @staticmethod
    def _mark(buttons: dict, chosen) -> None:
        for key, b in buttons.items():
            b.config(bg=BLUE if key == chosen else LINE)

    def _history_tab(self, tabs) -> None:
        page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Historie")
        bar = self._bar(page)
        self.span, self.period, self.detail = "tag", None, "streams"
        self.span_buttons = self._choices(bar, {"tag": "Tage", "woche": "Wochen", "monat": "Monate"}, self.choose_span)
        self.period_note = tk.Label(bar, bg=CARD, fg=DIM, font=(FONT, 9))
        self.period_note.pack(side="left", padx=8)
        self.detail_buttons = self._choices(bar, {"streams": "Nach Stream", "trades": "Einzelne Trades"}, self.choose_detail, "right")
        self.periods = Table(page, [("zeit", "Zeitraum", 125, 0), ("n", "Trades", 60, 0), ("gut", "Gewonnen", 80, 0), ("schlecht", "Verloren", 75, 0),
                                    ("quote", "Quote", 60, 0), ("gesamt", "Ergebnis", 95, 1), ("prozent", "Vom Konto", 80, 0),
                                    ("bester", "Bester Stream", 150, 2)], on_click=lambda i, _: self.choose_period(i), row_height=24,
                             bold=("zeit", "gesamt"))
        self.by_stream = Table(page, [("nr", "Nr.", 45, 0), ("name", "Stream", 210, 3), ("n", "Trades", 60, 0), ("gut", "Gewonnen", 80, 0),
                                      ("schlecht", "Verloren", 75, 0), ("quote", "Quote", 60, 0), ("gesamt", "Ergebnis", 95, 1)],
                               sort=("gesamt", True), row_height=24, bold=("name", "gesamt"))
        self.by_trade = Table(page, [("zu", "Geschlossen", 100, 0), ("nr", "Nr.", 45, 0), ("name", "Stream", 180, 3), ("markt", "Markt", 82, 0),
                                     ("signal", "Signal", 75, 0), ("lot", "Lot", 60, 0), ("grund", "Ende", 110, 0), ("gesamt", "Ergebnis", 95, 1)],
                              row_height=24, bold=("name", "gesamt"))
        self.periods.pack(side="left", fill="both", expand=True)

    def choose_span(self, span: str) -> None:
        self.span, self.period = span, None
        self.show_profit()

    def choose_period(self, key: str) -> None:
        self.period = None if self.period == key else key  # noch einmal klicken: wieder alle
        self.show_profit()

    def choose_detail(self, what: str) -> None:
        self.detail = what
        self.show_profit()

    @staticmethod
    def _sum_cells(xs: list[dict]) -> dict:
        r = stats.summary([x["pnl"] for x in xs])
        return {"n": (str(r["n"]), TEXT, r["n"]), "gut": (str(r["gut"]), GREEN, r["gut"]), "schlecht": (str(r["schlecht"]), RED, r["schlecht"]),
                "quote": (f"{r['quote']:.0f} %", TEXT, r["quote"]) if r["n"] else ("–", DIM, None), "gesamt": money(r["summe"])}

    def show_profit(self) -> None:
        """Links ein Zeitraum je Zeile, rechts die Streams oder Trades des angeklickten Zeitraums."""
        done = [x for x in self.trades.get("closed", []) if self.market in (None, x["symbol"])]
        everything = stats.by_period(self.trades.get("closed", []), self.span)
        groups = stats.by_period(done, self.span)
        rows, balance = [], read_json(STATUS_FILE, {}).get("konto", {}).get("guthaben", 0)
        for key in sorted(everything, reverse=True):
            balance -= sum(x["pnl"] for x in everything[key])  # Kontostand davor, soweit er vom Bot kommt
            if key not in groups:
                continue
            xs = groups[key]
            total, best = sum(x["pnl"] for x in xs), max(stats.by_stream(xs).items(), key=lambda g: sum(x["pnl"] for x in g[1]))
            top = sum(x["pnl"] for x in best[1])
            rows.append({"id": key, "z": self._sum_cells(xs) | {
                "zeit": (stats.period_name(key, self.span), TEXT, key),
                "prozent": (f"{100 * total / balance:+.2f} %", money(total)[1], total / balance) if balance > 0 else ("–", DIM, None),
                "bester": (f"{best[0]}  {top:+.2f}", GREEN, top) if top > 0 else ("keiner im Plus", DIM, top)}})
        self.periods.selected = self.period
        self.periods.rows = []  # Markierung neu zeichnen
        self.periods.set_rows(rows)
        chosen = groups.get(self.period, []) if self.period else done
        name = stats.period_name(self.period, self.span) if self.period else "alle Tage zusammen (Zeitraum anklicken)"
        self.period_note.config(text=f"Rechts: {name}" + (f", nur {NAMES[self.market]}" if self.market else ""))
        self._mark(self.span_buttons, self.span)
        self._mark(self.detail_buttons, self.detail)
        shown, hidden = (self.by_stream, self.by_trade) if self.detail == "streams" else (self.by_trade, self.by_stream)
        hidden.pack_forget()
        shown.pack(side="left", fill="both", expand=True, padx=(8, 0))
        numbers = {x["name"]: x["nr"] for x in all_streams()}
        self.by_stream.set_rows([{"id": n, "z": self._sum_cells(xs) | {"nr": (str(numbers.get(n) or "–"), TEXT, numbers.get(n)), "name": (n, TEXT)}}
                                 for n, xs in stats.by_stream(chosen).items()])
        ends = {e.get("position"): e["status"] for e in self.trades.get("verlauf", []) if e.get("position")}
        self.by_trade.set_rows([self._closed_row(x, numbers, ends) for x in sorted(chosen, key=lambda x: -x["closed_ts"])[:500]])
        self.show_times()

    @staticmethod
    def _closed_row(x: dict, numbers: dict, ends: dict) -> dict:
        long_, name = x["direction"] == "long", " + ".join(x["streams"])
        return {"id": x["position"], "z": {
            "zu": (time.strftime("%d.%m. %H:%M", time.localtime(x["closed_ts"])), TEXT, x["closed_ts"]),
            "nr": (str(numbers.get(name) or "–"), TEXT, numbers.get(name)), "name": (name, TEXT), "markt": (coin(x["symbol"]), TEXT),
            "signal": ("▲ Long" if long_ else "▼ Short", GREEN if long_ else RED), "lot": (f"{x['volume']:g}", TEXT, x["volume"]),
            "grund": (ends.get(x["position"], "–"), DIM), "gesamt": money(x["pnl"])}}

    # ---------- Reiter "Beste Handelszeiten" ----------
    def _times_tab(self, tabs) -> None:
        page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Beste Handelszeiten")
        bar = self._bar(page)
        self.clock_mode = "stunde"
        self.clock_buttons = self._choices(bar, {"stunde": "Uhrzeit", "wochentag": "Wochentag"}, self.choose_clock)
        self.clock_note = tk.Label(bar, bg=CARD, fg=DIM, font=(FONT, 9))
        self.clock_note.pack(side="left", padx=8)
        self.times = Table(page, [("zeit", "Einstieg", 120, 0), ("n", "Demo-Trades", 100, 0), ("gut", "Gewonnen", 85, 0), ("schlecht", "Verloren", 80, 0),
                                  ("quote", "Quote", 65, 0), ("gesamt", "Ergebnis USD", 110, 1), ("pn", "Papier-Signale", 110, 0),
                                  ("pquote", "Quote Papier", 100, 0), ("pr", "Papier im Schnitt", 125, 1)], row_height=24, bold=("zeit", "gesamt"))
        self.times.pack(fill="both", expand=True)

    def choose_clock(self, mode: str) -> None:
        self.clock_mode = mode
        self.show_times()

    def show_times(self) -> None:
        def mine(items):
            return [x for x in items if self.market in (None, x["symbol"])]
        demo = stats.by_clock(mine(self.trades.get("closed", [])), self.clock_mode)
        paper = stats.by_clock(mine(stats.paper(self.trades)), self.clock_mode)
        rows = []
        for key in sorted(set(demo) | set(paper)):
            p = stats.summary([e["R"] for e in paper.get(key, [])])
            rows.append({"id": key, "z": self._sum_cells(demo.get(key, [])) | {
                "zeit": (stats.clock_name(key, self.clock_mode), TEXT, key), "pn": (str(p["n"] or "–"), TEXT, p["n"]),
                "pquote": (f"{p['quote']:.0f} %", TEXT, p["quote"]) if p["n"] else ("–", DIM, None),
                "pr": (f"{p['summe'] / p['n']:+.2f} R", money(p["summe"])[1], p["summe"] / p["n"]) if p["n"] else ("–", DIM, None)}})
        self.times.set_rows(rows)
        self._mark(self.clock_buttons, self.clock_mode)
        days = len(stats.by_period(self.trades.get("closed", []), "tag"))
        self.clock_note.config(text=f"Bisher Daten von {days} Tagen. Aussagekräftig wird es ab etwa 30 Trades je Zeile." if days < 30 else
                               "Unter etwa 30 Trades je Zeile ist das Ergebnis noch Zufall.")

    # ---------- Reiter "Auswertung" ----------
    def _rating_tab(self, tabs) -> None:
        self.rating_page = page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Auswertung")
        self.rating_note = tk.Label(page, bg=CARD, fg=DIM, font=(FONT, 9), anchor="w", text=(
            "„Handeln“ und „Beobachten“ anklicken schaltet um.  Handeln AUS = der Stream wird weiter gemessen, aber nur auf Papier.  "
            "Beobachten AUS = er wird gar nicht mehr geöffnet.  Rot = mindestens 3 Verlusttage in Folge."))
        self.rating_note.pack(fill="x", padx=8, pady=(4, 2))
        self.rating = Table(page, [("nr", "Nr.", 45, 0), ("name", "Stream", 210, 3), ("handeln", "Handeln", 75, 0), ("an", "Beobachten", 90, 0),
                                   ("n", "Trades", 60, 0), ("quote", "Quote", 60, 0), ("heute", "Heute", 80, 1), ("tage", "Letzte 5 Tage (heute rechts)", 290, 2),
                                   ("folge", "Verlusttage", 90, 0), ("gesamt", "Insgesamt", 95, 1), ("pquote", "Papier-Quote", 110, 0),
                                   ("pr", "Papier", 80, 0)], on_click=self.click_rating, sort=("gesamt", True), row_height=22,
                            bold=("name", "gesamt", "handeln", "an"))
        self.rating.pack(fill="both", expand=True)

    def click_rating(self, nr: int, col: str) -> None:
        key = {"handeln": "handeln", "an": "aktiv"}.get(col)
        if key:
            save_streams([{**x, key: not x.get(key, True)} if x["nr"] == nr else x for x in all_streams()])
            self.fill_pool()
            self.show_rating()

    def show_rating(self) -> None:
        closed, paper = self.trades.get("closed", []), stats.paper(self.trades)
        rows = []
        for x in [x for x in all_streams() if x.get("kategorie") != "info"]:
            mine = [t for t in closed if x["name"] in t["streams"]]
            p = stats.summary([e["R"] for e in paper if x["name"] in e["streams"]])
            days, streak = stats.last_days(mine, 5), stats.losing_days(mine)
            on, trade, ea = x.get("aktiv", True), x.get("handeln", True), x.get("kategorie") == "ea"
            z = self._sum_cells(mine) if mine else {k: ("–", DIM, None) for k in ("n", "quote", "gesamt")}
            rows.append({"id": x["nr"], "z": z | {
                "nr": (str(x["nr"]), TEXT, x["nr"]), "name": (("EA: " if ea else "") + x["name"], RED if streak >= 3 else TEXT if on else DIM),
                "handeln": ("AN" if trade else "AUS", GREEN if trade else RED), "an": ("AN" if on else "AUS", GREEN if on else RED),
                "heute": money(days[-1]), "tage": ("   ".join("–" if d is None else f"{d:+.0f}" for d in days),
                                                   money(sum(d or 0 for d in days))[1], sum(d or 0 for d in days)),
                "folge": (str(streak or "–"), RED if streak >= 3 else TEXT, streak),
                "pquote": (f"{p['quote']:.0f} % von {p['n']}", TEXT, p["quote"]) if p["n"] else ("–", DIM, None),
                "pr": (f"{p['summe']:+.1f} R", money(p["summe"])[1], p["summe"]) if p["n"] else ("–", DIM, None)}})
        self.rating.set_rows(rows)

    # ---------- Reiter "Trades und Signale", "Einzelne Streams" ----------
    def show_history(self, floating: dict[int, float]) -> None:
        for key, table in self.history.items():
            items = [e for e in self.trades.get("verlauf", []) if e["art"] == key and self.market in (None, e["symbol"])]
            table.set_rows([self._trade_row(e, floating) for e in reversed(items[-300:])])

    @staticmethod
    def _trade_row(e: dict, floating: dict[int, float]) -> dict:
        def clock(ts):
            return time.strftime("%d.%m. %H:%M", time.localtime(ts)) if ts else "–"
        value = e.get("geld", e.get("R", 0))
        if e["status"] == "ausgelassen":
            result = ("kein Trade", DIM)
        elif e["status"] == "wartet":
            result = ("Limit-Order wartet", AMBER)
        elif e["status"] != "läuft":
            amount = f"{e['geld']:+.2f} USD" if "geld" in e else f"{e.get('R', 0):+.1f} R"
            mark = {"SL": "✖ SL"}.get(e["status"], ("✔ " if e["status"].startswith("TP") else "") + e["status"])
            result = (f"{mark}  {amount}", GREEN if value > 0 else RED if value < 0 else DIM, value)
        elif "hinweis" in e:
            result = ("läuft auf Papier", DIM)
        elif (f := floating.get(e.get("position"))) is not None:
            result = ((f"TP{e['ziele']} ✔, " if e.get("ziele") else "") + f"läuft  {f:+.2f} USD", AMBER, f)
        else:
            result = ("läuft", AMBER)
        if e["demo"]:
            kind = f"{'Limit' if e.get('order') else 'Demo'} {e['lot']:g} Lot" + (f", Stufe {e['stufe']}" if e.get("stufe") else "")
        else:
            why = e.get("hinweis", "")
            kind = f"Limit {e['lot']:g} Lot" if e["status"] == "wartet" else ("" if e["status"] == "ausgelassen" else "Papier: ") + (re.sub(r"Spread zu groß \((\d+ %).*", r"Spread \1 vom SL", why) if why else "nur messen")
        if len(e.get("tps", [])) > 1 and (e["demo"] or e["status"] == "wartet"):
            kind += f", {len(e['tps'])} Ziele"
        long_, risk = e["richtung"] == "long", abs(e["entry"] - e["sl"])
        ratio = abs(e["tp"] - e["entry"]) / risk if risk else None
        return {"id": e.get("id", 0), "z": {
            "id": (str(e.get("id", "")), DIM, e.get("id", 0)), "auf": (clock(e["ts"]), TEXT, e["ts"]),
            "signal": ("▲ Long" if long_ else "▼ Short", GREEN if long_ else RED), "markt": (coin(e["symbol"]), TEXT),
            "entry": (price(e["entry"]), TEXT, e["entry"]), "sl": (price(e["sl"]), RED, e["sl"]), "tp": (price(e["tp"]), GREEN, e["tp"]),
            "crv": (f"1 : {ratio:.1f}".replace(".", ",") if ratio else "–", TEXT, ratio),
            "stream": (f"{'+'.join(map(str, e['nr']))}  {' + '.join(e['streams'])}", TEXT, e["nr"][0] if e["nr"] else 0), "art": (kind, DIM),
            "status": result, "zu": (clock(e.get("ende")), DIM, e.get("ende")), "bild": ("zeigen", BLUE) if e.get("bild") else ("–", DIM), "sehen": ("ansehen", BLUE)}}
