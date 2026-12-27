import sys; sys.path.insert(0,'.')
import cv2
from signalbot.chart_reader import *
from signalbot.voting import SignalTracker
for f in ('arbeit/testbilder/neu/btceth5_forexlia.png','arbeit/testbilder/neu/gold5_forexlia.png'):
    im=cv2.imread(f); n=1 if 'gold' in f else 2; w=im.shape[1]//n
    for i in range(n): print(f[-24:],i,[(round(x,2),d) for x,d in find_signs(im[:,i*w:(i+1)*w])])
S=lambda d,p:ChartSignal('E',d,'schild',position=p)
t=SignalTracker(); r=[t.update('s','E',S(d,p),n*30.) for n,(d,p) in enumerate([('short',.8),('long',.18),('long',.18),('short',.79),('short',.79),('long',.9),('long',.9),('long',.89)])]
print(r); assert r==[False]*6+[True,False]
t=SignalTracker(); t.update('s','E',S('short',.8),0); r=[t.update('s','E',S('long',.2),n*30.) for n in range(1,14)]; assert not any(r)
assert [t.update('s','E',S('short',.5),500.),t.update('s','E',S('short',.5),530.)]==[False,True]; print('Sperre ok')
