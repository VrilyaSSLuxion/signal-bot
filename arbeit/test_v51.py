"""V5.1: Stop-Order, Erkennung am Signal, Kerzen abschaltbar, Versatz aus Kerzen, Netzname. Es wird nichts gehandelt."""
import sys,time,logging,shutil; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from types import SimpleNamespace as N
from collections import deque
from signalbot import main as M, levels as L, netz, views as V
from signalbot.voting import Vote
logging.disable(logging.CRITICAL); tmp=Path('arbeit/_v51'); shutil.rmtree(tmp,ignore_errors=True); tmp.mkdir()
M.ORDER_DIR=tmp/'a'; M.TRADES_FILE=tmp/'t.json'; M.PAUSE_FILE=tmp/'P'; M.append_jsonl=lambda *a:None; M.all_streams=lambda:[]
assert L.clean({})['vorher']=='markt' and L.clean({})['kerzen'] is True and L.clean({'vorher':'stop','kerzen':False})['vorher']=='stop' and L.clean({'kerzen':False})['kerzen'] is False and L.clean({'vorher':'x'})['vorher']=='markt'
b=M.Bot(M.load_config()); b.trades={k:[] for k in ('open','closed','shadow','verlauf','limit','vergleich')}; b.feed=N(decision=lambda *a:None,vote=lambda *a:None,orders=lambda:[]); b.streams={'A':{'nr':18,'name':'A'}}; b.learner.sltp.update=lambda *a:None
base={'risiko_usd':100,'sl_tp':'stream','min_streams':1,'mehrfach':True,'max_trades':50,'limit':'limit','vorher':'stop'}; b.switches=L.clean(base); b.cfg['trading']['enabled']=True
q=[99.9,100.1]; sent,lim,weg=[],[],[]; m=M.mt; m.bid_ask=lambda s:tuple(q); m.atr=lambda *a:1.; m.server_time=lambda s:0; m.positions=lambda:[]; m.account=lambda:{'equity':50000}; m.spread_points=lambda s:5; m.touched=lambda *a:''; m.closed_markets=lambda s:set()
m.size=lambda s,d,r,lot:{'volume':1.,'verlust':100,'equity':50000}; m.split=lambda s,v,sh:[round(v*x,2) for x in sh]; m.cancel_order=weg.append
m.place_market=lambda sym,d,sl,tp,*a:(sent.append((d,sl,tp)),{'position':100+len(sent),'risk_money':100.,'volume':1.,'price':q[1]})[1]
m.place_limit=lambda sym,d,price,sl,tp,risk,magic,com,lot,minutes,stop=False:(lim.append((d,price,sl,tp,stop)),{'order':500+len(lim),'risk_money':100.,'volume':1.,'price':price})[1]
E={'kerzen':'passt','uhr':'nein','kurs':'passt','youtube':'nein','art':'Kerzen','lesen':'level','versatz':-3.2}
def sig(entry,sl,tp,d='long'): b._on_signal(Vote('A','A','M5','BTCUSD',d,time.time(),entry,sl,tp,[tp],'b.jpg',E)); return b.trades['verlauf'][-1]
# Kurs noch vor dem Einstieg: Stop-Order
e=sig(101.,99.,103.); assert lim[-1]==('long',101.,99.,103.,True) and e['status']=='wartet' and e['weg']=='stop' and not sent and e['entry']==101. and 'Stop-Order' in b.signals[-1]['ergebnis'],(lim,e)
e=sig(99.,101.,97.,'short'); assert lim[-1]==('short',99.,101.,97.,True) and e['weg']=='stop'
# schon weiter: weiter Limit-Order; fast am Einstieg: sofort
e=sig(99.5,99.,103.); assert lim[-1][4] is False and e['weg']=='limit'; n=len(lim); e=sig(100.2,99.,103.); assert len(lim)==n and sent and e['demo']
b.switches=L.clean({**base,'vorher':'markt'}); e=sig(101.,99.,103.); assert len(lim)==n and e['demo']; b.switches=L.clean(base)
# Kurs fällt ohne Einstieg zum Stop-Loss: Stop-Order weg, Limit-Order bleibt
m.order_state=lambda o:('wartet',0,0.); b.trades['limit']=[t for t in b.trades['limit'] if t['direction']=='long']; weg.clear(); q[:]=[98.8,98.9]; b._check_limits(); assert weg==[501] and [t.get('grund') for t in b.trades['limit']]==['SL schon erreicht',None],(weg,b.trades['limit']); q[:]=[99.9,100.1]
# Erkennung steht am Signal und in der Anzeige
assert e['erkannt']==E and any(x['art']=='einzel' and x['erkannt']==E for x in b.trades['verlauf']); assert V.checked(e)[0]=='Kerzen + Kurs' and V.checked({})[0]=='–' and V.checked({'erkannt':{**E,'kerzen':'nein','kurs':'falsch'}})[0]=='unsicher'
t=V.check_text({'erkannt':{**E,'kerzen':'nein'}}); print(t); assert 'Kerzen nicht erkannt' in t and '✔ Kurs' in t and 'Tafel' in t and '-3.2' in t and V.check_text({})==''; z=V.Views._trade_row(e,{},{})['z']; assert set(z)=={c[0] for c in V.HISTORY}
# Kerzen an und aus; Streams ohne lesbare Kerzen laufen weiter über Uhr und Kurs
calls=[]; b._candles=lambda *a:calls.append(1) or C[0]; C=[(0,5)]; info=lambda uhr=None,kurs=None:{'BTCUSD':{'tf':'M5','uhr':uhr,'kurs':kurs}}; P={'BTCUSD':100.}; now=time.time()
assert b._is_live('A',info(),P,now) and b.live['A']['art']=='Kerzen' and b.live['A']['pruefung']=={'kerzen':'passt','uhr':'nein','kurs':'nein'}
b.live.clear(); C[0]=None; assert b._is_live('A',info(kurs=100.1),P,now) and b.live['A']['art']=='Kurs' and b.live['A']['pruefung']=={'kerzen':'nein','uhr':'nein','kurs':'passt'}; assert b._is_live('A',info(uhr=5),P,now) and b.live['A']['art']=='Uhr'
b.live.clear(); assert b._is_live('A',info(),P,now) and b.live['A']['art']=='','ohne alles fällt der Stream nicht weg'
C[0]=(20,5); b.live.clear(); assert not b._is_live('A',info(),P,now) and b.live['A']['pruefung']['kerzen']=='falsch'; n=len(calls); b.switches['kerzen']=False; b.live['A']={'art':'Kerzen','schlecht':0,'falsch':[],'geladen':0.}
assert b._is_live('A',info(),P,now) and len(calls)==n and b.live['A']['art']=='' and b.live['A']['pruefung']['kerzen']=='aus'
# Versatz: zuerst der Kurs im Bild, ohne ihn die Kerzen
b.switches['ausgleich']=True; b.basis.clear(); b.candle_basis={('A','BTCUSD'):deque([-70.,-72.,-68.])}; assert b._offset('A','BTCUSD')==-70.; b.basis[('A','BTCUSD')]=deque([-60.,-61.]); assert b._offset('A','BTCUSD')==-70.; b.basis[('A','BTCUSD')].append(-59.); assert b._offset('A','BTCUSD')==-60.; b.switches['ausgleich']=False; assert b._offset('A','BTCUSD')==0
# Netz: Name, Handy, je Netz eigene Höchstwerte
netz.read_json=lambda *a:{'2027010105':18.3}; netz.write_json=lambda *a:None; names=[['Hausnetz']]; netz.networks=lambda:names[0]; netz.adapter=lambda:(1,'WLAN')
x=netz.Meter(); x._bytes=lambda:None; x.searching=True; speed=[9.]; x._pc=lambda:speed[0]; x.measure(0); r=x.report(); assert (r['netz'],r['art'],r['handy'],r['spitze'])==('Hausnetz','WLAN',False,9.),r
names[0]=['iPhone']; speed[0]=40.; x.last=None; x.measure(0); r=x.report(); assert r['netz']=='iPhone' and r['handy'] and r['spitze']==40. and r['pc']==40. and r['netze']=={'Hausnetz':9.,'iPhone':40.},r
names[0]=['Hausnetz']; speed[0]=3.; x.last=None; x.measure(0); assert x.report()['spitze']==9.,'das schnelle Handy zählt nicht fürs Hausnetz'
names[0]=[]; x.last=None; x.measure(0); assert x.report()['netz']==''
shutil.rmtree(tmp); print('V5.1 ok')
# TradeVector: Ziele ohne Leerzeichen und als Kacheln
from signalbot.chart_reader import interpret,join_targets,read_charts
import cv2
K=[('BITCOIN',1.,.1,.03),('ENTRY 47,320',1.,.7,.37),('STOP 47,229',1.,.7,.6)]; T3=[(f'TP{i}',1.,.82+.045*i,.5) for i in (1,2,3)]+[(v,1.,.82+.045*i,.525) for i,v in ((1,'47,412'),(2,'47,503'),(3,'47,595'))]
r=lambda x:(lambda g:(g.direction,g.entry,g.sl,g.tp,g.tps))(interpret(K+x,'BTCUSD',['BITCOIN']))
assert r(T3)==r(T3+[('TP147,412',1.,.7,.1)])==('long',47320.,47229.,47412.,[47412.,47503.,47595.]) and r([('TP147,412',1.,.7,.1)])[4]==[47412.]
assert r([])[3] is None and r([T3[0],T3[3]])[3] is None,'eine einzelne Kachel zählt nicht'
H=[('ENTRY 147,320',1.,.7,.37),('TP147,412',1.,.7,.1)]; assert join_targets(H)==H,'Kurs über 100.000: nichts abtrennen'
g=read_charts(cv2.resize(cv2.imread('arbeit/testbilder/tradevector_btc.jpg'),(1311,737)),['BTCUSD'],M.load_config()['symbols'],[[0,.07,1,.87]],'level',{'BTCUSD':47290.},2.)[0]['BTCUSD']; assert (g.direction,g.entry,g.sl,g.tps)==('long',47320.,47229.,[47412.,47503.,47595.]),g
P2=[('BITCOIN',1.,.1,.03),('BUY',1.,.87,.552),('47,320',1.,.959,.552),('STOP 47,229',1.,.873,.644)]+[(f'TP{i}',1.,.825+.046*i,.587) for i in (1,2,3)]+[(v,1.,.825+.046*i,.61) for i,v in ((1,'47,412'),(2,'47,503'),(3,'47,595'))]
g=interpret(P2,'BTCUSD',['BITCOIN']); assert (g.direction,g.entry,g.sl,g.tps)==('long',47320.,47229.,[47412.,47503.,47595.]),'Einstieg aus der Tafel'
assert interpret(P2+[('CLOSED AT STOP',1.,.954,.644)],'BTCUSD',['BITCOIN']) is None,'beendeter Trade ist kein Signal'
f,i=read_charts(cv2.imread('arbeit/testbilder/tradevector_btc_zu.png'),['BTCUSD'],M.load_config()['symbols'],[[0,.07,1,.87]],'level',{'BTCUSD':47150.},2.); assert f['BTCUSD'] is None and i['BTCUSD']['grund']=='kein Signal im Chart'
print('TradeVector ok')
