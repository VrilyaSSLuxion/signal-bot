"""V5.2: Lot-Spalte, Krypto und Forex als Gruppen. Öffnet das Fenster, schreibt nichts. Mit „bild“: arbeit/diag/v52_*.png."""
import sys,time,json,cv2; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import panel as P, views as V, table as T, einfuehrung as G
from signalbot.browser import StreamBrowser
assert V.SYMBOLS==['ADAUSD','BTCUSD','DOGEUSD','ETHUSD','SOLUSD','XRPUSD','XAGUSD','XAUUSD']
assert [V.fits(c,s) for c,s in ((None,''),('krypto','BTCUSD'),('krypto','XAUUSD'),('forex','XAGUSD'),('forex',''),('BTCUSD','BTCUSD'),('BTCUSD','ETHUSD'))]==[True,True,False,True,False,True,False]
L=lambda lots,**k:V.lot_size({'demo':True,'status':'läuft','lot':1.33,'position':7,**k},lots)
assert L({7:.88})[0]=='0.88 von 1.33' and L({7:1.33})[0]=='1.33' and L({})[0]=='1.33' and L({7:.88},status='TP')[0]=='1.33' and L({},demo=False,status='wartet',lot=.5)[0]=='0.5' and L({},demo=False,status='SL',lot=None)[0]=='–'
P.write_json=V.write_json=G.write_json=lambda *a:None; T.WIDTHS_FILE=Path('arbeit/_b52.json'); P.LAYOUT_FILE=P.LAYOUT_FILE.with_name('_nix.json')
x=P.Panel(); r=x.root; r.title('B52'); r.geometry('1560x960+20+5'); x.popup=lambda *a,**k:None; err=[]; r.report_callback_exception=lambda *a:err.append(a)
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.01)
def snap(f):
    if 'bild' in sys.argv: q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':int(r.wm_frame(),16)}; cv2.imwrite(f'arbeit/diag/v52_{f}.png',q.window_image('p'))
wait(2); assert [b['text'] for b in x.chips.values()]==['Alle','Krypto','ADA','BTC','DOGE','ETH','SOL','XRP','Forex','XAG (Silber)','XAU (Gold)']
ids=[q['id'] for q in x.markets_table.rows]; assert ids==['ADAUSD','BTCUSD','DOGEUSD','ETHUSD','SOLUSD','XRPUSD','krypto','XAGUSD','XAUUSD','forex','gesamt'],ids
tools=x.chips[None].master  # nichts darf sich überdecken oder abgeschnitten sein, auch im schmalsten Fenster
for w in (1500,1560,1900):
    r.geometry(f'{w}x960+20+5'); wait(.5); boxes=sorted((c.winfo_x(),c.winfo_x()+c.winfo_width(),c.winfo_reqwidth()) for c in tools.winfo_children() if c is not x.tool_note)
    f=T.tkfont.Font(font=x.tool_note['font']) if hasattr(T,'tkfont') else __import__('tkinter.font').font.Font(font=x.tool_note['font'])
    if w>=1560: assert all(f.measure(t)<=x.tool_note.winfo_width() for t in ('Erst Zeile anklicken','Lädt neu: Nr. 46','Kein Problem da','12 laden neu','Nr. 46 pausiert.')),x.tool_note.winfo_width()
    assert all(a[1]<=b[0] for a,b in zip(boxes,boxes[1:])) and all(b-a>=q for a,b,q in boxes) and boxes[-1][1]<=tools.winfo_width(),(w,boxes); print(w,'Platz für Hinweis',x.tool_note.winfo_width())
r.geometry('1560x960+20+5'); wait(.5); snap('alle')
coins={'krypto':set(V.SYMBOLS[:6]),'forex':set(V.SYMBOLS[6:])}; num=lambda k:x.markets_table.rows[ids.index(k)]['z']
for g,m in coins.items():
    x.choose_market(g); wait(.4); assert {q['sym'] for q in x.table.rows if not q.get('titel')}<=m; names={V.coin(s) for s in m}; assert {q['z']['markt'][0] for q in x.history['gemeinsam'].rows}<=names
    assert num(g)['offen'][2]==sum(num(s)['offen'][2] for s in m) and abs(num(g)['lot'][2]-sum(num(s)['lot'][2] for s in m))<.02; assert x.markets_table.selected==g; print(g,x.tile_titles['trades']['text'],x.tiles['trades']['text'],x.period_note['text'][-20:]); snap(g)
x.choose_market('gesamt'); wait(.3); assert x.market is None
rows=x.history['gemeinsam'].rows; assert all(('lot' in q['z']) and 'Lot' not in q['z']['art'][0] for q in rows); print([(q['id'],q['z']['lot'][0]) for q in rows if q['z']['status'][0].startswith(('läuft','TP1 ✔, l','TP2 ✔, l'))])
k='trades'; x.only(k); wait(.5); snap('trades'); assert not err,err; r.destroy(); print('V5.2 ok')
