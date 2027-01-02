"""Wie gut trennt der Kerzenvergleich echte Zeit (0) von falscher Zeit? Aufruf: kerzen_messen.py teil teile"""
import sys,glob,json,time; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import cv2,numpy as np; cv2.setNumThreads(1)
from signalbot import kerzen as K
from signalbot.chart_reader import read_timeframe
Z='arbeit/kerzen/'; R={}; T={'M1':1,'M3':3,'M5':5,'M15':15,'M30':30,'H1':60,'H4':240}
def bars(sym,ts,tf):
    r=R.setdefault(sym,np.load(Z+sym+'.npy')); r=r[r[:,0]<=ts-30]; 
    if len(r)<100 or ts-r[-1,0]>600: return None,None
    g=(r[:,0]//(60*tf)).astype(int); i=np.flatnonzero(np.r_[True,g[1:]!=g[:-1]]); return np.c_[np.maximum.reduceat(r[:,2],i),np.minimum.reduceat(r[:,3],i)],r[-1,4]
a,b=int(sys.argv[1]),int(sys.argv[2]); out=[]; end=time.time()+float(sys.argv[3]) if len(sys.argv)>3 else 9e99
for f in sorted(glob.glob(Z+'2*.json'))[a::b][::-1]:
    if time.time()>end: break
    d=json.load(open(f,encoding='utf-8')); img=cv2.imread(d['f'])[40:]; h,w=img.shape[:2]
    for t in d['teile']:
        tf=read_timeframe(t['boxes']) or (d['tf'] if d['tf']!='auto' else None); q=t['q']
        if tf not in T: out.append((d['nr'],t['sym'],tf,'tf')); continue
        p=img[int(q[1]*h):int(q[3]*h),int(q[0]*w):int(q[2]*w)]; row=[]
        for off in (0,8*T[tf],20*T[tf]):
            B,pr=bars(t['sym'],d['ts']+60*off,T[tf]); 
            if B is None or (off>0 and d['ts']+60*off>R[t['sym']][-1,0]): row.append(None); continue
            u=time.time(); r=K.compare(p,t['boxes'],B,pr); row.append(None if r is None else (round(r['wert'],2),round(r['zufall'],2),r['fehlt'],round(r['breite'],1),int(r['x']),int(r['dy']),round(time.time()-u,1)))
            if r is None: break
        out.append((d['nr'],t['sym'],tf,d['f'][-26:-4],row))
json.dump(out,open(Z+f'erg_r{a}.txt','w'))
for o in out: print(o[0],o[1][:4],o[2],*( [' | '.join('-' if x is None else f'{x[0]:.2f}/{x[1]:.2f} fehlt {x[2]:2}' for x in o[4]), o[4][0]] if len(o)>4 else ['keine Zeitebene']))
