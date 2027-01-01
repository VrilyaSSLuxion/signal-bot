"""Leser für feste Sätze, mit den Einträgen aus streams.yaml und gesicherten Bildern."""
import sys,cv2,glob,yaml; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from signalbot import chart_reader as C
from signalbot.common import load_config
A=load_config()['symbols']; S={s['nr']:s for s in yaml.safe_load(open('streams.yaml',encoding='utf8'))['streams']}; P={'BTCUSD':49110.,'XAUUSD':3577.,'ETHUSD':1618.}
def rd(nr,f): s=S[nr]; return C.read_charts(cv2.imread(f),s['charts'],A,s.get('bereiche'),s.get('art'),P,s.get('zoom',2))
K='arbeit/kandidaten_neu2/'
for nr,f,want in [(62,K+'Brgg9ZN_lL0_2.png','short'),(63,K+'WJKOla4NPlo_2.png','long'),(63,'arbeit/kandidaten_live/WJKOla4NPlo_1.png','long'),(63,'arbeit/kandidaten_live/WJKOla4NPlo_2.png','long'),(64,K+'bYmiWBMBEro_0.png','short'),(64,K+'bYmiWBMBEro_2.png','short'),(61,K+'moPijOSBFTk_2.png','short'),(61,'arbeit/kandidaten_live/moPijOSBFTk_2.png',None)]:
    g,n=rd(nr,f); v=g['BTCUSD']; print(nr,f[-17:],v and v.direction,n['BTCUSD']['tf']); assert (v and v.direction)==want; assert nr==61 or n['BTCUSD']['tf'] is None
# falsches Bild (Werbung, anderer Stream): nichts melden
for nr in (62,63,64): assert not any(rd(nr,K+'dn8emL7R5EU_2.png')[0].values()) and not any(rd(nr,K+'V8Xw20Biewc_2.png')[0].values())
b=lambda t,x=.1:(t,.9,x,.5)
assert C.text_signal([b('15M·SHORT'),b('15M LONG')],r'^15M\W*(LONG|SHORT)') is None
print('Textsignal ok')
