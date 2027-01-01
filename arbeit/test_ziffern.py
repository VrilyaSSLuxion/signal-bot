"""Falsch gelesene Ziffern: über die Preisskala berichtigen, sonst verwerfen. Tabellen bleiben unberührt."""
import sys; sys.path.insert(0, '.')
from signalbot import chart_reader as c
NAME = [('BITCOIN / TETHERUS 1 BINANCE', .9, .2, .01)]
AX = [(f'{49700 - i * 100:,}.0', .9, .97, .01 + i * .07) for i in range(13)]  # 49.700 oben, 100 je 0,07
Y = lambda v: .01 + (49700 - v) / 100 * .07
L = lambda t, v, shown=None: (f'{t}: {shown or f"{v:.2f}"}', .9, .88, Y(v))
go = lambda *b, ax=AX: c.interpret(NAME + ax + list(b), 'BTCUSD', ['BITCOIN', 'BTC'], 'level')
E, S, T1, T2, T3 = L('ENTRY', 49008.43), L('SL', 48803.53), L('TP1', 49145.02), L('TP2', 49281.62), L('TP3', 49418.21)
good = go(E, S, T1, T2, T3); assert (good.direction, good.entry, good.sl, good.tps) == ('long', 49008.43, 48803.53, [49145.02, 49281.62, 49418.21])
def same(x): assert x and (x.direction, x.entry, x.sl, x.tps) == (good.direction, good.entry, good.sl, good.tps), x
same(go(E, L('SL', 48803.53, '45803.53'), T1, T2, T3)); same(go(L('ENTRY', 49008.43, '45008.43'), S, T1, T2, T3))
same(go(E, S, T1, L('TP2', 49281.62, '45281.62'), L('TP3', 49418.21, '45418.21')))
x = go(E, L('SL', 48803.53, '45803.53')); assert x.sl == 48803.53, 'zwei Schilder reichen zum Berichtigen'
assert go(E, L('SL', 48803.53, '45303.53'), T1, T2) is None, 'zwei falsche Ziffern: nicht raten'
x = go(E, S, T1, L('TP2', 49281.62, '45781.62'), T3); assert x.entry == good.entry and x.tps == [49145.02], 'unklares Ziel fällt weg'
# Ohne Skala oder mit Zahlen in einer Tabelle wird nichts verändert
tab = [(t, cf, .1, .2 + i * .03) for i, (t, cf, *_) in enumerate((E, S, T1, T2, T3))]
assert c.price_scale(NAME + AX[:3]) is None and c.check_digits(NAME + AX + tab)[1] is False; same(go(*tab)); same(go(E, S, T1, T2, T3, ax=[]))
# Skala selbst mit einem Lesefehler
bad = list(AX); bad[4] = ('45,300.0', .9, .97, bad[4][3]); same(go(E, L('SL', 48803.53, '45803.53'), T1, T2, T3, ax=bad))
# Gerundete Schilder bei kleinen Kursen sind kein Lesefehler
D = [(f'{.0469 - i * .0001:.5f}', .9, .97, .05 + i * .054) for i in range(12)]; d = [(t, .9, .83, y) for t, y in (('TP 2:0.047', .007), ('TP 1:0.0467', .15), ('ENTRY: 0.0465', .294), ('SL:0.0461', .512))]
assert c.price_scale(D) and c.check_digits(D + d) == (D + d, False)
# Notbremse ohne Skala: M1 und ein Stop-Loss 6 % weg
import numpy as np
def charts(tf, sl):
    c.ocr_boxes = lambda img: [(f'BITCOIN / TETHERUS {tf} BINANCE', .9, .2, .01), E, L('SL', 48803.53, sl), T1, ('49,008.0', .9, .97, .5), ('49,100.0', .9, .97, .44), ('48,900.0', .9, .97, .56)]
    g, i = c.read_charts(np.zeros((700, 1311, 3), np.uint8), ['BTCUSD'], {'BTCUSD': ['BITCOIN', 'BTC']}, None, 'level', {'BTCUSD': 49010.}); return g['BTCUSD'], i['BTCUSD']
assert charts('· 1 ·', '48803.53')[0] and charts('· 1 ·', '48803.53')[1]['tf'] == 'M1', charts('· 1 ·', '48803.53')
g, i = charts('· 1 ·', '45803.53'); assert g is None and 'unklar' in i['grund'], (g, i)
assert charts('· 1H ·', '46903.53')[0], 'im H1 darf der SL weiter weg sein'
print('Ziffern ok')
