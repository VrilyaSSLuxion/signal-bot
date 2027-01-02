"""Anzeigen des Bedienfensters: Tabelle je Markt, Streams, Trades, Gewinn pro Tag und das kleine Stream-Fenster."""
from __future__ import annotations

import json
import os
import re
import time
import tkinter as tk
from tkinter import ttk
import webbrowser

from . import auswertung as stats, speicher
from .common import SHARP_FILE, MESSAGE_FILE, ORDER_DIR, PICTURE_DIR, PREVIEW_DIR, RELOAD_FILE, STATUS_FILE, load_switches, read_json, write_json
from .levels import DEFAULTS, coin, fmt as price, market_group, next_ladder
from .kurs import LiveChart, LivePrices
from .pool import all_streams, save_streams
from .bild import Page, Tabs, Zoom, button, place
from .stil import AMBER, BG, BLUE, CARD, DIM, EDGE, FONT, GOLD, GREEN, HEAD, LINE, PAPER_BAD, PAPER_GOOD, RED, TEXT, paint
from .table import Table

KINDS = {"": "Alle", "signal": "Signale", "trade": "Trades", "warnung": "Warnungen", "technik": "Technik"}
SYMBOLS = sorted(DEFAULTS["lots"], key=lambda s: (market_group(s) == "forex", s))  # erst die Coins, dann Gold und Silber
GROUPS = {"krypto": "Krypto", "forex": "Forex"}
NAMES = {"ADAUSD": "ADA (Cardano)", "BTCUSD": "BTC (Bitcoin)", "DOGEUSD": "DOGE (Dogecoin)", "ETHUSD": "ETH (Ethereum)", "SOLUSD": "SOL (Solana)",
         "XAGUSD": "XAG (Silber)", "XAUUSD": "XAU (Gold)", "XRPUSD": "XRP (Ripple)"}
EA_TITLE = "TRADING-BOTS VON ANDEREN"
LIVE_TITLE = "LIVE-TRADING, HIER HANDELN MENSCHEN"
INFO_TITLE = "HEATMAP UND ORDERBUCH, NUR ZUM ANSEHEN"
PROBLEMS = ("eingefroren", "nicht live", "wartet", "unscharf", "Seite", "verdeckt")  # hier hilft vielleicht neu laden

# (Schlüssel, Titel, Breite, dehnbar)
STREAM_COLUMNS = (("nr", "Nr.", 45, 0), ("ok", "", 30, 0), ("name", "Stream", 220, 3), ("markt", "Markt", 82, 0), ("live", "Live", 72, 0), ("tf", "Zeit", 62, 0),
                  ("signal", "Signal", 90, 0), ("entry", "Einstieg", 95, 1), ("sl", "Stop-Loss", 95, 1), ("tp", "Take-Profit", 95, 1),
                  ("stand", "Stand", 215, 3), ("sehen", "Ansehen", 88, 0), ("neu", "Neu laden", 88, 0))
MARKET_COLUMNS = (("markt", "Markt", 130, 0), ("balken", "Long / Short", 260, 4), ("up", "Long", 55, 0), ("down", "Short", 55, 0),
                  ("offen", "Offen", 55, 0), ("lot", "Lot offen", 75, 0), ("floating", "Floating", 95, 1), ("heute", "Heute", 95, 1),
                  ("n", "Trades heute", 95, 0), ("gesamt", "Insgesamt", 95, 1), ("letzter", "Letzter Trade", 170, 1))
HISTORY = (("id", "Nr.", 42, 0), ("auf", "Auf", 88, 0), ("signal", "Signal", 66, 0), ("markt", "Markt", 82, 0), ("entry", "Einstieg", 78, 1),
           ("sl", "Stop-Loss", 78, 1), ("tp", "Take-Profit", 78, 1), ("crv", "Risk-Reward", 78, 0), ("lot", "Lot", 88, 0), ("stream", "Stream", 122, 2),
           ("art", "Art", 86, 1), ("erkannt", "Erkannt an", 82, 0), ("mart", "Martingale", 76, 0), ("status", "Ergebnis", 178, 5), ("zu", "Zu", 88, 0), ("bild", "Bild", 56, 0), ("sehen", "Ansehen", 66, 0), ("mt5", "In MT5", 80, 0))


def fits(chosen: str | None, sym: str) -> bool:
    """Gehört der Markt zur Auswahl? None = alle, sonst ein Markt oder eine Gruppe (Krypto, Forex)."""
    return chosen in (None, sym) or (chosen in GROUPS and bool(sym) and market_group(sym) == chosen)


def lot_size(e: dict, lots: dict[int, float]) -> tuple:
    """Zelle für die Lotgröße. Ist ein Teil beim Ziel schon zu, steht da, was noch offen ist: „0.88 von 1.33“."""
    if not (e["demo"] or e["status"] == "wartet"):
        return "–", DIM, None
    rest = lots.get(e.get("position")) if e["status"] == "läuft" else None
    return f"{rest:g} von {e['lot']:g}" if rest is not None and rest < e["lot"] - 1e-6 else f"{e['lot']:g}", TEXT, e["lot"]


def martingale(e: dict) -> tuple:
    """Zelle für die Martingale-Stufe: „3 von 9“. Ältere Trades kennen nur ihre Stufe, nicht die Höchstzahl."""
    if not (e["demo"] or e["status"] == "wartet") or not (e.get("stufen") or e.get("stufe")):
        return "–", DIM, None
    step = e.get("stufe", 0) + 1
    return f"{step} von {max(step, e['stufen'])}" if e.get("stufen") else f"Stufe {step}", AMBER if step > 1 else DIM, step


CHECKS = {"kerzen": ("Kerzen", {"passt": "Kerzen passen", "falsch": "Kerzen passen nicht", "unklar": "Kerzen erkannt, die neuesten fehlten", "nein": "Kerzen nicht erkannt", "aus": "Kerzenvergleich aus"}),
          "uhr": ("Uhr", {"passt": "Uhr im Bild stimmt", "falsch": "Uhr im Bild geht falsch", "nein": "keine Uhr im Bild"}),
          "kurs": ("Kurs", {"passt": "Kurs im Bild stimmt", "falsch": "Kurs im Bild weicht ab", "nein": "kein Kurs lesbar"}),
          "youtube": ("YouTube", {"passt": "YouTube sagt live"})}
READ_FROM = {"level": "Tafel mit Einstieg, Stop-Loss und Ziel", "schild": "Kauf- oder Verkauf-Schild im Chart", "pfeil": "Pfeil im Chart", "tabelle": "Tabelle mit der offenen Position"}


def checked(e: dict) -> tuple:
    """Zelle: woran der Stream beim Signal als live erkannt wurde. Ältere Signale wissen das nicht."""
    x = e.get("erkannt") or {}
    good = [name for key, (name, _) in CHECKS.items() if x.get(key) == "passt"]
    if not x:
        return "–", DIM, None
    return " + ".join(good[:2]) or "unsicher", GREEN if good else AMBER, len(good)


def check_text(e: dict) -> str:
    """Alle Prüfungen in einer Zeile: was gepasst hat und was nicht ging."""
    x = e.get("erkannt") or {}
    parts = [("✔ " if x[key] == "passt" else "✖ " if x[key] == "falsch" else "–  ") + words[x[key]] for key, (_, words) in CHECKS.items() if x.get(key) in words]
    if x.get("lesen") in READ_FROM:
        parts.append("gelesen aus: " + READ_FROM[x["lesen"]])
    if x.get("versatz"):
        parts.append(f"Werte um {x['versatz']:+.5g} an deinen Broker angepasst")
    return "     ".join(parts)


def is_today(ts: float | None) -> bool:
    return bool(ts) and time.strftime("%Y%m%d", time.localtime(ts)) == time.strftime("%Y%m%d")


def ratio(entry: float, sl: float, tp: float) -> str:
    """Risk-Reward als Text, zum Beispiel „1 : 1,5“."""
    risk = abs(entry - sl)
    return f"1 : {abs(tp - entry) / risk:.1f}".replace(".", ",") if risk else "–"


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
            self.big = Zoom(self.root, "", 50 if small else 100)
            self.big.attributes("-topmost", True)
            for title, cmd in (("In YouTube öffnen", lambda: self.open_youtube(self.big_nr)), ("↻  Neu laden", lambda: self.reload([self.big_nr]))):
                button(self.big.tools, title, cmd).pack(side="right", padx=3)
            self.big.open_at(*((760, 430) if small else (1310, 800)))
        if nr != self.big_nr:
            (PREVIEW_DIR / "gross.png").unlink(missing_ok=True)
            self.big.say("Bild kommt gleich ...")
        self.big_nr, self.big.stamp = nr, None
        name = self.stream_entry(nr).get("name", "")
        self.big.title(f"Stream {nr}: {name}, nur Ansicht")
        self.big.head.config(text=f"{nr}  {name}"[:40])
        self.big.lift()

    def open_big(self, nr: int) -> None:
        self.view(nr, small=False)

    def show_big(self, streams: dict) -> None:
        import cv2  # erst hier, das Fenster soll schnell starten
        import numpy as np
        stand = next((r["stand"] for r in streams.values() if r["nr"] == self.big_nr), None)
        path, is_open = PREVIEW_DIR / "gross.png", bool(stand) and not stand.startswith("wartet")
        try:
            if is_open and path.exists():
                if (stamp := path.stat().st_mtime) != self.big.stamp:
                    self.big.set_image(cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR))
                    self.big.stamp = stamp
                return
        except (OSError, tk.TclError, cv2.error):
            return  # wird gerade geschrieben
        self.big.say("Bild kommt gleich ..." if is_open else "Dieser Stream ist gerade nicht geöffnet.\n„Neu laden“ holt ihn nach vorn.")

    # ---------- Screenshot vom Signal und Übertragen in MT5 ----------
    def show_picture(self, file: str, nr: int = 0) -> None:
        if self._signal_window("Signale", file, file, "Screenshot", TEXT) and nr:
            self._youtube_button(self.signal, nr)

    def _youtube_button(self, w: Page, nr: int) -> None:
        button(w.tools, "▶  In YouTube öffnen", lambda: self.open_youtube(nr)).pack(side="left", padx=(0, 6))

    def _signal_window(self, title: str, file: str, key, label: str, color: str) -> bool:
        """Neuer Tab im Signal-Fenster. False, wenn es den Tab schon gibt, dann wird nur dorthin gewechselt."""
        import cv2
        import numpy as np
        win = self.signal_win
        if win is None or not win.winfo_exists():
            self.signal_win = win = Tabs(self.root, title)
            place(win, 1700, 960, 30)
        win.deiconify()
        win.lift()
        win.focus_force()
        if page := win.find(key):
            win.show(page)
            return False
        w = win.add(key, label, color)
        w.entry = None
        try:
            img = cv2.imdecode(np.frombuffer((PICTURE_DIR / file).read_bytes(), np.uint8), cv2.IMREAD_COLOR) if file else None
        except OSError:
            img = None
        if img is None:
            w.say("Zu diesem Signal gibt es kein Bild." if not file else "Der Screenshot ist nicht mehr da. Bilder werden nach 30 Tagen gelöscht.")
        else:
            w.after(60, lambda: w.set_image(img))
        return True

    @property
    def signal(self) -> Page | None:
        """Der Tab, der gerade vorn ist."""
        win = self.signal_win
        return win.active if win is not None and win.winfo_exists() else None

    def show_trade(self, kind: str, trade_id: int) -> None:
        """Screenshot und darunter die Werte des Signals, mit Knöpfen zum Übertragen in MT5."""
        if not (e := self.trade_entry(kind, trade_id)):
            return
        long_ = e["richtung"] == "long"
        if not self._signal_window("Signale", e.get("bild", ""), (kind, trade_id), f"{'▲' if long_ else '▼'} {coin(e['symbol'])}  Nr. {trade_id}", GREEN if long_ else RED):
            return
        w, foot = self.signal, tk.Frame(self.signal.foot, bg=CARD, padx=12, pady=8, highlightthickness=2, highlightbackground=EDGE)
        foot.pack(fill="x")
        w.head.config(text=f"{'▲ Long' if long_ else '▼ Short'} {coin(e['symbol'])}   Stream {' + '.join(f"{n} {s}" for n, s in zip(e.get('nr') or [], e['streams'])) or ' + '.join(e['streams'])}   {time.strftime('%d.%m. %H:%M', time.localtime(e['ts']))}",
                      fg=GREEN if long_ else RED)
        w.kind, w.sent, w.fields, w.under, w.money = kind, 0.0, {}, {}, None
        w.file, w.nr = e.get("bild", ""), (e.get("nr") or [0])[0]
        w.sharp_file = w.file.removesuffix(".jpg") + "_scharf.jpg"
        if w.nr:
            self._youtube_button(w, w.nr)
        w.sharp = button(w.tools, "", self.sharp_picture)
        if w.file and w.nr:
            w.sharp.pack(side="left")
        w.is_sharp, w.asked = False, 0.0
        self.show_sharp({}, w)
        row, goals = tk.Frame(foot, bg=CARD), (e.get("tps") or [e["tp"]]) + [None, None]
        row.pack(fill="x")

        def text(v):
            return price(v).replace(" ", "") if v else ""
        for key, title, value, color in (("entry", "Einstieg", text(e["entry"]), TEXT), ("sl", "Stop-Loss", text(e["sl"]), RED), ("tp1", "Take-Profit 1", text(goals[0]), GREEN),
                                         ("tp2", "Take-Profit 2", text(goals[1]), GREEN), ("tp3", "Take-Profit 3", text(goals[2]), GREEN), ("lot", "Lot (leer = Bot)", "", TEXT)):
            box = tk.Frame(row, bg=CARD)
            box.pack(side="left", padx=(0, 10))
            tk.Label(box, text=title, bg=CARD, fg=DIM, font=(FONT, 9)).pack(anchor="w")
            w.fields[key] = f = tk.Entry(box, width=11, bg=LINE, fg=color, insertbackground=TEXT, relief="flat", font=(FONT, 12, "bold"))
            f.insert(0, value)
            f.pack(ipady=3)
            f.bind("<KeyRelease>", lambda _: self._reward(w))
            w.under[key] = u = tk.Label(box, bg=CARD, fg=color, font=(FONT, 10, "bold"), anchor="w")
            u.pack(anchor="w")
        w.buttons = []
        for title, way, color in (("Stop-Order", "stop", "#9a5b12"), ("Limit-Order", "limit", EDGE), ("Zum Marktpreis", "markt", "#17804f")):
            b = button(row, title, lambda x=way: self.send_order(x), color)
            b.way = way
            b.pack(side="right", padx=4, ipady=5)
            w.buttons.append(b)
        w.info = tk.Label(foot, bg=CARD, fg=DIM, font=(FONT, 10), anchor="w", justify="left", wraplength=1250)
        w.reward = tk.Label(foot, bg=CARD, fg=GOLD, font=(FONT, 13, "bold"), anchor="w", justify="left")
        w.reward.pack(fill="x", pady=(4, 0))
        w.info.pack(fill="x", pady=(2, 0))
        if text_ := check_text(e):
            w.seen = tk.Label(foot, text="Erkennung:  " + text_, bg=CARD, fg=DIM, font=(FONT, 9), anchor="w", justify="left", wraplength=1640)
            w.seen.pack(fill="x", pady=(2, 0))
        if self.live_prices is None:
            self.live_prices = LivePrices((self.cfg.get("mt5") or {}).get("path"))
        frame = {"M1": "M1", "M5": "M5", "M15": "M15", "M30": "M15", "H1": "H1", "H4": "H1"}.get(next((x["timeframe"] for x in all_streams() if x["nr"] == w.nr), ""), "M5")
        w.live = LiveChart(w.side, self.live_prices, e["symbol"], long_, e["ts"], frame)
        w.live.pack(fill="y", expand=True, padx=(6, 0))
        w.entry = trade_id
        self.watch_price()
        self.watch_signal(read_json(STATUS_FILE, {}), None)

    @staticmethod
    def _load_picture(w: Page, file: str) -> bool:
        import cv2
        import numpy as np
        try:
            img = cv2.imdecode(np.frombuffer((PICTURE_DIR / file).read_bytes(), np.uint8), cv2.IMREAD_COLOR)
        except (OSError, cv2.error):
            return False
        if img is not None:
            w.set_image(img)
        return img is not None

    def sharp_picture(self) -> None:
        """Umschalten zwischen dem Bild vom Signal und dem scharfen, oder das scharfe erst aufnehmen lassen."""
        w = self.signal
        if (PICTURE_DIR / w.sharp_file).exists():
            w.is_sharp = not w.is_sharp
            self._load_picture(w, w.sharp_file if w.is_sharp else w.file)
        elif str(self.stop_btn["state"]) != "normal":
            w.sharp.config(text="Bot läuft nicht")
            return
        else:
            w.asked = time.time()
            write_json(SHARP_FILE, {"ts": w.asked, "nr": w.nr, "bild": w.file})
        self.show_sharp({}, w)

    def show_sharp(self, d: dict, w: Page) -> None:
        s = d.get("scharf") or {}
        if w.asked and (PICTURE_DIR / w.sharp_file).exists():
            w.asked = 0.0
            w.is_sharp = self._load_picture(w, w.sharp_file)
        if w.asked:
            failed = (s.get("bild") == w.file and s.get("ende") and d.get("ts", 0) > w.asked + 5) or time.time() - w.asked > 180
            w.sharp.config(text="Ging nicht, noch einmal" if failed else f"1080p wird geholt ... {time.time() - w.asked:.0f} s", state="normal" if failed else "disabled")
        elif (PICTURE_DIR / w.sharp_file).exists():
            w.sharp.config(text="Bild vom Signal" if w.is_sharp else "Scharfes Bild", state="normal")
        else:
            w.sharp.config(text="In 1080p neu aufnehmen", state="normal")

    @staticmethod
    def _values(w: Page) -> dict | None:
        """Was in den Feldern steht, None bei einer ungültigen Zahl."""
        out = {}
        for key, f in w.fields.items():
            raw = f.get().replace(" ", "").replace(",", ".")
            try:
                out[key] = float(raw) if raw else None
            except ValueError:
                return None
            if out[key] is not None and not 0 < out[key] < 1e9:
                return None
        return out if out["entry"] and out["sl"] and (out["tp1"] or out["tp2"] or out["tp3"]) else None

    def _reward(self, w: Page) -> None:
        """Risk-Reward groß, dazu unter jedem Feld, was es einbringt oder kostet. w.money = (Lot, USD je Lot und Punkt, Kurs)."""
        v = self._values(w)
        for u in w.under.values():
            u.config(text="")
        sign = 1 if (self.trade_entry(w.kind, w.entry).get("richtung") == "long") else -1
        if not v or sign * (v["entry"] - v["sl"]) <= 0:
            w.reward.config(text="Risk-Reward: bitte die Zahlen prüfen" if v is None else "Der Stop-Loss liegt auf der falschen Seite vom Einstieg", fg=RED)
            return
        goals, lot = [k for k in ("tp1", "tp2", "tp3") if v[k]], v["lot"] or (w.money[0] if w.money else 0)
        worth = w.money[1] * lot if w.money else 0
        if worth:
            w.under["sl"].config(text=f"−{worth * abs(v['entry'] - v['sl']):.0f} USD")
        for k in goals:
            good = sign * (v[k] - v["entry"]) > 0
            w.under[k].config(text=f"RR {ratio(v['entry'], v['sl'], v[k])}" if good else "falsche Seite")
        parts = [f"TP{k[2]}  {ratio(v['entry'], v['sl'], v[k])}" for k in goals]
        gain = worth * sum(max(0.0, sign * (v[k] - v["entry"])) for k in goals) / len(goals)
        money = f"      Risiko etwa {worth * abs(v['entry'] - v['sl']):.0f} USD, Gewinn etwa {gain:.0f} USD{', wenn alle Ziele erreicht werden' if len(goals) > 1 else ''}" if worth else ""
        w.reward.config(text="Risk-Reward:  " + "     ".join(parts) + money, fg=GOLD)

    def send_order(self, way: str) -> None:
        """Nur dieser Klick löst die Order aus. Ausführen und prüfen macht der Bot, und nur auf dem Demo-Konto."""
        w = self.signal
        v = self._values(w)
        if v is None:
            w.info.config(text="Bitte die Zahlen prüfen: Einstieg, Stop-Loss und mindestens ein Take-Profit müssen drinstehen.", fg=RED)
            return
        if str(self.stop_btn["state"]) != "normal":
            w.info.config(text="Der Bot läuft nicht. Bitte zuerst oben auf „Starten“ klicken.", fg=RED)
            return
        ORDER_DIR.mkdir(exist_ok=True)
        w.sent = time.time()
        write_json(ORDER_DIR / f"{w.kind}_{w.entry}.json", {"ts": w.sent, "art": w.kind, "id": w.entry, "weg": way, "entry": v["entry"], "sl": v["sl"],
                                                            "tps": [v[k] for k in ("tp1", "tp2", "tp3") if v[k]], "lot": v["lot"]})
        for b in w.buttons:
            b.config(state="disabled")
        w.info.config(text="Wird übertragen ...", fg=AMBER)

    def watch_price(self) -> None:
        """Jede Sekunde der Kurs von jetzt, nur im Tab, der gerade vorn ist."""
        if self.price_job:
            self.root.after_cancel(self.price_job)
        self.price_job, w = None, self.signal
        if w is None:
            return  # Fenster zu: der Thread hört von selbst auf
        if getattr(w, "live", None):
            def number(f):
                try:
                    return float(f.get().replace(" ", "").replace(",", ".")) or None
                except ValueError:
                    return None
            v = {k: number(f) for k, f in w.fields.items()}
            w.live.show(v["entry"], v["sl"], [(i, v[f"tp{i}"]) for i in (1, 2, 3) if v[f"tp{i}"]])
        self.price_job = self.root.after(1000, self.watch_price)

    def watch_signal(self, d: dict, active: bool | None) -> None:
        """Alle offenen Tabs auffrischen, auch in den hinteren kann eine Antwort vom Bot kommen."""
        if self.signal is not None:
            for w in list(self.signal_win.pages):
                self._watch_page(w, d)

    def _watch_page(self, w: Page, d: dict) -> None:
        """Unter den Feldern: Kurs von jetzt, Lot und Verlust. Nach dem Klick das Ergebnis."""
        if not w.entry or not (e := self.trade_entry(w.kind, w.entry)):
            return
        self.show_sharp(d, w)
        if w.sent:
            answer = next((m for m in reversed(self.messages) if m["ts"] >= w.sent and m["art"] in ("trade", "warnung") and f"Signal Nr. {w.entry} " in m["text"]), None)
            if answer:
                good = answer["art"] == "trade"
                w.info.config(text=answer["text"], fg=GREEN if good else RED)
                if not good:  # noch einmal versuchen dürfen
                    w.sent = 0.0
                    w.hold = time.time()
                    for b in w.buttons:
                        b.config(state="normal")
            elif time.time() - w.sent > 60:
                w.info.config(text="Keine Antwort vom Bot. Bitte in MT5 nachsehen, ob die Order da ist.", fg=RED)
            return
        if e["demo"] or e["status"] == "wartet":
            for b in w.buttons:
                b.config(state="disabled")
            w.info.config(text=f"Dieses Signal ist schon in MT5, {e['lot']:g} Lot." if e["status"] in ("läuft", "wartet") else f"Dieses Signal wurde schon gehandelt, {e['lot']:g} Lot.", fg=GREEN)
            return
        if time.time() - getattr(w, "hold", 0) < 12:
            return  # die Fehlermeldung erst lesen lassen
        b, v = d.get("beispiele", {}).get(e["symbol"]), self._values(w)
        if not b or not v:
            w.info.config(text="Gerade kein Kurs, der Bot läuft nicht oder der Markt ist zu." if not b else "Bitte die Zahlen prüfen.", fg=AMBER)
            return
        risk, per_lot = abs(v["entry"] - v["sl"]), b["verlust"] / b["volume"] / b["sl_abstand"] if b["volume"] and b["sl_abstand"] else 0
        fixed = self.size.get() == "Feste Lotgröße"
        lot = v["lot"] or (b["volume"] if fixed or not risk else b["volume"] * b["sl_abstand"] / risk)
        ladder, step = next_ladder(s := load_switches(self.cfg), self.trades["closed"], self.trades["open"] + [t for t in self.trades.get("limit", []) if "grund" not in t], e["symbol"], e["streams"])
        if step and not v["lot"]:  # wie _trade_size im Bot: über der Verlustgrenze wird die Erhöhung gekürzt
            factor, share = s["martingale"]["faktor"] ** step, 100 * lot * per_lot * risk / b["equity"] if b.get("equity") else 0
            if share * factor > s["martingale"]["max_verlust"]:
                factor = max(1.0, s["martingale"]["max_verlust"] / share)
            lot *= factor
        ladder_text = f" (Martingale Leiter {ladder}, Stufe {step + 1})" if step and not v["lot"] else ""
        w.money = (lot, per_lot, b["kurs"])
        self._reward(w)
        goal = v["tp1"] or v["tp2"] or v["tp3"]
        long_ = e["richtung"] == "long"
        over = ((b["kurs"] >= goal) or (b["kurs"] <= v["sl"])) if long_ else ((b["kurs"] <= goal) or (b["kurs"] >= v["sl"]))
        better = (b["kurs"] < v["entry"]) if long_ else (b["kurs"] > v["entry"])  # Kurs ist günstiger als der Einstieg: dort wartet eine Stop-Order
        for button_ in w.buttons:
            button_.config(state="normal" if button_.way == "markt" or (button_.way == "stop") == better else "disabled")
        name = f"{'Buy' if long_ else 'Sell'}-{'Stop' if better else 'Limit'}"
        side = 1 if long_ else -1
        now = f"RR {ratio(b['kurs'], v['sl'], goal)} bis TP1" if not over else "nicht mehr sinnvoll, Stop-Loss oder Ziel ist schon erreicht"
        w.info.config(fg=AMBER if over else DIM, text=f"Kurs jetzt {price(b['kurs'])}, etwa {lot:.2f} Lot{ladder_text}.  Zum Marktpreis: {now}.  "
                      f"{name}: wartet bei {price(v['entry'])}, bis der Kurs {'zurückkommt' if (b['kurs'] - v['entry']) * side > 0 else 'dorthin läuft'}, höchstens {s['limit_min']} Minuten.  Nur Demo-Konto.")

    # ---------- Speicher ----------
    def open_memory(self) -> None:
        if self.memory_win is not None and self.memory_win.winfo_exists():
            self.memory_win.destroy()
            return
        self.memory_win = w = tk.Toplevel(self.root, bg=BG)
        w.title("Speicher")
        w.geometry(f"700x{min(640, w.winfo_screenheight() - 160)}+{self.root.winfo_rootx() + 300}+{self.root.winfo_rooty() + 90}")
        tk.Label(w, text="Wohin geht der Speicher?", bg=BG, fg=GOLD, font=(FONT, 15, "bold")).pack(anchor="w", padx=14, pady=(10, 4))
        self.memory_bars = tk.Canvas(w, bg=BG, height=92, highlightthickness=0)
        self.memory_bars.pack(fill="x", padx=14)
        tk.Label(w, bg=BG, fg=DIM, font=(FONT, 9), justify="left", anchor="w", wraplength=660, text=(
            "„Im Arbeitsspeicher“ liegt gerade wirklich im schnellen Speicher. „Insgesamt belegt“ zählt auch, was Windows auf die Festplatte ausgelagert hat. "
            "Ist „Insgesamt“ voll, können Programme abstürzen.")).pack(fill="x", padx=14, pady=(2, 8))
        box = tk.Frame(w, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="both", expand=True, padx=14, pady=(0, 14))
        self.memory_table = Table(box, name="speicher", columns=[("name", "Programm", 250, True), ("anzahl", "Prozesse", 80, False), ("ram", "Im Arbeitsspeicher", 145, False), ("belegt", "Insgesamt belegt", 135, False)], bold=("name",))
        self.memory_table.pack(fill="both", expand=True)
        w.bind("<Escape>", lambda _: w.destroy())
        self.memory_ts = 0.0
        w.after(80, lambda: w.winfo_exists() and self.show_memory(read_json(STATUS_FILE, {})))

    def show_memory(self, d: dict) -> None:
        """Kachel mit dem freien Speicher, bei offenem Fenster auch die Aufteilung nach Programmen."""
        if time.time() - self.memory_ts < 3:
            return
        self.memory_ts, m = time.time(), speicher.totals()

        def gb(v):
            return f"{v:.1f}".replace(".", ",")

        def level(free, whole):
            return RED if free < 0.05 * whole else AMBER if free < 0.12 * whole else GREEN
        worst = min((m["ram_frei"] / m["ram"], level(m["ram_frei"], m["ram"])), (m["gesamt_frei"] / m["gesamt"], level(m["gesamt_frei"], m["gesamt"])))[1]
        self.tiles["speicher"].config(text=f"{gb(m['ram'] - m['ram_frei'])} von {gb(m['ram'])} GB", fg=TEXT if worst == GREEN else worst)
        if self.memory_win is None or not self.memory_win.winfo_exists():
            return
        c, wide = self.memory_bars, max(300, self.memory_bars.winfo_width())
        c.delete("all")
        for y, title, free, whole in ((0, "Arbeitsspeicher", m["ram_frei"], m["ram"]), (46, "Insgesamt mit Auslagerungsdatei", m["gesamt_frei"], m["gesamt"])):
            c.create_text(0, y + 8, anchor="w", text=title, fill=TEXT, font=(FONT, 10, "bold"))
            c.create_text(wide - 2, y + 8, anchor="e", text=f"{gb(whole - free)} von {gb(whole)} GB belegt, {gb(free)} frei", fill=DIM, font=(FONT, 10))
            c.create_rectangle(0, y + 20, wide - 2, y + 34, fill=LINE, outline="")
            c.create_rectangle(0, y + 20, (wide - 2) * (1 - free / whole), y + 34, fill=level(free, whole), outline="")
        try:
            groups = speicher.by_program([os.getpid(), *d.get("pids", [])])
        except OSError:
            return
        self.memory_table.set_rows([{"id": g["name"], "z": {
            "name": (g["name"], GOLD if g["bot"] else TEXT), "anzahl": (str(g["anzahl"]), DIM, g["anzahl"]),
            "ram": (f"{gb(g['ram'])} GB", TEXT, g["ram"]), "belegt": (f"{gb(g['belegt'])} GB", TEXT, g["belegt"])}} for g in groups if g["belegt"] >= 0.05 or g["bot"]])

    # ---------- Meldungen ----------
    def open_messages(self) -> None:
        if self.messages_win is not None and self.messages_win.winfo_exists():
            self.messages_win.destroy()
            return
        self.messages_win = w = tk.Toplevel(self.root, bg=BG)
        w.title("Meldungen")
        w.geometry(f"820x{min(700, w.winfo_screenheight() - 160)}+{max(0, self.root.winfo_rootx() + self.root.winfo_width() - 860)}+{self.root.winfo_rooty() + 60}")
        tk.Label(w, text="Meldungen", bg=BG, fg=GOLD, font=(FONT, 15, "bold")).pack(anchor="w", padx=14, pady=(10, 2))
        bar = tk.Frame(w, bg=BG)
        bar.pack(fill="x", padx=8)
        self.message_buttons = self._choices(bar, KINDS, self.choose_messages)
        tk.Label(bar, text="Neueste oben. Signal anklicken = Screenshot und Übertragen", bg=BG, fg=DIM, font=(FONT, 9)).pack(side="right", padx=8)
        box = tk.Frame(w, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        box.pack(fill="both", expand=True, padx=14, pady=10)
        self.box = t = tk.Text(box, wrap="word", state="disabled", font=(FONT, 10), bg=CARD, fg=TEXT, relief="flat", padx=10, pady=8, spacing1=3, spacing3=3, cursor="arrow")
        down = ttk.Scrollbar(box, command=t.yview)
        t.config(yscrollcommand=down.set)
        down.pack(side="right", fill="y")
        t.pack(side="left", fill="both", expand=True)
        for tag, color in (("zeit", GOLD), ("neu", AMBER), ("signal", TEXT), ("trade", GREEN), ("warnung", RED), ("technik", DIM)):
            t.tag_configure(tag, foreground=color)
        t.tag_configure("tag", foreground=GOLD, font=(FONT, 10, "bold"), spacing1=8)
        self.new_since, self.message_kind = self.read_until, ""
        w.bind("<Escape>", lambda _: w.destroy())
        self.draw_messages()

    def choose_messages(self, kind: str) -> None:
        self.message_kind = kind
        self.draw_messages()

    def draw_messages(self) -> None:
        t, day = self.box, ""
        self._mark(self.message_buttons, self.message_kind)
        t.config(state="normal")
        top = t.yview()[0]
        t.delete("1.0", "end")
        for m in reversed([m for m in self.messages if self.message_kind in ("", m["art"])][-400:]):
            if (d := time.strftime("%d.%m.%Y", time.localtime(m["ts"]))) != day:
                day = d
                t.insert("end", ("Heute, " if is_today(m["ts"]) else "") + d + "\n", "tag")
            t.insert("end", time.strftime("%H:%M  ", time.localtime(m["ts"])), "zeit")
            if m["ts"] > self.new_since:
                t.insert("end", "neu  ", "neu")
            tags = [m["art"]]
            if m.get("id"):
                tags.append(link := f"s{m['id']}")
                t.tag_bind(link, "<Button-1>", lambda _, i=m["id"]: self.show_trade("gemeinsam", i))
            t.insert("end", m["text"] + "\n", tuple(tags))
        t.config(state="disabled")
        t.yview_moveto(top)
        self.read_until = time.time()
        write_json(MESSAGE_FILE.with_name("meldungen_gelesen.json"), {"ts": self.read_until})

    def show_messages(self) -> None:
        """Neue Meldungen einlesen und am Knopf die ungelesenen zählen."""
        try:
            stamp = MESSAGE_FILE.stat().st_mtime
        except OSError:
            return
        fresh = stamp != self.messages_stamp
        if fresh:
            self.messages_stamp = stamp
            out = []
            for line in MESSAGE_FILE.read_text(encoding="utf-8", errors="replace").splitlines()[-1000:]:
                try:
                    out.append(json.loads(line))
                except ValueError:
                    pass  # wird gerade geschrieben
            self.messages = out
            if self.messages_win is not None and self.messages_win.winfo_exists():
                self.draw_messages()
        new = sum(m["ts"] > self.read_until for m in self.messages)
        self.bell.config(text=f"Meldungen ({min(new, 99)}{'+' if new > 99 else ''})" if new else "Meldungen")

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
        self.tool_note.config(text=("Lädt neu: Nr. " + ", ".join(map(str, numbers)) if len(numbers) < 4 else f"{len(numbers)} laden neu") if numbers else "Kein Problem da", fg=AMBER)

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
        self.tool_note.config(text=f"Nr. {nr} pausiert. Wieder an: Reiter „Auswertung“ oder Haken „benutzen“", fg=AMBER)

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
        if col == "mt5" or (col == "bild" and self.trade_entry(kind, trade_id).get("bild")):
            self.show_trade(kind, trade_id)
        elif col in ("sehen", "status") and (numbers := self.trade_streams(kind, trade_id)):
            self.view(numbers[0])

    def trade_menu(self, kind: str, trade_id: int) -> list:
        file = self.trade_entry(kind, trade_id).get("bild")
        first = [("Screenshot und in MT5 übertragen" if file else "In MT5 übertragen", lambda: self.show_trade(kind, trade_id)), None]
        return first + [(f"Stream {nr}: {what}", lambda f=f, n=nr: f(n)) for nr in self.trade_streams(kind, trade_id)
                for what, f in (("Mini-Ansicht", self.view), ("In YouTube öffnen", self.open_youtube))]

    def choose_market(self, sym: str | None) -> None:
        self.market = None if sym == "gesamt" else sym
        self.history_stamp = 0.0  # auch Trades und Gewinne neu zeigen
        self.refresh()

    # ---------- Tabelle der Streams ----------
    def stream_rows(self, d: dict) -> list[dict]:
        out, watched, eas = [], d.get("symbole", []), self.ea_numbers()
        group = lambda nr: "ea" if nr in eas else "live" if nr in self.live_nr else "signal"

        def head(art, title):
            if not any(x["art"] == art for x in out):
                out.append({"id": None, "sym": "", "art": art, "titel": True, "z": {"nr": (title, BLUE)}})
        away = {n: {"nr": r["nr"], "stand": ("nicht erreichbar" if r["fehler"] else "gerade nicht live") + (f" seit {time.strftime('%d.%m. %H:%M', time.localtime(r['seit']))}" if r.get("seit") else "")
                    + (", nur manchmal live" if r["zeitweise"] else "")} for n, r in d.get("offline", {}).items() if n not in d.get("streams", {})}
        for name, r in sorted((away | d.get("streams", {})).items(), key=lambda x: (("signal", "live", "ea").index(group(x[1].get("nr"))), x[0].lower())):
            nr = r.get("nr", 0)
            if group(nr) != "signal":
                head(group(nr), EA_TITLE if nr in eas else LIVE_TITLE)
            charts = {k: v for k, v in r.get("charts", {}).items() if k in watched}
            both = len(self.stream_charts.get(nr, [])) > 1  # ein Stream mit zwei Märkten hat zwei Zeilen: 1a und 1b
            for i, (sym, c) in enumerate((charts or {k: {} for k in self.stream_charts.get(nr, []) if k in watched} or {"": {}}).items()):
                letter = "abcdefghijk"[min(self.stream_charts[nr].index(sym), 10)] if both and sym in self.stream_charts[nr] else ""
                out.append({"id": (nr, sym), "sym": sym, "art": group(nr),
                            "z": self._stream_cells(name, nr, sym, c, r["stand"], r.get("live")) | {"nr": (f"{nr}{letter}", TEXT, nr + i / 100)}})
        for name, r in sorted(d.get("info", {}).items(), key=lambda x: x[0].lower()):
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
             "live": {"Kerzen": ("✔ Kerzen", GREEN), "Uhr": ("✔ Uhr", GREEN), "Kurs": ("✔ Kurs", GREEN), "alt": ("✖ alt", RED)}.get(live, ("?", DIM)),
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
        if state.startswith("wartet") and not new:
            note = state.removeprefix("wartet, ")
        return z | {"ok": ("✔", GREEN if not state.startswith("wartet") else DIM), "signal": ("▲ LONG" if long_ else "▼ SHORT", GREEN if long_ else RED),
                    "entry": (price(c["entry"]), TEXT, c["entry"]), "sl": (price(c["sl"]), RED if c["sl"] else DIM, c["sl"]),
                    "tp": (price(c["tp"]), GREEN if c["tp"] else DIM, c["tp"]), "stand": (note, AMBER if new else DIM)}

    # ---------- je Markt ----------
    def facts(self, d: dict, rows: list[dict], sym: str | None) -> dict:
        """Alles zu einem Markt, sym=None: alle Märkte zusammen."""
        def mine(items):
            return [x for x in items if fits(sym, x["symbol"])]
        open_, done = mine(d.get("positionen", [])), mine(self.trades.get("closed", []))
        opened = mine(e for e in self.trades.get("verlauf", []) if e["art"] == "gemeinsam" and e.get("demo"))
        today = [x["pnl"] for x in done if is_today(x["closed_ts"])]
        sides = [r["z"]["signal"][0] for r in rows if not r.get("titel") and fits(sym, r["sym"])]
        return {"up": sum(x.endswith("LONG") for x in sides), "down": sum(x.endswith("SHORT") for x in sides), "offen": len(open_),
                "lot": round(sum(x["lot"] for x in open_), 2), "floating": sum(x["floating"] for x in open_) if open_ else None,
                "heute": sum(today) if today else None, "n": len(today), "gesamt": sum(x["pnl"] for x in done) if done else None,
                "letzter": opened[-1] if opened else None}

    def show_assets(self, d: dict, rows: list[dict]) -> None:
        """Tabelle je Markt und die Kacheln oben. Ist ein Markt gewählt, gelten die Kacheln nur für ihn."""
        table, used = [], [s for s in SYMBOLS if s in (d.get("symbole") or SYMBOLS)]
        by_group = {g: [s for s in used if market_group(s) == g] for g in GROUPS}
        sums = all(by_group.values())  # nur eine Gruppe gewählt: „Gesamt“ reicht
        for sym in [*(x for g, members in by_group.items() for x in (*members, *([g] if sums else []))), None]:
            f = self.facts(d, rows, sym)
            z = {"markt": ((NAMES | GROUPS)[sym] if sym else "Gesamt", TEXT), "offen": (str(f["offen"] or "–"), TEXT, f["offen"]),
                 "lot": (f"{f['lot']:g}" if f["lot"] else "–", TEXT, f["lot"]), "floating": money(f["floating"]), "heute": money(f["heute"]),
                 "n": (str(f["n"] or "–"), TEXT, f["n"]), "gesamt": money(f["gesamt"]), "letzter": last_trade(f["letzter"], not sym or sym in GROUPS)}
            if sym in GROUPS:
                table.append({"id": sym, "z": z, "summe": True})
            elif sym:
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

        f, k, about = self.facts(d, rows, self.market), d.get("konto", {}), f" {GROUPS.get(self.market) or coin(self.market)}" if self.market else ""
        for key, title in (("heute", "Gewinn heute"), ("floating", "Floating"), ("trades", "Offene Trades"), ("letzter", "Letzter Trade"),
                           ("long", "Long / Short")):
            self.tile_titles[key].config(text=title + about)
        today = f["heute"] or 0.0
        base = k.get("guthaben", 0) - (self.facts(d, rows, None)["heute"] or 0.0)  # Kontostand heute früh
        self.tiles["heute"].config(text=f"{today:+.2f} USD" + (f"  ({100 * today / base:+.2f} %)" if base else ""), fg=money(today)[1])
        self.tiles["floating"].config(text=f"{f['floating'] or 0:+.2f} USD", fg=money(f["floating"] or 0.0)[1])
        self.tiles["trades"].config(text=f"{f['offen']}  ({f['lot']:g} Lot)" if f["offen"] else "0")
        text, color, _ = last_trade(f["letzter"], not self.market or self.market in GROUPS)
        self.tiles["letzter"].config(text=text, fg=color)
        self.tiles["long"].config(text=f"▲ {f['up']}", fg=GREEN)
        self.short_label.config(text=f"▼ {f['down']}", fg=RED)
        for sym, b in self.chips.items():
            paint(b, BLUE if sym == self.market else LINE)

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
            paint(b, BLUE if key == chosen else LINE)

    def _history_tab(self, tabs) -> None:
        page = tk.Frame(tabs, bg=CARD)
        tabs.add(page, text="Historie")
        bar = self._bar(page)
        self.span, self.period, self.detail = "tag", None, "streams"
        self.span_buttons = self._choices(bar, {"tag": "Tage", "woche": "Wochen", "monat": "Monate", "gesamt": "Gesamt"}, self.choose_span)
        self.period_note = tk.Label(bar, bg=CARD, fg=DIM, font=(FONT, 9))
        self.period_note.pack(side="left", padx=8)
        self.detail_buttons = self._choices(bar, {"streams": "Nach Stream", "trades": "Einzelne Trades"}, self.choose_detail, "right")
        self.periods = Table(page, name="zeitraum", columns=[("zeit", "Zeitraum", 125, 0), ("n", "Trades", 60, 0), ("gut", "Gewonnen", 80, 0), ("schlecht", "Verloren", 75, 0),
                                    ("quote", "Quote", 60, 0), ("gesamt", "Ergebnis", 95, 1), ("prozent", "Vom Konto", 80, 0),
                                    ("bester", "Bester Stream", 150, 2)], on_click=lambda i, _: self.choose_period(i), row_height=24,
                             bold=("zeit", "gesamt"))
        self.by_stream = Table(page, name="je_stream", columns=[("nr", "Nr.", 45, 0), ("name", "Stream", 210, 3), ("n", "Trades", 60, 0), ("gut", "Gewonnen", 80, 0),
                                      ("schlecht", "Verloren", 75, 0), ("quote", "Quote", 60, 0), ("gesamt", "Ergebnis", 95, 1), ("schnitt", "Je Trade", 80, 0),
                                      ("faktor", "Profit-Faktor", 95, 0), ("seit", "Seit", 70, 0)],
                               sort=("gesamt", True), row_height=24, bold=("name", "gesamt"))
        self.by_trade = Table(page, name="je_trade", columns=[("zu", "Geschlossen", 100, 0), ("nr", "Nr.", 45, 0), ("name", "Stream", 180, 3), ("markt", "Markt", 82, 0),
                                     ("signal", "Signal", 75, 0), ("lot", "Lot", 60, 0), ("grund", "Ende", 110, 0), ("gesamt", "Ergebnis", 95, 1)],
                              row_height=24, bold=("name", "gesamt"))
        self.history_layout = None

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

    @staticmethod
    def _quality_cells(xs: list[dict]) -> dict:
        """Schnitt je Trade und Profit-Faktor (Gewinne geteilt durch Verluste, über 1 = im Plus)."""
        won, lost, first = sum(x["pnl"] for x in xs if x["pnl"] > 0), -sum(x["pnl"] for x in xs if x["pnl"] < 0), min(x["closed_ts"] for x in xs)
        factor = won / lost if lost else None
        return {"schnitt": money((won - lost) / len(xs)), "seit": (time.strftime("%d.%m.", time.localtime(first)), DIM, first),
                "faktor": (f"{factor:.2f}", GREEN if factor > 1 else RED, factor) if factor is not None else ("nur Gewinne" if won else "–", DIM, None)}

    def show_profit(self) -> None:
        """Links ein Zeitraum je Zeile, rechts die Streams oder Trades des angeklickten Zeitraums."""
        done = [x for x in self.trades.get("closed", []) if fits(self.market, x["symbol"])]
        whole = self.span == "gesamt"  # alles zusammen: links gibt es dann nichts auszuwählen
        everything = {} if whole else stats.by_period(self.trades.get("closed", []), self.span)
        groups = {} if whole else stats.by_period(done, self.span)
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
        first = min((x["closed_ts"] for x in done), default=None)
        since = f"Alle echten Demo-Trades seit {time.strftime('%d.%m.%Y', time.localtime(first))}" if first else "Noch keine Trades"
        self.period_note.config(text=(since if whole else f"Rechts: {name}") + (f", nur {(NAMES | GROUPS)[self.market]}" if self.market else ""))
        self._mark(self.span_buttons, self.span)
        self._mark(self.detail_buttons, self.detail)
        if self.history_layout != (layout := (whole, self.detail)):
            self.history_layout = layout
            for table in (self.periods, self.by_stream, self.by_trade):
                table.pack_forget()
            if not whole:
                self.periods.pack(side="left", fill="both", expand=True)
            (self.by_stream if self.detail == "streams" else self.by_trade).pack(side="left", fill="both", expand=True, padx=(0 if whole else 8, 0))
        numbers = {x["name"]: x["nr"] for x in all_streams()}
        rows = [{"id": n, "z": self._sum_cells(xs) | self._quality_cells(xs) | {"nr": (str(numbers.get(n) or "–"), TEXT, numbers.get(n)), "name": (n, TEXT)}}
                for n, xs in stats.by_stream(chosen).items()]
        if chosen:
            rows.append({"id": "summe", "summe": True, "z": self._sum_cells(chosen) | self._quality_cells(chosen) | {"nr": ("", TEXT), "name": ("Alle Streams", TEXT)}})
        self.by_stream.set_rows(rows)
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
        self.times = Table(page, name="zeiten", columns=[("zeit", "Einstieg", 120, 0), ("n", "Demo-Trades", 100, 0), ("gut", "Gewonnen", 85, 0), ("schlecht", "Verloren", 80, 0),
                                  ("quote", "Quote", 65, 0), ("gesamt", "Ergebnis USD", 110, 1), ("pn", "Papier-Signale", 110, 0),
                                  ("pquote", "Quote Papier", 100, 0), ("pr", "Papier im Schnitt", 125, 1)], row_height=24, bold=("zeit", "gesamt"))
        self.times.pack(fill="both", expand=True)

    def choose_clock(self, mode: str) -> None:
        self.clock_mode = mode
        self.show_times()

    def show_times(self) -> None:
        def mine(items):
            return [x for x in items if fits(self.market, x["symbol"])]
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
        self.rating_note.pack(fill="x", padx=8, pady=(4, 0))
        self.compare_note = tk.Label(page, bg=CARD, fg=GOLD, font=(FONT, 9), anchor="w")
        self.compare_note.pack(fill="x", padx=8, pady=(0, 2))
        self.rating = Table(page, name="auswertung", columns=[("nr", "Nr.", 45, 0), ("name", "Stream", 210, 3), ("handeln", "Handeln", 75, 0), ("an", "Beobachten", 90, 0),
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

    def show_compare(self) -> None:
        """Bringt der Kursausgleich etwas? Dieselben Signale auf Papier mit und ohne ihn."""
        done = [e for e in self.trades.get("vergleich", []) if e["mit"]["R"] is not None and e["ohne"]["R"] is not None]
        if not done:
            self.compare_note.config(text="Kursausgleich: Der Vergleich mit und ohne läuft, es gibt noch kein fertiges Signal.")
            return
        a, b = (sum(e[k]["R"] for e in done) for k in ("mit", "ohne"))
        end = "noch zu wenig für ein Urteil" if len(done) < 50 else "mit Ausgleich besser" if a > b else "ohne Ausgleich besser"
        self.compare_note.config(text=f"Kursausgleich auf Papier, {len(done)} Signale: mit {a:+.1f} R, ohne {b:+.1f} R ({end}). 1 R = der Betrag, den ein Stop-Loss kostet.")

    def show_rating(self) -> None:
        self.show_compare()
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
    def show_history(self, floating: dict[int, float], lots: dict[int, float]) -> None:
        for key, table in self.history.items():
            items = [e for e in self.trades.get("verlauf", []) if e["art"] == key and fits(self.market, e["symbol"])]
            table.set_rows([self._trade_row(e, floating, lots) for e in reversed(items[-300:])])

    @staticmethod
    def _trade_row(e: dict, floating: dict[int, float], lots: dict[int, float]) -> dict:
        def clock(ts):
            return time.strftime("%d.%m. %H:%M", time.localtime(ts)) if ts else "–"
        why = re.sub(r"Spread zu groß \((\d+ %).*", r"Spread \1 vom SL", e.get("hinweis", ""))
        order, r = "Stop" if e.get("weg") == "stop" else "Limit", f"{e.get('R', 0):+.1f} R"
        measured = e["art"] == "einzel"  # jeder Stream für sich, immer nur auf Papier
        reason = f"  ({why})" if why else "" if measured else "  (Demo-Trades aus)"
        if e["status"] == "ausgelassen":
            result = (f"kein Trade{reason}", DIM, None)
        elif e["status"] == "wartet":
            result = (f"{order}-Order wartet", AMBER, None)
        elif e["demo"] and e["status"] != "läuft":  # echter Trade: das Geld zählt
            value = e.get("geld", 0)
            mark = {"SL": "✖ SL"}.get(e["status"], ("✔ " if e["status"].startswith("TP") else "") + e["status"])
            result = (f"{mark}  {value:+.2f} USD  ({r})", GREEN if value > 0 else RED if value < 0 else DIM, value)
        elif e["demo"]:
            f = floating.get(e.get("position"))
            result = ((f"TP{e['ziele']} ✔, " if e.get("ziele") else "") + "läuft" + (f"  {f:+.2f} USD" if f is not None else ""), AMBER, f)
        elif e["status"] == "läuft":
            result = (f"nur Papier, läuft noch{reason}", DIM, None)
        else:
            mark = "nach 24 Stunden beendet" if e["status"] == "abgelaufen" else e["status"]
            result = (f"nur Papier: {mark} {r}{reason}", PAPER_GOOD if e.get("R", 0) > 0 else PAPER_BAD if e.get("R", 0) < 0 else DIM, e.get("R", 0) if measured else None)
        if e["demo"]:
            kind = "Demo-Trade" + (f", {order}" if e.get("order") else "") + (", von Hand" if e.get("hand") else "") + (f", Leiter {e['leiter']}" if e.get("leiter", 1) > 1 else "")
        elif e["status"] == "wartet":
            kind = f"{order}-Order"
        else:
            kind = "kein Trade" if e["status"] == "ausgelassen" else "nur Papier, kein Geld"
        if len(e.get("tps", [])) > 1 and (e["demo"] or e["status"] == "wartet"):
            kind += f", {len(e['tps'])} Ziele"
        long_, risk = e["richtung"] == "long", abs(e["entry"] - e["sl"])
        reward = abs(e["tp"] - e["entry"]) / risk if risk else None
        return {"id": e.get("id", 0), "echt": e["demo"], "z": {
            "id": (str(e.get("id", "")), DIM, e.get("id", 0)), "auf": (clock(e["ts"]), TEXT, e["ts"]),
            "signal": ("▲ Long" if long_ else "▼ Short", GREEN if long_ else RED), "markt": (coin(e["symbol"]), TEXT),
            "entry": (price(e["entry"]), TEXT, e["entry"]), "sl": (price(e["sl"]), RED, e["sl"]), "tp": (price(e["tp"]), GREEN, e["tp"]),
            "crv": (ratio(e["entry"], e["sl"], e["tp"]), TEXT, reward), "lot": lot_size(e, lots),
            "stream": (f"{'+'.join(map(str, e['nr']))}  {' + '.join(e['streams'])}", TEXT, e["nr"][0] if e["nr"] else 0), "art": (kind, GOLD if e["demo"] else DIM), "erkannt": checked(e), "mart": martingale(e),
            "status": result, "zu": (clock(e.get("ende")), DIM, e.get("ende")), "bild": ("zeigen", BLUE) if e.get("bild") else ("–", DIM), "sehen": ("ansehen", BLUE),
            "mt5": ("✔ drin", GREEN) if e["demo"] else (f"✔ {order}", GREEN) if e["status"] == "wartet" else ("übertragen", BLUE)}}
