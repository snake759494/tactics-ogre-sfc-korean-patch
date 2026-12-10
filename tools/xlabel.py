"""상태 패널 'X:バトルコマンド' 라벨(2bpp 6타일, DA:96C9 → VRAM 6400) 한글화"""
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from dis65 import l2p, p2l
ROOT = Path(__file__).resolve().parent.parent
FONT = ImageFont.truetype(str(ROOT / 'fonts' / 'Galmuri7.ttf'), 8)
def render(W=48):
    for text in ('X:배틀커맨드', 'X:커맨드'):
        im = Image.new('L', (100, 12), 0); ImageDraw.Draw(im).text((0, 0), text, font=FONT, fill=255)
        a = np.array(im) > 127; ys, xs = np.nonzero(a)
        if xs.max() - xs.min() + 1 <= W - 1: break
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]; h, w = a.shape
    g = np.full((8, W), 3, np.uint8); oy = max(0, (8 - h) // 2 + (1 if h <= 6 else 0)); ox = (W - w) // 2
    g[oy:oy + min(h, 8 - oy), ox:ox + w][a[:8 - oy]] = 1
    return g
def build():
    d = bytearray(open(ROOT / 'data' / 'xbtn.bin', 'rb').read()); g = render()
    for k in range(6):
        t = 8 + k; b = bytearray(16)
        for y in range(8):
            for x in range(8):
                v = int(g[y, k * 8 + x])
                if v & 1: b[y * 2] |= 0x80 >> x
                if v & 2: b[y * 2 + 1] |= 0x80 >> x
        d[t * 16:t * 16 + 16] = b
    return bytes(d)
def apply(b):
    d = build(); src = p2l(b.alloc(d)) | 0x800000
    stub = bytes([0xDA, 0xA2]) + len(d).to_bytes(2, 'little') + bytes([0x86, 0x0C, 0xFA, 0x48, 0xA9, 0x80, 0x85, 0x0E, 0x68, 0x5C, 0x24, 0x9F, 0x80])
    st = p2l(b.alloc(stub)) | 0x800000
    o = l2p(0x8D894F); assert bytes(b.rom[o:o + 12]) == bytes.fromhex('a00064a2c996a9da227b9e80')
    b.rom[o + 4:o + 6] = (src & 0xFFFF).to_bytes(2, 'little'); b.rom[o + 7] = src >> 16
    b.rom[o + 9:o + 12] = st.to_bytes(3, 'little')
