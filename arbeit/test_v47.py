"""V4.7: Durchläufe, Statuszeile, Übersicht, YouTube-Knopf. Schreibt nichts in die echten Dateien."""
import sys,time,cv2,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot.runde import Rounds
from signalbot import fortschritt as F
R=Rounds(); N={'a','b','c','d'}; t=time.time()-1000
assert not R.update(N,t) and R.left(N,t) is None
for i,n in enumerate('abc'): R.mark(n,t+i,t+60*(i+1))
R.mark('a',t,t+200); assert len(R.done)==3 and not R.update(N,t+200) and abs(R.left(N,t+180)-60)<1
R.mark('d',t+5,t+240); assert R.update(N,t+240) and R.past[-1]['n']==4 and R.past[-1]['bis']-R.past[-1]['von'] in (239,240,241) and not R.done
R.mark('d',t+5,t+250); assert not R.done,'offen gebliebenes Fenster darf nicht doppelt zählen'
R.mark('d',t+300,t+320); assert list(R.done)==['d'] and abs(R.left(N,t+330)-180)<2
assert R.update({'d'},t+330) and not R.update(set(),t+340)   # ausgefallene Streams blockieren die Runde nicht
assert F.span(20)=='unter 1 min' and F.span(300)=='5 min' and F.span(7200)=='2,0 Std.'
from signalbot import panel as P, views as V, table as T
from signalbot.browser import StreamBrowser
from signalbot.common import read_json, STATE_DIR
P.write_json=V.write_json=lambda *a:None; T.WIDTHS_FILE=Path('arbeit/_breiten47.json'); auf=[]; V.webbrowser.open=auf.append
echt=P.read_json; pool=[x for x in P.all_streams() if x.get('kategorie') not in ('ea','info')]; nm={x['name']:x['nr'] for x in pool}; L=list(nm); now=time.time()
runde=dict(jetzt=[nm[L[3]],L[3]],heute=6,start=now-240,n=len(L)-2,fertig={n:now-10*i for i,n in enumerate(L[6:24])},rest=290.,laden=[L[5]],offen=L[:6],fest=L[:2],nummern=nm,weiter=None,runden=[dict(von=now-600*i-900,bis=now-600*i-360,n=len(L)-2) for i in range(6,0,-1)])
def lies(p,d):
    x=echt(p,d)
    return x|{'ts':time.time(),'runde':runde} if p==P.STATUS_FILE and x else x
P.read_json=V.read_json=lies
x=P.Panel(); x.guide.first_start=lambda:None; r=x.root; r.title('SB47'); r.geometry('1560x920'); err=[]; r.report_callback_exception=lambda *a:err.append(a)
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.02)
def pic(title,f):
    q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':win32gui.FindWindow(None,title)}; im=q.window_image('p')
    if im is not None: cv2.imwrite(f'arbeit/diag/{f}.png',im)
wait(4); assert x.progress.winfo_width()>350,x.progress.winfo_width()
t=[x.progress.itemcget(i,'text') for i in x.progress.find_all() if x.progress.type(i)=='text']; print(t); assert t[0].startswith('Liest Stream') and 'Durchlauf 7 heute' in t[1] and 'noch etwa 5 min' in t[1]
x.tiles['konto'].config(text='verdeckt'); x.tiles['heute'].config(text='verdeckt'); pic('SB47','v47_start')
x.progress.open(); wait(1); assert len(x.progress.now.rows)==len(nm) and len(x.progress.old.rows)==6; pic('Durchläufe der Streams','v47_uebersicht'); x.progress.win.destroy()
runde|={'jetzt':None,'weiter':now+400}; wait(2); t=[x.progress.itemcget(i,'text') for i in x.progress.find_all() if x.progress.type(i)=='text']; assert t[0].startswith('Pause, weiter um'); print(t[0])
runde|={'n':0,'fertig':{},'weiter':None}; wait(2)
e=next(e for e in reversed(x.trades['verlauf']) if e['art']=='gemeinsam' and e.get('bild') and e.get('nr')); x.show_trade('gemeinsam',e['id']); wait(1.5)
b=[w for w in x.signal.tools.winfo_children() if 'YouTube' in w['text']]; assert len(b)==1; b[0].invoke(); assert auf==[x.stream_entry(e['nr'][0])['url']],auf; x.signal_win.title('SIG47'); wait(.3); pic('SIG47','v47_signal')
x.show_picture(e['bild'],e['nr'][0]); wait(.5); assert any('YouTube' in w['text'] for w in x.signal.tools.winfo_children())
assert not err,err
# Schließen: auch wenn das Aufräumen scheitert, muss run() zurückkommen
import tkinter as tk
x.stop_btn.config(state='disabled'); weg=r.destroy
def kaputt(): raise tk.TclError("can't delete Tcl command")
r.destroy=kaputt; x.start_btn.after(300,lambda: r.tk.call(*r.tk.splitlist(r.protocol('WM_DELETE_WINDOW')))) if False else r.after(300,lambda: r.tk.eval(r.tk.call('wm','protocol','.','WM_DELETE_WINDOW')))
t0=time.time(); x.run(); assert time.time()-t0<5; print('Schließen ok')
try: weg()
except tk.TclError as q: print('Tk:',q)
T.WIDTHS_FILE.unlink(missing_ok=True); print('V4.7 ok')
