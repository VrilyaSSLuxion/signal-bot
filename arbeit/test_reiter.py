"""Reiter bebildern und die Stream-Verwaltung an einer KOPIE der Liste prüfen. Schalter bleiben unberührt."""
import sys,time,shutil; sys.path.insert(0,'.'); sys.stdout.reconfigure(encoding='utf-8')
from pathlib import Path
import cv2,win32gui
from signalbot import panel as P, pool
from signalbot.browser import StreamBrowser
copy=Path('arbeit/_streams_test.yaml'); shutil.copy('streams.yaml',copy); pool.POOL_FILE=copy
real=P.write_json; P.write_json=lambda p,d: real(p,d) if p in (P.PREVIEW_FILE,) else print('würde schreiben',p.name,d if p==P.RELOAD_FILE else '')
x=P.Panel(); x.root.title('Signal-Bot Test'); r=x.root; asked=[]
P.messagebox.askyesno=lambda *a:asked.append(a[0]) or True
def snap(n,title='Signal-Bot Test'):
    b=StreamBrowser.__new__(StreamBrowser); b.windows={'p':win32gui.FindWindow(None,title)}; im=b.window_image('p'); cv2.imwrite(f'arbeit/diag/{n}.png',im)
def wait(s):
    e=time.time()+s
    while time.time()<e: r.update(); time.sleep(.02)
tab=lambda t:x.tabs.select(next(i for i in x.tabs.tabs() if x.tabs.tab(i,'text')==t))
tab('Streams bearbeiten'); x.fill_pool(3); wait(2); snap('reiter_streams')
x.new_stream(); x.f_url.insert(0,'https://evil.com/x'); x.save_stream(); print('1',x.f_note['text'])
x.f_url.delete(0,'end'); x.f_url.insert(0,'https://youtu.be/bJAutNu3o7s?si=abc'); x.save_stream(); wait(6); print('2',x.f_note['text']); print(pool.all_streams()[-1])
x.new_stream(); x.f_url.insert(0,'https://www.youtube.com/watch?v=bJAutNu3o7s'); x.save_stream(); wait(5); print('3',x.f_note['text'])
x.fill_pool(3); wait(.3); x.f_name.insert('end',' X'); x.f_on.set(False); x.save_stream(); wait(5); print('4',x.f_note['text'],next(s for s in pool.all_streams() if s['nr']==3))
x.fill_pool(23); wait(.3); x.delete_stream(); print('5',asked,[s['nr'] for s in pool.all_streams()][-3:])
x.fill_pool(5); wait(.3); x.reload_one(); x.reload_all()
tab('Vorschau'); wait(14); snap('reiter_vorschau'); x.open_big(int(max((f for f in P.PREVIEW_DIR.glob('*.png') if f.stem.isdigit()),key=lambda f:f.stat().st_mtime).stem)); wait(12); snap('gross',x.big.title()); x.big.destroy()
tab('Märkte und Lot'); wait(2); snap('reiter_maerkte'); r.destroy(); copy.unlink()
