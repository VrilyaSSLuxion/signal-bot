"""Testdaten für den Kerzenvergleich: je Stream einige Signalbilder lesen (Texte merken) und M1-Kerzen dazu holen. Nur lesen, kein Handel. Aufruf: kerzen_daten.py teil teile | kurse"""
import sys,os,glob,json,time,datetime as D,collections; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import cv2,numpy as np
from signalbot.pool import all_streams
Z='arbeit/kerzen/'; S={s['nr']:s for s in all_streams()}; c=collections.defaultdict(list)
for f in sorted(glob.glob('state/bilder/*.jpg')):
    n=int(os.path.basename(f).split('_')[1])
    if n in S: c[n].append(f)
fs=[f for n,v in sorted(c.items()) for f in [v[i] for i in sorted({int(x) for x in np.linspace(0,len(v)-1,min(4,len(v)))})]]
if sys.argv[1]=='kurse':
    import MetaTrader5 as m
    from signalbot.common import load_config
    k=load_config(); p=(k.get('mt5') or {}).get('path'); assert (m.initialize(p) if p else m.initialize())
    shift=round((m.symbol_info_tick('BTCUSD').time-time.time())/1800)*1800; print('Broker-Uhr',shift/3600,'h voraus')
    for s in k['symbols']:
        m.symbol_select(s,True); r=m.copy_rates_from_pos(s,m.TIMEFRAME_M1,0,20000); np.save(Z+s+'.npy',np.array([(x['time']-shift,x['open'],x['high'],x['low'],x['close']) for x in r])); print(s,len(r),D.datetime.fromtimestamp(r[0]['time']-shift))
    m.shutdown(); sys.exit()
from signalbot.chart_reader import ocr_boxes
a,b=int(sys.argv[1]),int(sys.argv[2])
for f in fs[a::b]:
    o=Z+os.path.basename(f)[:-4]+'.json'
    if os.path.exists(o): continue
    n=int(os.path.basename(f).split('_')[1]); s=S[n]; img=cv2.imread(f)[40:]; h,w=img.shape[:2]; out=[]; done={}
    for i,sym in enumerate(s['charts']):
        q=tuple(s['bereiche'][i]) if s.get('bereiche') else (i/len(s['charts']),0,(i+1)/len(s['charts']),1)
        if q not in done:
            t=img[int(q[1]*h):int(q[3]*h),int(q[0]*w):int(q[2]*w)]; z=s.get('zoom',2.0)*1311/w; done[q]=ocr_boxes(cv2.resize(t,None,fx=z,fy=z,interpolation=cv2.INTER_CUBIC))
        out.append(dict(sym=sym,q=q,boxes=done[q]))
    json.dump(dict(f=f,nr=n,name=s['name'],tf=s['timeframe'],art=s.get('art'),ts=time.mktime(time.strptime(os.path.basename(f)[:15],'%Y%m%d-%H%M%S')),teile=out),open(o,'w',encoding='utf-8'))
print(len(fs),'Bilder')
