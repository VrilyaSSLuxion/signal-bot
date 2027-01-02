"""Position eines Menschen im MetaTrader-Chart lesen (Pro Liquidity Fx, echtes Bild) und Silber. Kein Handel."""
import sys; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import cv2
from signalbot.chart_reader import read_charts,chart_position,symbol_by_price
from signalbot.common import load_config
from signalbot.parser import to_float
from signalbot import levels as L
A=load_config()['symbols']; im=cv2.imread('arbeit/testbilder/proliq.png'); P={'BTCUSD':47100.,'XAUUSD':3579.,'XAGUSD':42.386}
for z in (2,2.5,3):
    s,i=read_charts(im,['BTCUSD','XAUUSD'],A,[[.715,0,1,1]]*2,'mt5chart',P,z); b=s['BTCUSD']; assert (b.direction,b.entry,b.sl,b.tp)==('short',47131.16,47421.5,None),(z,b); assert s['XAUUSD'] is None and not i['XAUUSD']['leer']
skala=[(f'{47000+100*k}.00',1,.9,.8-.05*k) for k in range(12)]; kopf=[('SELL',1,.05,.14),('BUY',1,.76,.14)]
f=lambda *t:chart_position(skala+kopf+list(t),47500.)
assert f()==(None,True)   # MetaTrader zu sehen, nichts offen
r=f(('BUY 0.10, +3.20 USD',1,.2,.591),('SL, -5.00 USD',1,.2,.691),('TP, 9.00 USD',1,.2,.491))[0]; assert (r.direction,r.entry,r.sl,r.tp)==('long',47400.,47200.,47600.),r
assert f(('BUY 0.10, 1 USD',1,.2,.591),('SELL 0.10, 1 USD',1,.2,.491))==(None,False)      # beides offen: keine klare Richtung
assert f(('SE11 0.10, 1 USD',1,.2,.591))==(None,False)                                      # verlesen heißt nicht „geschlossen“
assert chart_position(kopf,47500.)==(None,False) and chart_position(skala,47500.)==(None,False) and chart_position(skala+kopf,None)==(None,False)
# Silber
assert to_float('42.386')==42.386 and L.coin('XAGUSD')=='XAG (Silber)' and L.fmt(42.386)=='42.386' and 'XAGUSD' in L.DEFAULTS['lots']
box=[('SILVER / U.S. DOLLAR 5',1,.2,.05)]+[(f'42.{k}00',1,.95,.1*k) for k in range(1,7)]; assert symbol_by_price(box,P,A,'XAGUSD')=='XAGUSD'
print('MT5-Chart und Silber ok')
