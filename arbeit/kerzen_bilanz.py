"""Zählt: wie oft live erkannt, wie oft fälschlich live oder alt."""
import json,glob,collections
T={'M1':1,'M3':3,'M5':5,'M15':15,'M30':30,'H1':60,'H4':240}; C=collections.defaultdict(collections.Counter); fl=[]; D=set(); nr=collections.defaultdict(set)
for f in glob.glob('arbeit/kerzen/erg_*.txt'):
    for o in json.load(open(f)):
        if len(o)>4 and (o[3],o[1]) in D: continue
        if len(o)>4: D.add((o[3],o[1])); offs=(0,8,20) if 'erg_r' in f else (0,3,8,20)
        if len(o)<5: C['ohne Zeitebene']['x']+=1; continue
        for off,x in zip(offs,o[4]+[None]*4):
            if x is None: C[off]['keine Skala/Daten']+=1; continue
            ok=x[0]>=.38 and x[0]>=x[1]+.13; gap=x[2]*T[o[2]]; u='unklar' if not ok else 'LIVE' if gap<=3 or x[2]<=1 else 'ALT' if x[2]>=6 and gap>=6 else 'unklar'
            C[off][u]+=1
            if off==0: nr[u].add(o[0])
            if (off==0 and u=='ALT') or (off>=8 and u=='LIVE'): fl.append((o[0],o[1],o[2],o[3],off,x))
for k,v in C.items(): print(k,dict(v))
print('Streams erkannt',sorted(nr['LIVE']),'nicht',sorted(nr['unklar']-nr['LIVE'])); print('FEHLER'); [print(*x) for x in fl]
