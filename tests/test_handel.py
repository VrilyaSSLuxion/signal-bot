"""Trockentest: Order nur von MT5 prüfen lassen (order_check), nichts platzieren. Backtest mit Zufallssignalen."""
import sys,json,random,time; sys.path.insert(0,'.')
import MetaTrader5 as mt5
from pathlib import Path
from signalbot import mt5_bridge as mt, backtest
from signalbot.common import load_config
from signalbot.learner import SLTPBandit
cfg=load_config(); mt.connect(cfg)
real=mt5.order_send; seen=[]
class R: pass
def fake(req):
    c=mt5.order_check(req); seen.append(req); print('order_check:',c.retcode,c.comment,'| Lot',req['volume'],'Magic',req['magic'],req['comment'])
    r=R(); r.retcode=mt5.TRADE_RETCODE_DONE; r.price=req['price']; r.order=0; return r
mt5.order_send=fake
acc=mt5.account_info(); q=mt.bid_ask('BTCUSD'); info=mt5.symbol_info('BTCUSD')
per=lambda dist: dist/info.trade_tick_size*info.trade_tick_value*info.volume_min
print('Equity',acc.equity,'Spread',round(q[1]-q[0],2),'Margin 0.01:',mt5.order_calc_margin(0,'BTCUSD',.01,q[1]))
for tf in('M5','M15','H1','H4'):
    a=mt.atr('BTCUSD',14,tf); need=[round(per(k*a)/0.005) for k in(1,2.5)]
    print(tf,'ATR',round(a,1),'Verlust bei Mindestlot 1/2.5 ATR',round(per(a),2),round(per(2.5*a),2),'-> nötige Equity bei 0,5 %',need)
a=mt.atr('BTCUSD',14,'M15')
for d in('long','short'):
    sl,tp=SLTPBandit.levels('1.5x1.5',d,q[1],a)
    print('klein:',mt.place_market('BTCUSD',d,sl,tp,.005,25112603,30,'SignalBot S3+S5'))
    mt.place_market('BTCUSD',d,sl,tp,min(1,1.2*per(abs(q[1]-sl)+q[1]-q[0])/acc.equity),25112603,30,'SignalBot S3+S5')
mt5.order_send=real
# Backtest mit Zufallssignalen
random.seed(1); off=mt.server_time('BTCUSD')-time.time(); now=time.time(); S=[('A','a','M5'),('B','b','M5'),('C','c','M15')]; L=[];W=[]
t=now-5*86400
while t<now-86400:
    d=random.choice(['long','short'])
    for s,o,tf in random.sample(S,random.choice([1,2,3])):
        L.append(dict(stream=s,operator=o,timeframe=tf,symbol='BTCUSD',direction=d,ts=t,entry=None,sl=None,tp=None,mt5_ts=int(t+off))); t+=60
    W.append(dict(ts=t-300,lesbar=[dict(stream=s,operator=o,timeframe=tf,symbol='BTCUSD') for s,o,tf in S])); t+=random.randint(3600,9000)
p=Path('arbeit/backtest_test'); p.mkdir(exist_ok=True)
(p/'s.jsonl').write_text('\n'.join(map(json.dumps,L))); (p/'w.jsonl').write_text('\n'.join(map(json.dumps,W)))
print('Serverzeit minus PC-Zeit (h)',round(off/3600,2)); print(backtest.run(p/'s.jsonl',p/'w.jsonl'))
