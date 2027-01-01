"""Martingale-Regeln, Lotgröße mit Verlustgrenze und Platztausch eingefrorener Streams. Es wird nichts gehandelt."""
import sys, json, logging; sys.path.insert(0, '.')
from types import SimpleNamespace as E
from pathlib import Path
from signalbot import main as M
from signalbot.levels import clean, martingale_step
logging.disable(logging.CRITICAL)
s = clean({"martingale": {"an": True, "faktor": 2, "stufen": 2, "max_verlust": 10, "ab": 100}, "groesse": "lot"})
C = []
def close(pnl, st, ts, sym="BTCUSD", streams=("A",)): C.append(dict(symbol=sym, streams=list(streams), pnl=pnl, stufe=st, ts=ts, closed_ts=ts + 1))
step = lambda sym="BTCUSD", *st: martingale_step(s, C, sym, list(st or ("A",)))
assert step() == 0
close(-5, 0, 50); assert step() == 0, "vor dem Einschalten zählt nicht"
close(-5, 0, 110); assert step() == 1 and step("ETHUSD") == 0 and step("BTCUSD", "B") == 0 and step("BTCUSD", "A", "B") == 0
close(-5, 1, 120); assert step() == 2
close(0, 2, 125); assert step() == 2, "plus minus null: Stufe bleibt"
close(-5, 2, 130); assert step() == 0, "nach der letzten Stufe von vorn"
close(-5, 0, 140); assert step() == 1
close(9, 1, 150); assert step() == 0
s["martingale"]["an"] = False; close(-5, 0, 160); assert step() == 0
s["martingale"]["an"] = True
# Lotgröße: Verlust 100 je Lot, Konto 10000
M.mt.size = lambda sym, dist, risk, lot: {"verlust": 100 * lot, "equity": 10000}
b = M.Bot.__new__(M.Bot); b.switches = s; b.trades = {"closed": C}; b._lot = lambda sym: 0.5
d = E(symbol="BTCUSD", streams=["A"])
assert b._trade_size(d, 1)[1:3] == (1, 1.0)
s["martingale"]["max_verlust"] = .8; assert abs(b._trade_size(d, 1)[2] - .8) < 1e-9
s["martingale"]["max_verlust"] = .1; assert b._trade_size(d, 1)[2] == .5, "nie unter die normale Größe"
C.clear(); assert b._trade_size(d, 1)[1:3] == (0, .5)
# Eingefrorener Stream: 4 Versuche im Abstand von 3 Minuten, dann Platz für einen wartenden, nach 15 Minuten zurück
import numpy as np
T = [1e6]; M.time.time = lambda: T[0]; M.STOP_FILE = Path('arbeit/_gibtsnicht')
b = M.Bot(M.load_config()); b.switches['durchschalten'] = False; opened = []
b.browser = E(open=lambda k, v: opened.append((k, T[0])), close=lambda k: None, set_quality=lambda k: True, return_focus=lambda: None)
b._enough_memory = lambda *a: True; b._pc_full = lambda: ""; b._notify = lambda t: None
b.limit = 2; b.rank = {"kalt": 0, "x": 1, "y": 2}
b.queue = [dict(name=n, nr=i, video=n, charts=["BTCUSD"]) for i, n in enumerate(("kalt", "x", "y"), 1)]
img = np.zeros((90, 160, 3), np.uint8); b._fill(); b.loading.clear(); t0 = T[0]; gone = back = None
while T[0] < t0 + 3600 and not back:
    T[0] += 15; b.last_raise = T[0]
    if "kalt" in b.streams: b._moving("kalt", img, T[0]); b.loading.clear()
    b._fill(); b.loading.clear()
    if gone is None and "kalt" not in b.streams: gone = T[0]; assert set(b.streams) == {"x", "y"}, b.streams.keys(); print(b.readings["kalt"]["stand"])
    b._heal()
    if gone and "kalt" in b.streams: back = T[0]
print("Versuche nach min:", [round((t - t0) / 60, 1) for k, t in opened if k == "kalt"], "| Platz gemacht", round((gone - t0) / 60, 1), "| zurück", round((back - t0) / 60, 1))
print("Martingale ok")
# Zur Einordnung: hätte Martingale den bisherigen Trades geholfen? (Reihenfolge nach Schließzeit, ohne Verlustgrenze)
real = json.load(open("state/trades.json", encoding="utf-8"))["closed"]
for f in (1, 1.5, 2):
    st, total, worst, run = {}, 0, 0, 0
    for t in sorted(real, key=lambda t: t["closed_ts"]):
        k = (t["symbol"], *t["streams"]); n = st.get(k, 0); p = t["pnl"] * f ** n; total += p; run = min(run, total); worst = min(worst, p)
        st[k] = 0 if p > 0 else (n + 1 if n < 3 else 0)
    print(f"Faktor {f}: Summe {total:+.2f}, schlechtester Trade {worst:+.2f}")
