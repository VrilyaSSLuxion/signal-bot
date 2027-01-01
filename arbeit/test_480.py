"""Liest der Bot bei 480p noch dasselbe wie bei 720p? Bilder aus leitung_messen.py, 480p durch Verkleinern nachgestellt."""
import sys,re,glob; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import cv2,subprocess
from signalbot.chart_reader import read_charts
from signalbot.common import load_config
from signalbot.pool import all_streams
cfg=load_config(); P=[s for s in all_streams()]
def run(img,s):
    f,i=read_charts(img,s['charts'],cfg['symbols'],s.get('bereiche'),s.get('art'),None,s.get('zoom',2.0))
    return {k:(v and (v.direction,v.entry,v.sl,v.tp), i[k]['tf']) for k,v in f.items()}
# Fensternummer -> Stream-Nummer, von Hand aus den Titeln
M={0:4,2:5,3:15,4:27,5:1,7:3,8:8,9:28,10:12,15:7,16:6,17:17,18:26,1:2}
same=0;tot=0
TEIL=[int(x) for x in sys.argv[1:3]] or [0,1]  # z. B. „0 4“ = erster von vier Teilen, gleichzeitig startbar
for i,nr in list(M.items())[TEIL[0]::TEIL[1]]:
    s=next(x for x in P if x['nr']==nr); img=cv2.imread(f'arbeit/diag/schaerfe/{i}.png')
    a=run(img,s); out=[]
    for w in (854,640):
        low=cv2.resize(cv2.resize(img,(w,w*9//16),interpolation=cv2.INTER_AREA),(img.shape[1],img.shape[0]),interpolation=cv2.INTER_CUBIC)
        out.append(run(low,s))
    print(nr,s['name'],'\n  720',a,'\n  480',out[0]==a,out[0],'\n  360',out[1]==a)
