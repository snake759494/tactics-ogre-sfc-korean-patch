"""키 시퀀스 재생 후 프레임 그리드 저장. 사용: play.py rom state_in seq out.png [state_out]
seq: 'start,a*5,down,wait60' 형식"""
import sys;sys.path.insert(0,'tools')
from emu import Emu
from PIL import Image
e=Emu(sys.argv[1])
if sys.argv[2]!='-': e.load(open(sys.argv[2],'rb').read())
ims=[]
for tok in sys.argv[3].split(','):
    n=1
    if '*' in tok: tok,n=tok.split('*'); n=int(n)
    for _ in range(n):
        if tok.startswith('wait'): e.run(int(tok[4:]))
        elif tok=='shot': ims.append(e.image()); continue
        else: e.press(tok,3,40)
    ims.append(e.image()) if tok!='shot' and len(ims)<0 else None
ims.append(e.image())
ims=ims[-16:]; c=4; r=(len(ims)+3)//4
W=Image.new('RGB',(256*c,224*r))
for i,im in enumerate(ims): W.paste(im,((i%c)*256,(i//c)*224))
W.save(sys.argv[4])
if len(sys.argv)>5: open(sys.argv[5],'wb').write(e.save())
e.close()
