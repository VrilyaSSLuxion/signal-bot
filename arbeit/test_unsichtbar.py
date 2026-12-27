"""Beobachtet den Start: War je ein Edge-App-Fenster des Bots im Bild? Wie lange hatte eins den Fokus?"""
import sys,time; sys.path.insert(0,'.')
import win32gui,win32process
from signalbot.browser import _windows,_own_pids
from signalbot.common import read_json,SWITCH_FILE
on=lambda:read_json(SWITCH_FILE,{}).get('sichtbar') is True
vis=0; old=_windows(); t0=time.time(); seen={}; focus=run=worst=0; last=time.time()
while time.time()-t0<float(sys.argv[1]):
    now=time.time()
    for h in _windows()-old:
        r=win32gui.GetWindowRect(h); s=seen.setdefault(h,[0,0]); s[r[2]>0 and r[0]<1920 and not win32gui.IsIconic(h)]+=now-last
    if win32gui.GetForegroundWindow() in seen: focus+=now-last; run+=now-last; worst=max(worst,run)
    else: run=0
    if on(): vis+=now-last
    last=now; time.sleep(.01)
p=_own_pids(); ours=[h for h in seen if win32gui.IsWindow(h) and win32process.GetWindowThreadProcessId(h)[1] in p]
print('Streams zeigen war an:',round(vis,1),'s'); print('Bot-Fenster',len(ours),'| Sekunden im Bild je Fenster',[round(seen[h][1],2) for h in ours],'| Fokus gesamt',round(focus,2),'s, am Stück höchstens',round(worst,2),'s')
