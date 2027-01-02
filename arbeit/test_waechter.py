"""Wächter: neuer Link, Meldungen, Aufzeichnung, zeitweise Streams, kaputtes Internet. Ohne Netz."""
import sys; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
from signalbot import waechter as W
import signalbot.main as M
M.Bot._log_message=staticmethod(lambda *a,**k:None)   # nicht in die echten Meldungen des Nutzers schreiben
T=[1e9]; W.time=type('t',(),{'time':staticmethod(lambda:T[0])}); W.WATCH_FILE=Path('arbeit/_cf_waechter.json'); W.WATCH_FILE.unlink(missing_ok=True)
W.brake.step,W.brake.until=0,0.   # eine echte Pause von YouTube darf hier nicht mitspielen
S={}; L={}; asked=[]
def check(s,sec=0):
    asked.append(s['nr']); st,t=S[s['nr']]; return s|{'status':st,'info':t,'video':s['url'][-11:],'kanal_id':'UC'+'x'*22}
W.check=check; W.live_videos=lambda c:L['x']
u='https://www.youtube.com/watch?v='
pool=[dict(nr=1,name='A',url=u+'aaaaaaaaaaa'),dict(nr=2,name='B',url=u+'bbbbbbbbbbb'),dict(nr=3,name='C',url=u+'ccccccccccc',zeitweise=True),dict(nr=4,name='D',url=u+'ddddddddddd')]
S.update({1:('online','LIVE Bitcoin 5-Min Signals'),2:('online','LIVE Gold 1-Min Signals'),3:('offline','x'),4:('online','LIVE ETH M5')}); L['x']=[]
w=W.Watcher(); r=w.run(pool,10,15); assert r['gefragt']==4 and not r['meldungen'] and not r['neu']
T[0]+=60; r=w.run(pool,10,15); assert r['gefragt']==0,'fragt zu oft'
# Kanal wechselt: gleicher Titel -> neuer Link; anderer Markt -> keiner
T[0]+=600; S[1]=('offline','LIVE Bitcoin 5-Min Signals'); L['x']=[('nnnnnnnnnnn','LIVE Bitcoin 5-Min Signals 2027'),('eeeeeeeeeee','LIVE Ethereum 5-Min Signals'),('bbbbbbbbbbb','LIVE Gold 1-Min Signals')]
r=w.run(pool,10,15); assert r['neu']=={1:'nnnnnnnnnnn'} and 'neuen Link' in r['meldungen'][0],r
pool[0]['url']=u+'nnnnnnnnnnn'; S[1]=('online','LIVE Bitcoin 5-Min Signals 2027')
# zwei passende: nicht raten
assert W.successor('LIVE BTC 5-Min Signals',[('1'*11,'LIVE BTC 5-Min Signals'),('2'*11,'LIVE BTC 5-Min Signals')],set())[0] is None
assert W.successor('LIVE BTC 5-Min Signals',[('1'*11,'LIVE BTC 1-Min Signals')],set())[0] is None
# weg und kein Ersatz: erst nach 20 min, dann 1x am Tag; zeitweise nie
S[2]=('offline','LIVE Gold 1-Min Signals'); L['x']=[]; n=[]
for _ in range(200): T[0]+=900; n+=w.run(pool,10,15)['meldungen']
assert len([x for x in n if 'Nicht mehr live' in x]) in (2,3),n; assert not any('3 C' in x for x in n); assert '2 B' in n[0]
S[2]=('online','x'); T[0]+=900; assert 'wieder live' in w.run(pool,10,15)['meldungen'][0]
# Internet weg: keine Meldung
S.update({i:('fehler','') for i in (1,2,3,4)}); m=[]
for _ in range(20): T[0]+=900; m+=w.run(pool,10,15)['meldungen']
assert not m,m
T[0]+=60; assert w.run(pool,10,15)['gefragt']==0,'nach Fehler zu schnell'
# direkt vor dem Signal
b=M.Bot(M.load_config()); b.watcher=w; b.streams={'A':pool[0]|{'video':'nnnnnnnnnnn'}}; import time
def ans(st,v): M.check=lambda s,sec=0:s|{'status':st,'video':v}
ans('online','nnnnnnnnnnn'); assert b._confirmed_live('A'); ans('offline','nnnnnnnnnnn'); assert b._confirmed_live('A'),'120 s gemerkt'
b.streams['A'].pop('geprueft'); assert not b._confirmed_live('A'),'Aufzeichnung'; ans('online','zzzzzzzzzzz'); assert not b._confirmed_live('A')
ans('fehler',None); b.live={}; assert not b._confirmed_live('A'); b.live={'A':{'art':'Uhr','ts':time.time()}}; assert b._confirmed_live('A')
W.WATCH_FILE.unlink(missing_ok=True); print('test_waechter ok')
