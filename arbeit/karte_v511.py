"""Karte „Signal-Bot“ unter Windows Tools auf V5.1.1. Ohne Zusatz nur Vorschau in arbeit/webseite_vorschau.
Mit „live“: nur FEAR+GREED V30 (live seit 02.01.2027), sichert vorher, ändert nur diese eine Karte. V30 lädt selbst hoch!"""
import json,shutil,sys,os
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
ROOT=Path('C:/Users/Luxio/Downloads/-CLAUDE-/-FEAR+GREED-'); R='https://github.com/VrilyaSSLuxion/signal-bot'; V,D='V5.1.1','02.01.2027'
START,END='  /* signal-bot */\r\n','  /* signal-bot ende */\r\n'
BILDER=(('bedienfenster','docs/bedienfenster.png','Das Bedienfenster mit Märkten, Livestreams und Trades','The control window with markets, livestreams and trades','نافذة التحكم'),
 ('einrichtung','docs/bilder/einrichtung.png','Die Einrichtung zeigt zu jeder Auswahl ein Bild','The setup shows a picture for every choice','الإعداد يعرض صورة لكل خيار'),
 ('signal','docs/bilder/signal.png','Bild zu einem Signal, daneben der Kurs von jetzt','Picture of a signal, next to it the current price','صورة إشارة وبجانبها السعر الحالي'),
 ('rundgang','docs/bilder/rundgang.png','Der Rundgang erklärt jede Einstellung','The guided tour explains every setting','الجولة الإرشادية تشرح كل إعداد'),
 ('einstellungen','docs/bilder/einstellungen.png','Die Einstellungen','The settings','الإعدادات'),
 ('durchlaeufe','docs/bilder/durchlaeufe.png','Durchläufe der Streams','Rounds of the streams','جولات البثوث'),
 ('vorschau','docs/bilder/vorschau.png','Vorschau aller Streams','Preview of all streams','معاينة جميع البثوث'),
 ('trades','docs/bilder/trades.png','Trades und Signale','Trades and signals','الصفقات والإشارات'),
 ('historie','docs/bilder/historie.png','Historie je Tag und je Stream','History per day and per stream','السجل لكل يوم ولكل بث'))
def neu(T):
    T['full']=f'Windows-Programm (Python) · {V}'
    for f in T['facts']:
        if f[0]=='Version': f[1]=V
        if f[0].startswith('Datum'): f[1]=D
    l=T['links'][0]; assert 'archive' in l[0]; l[0]=f'{R}/archive/refs/tags/{V}.zip'; l[4]=l[5]=f'{V} · Windows'; l[6]=V
    T['images']=[[f'img/signal-bot/v51-{n}.png',*t] for n,_,*t in BILDER]
    for i,t in enumerate(('Neuer Livestream eines Kanals wird selbst gefunden, Aufzeichnungen werden nicht gehandelt','Finds a channel\'s new livestream by itself, recordings are not traded','يجد البث الجديد للقناة تلقائيًا ولا يتداول التسجيلات')):
        if t not in T['features'][i]: T['features'][i].append(t)
    for i,(a,b) in enumerate((('Dogecoin und Gold','Dogecoin, Gold und Silber'),('Dogecoin and gold','Dogecoin, gold and silver'),('ودوجكوين والذهب','ودوجكوين والذهب والفضة'))):
        T['features'][i]=[b.join(x.split(a)) if b not in x else x for x in T['features'][i]]
    N=[[V,D,['Einrichtung mit Vorschaubildern, Stop-Order vor dem Einstieg, zeigt an, woran ein Livestream erkannt wurde','Setup with preview pictures, stop order before the entry, shows how a livestream was recognised','إعداد مع صور معاينة وأمر إيقاف قبل الدخول']],
       ['V5.0',D,['Kurs von jetzt und Live-Chart im Signalfenster, Silber, Gruppe Live-Trading','Current price and live chart in the signal window, silver, group for live trading','السعر الحالي ورسم مباشر في نافذة الإشارة، والفضة']],
       ['V4.9',D,['Erkennt Aufzeichnungen am Vergleich mit den echten Kerzen','Recognises recordings by comparing them with the real candles','يتعرف على التسجيلات بمقارنة الشموع']],
       ['V4.8',D,['Einführung ins Programm mit Rundgang, Einrichtung und Hilfe zu jeder Funktion','Introduction with a guided tour, setup and help for every function','مقدمة للبرنامج مع جولة إرشادية وإعداد ومساعدة لكل وظيفة']],
       ['V4.7',D,['Statuszeile mit dem gerade gelesenen Stream und den Durchläufen, Stream direkt in YouTube öffnen','Status line with the stream being read and the rounds, open the stream directly in YouTube','شريط حالة يعرض البث الذي تتم قراءته وعدد الجولات، وفتح البث مباشرة في يوتيوب']],
       ['V4.6','01.01.2027',['Meldungen lassen sich mit einem X wegklicken','Notifications can be closed with an X','يمكن إغلاق الإشعارات بزر X']],
       ['V4.5','01.01.2027',['Gesamtübersicht aller Streams, Spalte für die Martingale-Stufe, Leser für Dreiecke und Punkte','Overall view of all streams, column for the martingale step, reads triangles and dots','نظرة عامة على كل البثوث وعمود مرحلة المارتينجال']],
       ['V4.4','01.01.2027',['Prüft vor jedem Signal, ob der Stream live ist, findet neue Links selbst','Checks before every signal that the stream is live, finds new links by itself','يتحقق من البث المباشر قبل كل إشارة']],
       ['V4','01.01.2027',['Signale auf Knopfdruck in MetaTrader 5 übertragen, mehrere Trades je Stream, neuer Stil','Send signals to MetaTrader 5 with one click, several trades per stream, new look','نقل الإشارات إلى ميتاتريدر 5 بنقرة واحدة']]]
    T['versions']=N+[v for v in T['versions'] if v[0] not in [n[0] for n in N]]
    return T
def setze(www,sicher=None):
    p=www/'windows-tools/index.html'; s=p.read_bytes().decode('utf-8'); assert s.count(START)==s.count(END)==1
    a,b=s.index(START)+len(START),s.index(END); alt=json.loads(s[a:b].strip().rstrip(',')); roh=lambda T:'  '+json.dumps(T,ensure_ascii=False,indent=2).replace('\n','\r\n  ')+',\r\n'
    assert roh(alt)==s[a:b],'Karte wurde von Hand geändert'
    if sicher: sicher.parent.mkdir(parents=True,exist_ok=True); sicher.exists() or shutil.copy2(p,sicher)
    for n,f,*_ in BILDER: shutil.copy2(f,p.parent/f'img/signal-bot/v51-{n}.png')   # Bild zuerst, dann der Text
    t=p.with_suffix('.neu'); t.write_bytes((s[:a]+roh(neu(alt))+s[b:]).encode('utf-8')); os.replace(t,p); print('aktualisiert:',p)
if 'live' in sys.argv:
    for v in ('V30',): setze(ROOT/v/'site/www',ROOT/'Sicherungen/2027-01-02_vor-Signal-Bot-V5.1.1'/v/'index.html')
else:
    z=Path('arbeit/webseite_vorschau'); shutil.rmtree(z,ignore_errors=True); shutil.copytree(ROOT/'V30/site/www',z); setze(z)
