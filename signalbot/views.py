"""Anzeigen des Bedienfensters: Tabelle je Markt, Streams, Trades, Gewinn pro Tag und das kleine Stream-Fenster."""
from __future__ import annotations

import re
import time
import tkinter as tk
import webbrowser

from .common import PREVIEW_DIR, RELOAD_FILE, STATUS_FILE, read_json, write_json
from .levels import DEFAULTS, coin, fmt as price
from .pool import all_streams, save_streams
from .table import BLUE, CARD, DIM, FONT, GREEN, LINE, RED, TEXT, Table

BG, AMBER = "#12161f", "#f0a020"
SYMBOLS = list(DEFAULTS["lots"])
NAMES = {"BTCUSD": "Bitcoin", "ETHUSD": "Ethereum", "XRPUSD": "XRP", "SOLUSD": "Solana", "ADAUSD": "Cardano (ADA)",
         "DOGEUSD": "Dogecoin", "XAUUSD": "Gold"}
EA_TITLE = "TRADING-BOTS VON ANDEREN"
PROBLEMS = ("eingefroren", "wartet", "unscharf", "Seite", "verdeckt")  # hier hilft vielleicht neu laden

# (Schlüssel, Titel, Breite, dehnbar)
STREAM_COLUMNS = (("nr", "Nr.", 45, 0), ("ok", "", 30, 0), ("name", "Stream", 220, 3), ("markt", "Markt", 65, 0), ("tf", "Zeit", 62, 0),
                  ("signal", "Signal", 90, 0), ("entry", "Einstieg", 95, 1), ("sl", "Stop-Loss", 95, 1), ("tp", "Take-Profit", 95, 1),
                  ("stand", "Stand", 225, 3), ("sehen", "Ansehen", 88, 0), ("neu", "Neu laden", 88, 0))
MARKET_COLUMNS = (("markt", "Markt", 115, 0), ("balken", "Long / Short", 260, 4), ("up", "Long", 55, 0), ("down", "Short", 55, 0),
                  ("offen", "Offen", 55, 0), ("lot", "Lot offen", 75, 0), ("floating", "Floating", 95, 1), ("heute", "Heute", 95, 1),
                  ("n", "Trades heute", 95, 0), ("gesamt", "Insgesamt", 95, 1), ("letzter", "Letzter Trade", 170, 1))
HISTORY = (("id", "Nr.", 45, 0), ("auf", "Auf", 95, 0), ("signal", "Signal", 75, 0), ("markt", "Markt", 60, 0), ("entry", "Einstieg", 85, 1),
           ("sl", "Stop-Loss", 85, 1), ("tp", "Take-Profit", 85, 1), ("crv", "Chance-Risiko", 100, 0), ("stream", "Stream", 170, 3),
           ("art", "Art", 165, 1), ("status", "Ergebnis", 165, 2), ("zu", "Zu", 95, 0), ("sehen", "Ansehen", 88, 0))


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
        self.tool_note.config(text="Wird neu geladen: Nr. " + ", ".join(map(str, numbers)) if numbers else "Kein Stream mit Problem", fg=AMBER)

    def reload_selected(self) -> None:
        if ids := self.table.selected_ids():
            self.reload([ids[0][0]])
        else:
            self.tool_note.config(text="Bitte zuerst eine Zeile in der Tabelle anklicken", fg=AMBER)

    def reload_problems(self) -> None:
        self.reload([r["id"][0] for r in self.table.rows if r["id"] and any(p in r["z"]["stand"][0] for p in PROBLEMS)])

    def click_stream(self, row_id: tuple, col: str) -> None:
        if col == "neu":
            self.reload([row_id[0]])
        elif col == "sehen":
            self.view(row_id[0])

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
        self.tool_note.config(text=f"Stream {nr} pausiert. Wieder an: Reiter „Streams“, Haken „benutzen“", fg=AMBER)

    def stream_menu(self, row_id: tuple) -> list:
        nr = row_id[0]
        return [("Mini-Ansicht", lambda: self.view(nr)), ("Große Ansicht", lambda: self.view(nr, small=False)),
                ("In YouTube öffnen", lambda: self.open_youtube(nr)), ("↻  Neu laden", lambda: self.reload([nr])), None,
                ("Link kopieren", lambda: self.copy(self.stream_entry(nr).get("url", ""))),
                ("Bearbeiten", lambda: self.edit_stream(nr)), ("Pausieren", lambda: self.pause_stream(nr))]

    def trade_streams(self, kind: str, trade_id: int) -> list[int]:
        e = next((e for e in self.trades.get("verlauf", []) if e["art"] == kind and e.get("id") == trade_id), {})
        return [nr for nr in e.get("nr", []) if nr]

    def click_trade(self, kind: str, trade_id: int, col: str = "sehen") -> None:
        if col in ("sehen", "status") and (numbers := self.trade_streams(kind, trade_id)):
            self.view(numbers[0])

    def trade_menu(self, kind: str, trade_id: int) -> list:
        return [(f"Stream {nr}: {what}", lambda f=f, n=nr: f(n)) for nr in self.trade_streams(kind, trade_id)
                for what, f in (("Mini-Ansicht", self.view), ("In YouTube öffnen", self.open_youtube))]

    def choose_market(self, sym: str | None) -> None:
        self.market = None if sym == "gesamt" else sym
        self.history_stamp = 0.0  # auch Trades und Gewinne neu zeigen
        self.refresh()

    # ---------- Tabelle der Streams ----------
    def stream_rows(self, d: dict) -> list[dict]:
        out, watched, eas = [], d.get("symbole", []), self.ea_numbers()
        for name, r in sorted(d.get("streams", {}).items(), key=lambda x: (x[1].get("nr") in eas, x[1].get("nr", 0))):
            nr = r.get("nr", 0)
            if nr in eas and not any(x.get("titel") for x in out):
                out.append({"id": None, "sym": "", "titel": True, "z": {"nr": (EA_TITLE, BLUE)}})
            charts = {k: v for k, v in r.get("charts", {}).items() if k in watched}
            for sym, c in (charts or {k: {} for k in self.stream_charts.get(nr, []) if k in watched} or {"": {}}).items():
                out.append({"id": (nr, sym), "sym": sym, "z": self._stream_cells(name, nr, sym, c, r["stand"])})
        return out

    @staticmethod
    def _stream_cells(name: str, nr: int, sym: str, c: dict, state: str) -> dict:
        tf = (c.get("tf") or "?") + (" ↻" if c.get("wechselt") else "") if c else ""
        z = {"nr": (str(nr), TEXT, nr), "name": (name, TEXT), "markt": (coin(sym), TEXT), "tf": (tf, TEXT if "richtung" in c else DIM),
             "sehen": ("ansehen", BLUE), "neu": ("neu laden", BLUE)}
        if "richtung" not in c:
            stand = c.get("grund") or state
            icon, color = (("❄", BLUE) if "froren" in stand else ("✖", RED) if "verdeckt" in stand or "passen nicht" in stand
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
        for sym in [*(d.get("symbole") or SYMBOLS), None]:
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

        f, k, about = self.facts(d, rows, self.market), d.get("konto", {}), f" {NAMES[self.market]}" if self.market else ""
        for key, title in (("heute", "Gewinn heute"), ("floating", "Floating"), ("trades", "Offene Trades"), ("letzter", "Letzter Trade"),
                           ("long", "Long / Short")):
            self.tile_titles[key].config(text=title + about)
        today = f["heute"] or 0.0
        base = k.get("guthaben", 0) - (self.facts(d, rows, None)["heute"] or 0.0)  # Kontostand heute früh
        self.tiles["heute"].config(text=f"{today:+.2f}" + (f"  ({100 * today / base:+.2f} %)" if base else ""), fg=money(today)[1])
        self.tiles["floating"].config(text=f"{f['floating'] or 0:+.2f}", fg=money(f["floating"] or 0.0)[1])
        self.tiles["trades"].config(text=f"{f['offen']}  ({f['lot']:g} Lot)" if f["offen"] else "0")
        text, color, _ = last_trade(f["letzter"], not self.market)
        self.tiles["letzter"].config(text=text, fg=color)
        if self.market:
            self.tiles["long"].config(text=f"▲ {f['up']}   ▼ {f['down']}", fg=GREEN if f["up"] > f["down"] else RED if f["down"] > f["up"] else TEXT)
        else:  # verschiedene Märkte nicht zusammenzählen
            self.tiles["long"].config(text="Markt anklicken", fg=DIM)
        for sym, b in self.chips.items():
            b.config(bg=BLUE if sym == self.market else LINE)

    # ---------- Reiter "Gewinn pro Tag" ----------
    def _profit_tab(self, tabs) -> None:
        page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Gewinn pro Tag")
        self.days = Table(page, [("tag", "Tag", 80, 0), ("n", "Trades", 65, 0), ("gut", "Gewonnen", 85, 0), ("schlecht", "Verloren", 80, 0)]
                          + [(x, NAMES[x].split(" ")[0], 85, 1) for x in SYMBOLS] + [("gesamt", "Gesamt", 95, 1), ("prozent", "Vom Konto", 90, 0)],
                          row_height=24, bold=("tag", "gesamt"))
        self.by_stream = Table(page, [("nr", "Nr.", 45, 0), ("name", "Stream", 260, 3), ("n", "Trades", 70, 0), ("gut", "Gewonnen", 90, 0),
                                      ("quote", "Quote", 70, 0), ("heute", "Heute", 95, 1), ("gesamt", "Insgesamt", 95, 1)],
                               sort=("gesamt", True), row_height=24, bold=("name", "gesamt"))
        self.days.place(relx=0, rely=0, relwidth=1, relheight=0.38)
        self.by_stream.place(relx=0, rely=0.4, relwidth=1, relheight=0.6)

    def show_profit(self) -> None:
        """Eine Zeile je Tag, darunter eine je Stream."""
        everything, days, names = {}, {}, {}
        for x in self.trades.get("closed", []):
            day = time.strftime("%Y%m%d", time.localtime(x["closed_ts"]))
            everything[day] = everything.get(day, 0.0) + x["pnl"]
            if self.market in (None, x["symbol"]):
                days.setdefault(day, []).append(x)
                names.setdefault(" + ".join(x["streams"]), []).append(x)
        rows, balance = [], read_json(STATUS_FILE, {}).get("konto", {}).get("guthaben", 0)
        for day in sorted(everything, reverse=True):
            balance -= everything[day]  # Kontostand vor diesem Tag, soweit er vom Bot kommt
            if day not in days:
                continue
            xs = [x["pnl"] for x in days[day]]
            won, lost = sum(v > 0 for v in xs), sum(v < 0 for v in xs)
            z = {"tag": (f"{day[6:]}.{day[4:6]}.", TEXT, int(day)), "n": (str(len(xs)), TEXT, len(xs)), "gut": (str(won), GREEN, won),
                 "schlecht": (str(lost), RED, lost), "gesamt": money(sum(xs)),
                 "prozent": (f"{100 * sum(xs) / balance:+.2f} %", money(sum(xs))[1], sum(xs) / balance) if balance > 0 else ("–", DIM, None)}
            for sym in SYMBOLS:
                part = [x["pnl"] for x in days[day] if x["symbol"] == sym]
                z[sym] = money(sum(part) if part else None)
            rows.append({"id": day, "z": z})
        self.days.set_rows(rows)
        numbers, rows = {x["name"]: x["nr"] for x in all_streams()}, []
        for name, xs in names.items():
            won, today = sum(x["pnl"] > 0 for x in xs), [x["pnl"] for x in xs if is_today(x["closed_ts"])]
            nr = numbers.get(name)
            rows.append({"id": name, "z": {
                "nr": (str(nr or "–"), TEXT, nr), "name": (name, TEXT), "n": (str(len(xs)), TEXT, len(xs)), "gut": (str(won), GREEN, won),
                "quote": (f"{100 * won / len(xs):.0f} %", TEXT, won / len(xs)), "heute": money(sum(today) if today else None),
                "gesamt": money(sum(x["pnl"] for x in xs))}})
        self.by_stream.set_rows(rows)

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
        if e["status"] != "läuft":
            amount = f"{e['geld']:+.2f} USD" if "geld" in e else f"{e.get('R', 0):+.1f} R"
            mark = {"TP": "✔ TP", "SL": "✖ SL"}.get(e["status"], e["status"])
            result = (f"{mark}  {amount}", GREEN if value > 0 else RED if value < 0 else DIM, value)
        elif "hinweis" in e:
            result = ("läuft auf Papier", DIM)
        elif (f := floating.get(e.get("position"))) is not None:
            result = (f"läuft  {f:+.2f} USD", AMBER, f)
        else:
            result = ("läuft", AMBER)
        if e["demo"]:
            kind = f"Demo {e['lot']:g} Lot" + (f", Stufe {e['stufe']}" if e.get("stufe") else "")
        else:
            why = e.get("hinweis", "")
            kind = "Papier: " + (re.sub(r"Spread zu groß \((\d+ %).*", r"Spread \1 vom SL", why) if why else "nur messen")
        long_, risk = e["richtung"] == "long", abs(e["entry"] - e["sl"])
        ratio = abs(e["tp"] - e["entry"]) / risk if risk else None
        return {"id": e.get("id", 0), "z": {
            "id": (str(e.get("id", "")), DIM, e.get("id", 0)), "auf": (clock(e["ts"]), TEXT, e["ts"]),
            "signal": ("▲ Long" if long_ else "▼ Short", GREEN if long_ else RED), "markt": (coin(e["symbol"]), TEXT),
            "entry": (price(e["entry"]), TEXT, e["entry"]), "sl": (price(e["sl"]), RED, e["sl"]), "tp": (price(e["tp"]), GREEN, e["tp"]),
            "crv": (f"1 : {ratio:.1f}".replace(".", ",") if ratio else "–", TEXT, ratio),
            "stream": (f"{'+'.join(map(str, e['nr']))}  {' + '.join(e['streams'])}", TEXT, e["nr"][0] if e["nr"] else 0), "art": (kind, DIM),
            "status": result, "zu": (clock(e.get("ende")), DIM, e.get("ende")), "sehen": ("ansehen", BLUE)}}
