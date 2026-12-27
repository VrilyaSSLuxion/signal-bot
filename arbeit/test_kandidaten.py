"""Leser an den Probebildern der neuen Streams prüfen."""
import sys,time; sys.path.insert(0,'.')
import cv2
from signalbot.chart_reader import read_charts,ocr_boxes
from signalbot.common import load_config
A=load_config()['symbols']; P=dict(BTCUSD=49600,ETHUSD=1582,XRPUSD=.8075,SOLUSD=60.3,ADAUSD=.128,DOGEUSD=.0493,XAUUSD=3638)
T={'doge5_diamond#':(['DOGEUSD'],'tabelle',None),'xrp5_diamond#':(['XRPUSD'],'tabelle',None),'ada5_diamond':(['ADAUSD'],'tabelle',None),'doge5_diamond':(['DOGEUSD'],'level',None),'xrp5_diamond':(['XRPUSD'],'level',None),'xrpsol5_infinity':(['XRPUSD','SOLUSD'],None,None),
 'btceth5_forexlia':(['BTCUSD','ETHUSD'],'tabelle',None),'btc_sniperiq':(['BTCUSD'],'level',[[0,.06,.8,.94]]),'btc_aurivex':(['BTCUSD'],'level',[[0,0,.8,.9]]),'btc_wealth':(['BTCUSD'],'level',[[0,0,.82,.7]]),
 'gold5_infinity':(['XAUUSD'],None,None),'gold5_forexlia':(['XAUUSD'],'tabelle',None),'eth5_diamond':(['ETHUSD'],'level',None)}
for k,(c,art,ber) in T.items():
    im=cv2.imread(f'arbeit/testbilder/neu/{k.strip('#')}.png'); t=time.time(); s,i=read_charts(im,c,A,ber,art,P,3 if 'forexlia' in k else 2)
    print(k,round(time.time()-t,1),'s',{x:(y and (y.direction,y.kind,y.entry,y.sl,y.tp,y.position)) for x,y in s.items()},i)
    if '-v' in sys.argv: print([(b[0],round(b[2],2),round(b[3],2)) for b in ocr_boxes(cv2.resize(im,None,fx=2,fy=2))][:60])
