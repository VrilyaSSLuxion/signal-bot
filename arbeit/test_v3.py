"""V3: TP1 bis TP3 aufteilen, Einstieg Markt oder Limit, Live-Prüfung, Kursausgleich, 480p, Screenshot, Spread. Es wird nichts gehandelt."""
import sys,time,logging; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from types import SimpleNamespace as N
import cv2,numpy as np
from signalbot import main as M, levels as L, chart_reader as R, spread as SP
from signalbot.voting import Vote
from signalbot.common import load_config
logging.disable(logging.CRITICAL)
# --- Lesen am echten Bild von Sniperiq
A=load_config()['symbols']; im=cv2.imread('arbeit/testbilder/sniperiq.png')
f,i=R.read_charts(im,['BTCUSD'],A,None,None,{'BTCUSD':49880.}); s=f['BTCUSD']
assert (s.direction,s.entry,s.sl,s.tps)==('long',49943.55,49871.26,[50015.84,50088.12,50160.41]),s
assert i['BTCUSD']['kurs']==49917.68 and i['BTCUSD']['uhr'] is None and abs(s.spot[0]-.61)<.02 and abs(s.spot[1]-.59)<.02
# --- Uhr
at=lambda h,m,sec=0:time.mktime((2026,12,27,h,m,sec,0,0,0))-time.timezone
box=lambda t:[(t,.99,.9,.98)]
for t,lag in (('17:11:41 UTC',19),('19:11:41 UTC+2',19),('SUN, DEC 27, 2026 AT 10:41:41 PM IST',19),('17:11:41UTC',19),('16:12:00 UTC',3600),('12:12:00 UTC-5',0),('13:02:00 (UTC)',4*3600+600)):
    got=R.clock_lag(box(t),at(17,12)); assert abs(got-lag)<1,(t,got)
assert R.clock_lag(box('19:00 UTC'),at(17,12)) is None and R.clock_lag(box('00:17'),1) is None
assert abs(R.clock_lag(box('23:59:50 UTC'),at(0,0,10))-20)<1,'über Mitternacht'
# --- Aufteilen
info=N(volume_step=.01,volume_min=.01,volume_max=100); M.mt.mt5=N(symbol_info=lambda s:info)
split=lambda v,k:M.mt.split('X',v,L.shares({'tp_teile':k},3))
assert split(1.88,'drittel')==[.64,.62,.62] and split(1,'70')==[.7,.15,.15] and split(.02,'drittel')==[.02,0,0]
assert [round(x,3) for x in L.shares({'tp_teile':'70'},2)]==[.824,.176]
# --- Handel mit nachgestelltem MT5
M.append_jsonl=lambda *a:None; M.all_streams=lambda:[]
b=M.Bot(M.load_config()); b.trades={'open':[],'closed':[],'shadow':[],'verlauf':[],'limit':[]}; b.feed=N(decision=lambda *a:None,vote=lambda *a:None); b.streams={'A':{'nr':18,'name':'A'}}
notes=[]; b._notify=notes.append; b.learner.streams.muted=lambda s:False; b.learner.sltp.update=lambda *a:None
b.switches=L.clean({'risiko_usd':100,'sl_tp':'stream','min_streams':1,'mehrfach':True,'max_trades':2,'limit':True,'spread_auto':True}); b.cfg['trading']['enabled']=True
b.spreads={'BTCUSD':{'vorschlag':2338}}
q=[99.9,100.1]; hit={}; sent=[]; lim=[]; gone=[]; live=[]; m=M.mt; pts=[1910]
m.bid_ask=lambda s:tuple(q); m.atr=lambda *a:1.; m.server_time=lambda s:0; m.positions=lambda:live; m.account=lambda:{'equity':50000}; m.spread_points=lambda s:pts[0]
m.touched=lambda s,late,d,sl,tp:hit.get(tp,'')
m.size=lambda s,dist,risk,lot:{'volume':round(lot or risk*50000/dist/10,2),'verlust':100,'equity':50000}
def market(sym,d,sl,tp,risk,magic,dev,com,lot): sent.append((tp,lot)); live.append(N(ticket=len(sent),magic=magic,symbol=sym,volume=lot or 1,profit=5.,swap=0.)); return {'position':len(sent),'risk_money':abs(100.1-sl)*(lot or 1)*10,'volume':lot or 1,'price':100.1}
def limit(sym,d,price,sl,tp,risk,magic,com,lot,minutes): lim.append((price,tp,lot,minutes)); return {'order':500+len(lim),'risk_money':abs(price-sl)*(lot or 1)*10,'volume':lot or 1,'price':price}
m.place_market,m.place_limit,m.cancel_order=market,limit,gone.append
def sig(entry,late=0,d='long',tps=(102.,103.,104.),sl=99.):
    b._on_signal(Vote('A','A','M1','BTCUSD',d,time.time(),entry,sl,tps[0],list(tps),'bild.jpg'),late); return b.trades['verlauf'][-1]
e=sig(100.); t=b.trades['open'][-1]
assert [x[0] for x in sent]==[102.,103.,104.] and e['demo'] and e['tps']==[102.,103.,104.] and e['bild']=='bild.jpg' and len(t['teile'])==3
assert 95<t['risk_money']<=100.01,t['risk_money']; assert abs(e['lot']-sum(x[1] for x in sent))<1e-9
assert b._open_positions()[0]['floating']==15. and len(b._open_positions())==1
sig(100.); assert len(sent)==6,'drei Teile zählen als ein Trade, der zweite geht noch'
e=sig(100.); assert e['hinweis']=='Höchstzahl offener Trades erreicht' and len(sent)==6
# TP1 erreicht, dann Rest am SL
res={1:{'pnl':60.,'preis':102.,'ts':1.,'grund':'TP'}}; m.closed_result=lambda n:res.get(n); b._check_closed()
first=b.trades['verlauf'][1] if b.trades['verlauf'][0]['art']=='einzel' else b.trades['verlauf'][0]
assert len(b.trades['open'])==2 and first['ziele']==1 and first['status']=='läuft' and any('TP1 erreicht' in n for n in notes)
n=len(notes); b._check_closed(); assert len(notes)==n,'nur einmal melden'
res|={2:{'pnl':-33.,'preis':99.,'ts':2.,'grund':'SL'},3:{'pnl':-33.,'preis':99.,'ts':3.,'grund':'SL'}}; b._check_closed()
assert len(b.trades['closed'])==1 and abs(b.trades['closed'][0]['pnl']+6)<1e-9 and first['status']=='TP1, Rest SL' and first['geld']==-6
res|={k:{'pnl':30.,'preis':104.,'ts':4.,'grund':'TP'} for k in(4,5,6)}; b._check_closed(); assert not b.trades['open'] and len(b.trades['closed'])==2; live.clear()
# Einstieg: Kurs besser = sofort, schlechter = Limit, auch bei frischen Signalen
n=len(sent); e=sig(100.5); assert len(sent)==n+3 and not lim,'Kurs 100 unter Einstieg 100,5: sofort'
b.trades['open']=[]; live.clear()
e=sig(99.8); assert e['status']=='wartet' and [x[:2] for x in lim]==[(99.8,102.),(99.8,103.),(99.8,104.)] and lim[0][3]==240
o=b.trades['limit'][0]; state={500+k:('wartet',0,0.) for k in(1,2,3)}; m.order_state=lambda k:state.get(k,('weg',0,0.))
q[:]=[102.5,102.7]; b._check_limits(); assert not gone,'TP1 ohne uns erreicht: Signal gilt weiter'
q[:]=[104.1,104.3]; b._check_limits(); assert gone==[501,502,503],'letztes Ziel erreicht: löschen'
q[:]=[99.9,100.1]; state={501:('offen',71,99.8),502:('wartet',0,0.),503:('wartet',0,0.)}; b._check_limits(); assert b.trades['limit'] and not b.trades['open']
state={501:('offen',71,99.8),502:('offen',72,99.8),503:('offen',73,99.8)}; b._check_limits(); t=b.trades['open'][-1]
assert not b.trades['limit'] and [x['position'] for x in t['teile']]==[71,72,73] and e['demo'] and e['position']==71; b.trades['open']=[]
e=sig(100.5,d='short',tps=(98.,97.),sl=101.); assert e['status']=='wartet' and lim[-1][:2]==(100.5,97.),'Short: Kurs 100 ist schlechter als 100,5'
m.order_state=lambda k:('weg',0,0.); b._check_limits()
# Alt, aber SL noch nicht erreicht: gilt weiter. SL erreicht: nicht
e=sig(100.5,late=7000); assert e['demo']; b.trades['open']=[]; live.clear()
hit={102.:'TP'}; e=sig(100.5,late=600); assert e['demo'],'TP1 war da, TP3 nicht'; b.trades['open']=[]; live.clear()
hit={104.:'TP'}; assert sig(100.5,late=600)['hinweis']=='TP war schon erreicht'; hit={104.:'SL'}; assert sig(100.5,late=600)['hinweis']=='SL war schon erreicht'; hit={}
n=len(sent); e=sig(100.5,tps=(100.2,103.,104.)); assert [x[0] for x in sent[n:]]==[103.,104.] and e['tps']==[103.,104.],'TP1 schon so gut wie erreicht'
b.trades['open'][-1:]=[b.trades['open'][-1]]; t=b.trades['open'][-1]; ids=[x['position'] for x in t['teile']]
res|={ids[0]:{'pnl':50.,'preis':103.,'ts':9.,'grund':'TP'},ids[1]:{'pnl':-50.,'preis':99.,'ts':5.,'grund':'SL'}}; b._check_closed(); assert e['status']=='TP1, Rest SL',e['status']
b.trades['open']=[]; live.clear()
b.switches['tp_teile']='tp1'; n=len(sent); sig(100.5); assert len(sent)==n+1 and sent[-1]==(102.,None); b.trades['open']=[]; live.clear(); b.switches['tp_teile']='drittel'
b.switches['tp_regel'],b.switches['crv']='fest',2.; n=len(sent); sig(100.5); assert len(sent)==n+1,'festes Chance-Risiko: ein Ziel'; b.switches['tp_regel']='stream'; b.trades['open']=[]; live.clear()
pts[0]=2400; assert 'erlaubt 2338' in sig(100.5)['hinweis']; b.switches|={'spread_auto':False}; b.switches['spreads']['BTCUSD']=0; assert sig(100.5)['demo']
# --- Live oder Aufzeichnung
P={'BTCUSD':50000.}; go=lambda k=None,u=None,n='A':b._is_live(n,{'BTCUSD':{'uhr':u,'kurs':k}},P,time.time())
assert go(50045.) and b.live['A']['art']=='Kurs' and go(50045.,20) and b.live['A']['art']=='Uhr'
assert not go(50045.,1000) and b.live['A']['art']=='Uhr' and not go(50045.,1000) and b.live['A']['art']=='alt','Uhr 17 Minuten zurück'
assert go(50045.,7200),'genau 2 Stunden und der Kurs passt: Zeitzone falsch gelesen'; assert not go(49000.,7200)
assert all(go(49273.,None,'B') for _ in range(9)),'immer derselbe falsche Wert: Mauszeiger auf alter Kerze'
r=[go(49000.+k,None,'C') for k in range(6)]; assert r==[True]*3+[False]*3 and b.live['C']['art']=='alt','fremder Kurs, der sich bewegt'
assert go(None,None,'D') and b.live['D']['art']==''
assert all(b._is_live('E',{'BTCUSD':{'uhr':None,'kurs':49000.+k,'nah':True}},P,time.time()) for k in range(9)),'der echte Kurs steht woanders im Bild'
go(50045.,10,'F'); assert all(go(49000.+k,None,'F') for k in range(9)),'Uhr war eben richtig'
b.learner.streams.muted=lambda s:True; b.learner.streams.weight=lambda s:.17; assert sig(100.5)['demo']; b.switches['stumm']=True; assert 'stummgeschaltet' in sig(100.5)['hinweis']; b.switches['stumm']=False
# --- Kursausgleich
assert b._offset('A','BTCUSD')==0; b.switches['ausgleich']=True; assert b._offset('A','BTCUSD')==-45. and b._offset('D','BTCUSD')==0
# --- 480p-Probe
M.write_json=lambda *a:None; b.quality={}; b.streams={'A':{'nr':18,'name':'A','charts':['BTCUSD']}}; b.sharp={'A':.2}; b.switches['durchschalten']=False
for k in range(8): b.last_probe=0; b._probe_quality('A',im,{'BTCUSD':49880.},f)
print('Sniperiq mit 480p:',b.quality['A'])
# --- Screenshot
M.PICTURE_DIR=Path('arbeit/diag'); name=b._picture('A','BTCUSD','M1',s,im,time.time()); out=cv2.imread(f'arbeit/diag/{name}'); assert out.shape[0]==im.shape[0]+40
Path('arbeit/diag/v3_screenshot.jpg').unlink(missing_ok=True); Path(f'arbeit/diag/{name}').rename('arbeit/diag/v3_screenshot.jpg')
assert SP.advice(1910,2337)==2338 and SP.advice(49,50)==54 and L.clean({'martingale':{'stufen':12}})['martingale']['stufen']==12
print('V3 ok')
