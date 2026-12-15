"""한글 글리프 생성: 갈무리11 Condensed를 원래 크기(7x11) 그대로 8x16 칸에 그린다.
글자는 전부 한 가지 색(색1), 글자 밖 오른쪽 아래에 원본식 그림자(색3). 겹침 중간색(색2)은 획이 흐려 보이므로 쓰지 않는다"""
from PIL import Image, ImageFont, ImageDraw
import numpy as np
from pathlib import Path
FONT = ImageFont.truetype(str(Path(__file__).resolve().parent.parent / 'fonts' / 'Galmuri11-Condensed.ttf'), 12)   # 12px = 픽셀 1:1
_cache = {}
def bitmap(ch):
    """8x16 1bpp (bool). 글자는 x=0..6, y=2..12에 위치"""
    if ch in _cache: return _cache[ch]
    im = Image.new('L', (8, 16)); ImageDraw.Draw(im).text((0, 1), ch, font=FONT, fill=255)
    _cache[ch] = np.array(im) > 127
    return _cache[ch]
def to2bpp(g):
    sh = np.zeros_like(g); sh[1:, 1:] = g[:-1, :-1]; sh &= ~g
    return b''.join(bytes([int(np.packbits(a)[0]), int(np.packbits(b)[0])]) for a, b in zip(g | sh, sh))
def crisp(d):
    """원본 2bpp 글자: 겹침색(2)만 글자색(1)으로 바꾸고 그림자(3)는 둔다"""
    out = bytearray(d)
    for k in range(0, len(d), 2): out[k] = d[k] | d[k + 1]; out[k + 1] = d[k] & d[k + 1]
    return bytes(out)
