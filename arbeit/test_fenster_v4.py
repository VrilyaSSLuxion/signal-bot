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
x.click_trade('gemeinsam', e['id'], 'mt5'); wait(1); w = x.signal; assert w.fit and w.img is not None and len(w.fields) == 6; print(w.info['text'])
w.sharp.invoke(); assert written[-1][0] == 'scharf.json' and written[-1][1]['bild'] == e['bild'] and 'geholt' in w.sharp['text']; w.asked = 0.0; x.show_sharp({}); pic(w, 'signal', 'Sig4'); p0 = w.percent; w.step(1); assert w.percent > p0 and not w.fit; w.step(1); w.step(1); wait(.2); pic(w, 'signal_gross', 'Sig4b'); w.step(-1); w.fit_in(); assert abs(w.percent - p0) < 1
w.fields['sl'].delete(0, 'end'); w.fields['sl'].insert(0, 'abc'); n = len(written); w.buttons[1].invoke(); assert len(written) == n and 'prüfen' in w.info['text']
w.fields['sl'].delete(0, 'end'); w.fields['sl'].insert(0, '48 000,5'); w.fields['lot'].insert(0, '0,25'); x.stop_btn.config(state='disabled'); w.buttons[1].invoke(); assert len(written) == n and 'läuft nicht' in w.info['text']
x.stop_btn.config(state='normal'); w.buttons[1].invoke(); name, o = [z for z in written if z[0].startswith('gemeinsam_')][-1]
assert name == f"gemeinsam_{e['id']}.json" and o['sl'] == 48000.5 and o['lot'] == .25 and o['weg'] == 'markt' and o['tps'] and w.buttons[0]['state'] == 'disabled', o
x.messages.append(dict(ts=time.time(), art='warnung', text=f"ACHTUNG: Signal Nr. {e['id']} nicht übertragen: Test")); x.watch_signal({}, True); assert 'nicht übertragen' in w.info['text'] and w.buttons[0]['state'] == 'normal'
w.buttons[0].invoke(); o = [z for z in written if z[0].startswith('gemeinsam_')][-1][1]; assert o['weg'] == 'limit'
x.messages.append(dict(ts=time.time(), art='trade', text=f"Signal Nr. {e['id']} von dir übertragen, als Limit-Order")); x.watch_signal({}, True); assert 'von dir' in w.info['text'] and w.buttons[0]['state'] == 'disabled'; w.destroy()
# Speicher
assert ' von ' in x.tiles['speicher']['text']; x.open_memory(); wait(.6); names = [q['z']['name'][0] for q in x.memory_table.shown]; print(names[:6]); assert 'Signal-Bot mit Stream-Fenstern' in names and len(names) > 5
big = [q['z']['belegt'][2] for q in x.memory_table.shown]; assert big == sorted(big, reverse=True); pic(x.memory_win, 'speicher', 'Spe4'); x.open_memory(); assert not x.memory_win.winfo_exists()
# Live-Ansicht
nr = next(s['nr'] for s in pool.all_streams()); x.view(nr); wait(.2); assert x.big.canvas.find_all(); wait(1.5); assert x.big.percent == 50; x.big.step(1); pic(x.big, 'ansicht', 'Big4'); x.open_big(nr); x.big.destroy(); wait(.3)
t = x.tiles; t['konto'].config(text='verdeckt'); x.fold('einstellungen', True); x.fold('maerkte', False); x.fold('streams', False); r.update(); snap('v4_haupt')
for k in ('Zeiten und Internet', 'Auswertung', 'Einstellungen', 'Streams bearbeiten', 'Märkte und Lot'): tab(k); wait(.6); snap('v4_' + k.split(' ')[0].lower().replace('ä', 'ae'))
import os; assert not os.path.exists('state/auftraege') or not os.listdir('state/auftraege')
r.destroy(); copy.unlink(); tmp.unlink(); print('V4 Fenster ok')
