"""V4.8: Einführung. Findet jeder Schritt sein Feld, sitzt die Sprechblase im Fenster, speichert die Einrichtung richtig? Schreibt nichts in echte Dateien.
Mit „bild“: Bilder nach arbeit/diag/v48_*.png"""
import re,sys,time,cv2,numpy as np,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import panel as P, views as V, table as T, einfuehrung as G, themen as H
from signalbot.browser import StreamBrowser
saved=[]; P.write_json=lambda f,d:f!=P.PREVIEW_FILE and saved.append((f,d)); lesen=G.read_json; G.read_json=lambda f,d:d if f==G.SEEN_FILE else lesen(f,d); V.write_json=lambda *a:None; seen=[]; G.write_json=lambda f,d:seen.append(d); T.WIDTHS_FILE=Path('arbeit/_breiten48.json')
P.messagebox.askyesno=lambda *a,**k:False
x=P.Panel(); r=x.root; r.title('SB48'); r.geometry('1560x920+20+5'); err=[]; r.report_callback_exception=lambda *a:err.append(a); x.popup=lambda *a,**k:None
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.01)
def shot(h):
    q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':h}; return q.window_image('p')
def frame(w): return win32gui.GetParent(w.winfo_id()) or w.winfo_id()
def tour_pic(name):
    """Bedienfenster mit Schleier und Sprechblase zusammengesetzt, so wie man es sieht."""
    g=x.guide; im=shot(int(r.wm_frame(),16))
    dark=(im*.34).astype(np.uint8); hit=g.target(); ox,oy=r.winfo_rootx(),r.winfo_rooty()
    a=lambda X,Y:(X-ox,Y-oy); (x1,y1),(x2,y2)=a(hit[0]-5,hit[1]-5),a(hit[2]+5,hit[3]+5); x1,y1=max(0,x1),max(0,y1); dark[y1:y2,x1:x2]=im[y1:y2,x1:x2]; cv2.rectangle(dark,(x1,y1),(x2,y2),(83,196,246),3)
    b=shot(frame(g.bubble)); X,Y=a(g.bubble.winfo_rootx(),g.bubble.winfo_rooty()); h,w=b.shape[:2]; h=min(h,dark.shape[0]-Y); w=min(w,dark.shape[1]-X); dark[Y:Y+h,X:X+w]=b[:h,:w]; cv2.imwrite(f'arbeit/diag/v48_{name}.png',dark)
wait(3); g=x.guide; bild='bild' in sys.argv
if bild:
    for k in ('konto','heute','floating'): x.tiles[k].config(text='verdeckt')
    for w in (x.mart_note,x.example): w.config(text=re.sub(r' (\(|= )[\d.,]+ % vom Konto\)?','',w['text']))   # daraus könnte man den Kontostand ausrechnen
    x.refresh=lambda:None
before=(set(x.folded),x.tabs.select(),x.trade_tabs.select()); saved.clear()
g.tour(); wait(.3); assert len(g.steps)==len(H.TOPICS); klein=0
for n,t in enumerate(H.TOPICS):
    wait(.25); hit=g.target(); assert hit,('kein Feld',t.key); X,Y,W,Hh=r.winfo_rootx(),r.winfo_rooty(),r.winfo_width(),r.winfo_height()
    assert hit[2]-hit[0]>20 and hit[3]-hit[1]>10 and hit[0]>=X-2 and hit[2]<=X+W+2 and hit[3]<=Y+Hh+2,(t.key,hit,(X,Y,W,Hh))
    assert win32gui.GetWindowRect(g.shade.winfo_id())==win32gui.GetWindowRect(r.winfo_id()),(t.key,'Schleier sitzt falsch')
    b=g.bubble; bx,by,bw,bh=b.winfo_rootx(),b.winfo_rooty(),b.winfo_width(),b.winfo_height(); assert bx>=X and by>=Y and bx+bw<=X+W and by+bh<=Y+Hh,(t.key,'Blase',bx,by,bw,bh)
    cover=max(0,min(bx+bw,hit[2])-max(bx,hit[0]))*max(0,min(by+bh,hit[3])-max(by,hit[1]))/((hit[2]-hit[0])*(hit[3]-hit[1])); print(f'{n+1:2} {t.key:14} Feld {hit[2]-hit[0]}x{hit[3]-hit[1]}  Blase {bw}x{bh}  verdeckt {cover:.0%}'); assert cover<.6,(t.key,cover)
    if bild and t.key in ('weiter','martingale','streams','teile','runde','trades'): tour_pic('rundgang_'+t.key)
    g.go(1)
wait(.2); assert g.shade is None and (set(x.folded),x.tabs.select(),x.trade_tabs.select())==before and not saved,'Fenster sieht danach anders aus oder etwas wurde gespeichert'
# Bewegen, Verkleinern, zurück, Abbrechen
g.tour(short=True); wait(.2); g.go(1); wait(.2); r.geometry('1500x740+60+20'); wait(.9); assert g.shade.winfo_rootx()==r.winfo_rootx() and g.shade.winfo_width()==r.winfo_width()
for _ in range(len(g.steps)-2): g.go(1); wait(.08); b=g.bubble; assert b.winfo_rooty()+b.winfo_height()<=r.winfo_rooty()+r.winfo_height()+2,(g.steps[g.i].key,'zu hoch für das kleine Fenster')
g.go(-1); wait(.1); g.end(); r.geometry('1560x920+20+5'); wait(.5)
# „groß“ bleibt erhalten
x.only('einstellungen'); z=set(x.folded); g.tour([H.BY_KEY['weiter']]); wait(.3); g.end(); assert set(x.folded)==z and x.before_big is not None; x.only('einstellungen'); wait(.2)
# Hilfe
g.help('weiter'); wait(.4); assert g.list.selection()==('weiter',)
if bild: cv2.imwrite('arbeit/diag/v48_hilfe.png',shot(win32gui.FindWindow(None,'Hilfe')))
g.search.insert(0,'martingale'); g._fill_list(); wait(.1); assert g.list.exists('martingale') and not g.list.exists('vorschau')
for t in H.TOPICS: g._explain(t); r.update()
g.win.destroy()
# Einrichtung: ohne „Übernehmen“ ändert sich nichts
saved.clear(); g.setup(); wait(.3)
for i in range(len(g.QUESTIONS)+1):
    g._page(i); wait(.12); w=g.win; low=max([c.winfo_y()+c.winfo_height() for c in w.winfo_children()[:-1] if c.winfo_ismapped() and c.winfo_y()<w.winfo_height()]+[0]); foot=w.winfo_children()[2]; assert all(c is foot or c.winfo_y()+c.winfo_height()<=foot.winfo_y()+1 for c in w.winfo_children()),(i,'Seite zu lang')
    if bild and i in (2,5): cv2.imwrite(f'arbeit/diag/v48_einrichtung_{i}.png',shot(win32gui.FindWindow(None,'Einrichtung')))
g._page([q[0] for q in g.QUESTIONS].index('groesse')); g.fields['risiko_usd'].delete(0,'end'); g.fields['risiko_usd'].insert(0,'abc'); assert not g._read() and 'Zahl' in g.error['text']; print(g.error['text'])
g.fields['risiko_usd'].delete(0,'end'); g.fields['risiko_usd'].insert(0,'75'); assert g._read(); g.new['limit']='nah'; g.new['martingale']=not g.old['martingale']; g._page(len(g.QUESTIONS)); wait(.2); assert not saved
if bild: cv2.imwrite('arbeit/diag/v48_einrichtung_ende.png',shot(win32gui.FindWindow(None,'Einrichtung')))
on=x.on; alt=x.mart_since; g.apply(); wait(.2); f,d=[s for s in saved if s[0]==P.SWITCH_FILE][-1]
assert d['limit']=='nah' and d['risiko_usd']==75 and d['martingale']['an']==g.new['martingale'] and d['handeln']==on and d['min_streams']==g.old['min_streams'],d
g.win.destroy(); g.first_start(); wait(.3); assert seen and g.win.winfo_exists()
if bild: cv2.imwrite('arbeit/diag/v48_willkommen.png',shot(win32gui.FindWindow(None,'Willkommen')))
g.win.destroy(); assert x.progress.winfo_width()>330,x.progress.winfo_width()
assert not err,err
r.destroy(); T.WIDTHS_FILE.unlink(missing_ok=True); print('V4.8 ok')
