"""Bremst YouTube (429), fragt der Bot nicht weiter, vergisst live Streams nicht und handelt nur mit Beweis im Bild. Ohne Internet, ohne echte Dateien."""
import sys,time,types,email.message,urllib.error; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from signalbot import pool as P, waechter as W
P.write_json=W.write_json=lambda f,d:disk.__setitem__(f.name,d); disk={}; clock=[1_000_000.]
P.time=W.time=types.SimpleNamespace(time=lambda:clock[0],strftime=time.strftime,localtime=time.localtime); calls=[]; stop=[True]
def page(req,timeout=0):
    calls.append(req.full_url)
    if stop[0]: raise urllib.error.HTTPError(req.full_url,429,'Too Many Requests',email.message.Message(),None)
    class R:
        headers={}; d=[('ytInitialPlayerResponse "isLiveNow":true <link rel="canonical" href="https://www.youtube.com/watch?v='+req.full_url[-11:]+'"><title>BTC - YouTube</title>').encode()]
        def read1(s,n): return s.d.pop() if s.d else b''
        def __enter__(s): s.d=list(R.d); return s
        def __exit__(s,*a): pass
    return R()
P.urllib.request.urlopen=page; P.brake.__init__(); P.brake.until=0.; P.brake.step=0
pool=[dict(nr=i,name=f'S{i}',url='https://www.youtube.com/watch?v='+f'abcdefgh{i:03}',charts=['BTCUSD'],timeframe='M1') for i in range(20)]
w=W.Watcher(); w.state={}; stop[0]=False; r=w.run(pool,10,15); assert len(calls)==20 and all(x['status']=='online' and x['geprueft']==clock[0] for x in r['ok'])
t0=clock[0]; clock[0]+=700; stop[0]=True; calls.clear(); r=w.run(pool,10,15); assert len(calls)<=2,len(calls); print('Anfragen beim ersten 429:',len(calls))
assert all(x['status']=='online' and x['vermutet'] and x['geprueft']==t0 for x in r['ok']) and len(r['meldungen'])==1; print(r['meldungen'][0])
for _ in range(3): clock[0]+=240; n=len(calls); assert not w.run(pool,10,15)['meldungen'] and len(calls)==n
# Neustart während der Pause: Gedächtnis aus der Datei, keine Anfrage
w2=W.Watcher(); w2.state=disk['streams_live.json']; P.read_json=lambda f,d:disk.get(f.name,d); P.brake.__init__(); assert P.brake.active(); calls.clear()
r=w2.run(pool,10,15); assert not calls and all(x['status']=='online' and x['video']==x['url'][-11:] for x in r['ok'])
# Pause vorbei, immer noch gesperrt: genau ein Versuch, dann doppelt so lange
clock[0]=P.brake.until+1; w2.run(pool,10,15); assert len(calls)==1 and 1790<P.brake.until-clock[0]<1810,(len(calls),P.brake.until-clock[0])
# wieder frei
clock[0]=P.brake.until+1; stop[0]=False; calls.clear(); w2.run(pool,10,15); clock[0]+=300; r=w2.run(pool,10,15); assert P.brake.step==0 and not any(x.get('vermutet') for x in r['ok']) and len(calls)>=20
# zu lange her oder schon weg: nicht raten
stop[0]=True; clock[0]+=7*3600; r=w2.run(pool,10,15); assert all(x['status']=='fehler' for x in r['ok'])
print('Bremse ok')
