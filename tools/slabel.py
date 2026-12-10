"""편성 화면 'START:パラメータ' 라벨(4bpp, 시트 타일 11~18, 07:8728) → 'START:능력치'"""
import numpy as np
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from dis65 import l2p, p2l
ROOT = Path(__file__).resolve().parent.parent
def px(d, t):
    g = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            for p in range(4): g[y, x] |= ((d[t*32+(p//2)*16+y*2+(p&1)] >> (7-x)) & 1) << p
    return g
def put(d, t, g):
    d[t*32:t*32+32] = bytes(32)
    for y in range(8):
        for x in range(8):
            for p in range(4):
                if g[y, x] >> p & 1: d[t*32+(p//2)*16+y*2+(p&1)] |= 0x80 >> x
def build():
    d = bytearray(open(ROOT / 'data' / 'startlbl.bin', 'rb').read())
    old = np.hstack([px(d, t) for t in range(11, 19)])
    c = Counter(old.flatten().tolist()); bg = c.most_common(1)[0][0]
    fg = [k for k, _ in c.most_common() if k != bg][0]
    font = ImageFont.truetype(str(ROOT / 'fonts' / 'Galmuri7.ttf'), 8)
    im = Image.new('L', (120, 12), 0); ImageDraw.Draw(im).text((0, 0), 'START:능력치', font=font, fill=255)
    a = np.array(im) > 127; ys, xs = np.nonzero(a); a = a[ys.min():ys.max()+1, xs.min():xs.max()+1]
    h, w = a.shape; assert w <= 63, w
    g = np.full((8, 64), bg, np.uint8); oy = (8 - h) // 2; ox = (64 - w) // 2
    g[oy:oy+h, ox:ox+w][a] = fg
    for k in range(8): put(d, 11 + k, g[:, k*8:k*8+8])
    return bytes(d)
def apply(b):
    d = build(); src = p2l(b.alloc(d)) | 0x800000
    stub = bytes([0xDA, 0xA2]) + len(d).to_bytes(2, 'little') + bytes([0x86, 0x0C, 0xFA, 0x48, 0xA9, 0x80, 0x85, 0x0E, 0x68, 0x5C, 0x24, 0x9F, 0x80])
    st = p2l(b.alloc(stub)) | 0x800000
    o = l2p(0x078728); assert bytes(b.rom[o:o + 9]) == bytes.fromhex('a20e93a9dc227b9e80')
    b.rom[o + 1:o + 3] = (src & 0xFFFF).to_bytes(2, 'little'); b.rom[o + 4] = src >> 16
    b.rom[o + 6:o + 9] = st.to_bytes(3, 'little')
