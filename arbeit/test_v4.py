"""V4: Leitern, Übertragen auf Knopfdruck, Durchschalten bei vollem Speicher, Kursausgleich im Vergleich. Es wird nichts gehandelt."""
import sys, time, json, logging, shutil; sys.path.insert(0, '.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from types import SimpleNamespace as N
from signalbot import main as M, levels as L
from signalbot.voting import Vote
logging.disable(logging.CRITICAL)
tmp = Path('arbeit/_v4'); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir()
M.ORDER_DIR = tmp / 'auftraege'; M.ORDER_DIR.mkdir(); M.TRADES_FILE = tmp / 't.json'; M.PAUSE_FILE = tmp / 'P'; M.STOP_FILE = tmp / 'S'; M.RELOAD_FILE = tmp / 'R'; M.PREVIEW_FILE = tmp / 'V'
logs = []; M.append_jsonl = lambda p, x: logs.append((p.name, x)); M.all_streams = lambda: []
# --- Leitern, reine Regel
s = L.clean({'martingale': {'an': True, 'faktor': 2, 'stufen': 3, 'max_verlust': 10, 'ab': 0}})
T = lambda ladder, step, pnl, ts: dict(symbol='BTCUSD', streams=['A'], leiter=ladder, stufe=step, pnl=pnl, ts=ts, closed_ts=ts)
nx = lambda closed, act: L.next_ladder(s, closed, act, 'BTCUSD', ['A'])
assert nx([], []) == (1, 0)
run1 = T(1, 1, 0, 5)
assert nx([T(1, 0, -5, 1)], []) == (1, 1), 'nach Verlust Stufe 2'
assert nx([T(1, 0, -5, 1)], [run1]) == (2, 0), 'Leiter 1 läuft auf Stufe 2: der neue fängt bei Stufe 1 an'
assert nx([T(1, 0, -5, 1), T(2, 0, -5, 6)], [run1]) == (2, 1), 'Leiter 2 hat verloren und merkt sich ihre Stufe'
assert nx([T(1, 0, -5, 1), T(2, 0, 5, 6)], [run1]) == (2, 0), 'nach Gewinn wieder Stufe 1'
assert nx([T(1, 0, -5, 1), T(2, 0, -5, 6)], [run1, T(2, 1, 0, 7)]) == (3, 0), 'beide laufen: dritte Leiter'
assert nx([T(1, 3, -5, 1)], []) == (1, 0) and L.next_ladder(s, [T(1, 0, -5, 1)], [run1], 'BTCUSD', ['B']) == (1, 0)
print('Leitern ok')
# --- Bot mit nachgestelltem MT5
b = M.Bot(M.load_config()); b.trades = {k: [] for k in ('open', 'closed', 'shadow', 'verlauf', 'limit', 'vergleich')}
b.feed = N(decision=lambda *a: None, vote=lambda *a: None, orders=lambda: []); b.streams = {'A': {'nr': 18, 'name': 'A'}}; b.learner.sltp.update = lambda *a: None
b.switches = L.clean({'risiko_usd': 100, 'sl_tp': 'stream', 'min_streams': 1, 'mehrfach': True, 'max_trades': 6, 'martingale': {'an': True, 'faktor': 2, 'stufen': 3, 'max_verlust': 10, 'ab': 1}, 'limit': True})
q = [99.9, 100.1]; sent, lim, stops, closed = [], [], [], set(); m = M.mt
m.bid_ask = lambda s: tuple(q); m.atr = lambda *a: 1.; m.server_time = lambda s: 0; m.positions = lambda: []; m.account = lambda: {'equity': 50000}; m.spread_points = lambda s: 5; m.touched = lambda *a: ''; m.closed_markets = lambda s: closed
m.size = lambda s, dist, risk, lot: {'volume': round(lot or risk * 50000 / dist / 10, 2), 'verlust': 100, 'equity': 50000}
m.split = lambda s, v, sh: [round(v * x, 2) for x in sh]; m.cancel_order = lambda t: None
def market(sym, d, sl, tp, risk, magic, dev, com, lot): sent.append((d, sl, tp, lot, risk)); return {'position': 100 + len(sent), 'risk_money': 100., 'volume': lot or 1., 'price': q[1]}
def limit(sym, d, price, sl, tp, risk, magic, com, lot, minutes, stop=False): lim.append((d, price, sl, tp, lot)); stops.append(stop); return {'order': 500 + len(lim), 'risk_money': 100., 'volume': lot or 1., 'price': price}
m.place_market, m.place_limit = market, limit
def sig(sl=99., tps=(102.,), entry=None, d='long'): b._on_signal(Vote('A', 'A', 'M5', 'BTCUSD', d, time.time(), entry, sl, tps[0], list(tps), 'b.jpg')); return b.trades['verlauf'][-1]
b.cfg['trading']['enabled'] = True; risk1 = None
e = sig(); assert e['demo'] and (e['leiter'], e['stufe']) == (1, 0); risk1 = sent[-1][4]
e = sig(); assert e['demo'] and (e['leiter'], e['stufe']) == (2, 0) and sent[-1][4] == risk1
t = b.trades['open'].pop(0); b.trades['closed'].append({**t, 'pnl': -100., 'closed_ts': time.time()})
e = sig(); assert (e['leiter'], e['stufe']) == (1, 1) and abs(sent[-1][4] / risk1 - 2) < 1e-9; print('Mehrere Trades je Stream ok')
# --- Auf Knopfdruck: automatisch aus, nur der Auftrag handelt
b.cfg['trading']['enabled'] = False; b.trades['open'].clear(); b.trades['closed'].clear(); sent.clear()
e = sig(tps=(102., 103.)); assert not e['demo'] and not sent
def click(e, **k):
    o = {'ts': time.time(), 'art': e['art'], 'id': e['id'], 'weg': 'markt', 'entry': e['entry'], 'sl': e['sl'], 'tps': e.get('tps', [e['tp']]), 'lot': None, **k}
    (M.ORDER_DIR / 'a.json').write_text(json.dumps(o)); n = len(logs); b._manual_orders(); assert not list(M.ORDER_DIR.iterdir())
    return ' '.join(x['text'] for p, x in logs[n:] if 'text' in x)
msg = click(e, ts=time.time() - 300); assert 'zu alt' in msg and not sent
assert 'falschen Seite' in click(e, sl=101.) and 'falschen Seite' in click(e, tps=[90.]) and 'falschen Seite' in click(e, sl=float('nan')) and not sent and not e['demo']
closed.add('BTCUSD'); assert 'zu' in click(e) and not sent; closed.clear()
M.PAUSE_FILE.touch(); assert 'pausiert' in click(e) and not sent; M.PAUSE_FILE.unlink()
def bad(*a): return {'error': 'kein Geld'}
m.place_market = bad; old = dict(e); assert 'kein Geld' in click(e, sl=98.) and {k: e.get(k) for k in old if k != 'hinweis'} == {k: old[k] for k in old if k != 'hinweis'}; m.place_market = market
click(e, lot=.4, sl=98.5); assert e['demo'] and e['hand'] and e['sl'] == 98.5 and [x[2] for x in sent] == [102., 103.] and abs(sum(x[3] for x in sent) - .4) < .02, (sent, e)
n = len(sent); assert 'schon in MT5' in click(e) and len(sent) == n
e = sig(); assert 'besser' in click(e, weg='limit', entry=100.5) and not lim
click(e, weg='limit', entry=99.5); assert lim[-1][:2] == ('long', 99.5) and e['status'] == 'wartet' and e['entry'] == 99.5 and len(b.trades['limit']) == 1
assert not stops[-1] and b.trades['limit'][-1]['weg'] == 'limit'
# Stop-Order: Long-Einstieg über dem Kurs, Short-Einstieg darunter. Auf der falschen Seite geht sie nicht
n = len(lim); e = sig(); assert 'hinaus' in click(e, weg='stop', entry=99.5) and len(lim) == n and 'unbekannte' in click(e, weg='quatsch') and len(lim) == n
msg = click(e, weg='stop', entry=100.5); assert stops[-1] and lim[-1][:2] == ('long', 100.5) and e['status'] == 'wartet' and e['weg'] == 'stop' and 'als Stop-Order' in msg and 'Stop-Order long' in msg, msg
e = sig(sl=101., tps=(97.,), d='short'); assert 'hinaus' in click(e, weg='stop', entry=100.4); click(e, weg='stop', entry=99.); assert stops[-1] and lim[-1][:3] == ('short', 99., 101.)
state = {}; m.order_state = lambda k: state.get(k, ('wartet', 0, 0.)); t = b.trades['limit'][-1]; state[t['order']] = ('offen', 900, 99.); b._check_limits(); assert e['demo'] and e['status'] == 'läuft' and e['entry'] == 99. and any('Stop-Order ausgeführt' in x.get('text', '') for _, x in logs)
t = b.trades['limit'][-1]; state[t['order']] = ('weg', 0, 0.); b._check_limits(); assert 'Stop-Order gelöscht: Zeit abgelaufen' in [x.get('hinweis') for x in b.trades['verlauf']]; print('Stop-Orders ok')
# Später entdeckt: der Kurs vor dem Signal zählt beim Durchschalten nicht, der von jetzt schon
D = lambda entry=100., d='long': M.Decision('BTCUSD', d, 'M5', ['A'], 1.0, entry); hit = []; m.touched = lambda *a: hit.append(a) or 'SL'
assert b._over(D(), 100., 99., 102., 300) == '' and b._over(D(), 98.9, 99., 102., 300) == 'SL' and b._over(D(), 102., 99., 102., 300) == 'TP' and b._over(D(d='short'), 101., 101., 98., 300) == 'SL' and not hit
assert b._over(D(None), 100., 99., 102., 3000) == '' and not hit and b._over(D(), 100., 99., 102., 1200) == 'SL' and len(hit) == 1; m.touched = lambda *a: ''; print('Spät entdeckt ok')
e = sig(); e['status'] = 'SL'; k = len(b.trades['verlauf']); click(e); assert len(b.trades['verlauf']) == k + 1 and b.trades['verlauf'][-1]['demo'] and e['status'] == 'SL' and not e['demo']
b.switches['max_trades'] = 1; assert 'Höchstzahl' in click(sig()); print('Übertragen ok')
# --- Klick im Dashboard von MT5: geht denselben Weg
from signalbot.chart_feed import ChartFeed
b.switches['max_trades'] = 50; f = ChartFeed(str(tmp)); b.feed = f; e = sig(tps=(102., 103.)); n = len(sent)
f.dashboard([e], 'Hallo; du'); rows = (tmp / 'signalbot/dashboard.csv').read_text(encoding='utf8').splitlines(); p = rows[1].split(';')
assert rows[0] == 'M;Hallo, du' and len(p) == 14 and p[1] == str(e['id']) and p[3] == '18' and p[5:7] == ['BTCUSD', 'long'] and p[10:] == ['103', '', 'offen', '0'], rows
file = tmp / f"signalbot/auftrag_{e['id']}.csv"; file.write_text(f"{int(time.time())};{e['id']};markt"); b._manual_orders(); assert e['demo'] and len(sent) == n + 2 and not file.exists()
file.write_text(f"{int(time.time())};{e['id']};markt"); b._manual_orders(); assert len(sent) == n + 2, 'zweiter Klick handelt nicht noch einmal'
file.write_text('Unsinn'); b._manual_orders(); (tmp / 'signalbot/auftrag_9.csv').write_text(f'{int(time.time())};99999;limit'); b._manual_orders(); assert len(sent) == n + 2 and not list((tmp / 'signalbot').glob('auftrag*'))
b.feed = N(decision=lambda *a: None, vote=lambda *a: None, orders=lambda: []); print('Dashboard ok')
# --- Kurs schon weiter als der Einstieg: Limit, Markt oder nah dran
D = lambda d, entry, tp: N(direction=d, entry=entry, tp=tp); w = lambda mode, d, mid: (b.switches.update(limit=mode, markt_bis=30), b._wants_limit(d, mid))[1]
long_, short = D('long', 100., 110.), D('short', 100., 90.)
assert [w(m, long_, 102.) for m in ('limit', 'markt', 'nah')] == [True, False, False] and [w(m, long_, 105.) for m in ('limit', 'markt', 'nah')] == [True, False, True]
assert [w(m, short, 98.) for m in ('limit', 'markt', 'nah')] == [True, False, False] and [w(m, short, 95.) for m in ('limit', 'markt', 'nah')] == [True, False, True]
assert not any(w(m, long_, 99.) or w(m, short, 101.) for m in ('limit', 'markt', 'nah')) and w('markt', long_, 110.) and w('markt', short, 89.)
assert [L.clean({'limit': x})['limit'] for x in (True, False, None, 'nah', 'quatsch')] == ['limit', 'markt', 'markt', 'nah', 'markt']; print('Limit oder Markt ok')
# --- Scharfes Bild in 1080p
import numpy as np
M.SHARP_FILE = tmp / 'scharf.json'; M.PICTURE_DIR = tmp; M.all_streams = lambda: [{'nr': 18, 'name': 'A', 'url': 'https://www.youtube.com/watch?v=abcdefghijk'}]; did = []; clock = [time.time()]; real_time, M.time.time = time.time, lambda: clock[0]
b.browser = N(open=lambda k, v: did.append(('auf', v)), close=lambda k: did.append('zu'), alive=lambda k: True, set_quality=lambda k, q='720P': (did.append(q), True)[1], grow=lambda k: did.append('groß'), shrink=lambda k: did.append('klein'), return_focus=lambda: None, big_frame=lambda k: np.zeros((1013, 1800, 3), np.uint8))
M.SHARP_FILE.write_text(json.dumps({'ts': clock[0], 'nr': 18, 'bild': '../x.jpg'})); b._sharp_picture(); assert not did
M.SHARP_FILE.write_text(json.dumps({'ts': clock[0], 'nr': 18, 'bild': 'x_18.jpg'}))
for _ in range(12): b._sharp_picture(); clock[0] += 5
assert did == [('auf', 'abcdefghijk'), 'klein', '1080P', 'groß', 'klein', '720P', 'zu'] and (tmp / 'x_18_scharf.jpg').exists() and b.sharp_state['stand'] == 'fertig' and b.sharp_job is None, did
M.time.time = real_time; M.all_streams = lambda: []; print('Scharfes Bild ok')
# --- Kursausgleich: mit und ohne auf Papier
b.trades['vergleich'] = []; b._compare('BTCUSD', 'long', 'A', 99.1, 101.1, -.9, 0 + time.time())
x = b.trades['vergleich'][0]; assert x['mit']['R'] is None and x['ohne']['sl'] == 100. and x['ohne']['tp'] == 102.
q[:] = [99.95, 100.15]; b._update_compare(); assert x['ohne']['R'] < 0 and x['mit']['R'] is None
q[:] = [101.2, 101.4]; b._update_compare(); assert x['mit']['R'] > 1; b._compare('BTCUSD', 'long', 'A', 101., 103., -.9, time.time()); assert b.trades['vergleich'][-1]['ohne']['R'] == 0.0; print('Vergleich ok')
# --- Durchschalten, obwohl der Speicher voll ist: 30 Streams, 6 Plätze, nur 5 gehen auf
C = [1e6]; real = time.time; M.time.time = lambda: C[0]
b = M.Bot(M.load_config()); b._notify = lambda t: None; b._enough_memory = lambda *a: True; b._pc_full = lambda: 'wartet, Speicher voll'
b.browser = N(open=lambda k, v: None, close=lambda k: None, set_quality=lambda k: True, return_focus=lambda: None); b.switches |= {'durchschalten': True, 'max_offen': 20, 'fest': 2, 'pruefen': 5}
b.queue = [dict(name=f's{i}', nr=i, charts=['BTCUSD'], video=str(i), timeframe='M1' if i in (20, 25) else 'M5') for i in range(30)]; b.rank = {f's{i}': i for i in range(30)}; seen = {}; most = 0
while C[0] < 1e6 + 3600:
    C[0] += 15; b._commands()
    for k in b.streams:
        if C[0] - b.progress[k]['opened'] > 20:
            b.loading.pop(k, None); b.reads[k] = b.reads.get(k, 0) + 1; b.sharp[k] = .2; b.readings[k] = {'nr': 1, 'ts': C[0], 'stand': 'gelesen', 'live': 'Uhr', 'charts': {'BTCUSD': {'richtung': 'long'}}}; seen.setdefault(k, []).append(C[0])
    b._heal(); most = max(most, len(b.streams))
gaps = {k: max(y - x for x, y in zip(v, v[1:])) for k, v in seen.items()}
print('gleichzeitig', most, '| längste Pause in min', round(max(gaps.values()) / 60, 1), '| Anzeige:', next(r['stand'] for r in b.readings.values() if r['stand'].startswith('wartet')))
assert len(seen) == 30 and most <= 6 and gaps['s20'] <= 30 and gaps['s25'] <= 30 and max(gaps.values()) < 1200
b._fill(); assert all('charts' in b.readings[r['name']] for r in b.queue), 'wartende zeigen, was zuletzt zu lesen war'
del b._enough_memory; gb = [2.]; M.free_memory_gb = lambda: gb[0]
while len(b.streams) > 3: b._pause_last()
b.parked.clear(); C[0] += 400; b.loading.clear(); b._fill(); assert len(b.streams) == 5, 'mit 2 GB frei geht es bis fünf Fenster weiter'
gb[0] = 1.; b._pause_last(); b.loading.clear(); b._fill(); assert len(b.streams) == 4, 'unter 1,5 GB geht kein Fenster auf'
M.time.time = real; shutil.rmtree(tmp); print('V4 Kern ok')
