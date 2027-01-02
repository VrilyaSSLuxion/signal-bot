"""Simulation: Das Internet schafft nur N Streams. Der Bot muss sich darauf einpendeln, ohne alle ständig neu zu starten."""
import sys,logging; sys.path.insert(0,'.')
from signalbot import main as M
M.Bot._log_message=staticmethod(lambda *a,**k:None)   # nicht in die echten Meldungen des Nutzers schreiben
from pathlib import Path
logging.disable(logging.CRITICAL)
T=[1e6]; M.time.time=lambda:T[0]; M.time.sleep=lambda s:None
M.RELOAD_FILE=M.PREVIEW_FILE=M.STOP_FILE=Path('arbeit/_gibtsnicht'); M.free_memory_gb=lambda:MEM[0]; M.Bot._pc_full=staticmethod(lambda:'')
class Br:
    def __init__(s): s.w={}; s.restarts=0; s.opens=0
    def open(s,k,v): s.w[k]=T[0]; s.opens+=1
    def close(s,k): s.w.pop(k,None)
    def set_quality(s,k): return True
    def return_focus(s): pass
    def restart(s): s.w={}; s.restarts+=1
def sim(cap,n=23,minutes=90):
    b=M.Bot(M.load_config()); b.browser=Br(); done=set(); b.switches['durchschalten']=False; b.switches['max_offen']=35
    b._too_expensive=lambda r:r['nr']>18
    M.mt.closed_markets=lambda s:set()
    pool=[dict(name=f's{i}',nr=i,charts=['BTCUSD'],status='online',video=str(i),info='') for i in range(1,n+1)]
    b.cfg['watch']['symbols']=['BTCUSD']; b._apply_pool([dict(r) for r in pool]); out=[]
    end=T[0]+minutes*60
    while T[0]<end:
        T[0]+=15; b._commands()
        for i,k in enumerate(list(b.streams)):   # reicht es nicht für alle, werden die Bilder unscharf
            b.sharp[k]=.2 if len(b.streams)<=cap or i<2 else .06
            if i<3*cap and T[0]-b.browser.w[k]>15: b.loading.pop(k,None)
            else: b.loading.setdefault(k,T[0])
        b._heal(); assert not set(b.streams)&{r['name'] for r in b.queue}; assert len(b.streams)+len(b.queue)==n
        out.append((len(b.streams),sum(b.sharp.get(k,0)>.11 for k in b.streams)))
    half=out[len(out)//2:]; print(f'Leitung {cap}: offen {min(o for o,_ in half)}-{max(o for o,_ in half)}, scharf im Schnitt {sum(r for _,r in half)/len(half):.1f}, Neustarts {b.browser.restarts}, Öffnungen {b.browser.opens}')
    return half,b
MEM=[9]
h,b=sim(99); assert h[-1]==(23,23) and b.browser.restarts==0
for c in (15,10,6): h,b=sim(c); assert sum(r for _,r in h)/len(h)>c*.6 and b.browser.restarts<=1
MEM[0]=2; h,b=sim(99); assert h[-1][0]==0 and b.readings['s1']['stand']=='wartet, Speicher voll'
MEM[0]=9; b._apply_pool([dict(name='s2',nr=2,charts=['BTCUSD'],status='fehler',info='x')]); assert [r['name'] for r in b.queue]==['s2'] and set(b.readings)=={'s2'}
print('Leitung ok')
