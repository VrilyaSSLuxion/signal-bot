"""Prüft die Leser an den echten Bildern der Streams aus der Liste des Nutzers."""
import sys; sys.path.insert(0,'.')
import cv2
from signalbot.chart_reader import *
from signalbot.common import load_config
A=load_config()['symbols']; P=dict(BTCUSD=49050,ETHUSD=1568)
def r(f,c,a,z=2.0):
    im=cv2.imread(f'arbeit/testbilder/liste/{f}'); im=cv2.resize(im,(1311,737),interpolation=cv2.INTER_AREA) if im.shape[1]==1280 else im
    s,i=read_charts(im,c,A,None,a,P,z); return [(v.direction,v.entry,v.sl,v.tp) if v else None for v in s.values()]
N=(None,)*3
assert r('_NiE4UZDMZA_echt1.png',['BTCUSD'],'bedingung')==[('short',*N)]
assert r('mqqcAwA7PsM_echt1.png',['BTCUSD'],'position')==[('short',49229.9,50011.1,48226.2)]
assert r('Yt-nIJiCGr4_echt0.png',['BTCUSD','ETHUSD'],'diamondschild')==[('short',*N),('short',*N)]
assert r('Yt-nIJiCGr4_echt1.png',['BTCUSD','ETHUSD'],'diamondschild')==[('short',*N),('short',*N)]
print('alt',r('Yt-nIJiCGr4.jpg',['BTCUSD','ETHUSD'],'diamondschild'))   # erwartet short, long
assert r('3H4IVQejlDE_echt1.png',['BTCUSD'],'level')==[('short',49260.98,49349.51,49172.45)]
P['BTCUSD']=0.9*49050; assert r('mqqcAwA7PsM_echt1.png',['BTCUSD'],'position')==[None]
B=lambda *t:[(a,.9,x,.5) for a,x in t]
assert condition_sign(B(('BEARISH CONDITION',.3),('BULLISH CONDITION',.5)))==(.5,'long')
assert condition_sign(B(('BEARISH CONDITION',.3),('BU??SH CONDITION',.5))) is None
P['BTCUSD']=49050; print('Target Hit',[r(f'mqqcAwA7PsM{x}',['BTCUSD'],'position') for x in ('.jpg','_echt0.png','_echt1.png')])
R=lambda *t:[(a,.9,x,y) for a,x,y in t]
assert open_position(R(('164108428',.1,.5),('SELL',.3,.5),('XAUUSD',.4,.5),('3640.12',.5,.5),('0.00',.6,.5)),'XAU',3638)==('short',3640.12)
assert open_position(R(('XAUUSD',.1,.2),('3636.47',.2,.2)),'XAU',3638) is None
assert open_position(R(('SELL',.3,.5),('XAUUSD',.4,.5),('3640.1',.5,.5),('BUY',.3,.6),('XAUUSD',.4,.6),('3641.1',.5,.6)),'XAU',3638) is None
from signalbot.voting import SignalTracker
C=lambda d,e=None:ChartSignal('B',d,'tabelle',e); T=SignalTracker()
assert [T.update('t','B',C(*a),i*400.) for i,a in enumerate([('short',100.),('short',101.),('leer',),('leer',),('leer',),('leer',),('short',99.),('short',99.),('short',98.)])]==[False]*3+[True]+[False]*3+[True,False]
im=cv2.imread('arbeit/testbilder/liste/k-gO7HFomss_echt1.png'); print(read_charts(im,['XAUUSD'],A,None,'position',{'XAUUSD':3637}))
im=cv2.imread('arbeit/testbilder/liste/mqqcAwA7PsM_echt1.png'); print(read_charts(im,['ETHUSD'],A,None,'position',{'ETHUSD':1568}))
H=[('S/L',.47,.7),('T/P',.55,.7),('PRICE',.4,.7)]
row=lambda y,side,e,sl,tp:[('BTCUSD',.03,y),(side,.3,y),('0.1',.35,y),(e,.41,y),(sl,.475,y),(tp,.555,y),('49 100.00',.62,y)]
b=R(*H,*row(.75,'BUY','49300.00','49000.50','50100.00'),('XAUUSD',.03,.8),('SELL',.3,.8),('3640.1',.41,.8),('3650.0',.475,.8)); p=open_position(b,'BTC',49200); assert p==('long',49300.0); assert terminal_levels(b,'BTC',*p)==(49000.5,50100.0)
b=R(*H,*row(.75,'BUY','49300.00','0.00','0.00')); assert terminal_levels(b,'BTC','long',49300.)==(None,None)
b=R(*H,*row(.75,'BUY','49300.00','49000.50','50100.00'),*row(.8,'BUY','49350.00','49010.50','50100.00')); assert terminal_levels(b,'BTC','long',49300.)==(None,50100.0)
im=cv2.imread('arbeit/testbilder/liste/4cr8WlKBH9A_echt1.png'); print('Balke',[read_charts(im,['BTCUSD','XAUUSD'],A,[[0,0,1,1]]*2,'position',{'BTCUSD':49250,'XAUUSD':3637},z)[1] for z in (2,3)])
print('Liste ok')
