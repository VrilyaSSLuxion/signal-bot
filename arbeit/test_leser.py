import sys, logging, time; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import cv2
from signalbot.chart_reader import read_charts, ocr_boxes
from signalbot.common import load_config
logging.disable(logging.INFO)
al=load_config()['symbols']
crop=lambda im:(lambda f:im[int(54*f):int(603*f),int(71*f):int(1050*f)])(im.shape[1]/1280)
for n,c in (('relaxtrade',0),('infinity_seite',1),('werbung_seite',1)):
    im=cv2.imread(f'arbeit/testbilder/{n}.jpg'); im=crop(im) if c else im
    t=time.time(); print(n,im.shape[:2])
    for s,r in read_charts(im,['BTCUSD','ETHUSD'],al)[0].items(): print('  ',s,r)
    print('   %.1fs'%(time.time()-t))

from signalbot.chart_reader import interpret
H=('BTC/USDT',1,.1,.03); A=al['BTCUSD']
d=lambda *b:(lambda r:r and r.direction)(interpret([H,*b],'BTCUSD',A))
assert d(('SELL',.9,.2,.5),('SROART BUY',.9,.8,.5))=='long'
assert d(('BUY',.9,.2,.5),('SMART SAL',.9,.8,.5))=='short'
assert d(('SELL',.9,.2,.5),('SMART BUY',.4,.8,.5)) is None
assert d(('BUY SELL',.9,.8,.5)) is None
assert d(('ENTRY: 100',.9,.9,.5),('SL: 95',.9,.9,.7),('TP1: 110',.9,.9,.3))=='long'
assert d(('ENTRY: 100',.9,.9,.5),('SL: 95',.9,.9,.7),('TP1: 90',.9,.9,.3)) is None
assert interpret([('BUY',.9,.8,.5)],'BTCUSD',A) is None
assert d(('LONG',.9,.3,.9),('SHORT',.9,.4,.9)) is None
assert d(('STRENGTH ABOVE 49824.9,',.9,.8,.4),('TRIGGERED',.9,.8,.42),('STOP AT 49630.9',.9,.8,.6),('T1 AT 49911.4',.9,.8,.3))=='long'
assert d(('WEAKNESS BELOW 1582.44,',.9,.8,.4),('NOT TRIGGERED',.9,.8,.42),('STOP AT 1588.86',.9,.8,.2)) is None
assert d(('ENTRY (49418.23)',.9,.8,.5),('SL (49237.84)',.9,.8,.6),('TP1 (49598.68)',.9,.8,.4))=='long'
assert d(('ENTRY : 100',.9,.8,.5),('STOP LOSS:',.9,.8,.6),('TP 1 : 98',.9,.8,.7))=='short'
from signalbot.voting import SignalTracker, Voting, Vote
from signalbot.chart_reader import ChartSignal as C
T=SignalTracker(); T.warm_up=0; L,S=C('B','long','schild'),C('B','short','schild')
assert [T.update('a','B',x,i) for i,x in enumerate([L,L,S,L,S,None,S,S])]==[False]*6+[True,False]
T=SignalTracker(); assert [T.update('a','B',x,i) for i,x in ((0,L),(30,S),(60,S),(90,S),(150,L),(180,L))]==[False]*5+[True]  # erste 2 Minuten nur Bestand
def run(*vs,watch=None,now=100):
    v=Voting(load_config()); [v.add(Vote(s,o,t,'B',r,ts)) for s,o,t,r,ts in vs]
    w=[dict(stream=s,operator=o,timeframe=t,symbol='B') for s,o,t,*_ in (watch or vs)]
    r=v.evaluate(w,{x['stream']:.5 for x in w},now); return r and r.direction
assert run(('a','x','M1','long',90),('b','y','M5','long',90))=='long'
assert run(('a','x','M1','long',90),('b','y','M15','long',90)) is None      # Zeitebenen zu weit auseinander
assert run(('a','x','M5','long',90),('b','x','M5','long',90)) is None       # gleicher Betreiber
assert run(('a','x','M5','long',90),('b','y','M5','short',90)) is None
assert run(('a','x','M5','long',90),('b','y','M5','long',90),('c','z','M5','short',90)) is None  # Veto
assert run(('a','x','M1','long',90),('b','y','M5','long',90),now=400) is None  # M1-Signal abgelaufen
r=interpret([H,('ENTRY 49825.91',.9,.8,.5),('SL 50355.8',.9,.8,.3),('TP1 (205',.9,.8,.7)],'BTCUSD',A); assert r.direction=='short' and r.tp is None
from signalbot.chart_reader import read_timeframe
assert read_timeframe([('BITCOIN / U.S. DOLLAR · 15 · CRYPTO',.9,.1,.05)])=='M15'
assert read_timeframe([('BITCOIN / U.S. DOLLAR · 4H · CRYPTO',.9,.1,.05)])=='H4'
from signalbot.voting import Decision, level_variants
D=Decision('B','long','M5',[],1,sl_all=[48900,48950,49000],tp_all=[49800,50000,50400])
assert level_variants(D,49500)=={'mitte':(48950,50000),'eng':(49000,49800),'weit':(48900,50400)}
assert level_variants(D,49900)['eng']==(49000,50000) and level_variants(D,48000)=={}
from signalbot.chart_reader import find_arrows
f=cv2.imread('arbeit/testbilder/lux.png'); h,w=f.shape[:2]
assert ''.join(d[0] for _,d in find_arrows(f[int(.035*h):int(.93*h),int(.03*w):int(.79*w)]))=='lslslslsl'
from signalbot.voting import Voting,Vote,SignalTracker
from signalbot.common import load_config as LC
from signalbot.chart_reader import ChartSignal as CS
V=Voting(LC()); w=[dict(stream=x,operator=x,timeframe='M5',symbol='BTCUSD') for x in 'ab']
V.add(Vote('a','a','M5','BTCUSD','long',1000.,100.,99.,102.)); V.add(Vote('b','b','M5','BTCUSD','long',1001.,100.,98.,103.))
D=V.evaluate(w,{'a':.4,'b':.6},1002.); assert level_variants(D,100.)['stream']==(98.,103.)     # besserer Stream, 1:1
assert level_variants(D,97.)=={}                                                               # Kurs schon unter allen SL -> ATR
D.pairs=[]; assert 'stream' not in level_variants(D,100.)
T=SignalTracker(); T.update('s','B',CS('B','short','level',100.,101.,99.),0); T.update('s','B',CS('B','long','level',100.,99.,102.),1)
n=CS('B','long','level',None,99.,None); assert T.update('s','B',n,2) and (n.entry,n.tp)==(100.,102.)
print('Regeltests ok')
