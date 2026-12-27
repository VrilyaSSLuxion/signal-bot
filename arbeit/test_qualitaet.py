import sys; sys.path.insert(0,'.')
import win32gui
from signalbot import browser as B
h=[]; win32gui.EnumWindows(lambda x,_: h.append(x) if win32gui.GetClassName(x)=='Chrome_WidgetWin_1' and win32gui.GetWindowRect(x)[0]<-5000 and win32gui.IsWindowVisible(x) else None,None)
b=B.StreamBrowser.__new__(B.StreamBrowser); b.windows=dict(enumerate(h)); b.visible=False; b.last_focus=win32gui.GetForegroundWindow()
for k in map(int,sys.argv[1:]): print(win32gui.GetWindowText(h[k])[:50],b.set_quality(k))
b.return_focus()
