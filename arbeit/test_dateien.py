"""Härtetest: einer schreibt, mehrere lesen dauernd dieselbe Datei. Früher: WinError 5. Dazu: Fehler im Durchgang beendet den Bot nicht."""
import sys,time,subprocess,logging; sys.path.insert(0,'.')
from pathlib import Path
from signalbot import common as C
F=Path('arbeit/_haerte.json')
if len(sys.argv)>1:
    end=time.time()+15; n=0
    while time.time()<end: assert C.read_json(F,None) is not None; n+=1
    raise SystemExit
C.write_json(F,{'x':0}); ps=[subprocess.Popen([sys.executable,__file__,'lesen'],stderr=subprocess.PIPE) for _ in range(3)]
def alt(p,d): t=p.with_suffix('.tmp'); t.write_text('{"x":1}'); t.replace(p)
def lauf(f,s):
    end=time.time()+s; ok=bad=0; worst=0
    while time.time()<end:
        t=time.time()
        try: f(F,{'x':list(range(2000))}); ok+=1
        except PermissionError: bad+=1
        worst=max(worst,time.time()-t)
    return ok,'Fehler',bad,'längste Wartezeit',round(worst,2)
time.sleep(1); print('alte Art:',lauf(alt,4)); print('neue Art:',lauf(C.write_json,8))
print('Leser fehlerfrei:',[p.wait()==0 for p in ps]); F.unlink()
logging.disable(logging.CRITICAL)
from signalbot import main as M
C2=C.load_config(); b=M.Bot(C2); b.cfg['watch']['loop_seconds']=0
class Br:
    visible=False
    def stop(self): pass
b._log_message=lambda *a,**k:None   # nicht in die echten Meldungen des Nutzers schreiben
M.StreamBrowser=Br; M.mt.connect=lambda c:None; M.mt.common_files=lambda:'arbeit/_cf'; b._check_magic=lambda:None; b._refresh_streams=lambda:setattr(b,'pool_stamp',M.POOL_FILE.stat().st_mtime); M.time.sleep=lambda s:None
M.STOP_FILE=Path('arbeit/_stop'); n=[0]
def cyc():
    n[0]+=1
    if n[0]%2: raise PermissionError('Test')
    if n[0]>=30: M.STOP_FILE.touch()
b._cycle=cyc; b.run(); print('15 Einzelfehler überstanden, Durchgänge:',n[0])
def immer(): n[0]+=1; raise ValueError('dauernd')
n[0]=0; b._cycle=immer
try: b.run(); print('FALSCH')
except ValueError: print('Dauerfehler beendet nach',n[0])
def demo(): raise M.mt.NotDemoAccount('x')
b._cycle=demo
try: b.run(); print('FALSCH')
except M.mt.NotDemoAccount: print('Demo-Schutz greift sofort')
import shutil; shutil.rmtree('arbeit/_cf',ignore_errors=True)
k=[0]
def conn(c):
    k[0]+=1
    if k[0]<4: raise RuntimeError('MT5 weg')
M.mt.connect=conn; b._cycle=lambda: M.STOP_FILE.touch(); b.run(); print('Anmeldung nach Aussetzer, Versuche:',k[0]); assert k[0]==4
