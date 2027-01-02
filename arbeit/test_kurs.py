"""Live-Kurs im Signalfenster und Kategorie Live-Trading. Nachgemachte Kurse, schreibt nichts in echte Dateien, sendet keine Order.
Mit „echt <Signal-Nr>“: einmal mit echtem Kurs aus MT5 (nur lesen) und Bild nach arbeit/diag/v49_kurs.png"""
import sys,time,cv2,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import panel as P, views as V, table as T, kurs as K, einfuehrung as G
from signalbot.browser import StreamBrowser
saved=[]; P.write_json=V.write_json=G.write_json=lambda f,d:saved.append(Path(f).name+' '+Path(f).parent.name); T.WIDTHS_FILE=Path('arbeit/diag/spalten_test49.json')
echt='echt' in sys.argv; N=int(sys.argv[-1]) if echt else 457
# Rechnung ohne Fenster
d=K.distance
assert d(100,True,100,90,120)[1]==K.GREEN and '50 %' in d(110,True,100,90,120)[0] and 'über' in d(110,True,100,90,120)[0]
assert '50 % vom Weg bis zum SL' in d(95,True,100,90,120)[0] and '50 % vom Weg bis TP1' in d(90,False,100,110,80)[0] and 'unter' in d(90,False,100,110,80)[0]
assert 'Stop-Loss ist schon' in d(111,False,100,110,80)[0] and 'Take-Profit 1 ist schon' in d(79,False,100,110,80)[0] and d(5,True,None,None,None)[0]==''
B=[(0,0,130,80,0),(60,0,105,95,0),(120,0,121,99,0)]; assert K.touched(B,60,True,90,120)=='Seit dem Signal war der Kurs schon am Take-Profit 1' and 'Stop-Loss und am Take' in K.touched(B,0,True,90,120) and K.touched(B,60,False,125,90)=='' and 'Stop-Loss' in K.touched(B,60,False,110,90)
kurs=[47100.]
def falsch(self,s,f):
    n=int(time.time())//300*300; b=[(n-300*(69-i),47000+10*((i*7)%13),47080+10*((i*7)%13),46950+10*((i*7)%13),47040+10*((i*5)%11)) for i in range(70)]
    return None if kurs[0] is None else dict(bid=kurs[0],ask=kurs[0]+2,zeit=time.time(),geholt=time.time(),kerzen=b)
if not echt: K.LivePrices.ask=falsch
x=P.Panel(); r=x.root; r.title('SB49'); r.geometry('1560x920+20+5'); err=[]; r.report_callback_exception=lambda *a:err.append(a); x.popup=lambda *a,**k:None; x.guide.first_start=lambda:None
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.01)
wait(1.5); x.show_trade('gemeinsam',N); wait(8 if echt else 1.5); w=x.signal; L=w.live
print('Fenster',w.winfo_width(),w.winfo_height(),'Kurs',L.number['text'],'|',L.where['text'],'|',L.small['text'])
assert L.winfo_width()>=400 and w.canvas.winfo_width()>600 and len(L.canvas.find_all())>100
if echt:
    q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':int(x.signal_win.wm_frame(),16)}; cv2.imwrite('arbeit/diag/v49_kurs.png',q.window_image('p'))
    for f in K.FRAMES: L.choose(f); wait(2.5); assert L.drawn and L.canvas.find_all(),f
    x.signal_win.destroy(); wait(7); assert not x.live_prices.thread.is_alive(),'Thread läuft weiter'
else:
    a=L.number['text']; kurs[0]=47150.; wait(1.3); assert L.number['text']!=a and L.number['fg']==K.GREEN
    w.fields['entry'].delete(0,'end'); w.fields['entry'].insert(0,'abc'); wait(1.3); assert L.where['text']==''   # halb getippte Zahl stört nicht
    kurs[0]=None; wait(1.3); assert 'Kurs kommt gleich' in L.where['text']; kurs[0]=47100.
    n=x.trades['verlauf'][-1]['id']; x.show_trade('gemeinsam',n); wait(1.3); assert x.signal is not w and x.signal.live.drawn; x.signal_win.show(w); wait(1.3)
    x.signal_win.destroy(); wait(1.3); assert x.price_job is None
    # Kategorie: eigene Gruppe in der Tabelle und in der Liste, Filterknopf
    pool=P.all_streams(); [s.pop('kategorie',0) for s in pool if s.get('kategorie')=='live']; [s.update(kategorie='live') for s in pool if s['nr'] in (64,65)]; P.all_streams=V.all_streams=lambda:[dict(s) for s in pool]; x.ea_stamp=0.; x.ea_numbers(); assert x.live_nr=={64,65}
    x.fill_pool(); k=x.pool_tree.get_children(); assert k.index('kopflive')<k.index('65')<k.index('kopfea')<k.index('kopfinfo')
    rows=x.stream_rows({'symbole':['BTCUSD','XAUUSD'],'streams':{s['name']:dict(nr=s['nr'],stand='gelesen',charts={}) for s in pool if s['nr'] in (1,33,64,65)}}); art=[q['art'] for q in rows]; print(art); assert art[0]=='signal' and art.count('live')==3 and art.index('live')<art.index('ea') and rows[art.index('live')]['titel']
    x._fill_form(next(s for s in pool if s['nr']==65)); assert P.KINDS[x.f_kind.get()]=='live'; x.choose_kind('live'); wait(.2); assert x.kind=='live' and not [f for f in saved if 'streams' in f or 'auftraege' in f]
assert not err,err; r.destroy(); T.WIDTHS_FILE.unlink(missing_ok=True); print('Kurs ok')
