"""한글 글리프 생성: 갈무리11 Condensed를 원래 크기(7x11) 그대로 8x16 칸에 그린다.
글자는 전부 한 가지 색(색1). 원본식 대각선 그림자(색3)와 겹침 중간색(색2)은 획 사이를 메워 흐려 보이므로 쓰지 않는다"""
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
    return b''.join(bytes([int(np.packbits(r)[0]), 0]) for r in g)
def crisp(d):
    """원본 2bpp 글자: 겹침색(2)은 글자색(1)으로, 그림자(3)는 투명으로"""
    out = bytearray(d)
    for k in range(0, len(d), 2): out[k] = d[k] ^ d[k + 1]; out[k + 1] = 0
    return bytes(out)
