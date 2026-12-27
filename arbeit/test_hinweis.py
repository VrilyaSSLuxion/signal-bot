"""Nachgebauter YouTube-Hinweis: klickt der Bot genau auf OK, und bei fremden Hinweisen gar nicht?"""
import sys; sys.path.insert(0,'.')
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from signalbot.browser import StreamBrowser
F=lambda n:ImageFont.truetype('segoeui.ttf',n)
def pic(title,button):
    i=Image.new('RGB',(1884,1032),(10,10,10)); d=ImageDraw.Draw(i); d.text((20,850),'BTCUSDT Live Chart 24/7',fill=(169,)*3,font=F(24))
    d.rectangle((540,330,1345,735),fill=(40,40,40)); d.multiline_text((805,445),title,fill='white',font=F(34))
    d.text((805,570),'Wir haben einige Einstellungen geändert und unter anderem die personalisierte Werbung deaktiviert',fill='white',font=F(13)) if 'geändert' in title else None
    d.text((1084,676),button,fill=(62,166,255),font=F(17)); d.rounded_rectangle((1130,665,1320,710),20,fill=(62,166,255)); d.text((1150,677),'Einstellungen überprüfen',fill='black',font=F(14))
    return np.array(i)[:,:,::-1].copy()
b=StreamBrowser.__new__(StreamBrowser); b.notice_tries={}; hits=[]; b._click=lambda k,x,y:hits.append((x,y))
a=pic('Wir haben einige deiner Einstellungen\ngeändert','OK'); print('abgedunkelt erkannt',b.covered(a),'geklickt',b._dismiss_notice('x',a),hits,'(OK liegt bei ca. 1096, 688)')
hits.clear(); a=pic('Bevor du zu YouTube weitergehst','OK'); print('fremder Hinweis geklickt:',b._dismiss_notice('y',a),hits)
