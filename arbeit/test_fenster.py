"""Neues Bedienfenster an Kopien prüfen und bebildern (arbeit/diag/f_*.png). Schalter, Streams und Bot bleiben unberührt."""
import json
import shutil
import sys
import time
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8")
from pathlib import Path
from types import SimpleNamespace as E
import cv2
import win32gui
from signalbot import panel as P, pool, views as V
from signalbot.browser import StreamBrowser
from signalbot.common import load_config, load_switches
from signalbot.levels import clean, with_ratio

copy = Path("arbeit/_streams_test.yaml")
shutil.copy("streams.yaml", copy)
pool.POOL_FILE = P.POOL_FILE = copy
written, opened = [], []
P.write_json = V.write_json = lambda p, d: written.append((p.name, d))
V.webbrowser.open = opened.append
real = P.read_json
extra = {}


def read(p, default):
    d = real(p, default)
    if p == P.STATUS_FILE and d:
        d["ts"] = time.time()
        d.update(extra)
    if p == P.TRADES_FILE:
        for kind in ('gemeinsam', 'einzel'):
            for i, e in enumerate((e for e in d['verlauf'] if e['art'] == kind), 1):
                e.setdefault('id', i)
    return d


P.read_json = V.read_json = read
x = P.Panel()
r = x.root
r.title("Signal-Bot Test")


def wait(s):
    end = time.time() + s
    while time.time() < end:
        r.update()
        time.sleep(.02)


def snap(name, title="Signal-Bot Test"):
    b = StreamBrowser.__new__(StreamBrowser)
    b.windows = {"p": win32gui.FindWindow(None, title)}
    img = b.window_image("p")
    print("KEIN BILD", name, r.state(), b.windows) if img is None else cv2.imwrite(f"arbeit/diag/f_{name}.png", img)


def tab(t):
    book = x.trade_tabs if t in ("Historie", "Beste Handelszeiten") else x.tabs
    x.fold("einstellungen", book is x.trade_tabs)
    book.select(next(i for i in book.tabs() if book.tab(i, "text") == t))


Path("arbeit/diag").mkdir(exist_ok=True)
wait(3)
print("Zustand:", x.state["text"], "| Größe", r.winfo_width(), r.winfo_height())
snap("trades")
# Sortieren: Klick auf "Markt" in der Stream-Tabelle
t = x.table
edge = t._edges()
t._sort_click(E(x=edge[3] + 5))
names = [q["z"]["markt"][0] for q in t.shown]
assert names == sorted(names, key=str.lower) or "" in names, names
t._sort_click(E(x=edge[3] + 5))
assert t.sort_down
t._sort_click(E(x=edge[3] + 5))
assert t.sort_by is None
h = x.history["gemeinsam"]
h._sort_click(E(x=h._edges()[0] + 3))
ids = [q["z"]["id"][2] for q in h.shown]
assert ids == sorted(ids) and len(set(ids)) == len(ids), "Nummern"
h._sort_click(E(x=h._edges()[10] + 3))
wait(.3)
# Klick auf "neu laden", Rechtsklick-Menü, Problem-Knopf
row = next(q for q in t.shown if q["id"])
y = t.shown.index(row) * t.row_height + 5
t.body.yview_moveto(0)
t._click(E(x=t._edges()[12] + 5, y=y))
assert written[-1] == ("neu_laden.json", [row["id"][0]]) or written[-1][1] == [row["id"][0]], written[-1]
menu = dict(m for m in t.menu(row["id"]) if m)
print("Menü:", list(menu))
menu["In YouTube öffnen"]()
assert opened and opened[-1].startswith("https://www.youtube.com/")
menu["Pausieren"]()
assert next(s for s in pool.all_streams() if s["nr"] == row["id"][0])["aktiv"] is False
x.reload_problems()
print("Problem-Streams:", x.tool_note["text"])
# An und aus mit einem Klick auf den Haken
tab("Streams bearbeiten"); wait(.5)
box = x.pool_tree.bbox("5", "#2")
x.switch_stream(E(x=box[0] + 5, y=box[1] + 5))
assert next(s for s in pool.all_streams() if s["nr"] == 5)["aktiv"] is False and not x.f_on.get()
x.fold("einstellungen", True)
# Märkte einzeln
for sym in ("BTCUSD", "ETHUSD"):
    x.choose_market(sym)
    wait(.2)
    assert all(q["sym"] == sym for q in x.table.rows if not q.get("titel"))
    assert all(q["z"]["markt"][0] == V.coin(sym) for q in x.history["gemeinsam"].rows)
    print(sym, {k: x.tiles[k]["text"] for k in ("heute", "floating", "trades", "long", "letzter")})
snap("ethereum")
x.choose_market(None)
x.fold("einstellungen", False); assert "maerkte" in x.folded
x.fold("einstellungen", True); assert "maerkte" not in x.folded
x.fold("maerkte", True); x.fold("einstellungen", False); x.fold("einstellungen", True); assert "maerkte" in x.folded
x.fold("maerkte", False)
for name in ("Historie", "Beste Handelszeiten", "Zeiten und Internet", "Auswertung", "Einstellungen", "Streams bearbeiten", "Märkte und Lot", "Vorschau"):
    tab(name)
    wait(.8)
    snap({"Märkte und Lot": "lot", "Streams bearbeiten": "bearbeiten"}.get(name, name.split(" ")[0].lower()))
total = sum(q["z"]["gesamt"][2] for q in x.periods.rows)
assert abs(total - sum(c["pnl"] for c in x.trades["closed"])) < .01, total
print("Summe", round(total, 2))
# Meldung und Mini-Ansicht
[q.destroy() for q in x.popups]; x.popups.clear()  # falls gerade ein echtes Signal kam
extra["signale"] = [{"ts": time.time() + 1, "nr": 1, "stream": "Relax&Trade BTC+ETH 1m", "symbol": "BTCUSD", "richtung": "long",
                     "entry": 49300., "sl": 49200., "tp": 49450., "ergebnis": "TEST, kein echtes Signal"}]
wait(2)
assert len(x.popups) == 1
x.popups[0].title("Meldung Test")
hw = x.popups[0].winfo_id()
b = StreamBrowser.__new__(StreamBrowser)
b.windows = {"p": win32gui.GetParent(hw) or hw}
cv2.imwrite("arbeit/diag/f_meldung.png", b.window_image("p"))
hinweis = x.popups[0]
buttons = [w for f in x.popups[0].winfo_children() for w in f.winfo_children() if w.winfo_class() == "Button"]
buttons[0].invoke()
wait(2)
assert x.big.winfo_exists() and x.big_nr == 1 and not hinweis.winfo_exists()
print("Mini-Ansicht:", x.big.title(), x.big.geometry())
x.big.destroy()
# Gespeicherte Einstellungen enthalten alles Alte unverändert
old = load_switches(load_config())
x.save()
new = clean(next(d for n, d in reversed(written) if isinstance(d, dict) and "handeln" in d))
for k in new:
    assert k in ("magic",) or new[k] == old[k], (k, new[k], old[k])
# Chance-Risiko
s = {"crv": 1.5}
assert with_ratio(s | {"tp_regel": "stream"}, "long", 100, 90, 105) == 105
assert with_ratio(s | {"tp_regel": "fest"}, "long", 100, 90, 130) == 115
assert with_ratio(s | {"tp_regel": "mindestens"}, "long", 100, 90, 105) == 115
assert with_ratio(s | {"tp_regel": "mindestens"}, "long", 100, 90, 130) == 130
assert with_ratio(s | {"tp_regel": "fest"}, "short", 100, 110, 99) == 85
r.destroy()
copy.unlink()
print("Fenster ok")
