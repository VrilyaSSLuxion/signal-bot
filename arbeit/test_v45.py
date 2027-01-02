"""V4.5: Marken, Spaltenbreite, Sortieren, Martingale-Spalte, Gesamtübersicht, Kacheln. Schreibt nichts in die echten Dateien."""
import sys,time,cv2,glob,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import panel as P, views as V, table as T, chart_reader as C
from signalbot.browser import StreamBrowser
P.write_json=lambda *a:None; T.WIDTHS_FILE=Path('arbeit/_breiten.json')
A=P.load_config()['symbols']
for art,r,z,i,want in (('punkte',[[0,0,1,.88]],3,'V8Xw20Biewc',{'live':'short','neu2':'long'}),('dreiecke',[[.03,.035,.832,.635]],2,'bJAutNu3o7s',{'live':'long','neu2_1':'short','neu2_2':'long'})):
    fs=glob.glob(f'arbeit/kandidaten_*/{i}_[12].png'); assert fs
    for f in fs:
        v=C.read_charts(cv2.imread(f),['BTCUSD'],A,r,art,{'BTCUSD':49110.},z)[0]['BTCUSD']; assert v.direction==want['live' if 'live' in f else 'neu2' if art=='punkte' else 'neu2_'+f[-5]],f
        if art=='punkte': assert abs(v.sl-(49215 if v.direction=='short' else 49032))<3,v.sl
    bad=C.read_charts(cv2.imread('arbeit/kandidaten_neu2/dn8emL7R5EU_2.png'),['BTCUSD'],A,r,art,{'BTCUSD':49110.},z)[0]; assert not any(bad.values())
m=V.martingale; b=dict(demo=True,status='SL')
assert m(b)[0]=='–' and m(b|dict(stufe=0,stufen=9))[0]=='1 von 9' and m(b|dict(stufe=3,stufen=9))[0]=='4 von 9' and m(b|dict(stufe=2))[0]=='Stufe 3' and m(dict(demo=False,status='SL',stufe=1))[0]=='–'
x=P.Panel(); r=x.root; r.title('SB45'); r.geometry('1560x920')
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.02)
def snap(n):
    q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':win32gui.FindWindow(None,'SB45')}; im=q.window_image('p')
    if im is not None: cv2.imwrite(f'arbeit/diag/{n}.png',im)
wait(4); snap('v45_start'); w=x.tiles['signal']; assert w.winfo_width()>=w.winfo_reqwidth(),'Kachel abgeschnitten'
t=x.history['gemeinsam']; e=type('E',(),{})(); col=[c[0] for c in t.columns]
def double(key): e.x=t._edges()[col.index(key)+1]; t._head_double(e); r.update()
for k in ('bild','crv','mart'): double(k); print(k,t.widths[k])
f=t.fonts[0]; assert t.widths['bild']==f.measure('zeigen')+20 < t.fonts[1].measure('Screenshot'), t.widths['bild']
snap('v45_breite')
for c in ('nr','markt','tf','url','an'):
    x.sort_pool(c); rows=[x.pool_tree.item(i,'values') for i in x.pool_tree.get_children() if i.isdigit()]; n=sum(1 for s in P.all_streams() if s.get('kategorie') not in ('ea','info','live')); k={'nr':0,'an':1,'markt':3,'tf':4,'url':5}[c]; v=[q[k] for q in rows[:n]]
    if c=='nr': assert [int(q) for q in v]==sorted(int(q) for q in v)
    elif c in('markt','url'): assert v==sorted(v)
x.sort_pool('nr'); x.sort_pool('nr'); assert x.pool_sort==('nr',True); x.sort_pool('nr'); assert x.pool_sort==('name',False)
x.choose_span('gesamt'); wait(.5); tot=x.by_stream.rows[-1]; assert tot.get('summe') and not x.periods.winfo_manager()
closed=x.trades['closed']; assert tot['z']['n'][2]==len(closed) and abs(tot['z']['gesamt'][2]-sum(q['pnl'] for q in closed))<.01; print('Gesamt',tot['z']['n'][0],tot['z']['quote'][0])
nb=next(w for w in x.history_tabs.winfo_children()) if hasattr(x,'history_tabs') else None
p=x.by_stream
while p and p.winfo_class()!='TNotebook': par,p=p,p.master
if p: p.select(par); wait(.6)
snap('v45_gesamt'); x.choose_span('tag'); wait(.3); assert x.periods.winfo_manager()
print(x._tile_text('signal').replace('\n',' | ')); assert x.tiles['signal']['text'] in ('noch keins','–') or 'Einstieg' in x._tile_text('signal')
r.destroy(); T.WIDTHS_FILE.unlink(missing_ok=True); print('V4.5 ok')
