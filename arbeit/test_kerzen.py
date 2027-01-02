"""Kerzenvergleich im Bot mit echten, gespeicherten Bildern: live, 8 und 20 Kerzen alt, falsche Zeitzone, YouTube gebremst. Kein Handel, kein Internet. Braucht arbeit/kerzen (kerzen_daten.py)."""
import sys,glob,json,time; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import cv2,numpy as np
from collections import deque
from signalbot import main as M,kerzen as K
Z='arbeit/kerzen/'; now=[0.,0]
def bars(sym,tf,n):
    r=np.load(Z+sym+'.npy'); r=r[r[:,0]<=now[0]+60*now[1]-30]; g=(r[:,0]//(60*M.TF_MINUTES[tf])).astype(int); i=np.flatnonzero(np.r_[True,g[1:]!=g[:-1]]); return list(zip(np.maximum.reduceat(r[:,2],i)[-n:],np.minimum.reduceat(r[:,3],i)[-n:]))
M.mt.candles=bars; asked=[]; M.check=lambda r,s:(asked.append(1),{'status':'fehler'})[1]
def load(nr,k=-1): return json.load(open([f for f in sorted(glob.glob(Z+'2*.json')) if f'_{nr}_' in f][k],encoding='utf-8'))
def bot(d,tf):
    b=M.Bot.__new__(M.Bot); b.live={}; b.basis={}; b.candle_basis={}; b.switches={'kerzen':True}; b.candle_fit={}; b.old_since={}; b.changing=set(); b.streams={'S':dict(nr=d['nr'],timeframe=tf,url='',video='x')}; b._forget=lambda n:None; b.watcher=None; return b
def run(b,d,off,lag=None,shown=True):
    now[:]=[d['ts'],off]; t=d['teile'][0]; img=cv2.imread(d['f'])[40:]; h,w=img.shape[:2]; q=t['q']; part=img[int(q[1]*h):int(q[3]*h),int(q[0]*w):int(q[2]*w)]; r=np.load(Z+t['sym']+'.npy'); pr=r[r[:,0]<=d['ts']][-1,4]
    u=time.time(); x=b._is_live('S',{t['sym']:dict(tf=None,uhr=lag,kurs=pr if shown else None,nah=False,teil=(part,t['boxes']))},{t['sym']:pr},time.time()); return x,b.live['S'].get('art'),round(time.time()-u,2)
for nr,tf in ((8,'M15'),(18,'M1'),(22,'M5')):
    d=load(nr); m=M.TF_MINUTES[tf]; b=bot(d,tf); r=run(b,d,0,lag=4*3600+700); assert r[:2]==(True,'Kerzen'),(nr,r); r2=run(b,d,0); assert r2[1]=='Kerzen' and r2[2]<r[2]; print(nr,tf,'live trotz falscher Uhr',r[2],'s, beim zweiten Mal',r2[2],'s')
    if b.live['S']['frisch']: assert b._confirmed_live('S') and not asked   # YouTube wird nicht gefragt
    for n in (8,20) if nr!=22 else ():   # bei 22 passt der Chart danach gar nicht mehr, dann zählen wie bisher Uhr und Kurs
        b=bot(d,tf); a=run(b,d,n*m); a2=run(b,d,n*m); assert not a[0] and a2[1]=='alt' and not b._confirmed_live('S'),(nr,n,a,a2); asked.clear(); print('  ',n,'Kerzen alt:',b.live['S']['text'])
    b=bot(d,tf); assert run(b,d,8*m,lag=5)[0]   # Uhr mit Zeitzone stimmt auf die Sekunde: der Streamer hat nur zurückgeblättert
d=load(8); b=bot(d,'M15'); d['teile'][0]['boxes']=[]; r=run(b,d,0); assert r[:2]==(True,'Kurs'); r=run(b,d,0,lag=20); assert r[1]=='Uhr'; print('ohne Skala weiter mit Uhr oder Kurs')
print('Kerzen ok')
