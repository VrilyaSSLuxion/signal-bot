"""V5.1: Einrichtung mit Vorschaubildern. Passt jede Seite ins Fenster, wird richtig gespeichert? Schreibt nichts in echte Dateien. Mit „bild“: Bilder nach arbeit/diag/v51_*.png"""
import sys,time,cv2,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import panel as P, views as V, table as T, einfuehrung as G
from signalbot.browser import StreamBrowser
saved=[]; P.write_json=lambda f,d:f!=P.PREVIEW_FILE and saved.append((f,d)); V.write_json=lambda *a:None; G.write_json=lambda f,d:None; T.WIDTHS_FILE=Path('arbeit/_breiten51.json')
x=P.Panel(); r=x.root; r.title('SB51'); r.geometry('1560x920+20+5'); err=[]; r.report_callback_exception=lambda *a:err.append(a); x.popup=lambda *a,**k:None
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.01)
def snap(n,t):
    if 'bild' in sys.argv: q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':win32gui.FindWindow(None,t)}; cv2.imwrite(f'arbeit/diag/v51_{n}.png',q.window_image('p'))
wait(1.5); g=x.guide; x.refresh=lambda:None; saved.clear(); g.setup(); wait(.2); Q=[q[0] for q in g.QUESTIONS]
for i,k in enumerate(Q):
    g._page(i); wait(.12); w=g.win; foot=w.winfo_children()[2]; kids=[c for c in w.winfo_children() if c is not foot and c.winfo_ismapped()]
    assert all(c.winfo_y()+c.winfo_height()<=foot.winfo_y() for c in kids),(k,'zu hoch',[(c.winfo_y()+c.winfo_height(),foot.winfo_y()) for c in kids]); assert all(c.winfo_x()>=0 and c.winfo_x()+c.winfo_width()<=w.winfo_width() for c in kids),(k,'zu breit')
    assert len(g.pictures)==(len(x.markets) if k=='symbole' else len(g.QUESTIONS[i][3])) and all(p.photo.width()>200 for p,_ in g.pictures),k; snap(f'{i:02}_{k}','Einrichtung')
    for v in [o[0] for o in g.QUESTIONS[i][3]]:   # jede Wahl, auch mit ihren Zahlenfeldern, muss passen
        g.new[k]=v; g._page(i); r.update_idletasks(); foot=w.winfo_children()[2]; assert all(c.winfo_y()+c.winfo_reqheight()<=foot.winfo_y() for c in w.winfo_children() if c is not foot),(k,v)
    g.new=dict(g.old)
# Zahl tippen ändert das Bild, falsche Zahl kommt nicht durch
g.new['tp_regel']='fest'; i=Q.index('tp_regel'); g._page(i); a=g.pictures[1][1]().tobytes(); e=g.fields['crv']; e.delete(0,'end'); e.insert(0,'3,5'); assert g._read(quiet=True) and g.pictures[1][1]().tobytes()!=a
e.delete(0,'end'); e.insert(0,'abc'); assert not g._read() and 'Zahl' in g.error['text']; e.delete(0,'end'); e.insert(0,'2,5'); assert g._read()
g.new['symbole']=(); g._page(0); assert not g._read() and 'Markt' in g.error['text']
g.new|={'symbole':('BTCUSD','XAGUSD'),'vorher':'stop','kerzen':False,'sl_tp':'atr','ausgleich':not g.old['ausgleich']}; assert not saved
g._page(len(Q)); wait(.2); snap('ende','Einrichtung'); w=g.win; foot=w.winfo_children()[2]; assert all(c.winfo_y()+c.winfo_height()<=foot.winfo_y() for c in w.winfo_children() if c is not foot)
on=x.on; g.apply(); wait(.1); d=[s for s in saved if s[0]==P.SWITCH_FILE][-1][1]
assert set(d['symbole'])=={'BTCUSD','XAGUSD'} and d['vorher']=='stop' and d['kerzen'] is False and d['sl_tp']=='atr' and d['tp_regel']=='fest' and d['crv']==2.5 and d['ausgleich']!=g.old['ausgleich'] and d['handeln']==on,d
g.welcome(); wait(.3); snap('willkommen','Willkommen'); g.win.destroy()
for s in ('einstellungen',): x.only(s); wait(.3)
snap('einstellungen','SB51')
assert not err,err
r.destroy(); T.WIDTHS_FILE.unlink(missing_ok=True); print('Einrichtung ok')
