"""한글 글리프 생성: 갈무리11 Condensed (7x11) -> 8x16 2bpp + 대각선 그림자"""
from PIL import Image, ImageFont, ImageDraw
import numpy as np
from pathlib import Path
FONT=ImageFont.truetype(str(Path(__file__).resolve().parent.parent/'fonts'/'Galmuri11-Condensed.ttf'),12)
_cache={}
def bitmap(ch):
    """8x16 1bpp (bool). 글자는 x=0..6, y=2..12에 위치"""
    if ch in _cache: return _cache[ch]
    im=Image.new('L',(32,32));d=ImageDraw.Draw(im);d.text((8,8),ch,font=FONT,fill=255)
    a=np.array(im)>127
    ref=Image.new('L',(32,32));ImageDraw.Draw(ref).text((8,8),'한',font=FONT,fill=255)
    r=np.array(ref)>127; ry,rx=np.where(r); top=ry.min(); left=rx.min()
    g=np.zeros((16,8),bool)
    ys,xs=np.where(a)
    for y,x in zip(ys,xs):
        gy=y-top+2; gx=x-left
        if 0<=gy<16 and 0<=gx<8: g[gy,gx]=True
    _cache[ch]=g; return g
def to2bpp(g):
    """원본 규칙: 색1=글자, 그림자(+1,+1)=색3, 글자∧그림자=색2"""
    sh=np.zeros_like(g); sh[1:,1:]=g[:-1,:-1]
    col=np.where(g&sh,2,np.where(g,1,np.where(sh,3,0)))
    out=bytearray()
    for y in range(16):
        p0=p1=0
        for x in range(8):
            c=col[y,x]; p0|=(c&1)<<(7-x); p1|=((c>>1)&1)<<(7-x)
        out+=bytes([p0,p1])
    return bytes(out)
