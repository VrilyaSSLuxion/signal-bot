"""V4.6: X in den Meldungen. Schreibt nichts in die echten Dateien. Dazu ein Bild für GitHub und Webseite (Kontostand verdeckt)."""
import sys,time,cv2,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from signalbot import panel as P, views as V, table as T
from signalbot.browser import StreamBrowser
from pathlib import Path
P.write_json=V.write_json=lambda *a:None; T.WIDTHS_FILE=Path('arbeit/_breiten46.json')
x=P.Panel(); r=x.root; r.title('SB46'); r.geometry('1560x920'); fehler=[]; r.report_callback_exception=lambda *a: fehler.append(a)
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.02)
def pic(h,f):
    q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':h}; im=q.window_image('p')
    if im is not None: cv2.imwrite(f,im)
    return im is not None
wait(4)
[q.destroy() for q in x.popups]; wait(.2)
zeige=x.popup; x.popup=lambda *a,**k:None   # echte Meldungen stören sonst die Zählung
zeige('TP1 erreicht: short BTC, +116.19, der Rest läuft weiter'); zeige('▼ SHORT BTC  22:00\nStream 1: Test\nEinstieg 1, SL 2, TP 3',1,'#b0333a'); zeige('Dritte Meldung')
wait(.5); a,b,c=x.popups; assert len(x.popups)==3
def unten(w): return w.winfo_rooty()+w.winfo_height()
for w in (a,b,c):
    k=w.cross; assert k.winfo_rootx()+k.winfo_width()==w.winfo_rootx()+w.winfo_width() and k.winfo_rooty()==w.winfo_rooty(),'X sitzt nicht oben rechts'
ua=unten(a); assert unten(b)==a.winfo_rooty()-8 and unten(c)==b.winfo_rooty()-8
for n,w in (('a',a),('b',b)): w.title('M46'+n); print(pic(win32gui.GetParent(w.winfo_id()) or w.winfo_id(),f'arbeit/diag/v46_meldung_{n}.png'))
a.cross.event_generate('<Button-1>'); wait(.4)
assert not a.winfo_exists() and x.popups==[b,c] and unten(b)==ua and unten(c)==b.winfo_rooty()-8,'nicht nachgerückt'
c.cross.event_generate('<Button-1>'); wait(.3); zeige('Neue'); wait(.3); assert len(x.popups)==2 and unten(x.popups[1])==b.winfo_rooty()-8
[w.destroy() for w in list(x.popups)]; wait(.3); assert not x.popups and not fehler,fehler
if 'bild' in sys.argv:
    x.fold('einstellungen',True); x.fold('maerkte',False); x.fold('streams',False); x.trade_tabs.select(0); wait(2.5)
    for k in ('konto','gewinn','heute'):
        if k in x.tiles: x.tiles[k].config(text='verdeckt')
    print(list(x.tiles)); x.refresh=lambda *q:None; wait(.6); pic(win32gui.FindWindow(None,'SB46'),'arbeit/diag/v46_start.png')
r.destroy(); T.WIDTHS_FILE.unlink(missing_ok=True); print('V4.6 ok')
