"""V2: Risiko in USD, Spreadfilter, Handelszeit, später entdeckte Signale, Limit-Orders, Durchschalten, Auswertung. Es wird nichts gehandelt."""
import sys,time,logging,tempfile; sys.path.insert(0,'.')
from pathlib import Path
from signalbot import main as M, levels as L, auswertung as A
from signalbot.chart_reader import ChartSignal as S
from signalbot.voting import SignalTracker, Vote
logging.disable(logging.CRITICAL)
tmp=Path('arbeit/_v2'); tmp.mkdir(exist_ok=True); M.append_jsonl=lambda *a:None; M.HISTORY_FILE=tmp/'alt.jsonl'
# Uhrzeit
assert [L.clock(x) for x in ('9','9:30','9.30','24','23:59','25','abc','')]==['09:00','09:30','09:30','00:00','23:59',None,None,None]
at=lambda h,m=0:time.mktime((2026,12,27,h,m,0,0,0,-1))
z=lambda a,b,on=True:{'zeit':{'an':on,'von':a,'bis':b}}
assert [L.in_hours(z('10:00','23:00'),at(h)) for h in (9,10,22,23)]==[False,True,True,False]
assert [L.in_hours(z('22:00','06:00'),at(h)) for h in (21,22,3,6)]==[False,True,True,False] and L.in_hours(z('10:00','11:00',False),at(3))
# Ausgelassene Einstellungen bekommen Vorgaben, unsinnige auch
c=L.clean({'zeit':{'an':True,'von':'xx'},'spreads':{'BTCUSD':-3}}); assert c['zeit']=={'an':True,'von':'10:00','bis':'23:00'} and c['spreads']['BTCUSD']==2000 and c['groesse']=='usd'
# Tracker: Stream war 5 Minuten zu, danach steht ein anderes Signal da
def go(steps,name='x|M5'):
    t=SignalTracker(7200); out=[]
    for at_,sig in steps: out.append((t.update(name,'BTCUSD',sig,at_),round(t.late)))
    return out
lvl=lambda d,e:S('BTCUSD',d,'level',e,e-10,e+10); sign=lambda d,p:S('BTCUSD',d,'schild',position=p)
r=go([(0,lvl('long',100)),(200,lvl('long',100)),(500,lvl('short',120)),(520,lvl('short',120))]); assert r[-1]==(True,300),r
r=go([(0,lvl('long',100)),(30,lvl('short',120)),(60,lvl('short',120))]); assert r[-1]==(True,0),r
r=go([(0,sign('long',.8)),(200,sign('long',.8)),(500,sign('short',.79)),(520,sign('short',.79))]); assert r[-1][0],r
r=go([(0,sign('long',.8)),(200,sign('long',.8)),(500,sign('short',.4)),(520,sign('short',.4))]); assert not r[-1][0],'altes Schild ist kein neues Signal'
# Handel mit nachgestelltem MT5
b=M.Bot(M.load_config()); b.trades={'open':[],'closed':[],'shadow':[],'verlauf':[],'limit':[]}; b.feed=type('F',(),{'decision':lambda *a:None,'vote':lambda *a:None})()
b.streams={'A':{'nr':3,'name':'A'}}; b._notify=lambda t:None; b.learner.streams.muted=lambda s:False
b.switches=L.clean({'groesse':'usd','risiko_usd':100,'sl_tp':'stream','min_streams':1,'mehrfach':True,'max_trades':50,'spreads':{'BTCUSD':1900},'spread_auto':False}); b.cfg['trading']['enabled']=True
b.learner.sltp.update=lambda *a:None
q=[100.,100.1]; pts=[1880]; hit=['']; sent=[]; lim=[]; gone=[]
m=M.mt; m.bid_ask=lambda s:tuple(q); m.atr=lambda *a:1.; m.server_time=lambda s:0; m.positions=lambda:[]; m.account=lambda:{'equity':50000}; m.spread_points=lambda s:pts[0]; m.touched=lambda *a:hit[0]
m.place_market=lambda *a:(sent.append(a),{'position':len(sent),'risk_money':100.,'volume':1.,'price':q[1]})[1]
m.place_limit=lambda *a:(lim.append(a),{'order':500+len(lim),'risk_money':100.,'volume':2.,'price':a[2]})[1]
m.cancel_order=gone.append
def sig(late=0,entry=100.,sl=99.,tp=102.,d='long'):
    b._on_signal(Vote('A','A','M5','BTCUSD',d,time.time(),entry,sl,tp),late); return b.trades['verlauf'][-1]
e=sig(); assert e['demo'] and abs(sent[-1][4]*50000-100)<1e-9 and sent[-1][8] is None,'100 USD Risiko'
b.switches['groesse']='risiko'; sig(); assert abs(sent[-1][4]-.005)<1e-9; b.switches['groesse']='usd'
pts[0]=1950; e=sig(); assert e['hinweis']=='Spread 1950 Punkte, erlaubt 1900' and not e['demo']; pts[0]=1880
b.switches['zeit']={'an':True,'von':'10:00','bis':'10:01'}; real=time.localtime; M.in_hours=lambda s:False; e=sig(); assert e['hinweis']=='außerhalb der Handelszeit'; M.in_hours=lambda s:True
M.all_streams=lambda:[{'name':'A','handeln':False}]; e=sig(); assert 'nur Papier' in e['hinweis']; M.all_streams=lambda:[]
n=len(sent); e=sig(120); assert e['demo'] and len(sent)==n+1,'2 Minuten alt: noch handeln'
e=sig(1200); assert e['status']=='ausgelassen' and 'zu alt' in e['hinweis'] and len(sent)==n+1,'20 Minuten alt ohne Limit: nicht mehr'
hit[0]='SL'; old=b.switches['nachholen']; b.switches['nachholen']=20; e=sig(700); b.switches['nachholen']=old; assert e['hinweis']=='SL war schon erreicht' and len(sent)==n+1; hit[0]=''
b.switches['limit']='limit'
e=sig(1200,entry=100.1); assert e['demo'] and len(sent)==n+2 and not lim,'Kurs nicht schlechter als der Einstieg: sofort'
q[:]=[100.8,100.9]; e=sig(1200); assert e['status']=='wartet' and lim[-1][2]==100. and lim[-1][3:5]==(99.,102.) and len(sent)==n+2,'Kurs weg: Limit am Einstieg'
m.order_state=lambda t:('wartet',0,0.); b._check_limits(); assert len(b.trades['limit'])==1
q[:]=[102.1,102.2]; b._check_limits(); assert gone==[501],'TP ohne uns erreicht: löschen'
m.order_state=lambda t:('weg',0,0.); b._check_limits(); assert not b.trades['limit'] and e['status']=='ausgelassen' and 'TP schon' in e['hinweis']
q[:]=[100.8,100.9]; e=sig(1200); k=len(b.trades['open']); m.order_state=lambda t:('offen',77,100.); b._check_limits(); assert len(b.trades['open'])==k+1 and b.trades['open'][-1]['position']==77 and e['demo'] and e['status']=='läuft'
m.order_state=lambda t:('wartet',0,0.); b.switches['mehrfach']=False; b.trades['open'].clear(); sig(1200); first=b.trades['limit'][-1]['order']; sig(1200); assert first in gone,'neues Signal ersetzt die alte Limit-Order'
b._update_history()
# Verlauf wird ausgelagert statt vergessen
old=[]; M.append_jsonl=lambda p,x:old.append(x); b.trades['verlauf']=[{'art':'einzel','id':i,'status':'SL'} for i in range(500)]; b._remember('einzel','BTCUSD','long',['A'],1,1,1,'x'); assert len(old)==1 and len(b.trades['verlauf'])==500
# Durchschalten: nur 6 Plätze, 14 Streams, jeder kommt dran, die wichtigsten bleiben offen
clock_=time.time; T=[1e6]; M.time.time=lambda:T[0]; M.STOP_FILE=M.RELOAD_FILE=M.PREVIEW_FILE=tmp/'nichts'
b=M.Bot(M.load_config()); b._notify=lambda t:None; b._enough_memory = lambda *a:True; b._pc_full=lambda:''
class Br:
    def open(s,k,v): pass
    def close(s,k): pass
    def set_quality(s,k): return True
    def return_focus(s): pass
b.browser=Br(); b.switches['durchschalten']=True; b.switches['max_offen']=6; b.limit=6
b.queue=[dict(name=f's{i}',nr=i,charts=['BTCUSD'],video=str(i)) for i in range(14)]; b.rank={f's{i}':i for i in range(14)}; seen={}; most=0
b.tracker.state[('s9|M5','BTCUSD')]={'pending':None}; left=0
while T[0]<1e6+1800:
    T[0]+=15; b._commands()
    for k in b.streams:
        if T[0]-b.progress[k]['opened']>30: b.loading.pop(k,None); b.reads[k]=b.reads.get(k,0)+1; b.sharp[k]=.2; seen.setdefault(k,[]).append(T[0])
    b._heal(); most=max(most,len(b.streams)); assert len(b.streams)+len(b.queue)==14
gaps={k:max(y-x for x,y in zip(v,v[1:])) for k,v in seen.items()}
print('Durchschalten: gleichzeitig',most,'| längste Pause je Stream in min',{k:round(v/60,1) for k,v in gaps.items()})
assert len(seen)==14 and most==6 and max(gaps[k] for k in('s0','s1'))<=30 and max(gaps.values())<900 and ('s9|M5','BTCUSD') in b.tracker.state
time.time=clock_  # Auswertung
now=time.mktime(time.localtime()); import datetime as dt
real_now=dt.datetime.now().timestamp(); t=lambda d,p,s='A':{'closed_ts':real_now-86400*d,'ts':real_now-86400*d,'pnl':p,'streams':[s],'symbol':'BTCUSD'}
xs=[t(0,-5),t(0,2),t(1,-1),t(2,4),t(2,-1)]; assert A.last_days(xs,5)==[None,None,3,-1,-3] and A.losing_days(xs)==2
assert sum(len(v) for v in A.by_period(xs,'woche').values())==5 and A.period_name('2026-53','woche')=='28.12. – 03.01.' and A.period_name('2026-12','monat')=='Dezember 2026'
for f in tmp.iterdir(): f.unlink()
tmp.rmdir(); print('V2 ok')
