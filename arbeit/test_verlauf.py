"""Verlauf, Magic Number und Trade-Ende mit nachgestelltem MT5 prüfen. Es wird keine Order gesendet und nichts gespeichert."""
import sys,time; sys.path.insert(0,'.')
from signalbot import main as M, mt5_bridge as mt
from signalbot.common import load_config
from signalbot.voting import Decision
import MetaTrader5 as m5
import logging; logging.disable(logging.CRITICAL)  # nichts ins echte Protokoll
cfg=load_config(); mt.connect(cfg)
ids=[d.position_id for d in m5.history_deals_get(int(time.time())-3*86400,int(time.time())+86400) if d.entry==1][-3:]
print('Echte geschlossene Trades anderer EAs, nur gelesen:'); [print(' ',mt.closed_result(i)) for i in ids]
M.append_jsonl=lambda *a:None
b=M.Bot(cfg); b.trades={'open':[],'closed':[],'shadow':[],'verlauf':[],'limit':[]}; b.feed=type('F',(),{'decision':lambda *a:None})()
b.streams={'A':{'nr':3},'B':{'nr':5},'C':{'nr':8}}; b.switches|={'magic':251126,'magic_stream':True,'sl_tp':'stream','groesse':'lot','lots':{'BTCUSD':.1,'XRPUSD':.06},'min_streams':2,'max_trades':5,'max_spread':50,'mehrfach':False}; b.cfg['trading']['enabled']=True
q=[100.,100.1]; mt.bid_ask=lambda s:tuple(q); mt.atr=lambda *a:1.; mt.server_time=lambda s:0; pos=[]; mt.positions=lambda:pos; sent=[]
def place(*a): sent.append(a); return {'position':777,'risk_money':10.,'volume':.1,'price':100.1}
mt.place_market=place
D=lambda:Decision('BTCUSD','long','M5',['A','B','C'],1.,None,99.,102.,[98.,99.],[102.,103.],'A',[('C',99.,102.),('A',98.,103.)])
b._on_decision(D(),time.time()); a=sent[0]; print('SL/TP',a[2:4],'Magic',a[5],'Kommentar',a[7],'Lot',a[8]); assert a[5]==25112608 and a[2:4]==(99.,102.)
pos=[type('P',(),{'ticket':777,'magic':25112608,'symbol':'BTCUSD'})()]; b._on_decision(D(),time.time()); assert len(sent)==1   # keine zweite Position
q[:]=[102.5,102.6]; b._update_history(); mt.closed_result=lambda i:{'pnl':19.,'preis':102.,'ts':time.time(),'grund':'TP'}; b._check_closed()
for e in b.trades['verlauf']: print({k:e.get(k) for k in('art','nr','demo','magic','status','geld','R','entry','ende_preis')})
assert [e['status'] for e in b.trades['verlauf']]==['TP','TP'] and not b.trades['open']

# --- einzeln: jeder Stream eigener Trade und eigene Magic Number
from signalbot.voting import Vote,Voting
b.trades={'open':[],'closed':[],'shadow':[],'verlauf':[],'limit':[]}; b.feed.vote=lambda *a:None; type(b.feed).vote=lambda *a:None; sent.clear(); pos.clear(); q[:]=[100.,100.1]; b.switches['min_streams']=1
n=[0]
def place2(*a): sent.append(a); n[0]+=1; return {'position':900+n[0],'risk_money':10.,'volume':a[8],'price':100.1}
mt.place_market=place2; V=lambda st,d,sl,tp:Vote(st,st,'M5','BTCUSD',d,time.time(),None,sl,tp)
b._on_signal(V('A','long',99.,102.)); b._on_signal(V('B','short',101.,98.)); b._on_signal(V('A','long',99.,102.))
print('einzeln:',[(a[1],a[2],a[3],a[5],a[7],a[8]) for a in sent]); assert [a[5] for a in sent]==[25112603,25112605]
assert b.trades['verlauf'][-1]['hinweis']=='schon ein Trade offen'
b.switches['martingale']['an']=False; b.switches['mehrfach']=True; b._on_signal(V('A','short',101.,98.)); assert len(sent)==3 and sent[-1][5]==25112603; b.switches['mehrfach']=False; print('mehrfach ok'); b._on_signal(V('C','long',99.95,102.)); print(b.trades['verlauf'][-1]['hinweis']); assert 'Spread' in b.trades['verlauf'][-1]['hinweis']
b.switches['max_trades']=2; b.trades['open']=[]; b.switches['max_trades']=1; pos.append(type('P',(),{'ticket':1,'magic':25112603,'symbol':'BTCUSD'})()); b._on_signal(V('C','long',99.,102.)); assert 'Höchstzahl' in b.trades['verlauf'][-1]['hinweis']
# --- Mindestzahl gilt wörtlich, auch wenn viele Streams lesbar sind; Gegenstimmen blockieren
def vote(k,sides,watch=10):
    v=Voting(cfg); v.min_operators=k; t=time.time()
    for i,d in enumerate(sides): v.add(Vote(f's{i}',f's{i}','M5','BTCUSD',d,t))
    w=[dict(stream=f's{i}',operator=f's{i}',timeframe='M5',symbol='BTCUSD') for i in range(watch)]
    r=v.evaluate(w,{x['stream']:.5 for x in w},t); return r and (r.direction,len(r.streams))
print(vote(2,['long']*2),vote(3,['long']*2),vote(3,['short']*3),vote(2,['long','long','short']),vote(2,['long']*3+['short']))
assert vote(2,['long']*2)==('long',2) and vote(3,['long']*2) is None and vote(3,['short']*3)==('short',3) and vote(2,['long','long','short']) is None and vote(2,['long']*3+['short'])==('long',3)
print('fremde Nutzung von 251126:',mt.foreign_use(lambda x:x==251126 or x//100==251126),'| von 20261216:',mt.foreign_use(lambda x:x==20261216)); print('Verlauf ok')
