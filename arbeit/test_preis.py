"""Streams ohne Marktnamen: Markt am Kurs erkennen, aber nie einen fremden Markt annehmen."""
import sys, cv2; sys.path.insert(0, '.')
from signalbot.chart_reader import read_charts
from signalbot.common import load_config
cfg = load_config(); pr = {'XAUUSD': 3579.5, 'SOLUSD': 59.9, 'XRPUSD': .74, 'BTCUSD': 49095., 'ETHUSD': 1593., 'ADAUSD': .124, 'DOGEUSD': .046}
def go(i, sym, p=pr): g, n = read_charts(cv2.imread(f'arbeit/kandidaten_neu/{i}.png'), [sym], cfg['symbols'], None, 'preis', p, 2.0); return (v := g[sym] if sym in g else None) and (v.direction, v.entry, v.sl, v.tps)
assert go('p7KfkiCji6U', 'XAUUSD') == ('long', 3545.93, 3509.96, [3569.9, 3593.88, 3617.86]); assert go('EQN3xn470dk', 'XAUUSD')[:3] == ('long', 3586.94, 3575.); assert go('LCsqFJVXrAc', 'SOLUSD')[:3] == ('short', 61.55, 63.52)
assert go('T5QkPj4dEZk', 'XAUUSD')[:3] == ('long', 3576.97, 3571.19) and go('yBc0H48-qeU', 'SOLUSD')[:3] == ('long', 60.03, 59.92)
assert go('p7KfkiCji6U', 'BTCUSD') is None and go('yBc0H48-qeU', 'XAUUSD') is None and go('HjaXZHrKaOw', 'ETHUSD') is None and go('p7KfkiCji6U', 'XAUUSD', pr | {'XAUUSD': 2500.}) is None
print('Preis ok')
