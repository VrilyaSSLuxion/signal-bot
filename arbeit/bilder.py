"""Macht alle Bilder für die Beschreibung auf GitHub: docs/bilder/*.png. Echte Daten, Kontostand verdeckt. Schreibt sonst nichts.
Der Bot sollte laufen, damit Streams und Vorschau gefüllt sind."""
import re,sys,time,cv2,win32gui; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import panel as P, views as V, table as T, einfuehrung as G, themen as H
from signalbot.browser import StreamBrowser
from signalbot.common import PICTURE_DIR, PREVIEW_FILE
Z=Path('docs/bilder'); Z.mkdir(parents=True,exist_ok=True); echt=P.write_json
P.write_json=lambda f,d:echt(f,d) if f==PREVIEW_FILE else None   # nur die Bitte um Vorschaubilder geht an den Bot
V.write_json=G.write_json=lambda *a:None; T.WIDTHS_FILE=Path('arbeit/_breiten_bilder.json'); T.read_json=lambda *a:{}
lies=V.read_json; V.read_json=lambda f,d:{**lies(f,d),'konto':{}} if f==V.STATUS_FILE else lies(f,d)   # Spalte „Vom Konto“ bleibt leer
x=P.Panel(); r=x.root; r.geometry('1560x920+20+5'); meld=x.popup; x.popup=lambda *a,**k:None; err=[]; r.report_callback_exception=lambda *a:err.append(a)
refresh=x.refresh
def masked():
    refresh()
    for k in ('konto','heute','floating'): x.tiles[k].config(text='verdeckt')
    for n in re.findall(r'(?:Verbunden mit|Mbit/s): (.+)',x.net_note['text'])[:1]: x.net_note.config(text=re.sub(r'(Verbunden mit: ).*',r'\1Hausnetz (WLAN)',re.sub(r'\nHöchster Wert je Netz.*','',x.net_note['text'])))   # Name des WLANs nicht veröffentlichen
    x.tile_titles['netz'].config(text='Internet: Hausnetz')
    for w in (x.mart_note,x.example): w.config(text=re.sub(r' (\(|= )[\d.,]+ % vom Konto\)?','',w['text']))   # daraus könnte man den Kontostand ausrechnen
x.refresh=masked
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.01)
def shot(w):
    q=StreamBrowser.__new__(StreamBrowser); q.windows={'p':int(w.wm_frame(),16)}; return q.window_image('p')
def save(name,im): cv2.imwrite(str(Z/f'{name}.png'),im,[cv2.IMWRITE_PNG_COMPRESSION,9]); print(name,im.shape[1],im.shape[0])
def crop(name,w,low=0):
    im=shot(r); a,b=w.winfo_rootx()-r.winfo_rootx(),w.winfo_rooty()-r.winfo_rooty(); save(name,im[max(0,b):b+(low or w.winfo_height()),max(0,a):a+w.winfo_width()])
def gross(key):
    if x.before_big is not None: x.only(next(k for k in x.sections if k not in x.folded))
    if key: x.only(key)
    wait(.3)
sec=lambda k:x.sections[k]['inhalt'].master
def tab(title): book,side=H.page(x,title); book.select(side); wait(.3)
if 'meldungen' in sys.argv: wait(2); x.open_messages(); wait(1); save('meldungen',shot(x.messages_win)); r.destroy(); raise SystemExit
wait(2); x.fold('einstellungen',True); x.fold('maerkte',False); x.fold('streams',False); x.fold('trades',False); x.trade_tabs.select(0); wait(.5); save('uebersicht',shot(r))
gross('streams'); crop('livestreams',sec('streams'),560)
gross('trades'); tab(H.T); crop('trades',sec('trades'),560); tab(H.O); crop('einzelne_streams',sec('trades'),420)
tab(H.H); x.choose_span('tag'); wait(.3); crop('historie',sec('trades'),420); x.choose_span('gesamt'); wait(.3); crop('historie_gesamt',sec('trades'),560); tab(H.B); crop('handelszeiten',sec('trades'),560)
gross('einstellungen'); tab(H.S); crop('einstellungen',sec('einstellungen'),345); tab(H.M); crop('maerkte_lot',sec('einstellungen'),345); tab(H.Z); crop('zeiten_internet',sec('einstellungen'),345)
tab(H.E); crop('streams_bearbeiten',sec('einstellungen'),345); tab(H.R); crop('auswertung',sec('einstellungen'),560)
tab(H.V); wait(6); crop('vorschau',sec('einstellungen')); gross('')
x.progress.open(); wait(1); save('durchlaeufe',shot(x.progress.win)); x.progress.win.destroy()
x.open_messages(); wait(1); save('meldungen',shot(x.messages_win)); x.messages_win.destroy()
good=[e for e in x.trades['verlauf'] if e['art']=='gemeinsam' and e.get('demo') and 'Sniperiq' in e['streams'][0] and len(e.get('tps') or [])>1 and e.get('bild') and (PICTURE_DIR/e['bild']).exists() and str(e['status']).startswith('TP')]
print('Sniperiq mit Zielen:',[(e['id'],e['status']) for e in good[-8:]]); wahl=int(sys.argv[1]) if len(sys.argv)>1 else (good[-1]['id'] if good else 0)
if wahl: x.show_trade('gemeinsam',wahl); wait(1.5); save('signal',shot(x.signal_win)); x.signal_win.destroy()
e=next(e for e in good if e['id']==wahl); meld_x=dict(richtung=e['richtung'],symbol=e['symbol'],ts=e['ts'],nr=e['nr'][0],stream=e['streams'][0],entry=e['entry'],sl=e['sl'],tp=e['tp'],ergebnis='Demo-Trade eröffnet',bild=e['bild'],id=e['id'])
x.popup=meld; x.show_signal(meld_x); wait(.5); save('meldung',shot(x.popups[-1])); [p.destroy() for p in list(x.popups)]; x.popup=lambda *a,**k:None
T.WIDTHS_FILE.unlink(missing_ok=True); print('Fehler:',err); r.destroy()
