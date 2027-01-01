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
# Das neueste Schild ist minutenlang nicht lesbar und taucht wieder auf: kein neues Signal. Ein echtes neues schon
t=SignalTracker(); t.update('s|M5','E',S('short',.8),0); r=[t.update('s|M5','E',S('long',.2),n*30.) for n in range(1,14)]
r+=[t.update('s|M5','E',S('short',.79),420.+n*30) for n in range(3)]; assert not any(r),r
r=[t.update('s|M5','E',S('long',.9),600.+n*30) for n in range(2)]; assert r==[False,True],r
# Gespeicherte Bilder von ForexLia: Felder der Tabelle sind keine Schilder
import glob,numpy as np
from pathlib import Path
for f in glob.glob('state/bilder/*_17_*.jpg'):
    if Path(f).name>'20270101-07': continue  # ab hier zeigen Bilder auch echte neue Schilder rechts
    im=cv2.imdecode(np.fromfile(f,np.uint8),1)[40:]
    for h in (im[:,:655],im[:,655:]): assert all(x<.65 for x,_ in find_signs(h)),f
print('Tabelle ok')
f=Path('state/bilder/20270101-072229_17_ETHUSD.jpg')
if f.exists():
    h=cv2.imdecode(np.fromfile(f,np.uint8),1)[40:,655:]; assert find_signs(h)[-1][1]=='long' and .8<find_signs(h)[-1][0]<.9; print('Echtes Buy-Schild ok')
