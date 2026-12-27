"""Minimiert alle Bot-Fenster, schließt danach eines, und schaut, ob der Bot sie zurückholt."""
import sys,time,json; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
import win32gui,win32con,win32process
from signalbot.browser import _own_pids,_windows
pids=_own_pids(); ours=lambda:[h for h in _windows() if win32process.GetWindowThreadProcessId(h)[1] in pids and win32gui.GetWindowText(h)]
w=ours(); print('Bot-Fenster',len(w),'minimiert',sum(map(win32gui.IsIconic,w)))
for h in w: win32gui.ShowWindow(h,win32con.SW_MINIMIZE)
time.sleep(1); t=time.time()
while any(map(win32gui.IsIconic,w)) and time.time()-t<90: time.sleep(.5)
print('nach',round(time.time()-t+1),'s noch minimiert:',sum(map(win32gui.IsIconic,w)))
win32gui.PostMessage(w[0],win32con.WM_CLOSE,0,0); time.sleep(3); print('nach Schließen',len(ours())); t=time.time()
while len(ours())<len(w) and time.time()-t<90: time.sleep(.5)
print('nach',round(time.time()-t+3),'s wieder',len(ours()))
time.sleep(40)
d=json.load(open('state/status.json',encoding='utf-8'))
for n,r in d['streams'].items(): print(' ',n,'|',r['stand'],r.get('charts',''))
for m in d['meldungen']: print(time.strftime('%H:%M:%S',time.localtime(m['ts'])),m['text'])
