"""남은 일본어 단추·부위 글자 한글화
- 출격 화면 단추 시트 DC:A267 (Y:サーチ, X:ステータス …), 장비 화면 'Y+L/R:サーチ' DC:957D, 장비 부위 글자 DC:9719(24x24 8개)"""
import numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from dis65 import l2p, p2l
import slabel, wmap
ROOT = Path(__file__).resolve().parent.parent
POS = ['양손', '한손', '손가락', '머리', '목', '몸', '발', '주머니']
F7 = ImageFont.truetype(str(ROOT / 'fonts' / 'Galmuri7.ttf'), 8)
def text(d, t0, t1, s):
    im = Image.new('L', (160, 12), 0); ImageDraw.Draw(im).text((0, 0), s, font=F7, fill=255)
    a = np.array(im) > 127; ys, xs = np.nonzero(a); a = a[ys.min():ys.max()+1, xs.min():xs.max()+1]
    h, w = a.shape; W = (t1 - t0) * 8; assert w <= W, (s, w, W)
    g = np.full((8, W), 3, np.uint8); oy = (8 - h) // 2; ox = (W - w) // 2
    g[oy:oy+h, ox:ox+w][a] = 1
    for k in range(t1 - t0): slabel.put(d, t0 + k, g[:, k*8:k*8+8])
def sheets():
    a = bytearray((ROOT / 'data' / 'sortie_btn.bin').read_bytes())
    for t0, t1, s in ((4, 8, '능력치'), (10, 14, 'Y:탐색'), (16, 23, 'Y+L/R:탐색'), (23, 29, 'X:상태'), (32, 37, 'X:아이템'), (37, 42, 'X:마법')): text(a, t0, t1, s)
    b = bytearray((ROOT / 'data' / 'ylr_btn.bin').read_bytes()); text(b, 0, 7, 'Y+L/R:탐색')
    c = bytearray()
    for s in POS:
        g = wmap.glyph(s, [('Galmuri11-Condensed.ttf', 12), ('Galmuri9.ttf', 10), ('Galmuri7.ttf', 8)], 24, 24)
        for r in range(3):
            for x in range(3): c += wmap.tile4(g[r*8:r*8+8, x*8:x*8+8])
    return bytes(a), bytes(b), bytes(c)
def vramstub(b, d):
    """80:9E7B(풀어서 VRAM 전송) 대신 ROM에서 바로 DMA"""
    src = p2l(b.alloc(d)) | 0x800000
    st = p2l(b.alloc(bytes([0xDA, 0xA2]) + len(d).to_bytes(2, 'little') + bytes([0x86, 0x0C, 0xFA, 0x48, 0xA9, 0x80, 0x85, 0x0E, 0x68, 0x5C, 0x24, 0x9F, 0x80]))) | 0x800000
    return src, st
def apply(b):
    A, B, C = sheets(); r = b.rom
    src, st = vramstub(b, A)
    for pc in (0x9DB05A, 0x9EC7F8):
        o = l2p(pc); assert bytes(r[o:o+5]) == bytes.fromhex('a267a2a9dc')
        r[o+1:o+3] = (src & 0xFFFF).to_bytes(2, 'little'); r[o+4] = src >> 16
        j = bytes(r[o:o+14]).index(b'\x22\x7B\x9E\x80'); r[o+j+1:o+j+4] = st.to_bytes(3, 'little')
    w = wmap.rawstub(b, A, 0x7E)
    for pc in (0x9EC84F, 0x9EC8A2):
        o = l2p(pc); assert bytes(r[o:o+9]) == bytes.fromhex('a267a2a9dc22b8f981'); r[o+6:o+9] = w.to_bytes(3, 'little')
    src, st = vramstub(b, B)
    o = l2p(0x87E26F)
    o += bytes(r[o:o+8]).index(bytes.fromhex('a27d95a9dc')); r[o+1:o+3] = (src & 0xFFFF).to_bytes(2, 'little'); r[o+4] = src >> 16
    assert bytes(r[o+5:o+9]) == b'\x22\x7B\x9E\x80'; r[o+6:o+9] = st.to_bytes(3, 'little')
    o = l2p(0x87C192); assert bytes(r[o:o+9]) == bytes.fromhex('a21997a9dc22b8f981'); r[o+6:o+9] = wmap.rawstub(b, C, 0x7E).to_bytes(3, 'little')
