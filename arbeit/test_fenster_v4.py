"""V4-Fenster an Kopien: Meldungen, Plus/Minus, Übertragen. Aufträge werden nur abgefangen, nichts geht an den Bot."""
import json
src = open('arbeit/test_fenster.py', encoding='utf-8').read().split("# Sortieren:")[0].replace('"Signal-Bot Test"', '"Signal-Bot Test4"').replace('_streams_test', '_streams_test4')
src = src.replace("x = P.Panel()", "tmp = Path('arbeit/_msg4.jsonl'); V.MESSAGE_FILE = tmp\ntmp.write_text(''.join(json.dumps(m, ensure_ascii=False) + '\\n' for m in MSG), encoding='utf-8')\nx = P.Panel()")
import time
now = time.time()
MSG = [dict(ts=now - 90000, art='technik', text='Programm startet frisch (regelmäßiger Neustart)'), dict(ts=now - 4000, art='warnung', text='ACHTUNG: Internet sehr langsam, 9 von 30 Streams nicht prüfbar'),
       dict(ts=now - 900, art='trade', text='DEMO-Trade long BTC, 1.44 Lot (Martingale Leiter 1, Stufe 2)'), dict(ts=now - 60, art='signal', text='SHORT BTC, Stream 3: Einstieg 49 117.47. Kein Trade: nur messen', id=232, nr=3, bild='')]
exec(src)
x.read_until = now - 2000; x.show_messages(); assert x.bell['text'] == 'Meldungen (2)', x.bell['text']
def pic(w, name, title):
    w.title(title); wait(.6); b = StreamBrowser.__new__(StreamBrowser); b.windows = {'p': win32gui.FindWindow(None, title)}; cv2.imwrite(f'arbeit/diag/f4_{name}.png', b.window_image('p'))
x.open_messages(); wait(.5); body = x.box.get('1.0', 'end'); assert body.count('neu  ') == 2 and 'Heute' in body and body.index('SHORT') < body.index('DEMO'); assert x.bell['text'] and written[-1][0] == 'meldungen_gelesen.json'
pic(x.messages_win, 'meldungen', 'Meld4'); x.choose_messages('warnung'); assert 'DEMO' not in x.box.get('1.0', 'end') and 'Internet' in x.box.get('1.0', 'end'); x.show_messages(); assert x.bell['text'] == 'Meldungen'; x.open_messages(); assert not x.messages_win.winfo_exists()
# Signal mit Bild, das noch nicht in MT5 ist
e = next(e for e in reversed(x.trades['verlauf']) if e['art'] == 'gemeinsam' and not e['demo'] and e.get('bild') and (Path('state/bilder') / e['bild']).exists())
x.click_trade('gemeinsam', e['id'], 'mt5'); wait(1); w = x.signal; assert w.fit and w.img is not None and len(w.fields) == 6; print(w.info['text']); way = {q.way: q for q in w.buttons}
w.sharp.invoke(); assert written[-1][0] == 'scharf.json' and written[-1][1]['bild'] == e['bild'] and 'geholt' in w.sharp['text']; w.asked = 0.0; x.show_sharp({}, w); pic(x.signal_win, 'signal', 'Sig4'); p0 = w.percent; w.step(1); assert w.percent > p0 and not w.fit; w.step(1); w.step(1); wait(.2); pic(x.signal_win, 'signal_gross', 'Sig4b'); w.step(-1); w.fit_in(); assert abs(w.percent - p0) < 1
w.fields['sl'].delete(0, 'end'); w.fields['sl'].insert(0, 'abc'); n = len(written); way['markt'].invoke(); assert len(written) == n and 'prüfen' in w.info['text']
w.fields['sl'].delete(0, 'end'); w.fields['sl'].insert(0, '48 000,5'); w.fields['lot'].insert(0, '0,25'); x.stop_btn.config(state='disabled'); way['markt'].invoke(); assert len(written) == n and 'läuft nicht' in w.info['text']
x.stop_btn.config(state='normal'); way['markt'].invoke(); name, o = [z for z in written if z[0].startswith('gemeinsam_')][-1]
assert name == f"gemeinsam_{e['id']}.json" and o['sl'] == 48000.5 and o['lot'] == .25 and o['weg'] == 'markt' and o['tps'] and w.buttons[0]['state'] == 'disabled', o
x.messages.append(dict(ts=time.time(), art='warnung', text=f"ACHTUNG: Signal Nr. {e['id']} nicht übertragen: Test")); x.watch_signal({}, True); assert 'nicht übertragen' in w.info['text'] and w.buttons[0]['state'] == 'normal'
way['stop'].config(state='normal'); way['stop'].invoke(); o = [z for z in written if z[0].startswith('gemeinsam_')][-1][1]; assert o['weg'] == 'stop'
x.messages.append(dict(ts=time.time(), art='trade', text=f"Signal Nr. {e['id']} von dir übertragen, als Limit-Order")); x.watch_signal({}, True); assert 'von dir' in w.info['text'] and w.buttons[0]['state'] == 'disabled'
# Tabs: das zweite Signal ersetzt das erste nicht, und die Eingaben bleiben stehen
win = x.signal_win; others = [y for y in reversed(x.trades['verlauf']) if y['art'] == 'gemeinsam' and y['id'] != e['id'] and not y['demo'] and y['status'] != 'wartet' and y['symbol'] == 'BTCUSD' and y.get('bild') and (Path('state/bilder') / y['bild']).exists()][:2]
for y in others: x.show_trade('gemeinsam', y['id']); wait(.3)
assert x.signal_win is win and len(win.pages) == 3 and x.signal.entry == others[1]['id'] and win.pages[0].fields['sl'].get() == '48 000,5'
x.show_trade('gemeinsam', others[0]['id']); assert len(win.pages) == 3 and x.signal is win.pages[1]
# Risk-Reward und welche Order passt
w = x.signal; way = {q.way: q for q in w.buttons}; x.trade_entry('gemeinsam', w.entry)['richtung'] = 'short'
for k, v in (('entry', '50000'), ('sl', '51000'), ('tp1', '48500'), ('tp2', '47000'), ('tp3', '')): w.fields[k].delete(0, 'end'); w.fields[k].insert(0, v)
D = lambda kurs: {'beispiele': {'BTCUSD': {'kurs': kurs, 'volume': 1., 'verlust': 1000., 'sl_abstand': 1000., 'equity': 300000}}}
w.fields['lot'].insert(0, '0,1'); x.watch_signal(D(50500.), True); print(w.reward['text']); print(w.info['text'])
assert 'TP1  1 : 1,5' in w.reward['text'] and 'TP2  1 : 3,0' in w.reward['text'] and 'Risiko etwa 100 USD, Gewinn etwa 225 USD' in w.reward['text'] and w.under['tp1']['text'] == 'RR 1 : 1,5' and w.under['sl']['text'] == '−100 USD'
assert way['stop']['state'] == 'normal' and way['limit']['state'] == 'disabled' and 'Sell-Stop' in w.info['text']; pic(win, 'tabs', 'Sig4c')
x.watch_signal(D(49500.), True); assert way['stop']['state'] == 'disabled' and way['limit']['state'] == 'normal' and 'Sell-Limit' in w.info['text']
w.fields['sl'].delete(0, 'end'); w.fields['sl'].insert(0, '49000'); x._reward(w); assert 'falschen Seite' in w.reward['text']
win.turn(1); win.close(win.active); assert len(win.pages) == 2; win.close(win.pages[0]); win.close(win.active); assert x.signal is None and not win.winfo_exists()
# Ergebnis-Spalte
base = dict(art='gemeinsam', id=1, ts=now, symbol='BTCUSD', richtung='long', streams=['A'], nr=[1], entry=100., sl=99., tp=102., demo=False, lot=.3)
row = lambda **k: x._trade_row(base | k, {5: 12.5}); res = lambda **k: row(**k)['z']['status'][0]
assert res(status='ausgelassen', hinweis='TP war schon erreicht') == 'kein Trade  (TP war schon erreicht)'
assert res(status='SL', demo=True, geld=-97.2, R=-1.1) == '✖ SL  -97.20 USD  (-1.1 R)' and row(status='SL', demo=True, geld=-1)['echt'] and not row(status='SL', R=-1)['echt']
assert res(status='abgelaufen', R=-.5, hinweis='Martingale: voriger Trade läuft noch') == 'nur Papier: nach 24 Stunden beendet -0.5 R  (Martingale: voriger Trade läuft noch)'
assert '12.50 USD' in res(status='läuft', demo=True, position=5) and res(status='wartet', weg='stop') == 'Stop-Order wartet' and 'noch' in res(status='läuft', hinweis='x')
# Spalten ziehen, merken, anpassen, zurücksetzen; ganzer Text unter der Maus
import signalbot.table as TT; TT.WIDTHS_FILE = tmp.with_name('_spalten4.json'); TT.WIDTHS_FILE.unlink(missing_ok=True); t = x.history['gemeinsam']; t.reset_widths(); wait(.2)
ev = lambda X, Y=5: type('E', (), dict(x=X, y=Y, x_root=400, y_root=400))
i = [c[0] for c in t.columns].index('status'); a = t._edges(); order = t.sort_by; t._head_press(ev(a[i + 1] + 2)); t._head_drag(ev(a[i + 1] + 122)); z = t._edges(); assert z[:i + 1] == a[:i + 1] and abs(z[i + 1] - a[i + 1] - 120) < 2, (a, z); t._head_release(None); assert t.sort_by == order
assert json.loads(TT.WIDTHS_FILE.read_text())['gemeinsam']['status'] == t.widths['status'] and t.side.winfo_manager()
again = TT.Table(r, t.columns, name='gemeinsam'); assert again.widths == t.widths; again.destroy()
k = next(n for n, c in enumerate(t.columns) if c[0] == 'stream'); z = t._edges(); t._head_press(ev(z[k + 1])); t._head_drag(ev(z[k] + 60)); t._head_release(None); wait(.2); t._hover(ev((t._edges()[k] + 20), 5)); wait(.6); assert t.tip is not None and t.tip.winfo_exists(); t._hide_tip()
t._head_double(ev(t._edges()[k + 1])); assert all(t._fit(q['z']['stream'][0], t.widths['stream'] - 12, False) == q['z']['stream'][0] for q in t.rows); t.reset_widths(); wait(.2); assert not t.side.winfo_manager() and 'gemeinsam' not in json.loads(TT.WIDTHS_FILE.read_text()); TT.WIDTHS_FILE.unlink(); print('Spalten ok')
# Speicher
assert ' von ' in x.tiles['speicher']['text']; x.open_memory(); wait(.6); names = [q['z']['name'][0] for q in x.memory_table.shown]; print(names[:6]); assert 'Signal-Bot mit Stream-Fenstern' in names and len(names) > 5
big = [q['z']['belegt'][2] for q in x.memory_table.shown]; assert big == sorted(big, reverse=True); pic(x.memory_win, 'speicher', 'Spe4'); x.open_memory(); assert not x.memory_win.winfo_exists()
# Live-Ansicht
nr = next(s['nr'] for s in pool.all_streams()); x.view(nr); wait(.2); assert x.big.canvas.find_all(); wait(1.5); assert x.big.percent == 50; x.big.step(1); pic(x.big, 'ansicht', 'Big4'); x.open_big(nr); x.big.destroy(); wait(.3)
t = x.tiles; t['konto'].config(text='verdeckt'); x.fold('einstellungen', True); x.fold('maerkte', False); x.fold('streams', False); r.update(); snap('v4_haupt')
for k in ('Zeiten und Internet', 'Auswertung', 'Einstellungen', 'Streams bearbeiten', 'Märkte und Lot'): tab(k); wait(.6); snap('v4_' + k.split(' ')[0].lower().replace('ä', 'ae'))
import os; assert not os.path.exists('state/auftraege') or not os.listdir('state/auftraege')
r.destroy(); copy.unlink(); tmp.unlink(); print('V4 Fenster ok')
