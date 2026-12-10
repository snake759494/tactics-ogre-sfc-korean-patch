"""월드맵 지명 그림(36개, 2bpp 64x16)과 날짜(월 이름 15종 + '룡월 일') 한글화"""
import numpy as np, re, glob
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from dis65 import l2p, p2l
import cmdlabel
ROOT = Path(__file__).resolve().parent.parent
FD = ROOT / 'fonts'
def font(name, size): return ImageFont.truetype(str(FD / name), size)
def load_ko():
    ko = {}
    for f in glob.glob(str(ROOT / 'data' / 'tr' / 'dko_*.txt')):
        for l in open(f, encoding='utf-8'):
            m = re.match(r'([0-9A-F]+):(.*)', l.rstrip('\n'))
            if m: ko[int(m.group(1), 16)] = m.group(2)
    return ko
def glyph(text, fonts, W, H, align='c'):
    """경계선 포함 W x H 안에 들어가는 가장 큰 글꼴로 렌더 → 0/1/3 배열"""
    for fn, sz in fonts:
        f = font(fn, sz)
        im = Image.new('L', (200, 30), 0); ImageDraw.Draw(im).text((2, 2), text, font=f, fill=255)
        a = np.array(im) > 127; ys, xs = np.nonzero(a)
        if xs.max() - xs.min() + 3 <= W and ys.max() - ys.min() + 3 <= H: break
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = a.shape; g = np.zeros((H, W), bool)
    oy = (H - h) // 2; ox = {'c': (W - w) // 2, 'r': W - w - 1, 'l': 1}[align]; g[oy:oy + h, ox:ox + w] = a
    out = np.zeros((H, W), np.uint8); p = np.pad(g, 1); nb = np.zeros_like(g)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1): nb |= p[1 + dy:H + 1 + dy, 1 + dx:W + 1 + dx]
    out[nb] = 1; out[g] = 3
    return out
def tile2(a):
    b = bytearray(16)
    for y in range(8):
        for x in range(8):
            v = int(a[y, x])
            if v & 1: b[y * 2] |= 0x80 >> x
            if v & 2: b[y * 2 + 1] |= 0x80 >> x
    return bytes(b)
def tile4(a):
    b = bytearray(32)
    for y in range(8):
        for x in range(8):
            v = int(a[y, x])
            for p in range(4):
                if v >> p & 1: b[(p // 2) * 16 + y * 2 + (p & 1)] |= 0x80 >> x
    return bytes(b)
BIG = [('Galmuri11-Bold.ttf', 12), ('Galmuri11-Condensed.ttf', 12), ('Galmuri9.ttf', 10), ('Galmuri7.ttf', 8)]
def names(ko):
    out = []
    for i in range(36):
        t = ko[0x829 + i]
        a = glyph(t, BIG, 64, 16)
        if (a == 3).sum() == 0: raise ValueError(t)
        out.append(b''.join(tile2(a[r * 8:r * 8 + 8, c * 8:c * 8 + 8]) for r in range(2) for c in range(8)))
    return out
def month_sheet(ko):
    d = bytearray(open(ROOT / 'data' / 'wm_month.bin', 'rb').read())
    for m in range(15):
        a = glyph(ko[0x850 + m][0], [('Galmuri9.ttf', 10)], 16, 16, 'r')
        cell = [a[0:8, 0:8], a[0:8, 8:16], a[8:16, 0:8], a[8:16, 8:16]]
        for k in range(4): d[(m * 4 + k) * 32:(m * 4 + k + 1) * 32] = tile4(cell[k])
    return bytes(d)
def date_img():
    a = np.zeros((16, 32), np.uint8)
    a[:, 0:24] = glyph('룡월', [('Galmuri9.ttf', 10)], 24, 16, 'l')
    a[:, 24:32] = glyph('일', [('Galmuri9.ttf', 10), ('Galmuri7.ttf', 8)], 9, 16, 'l')[:, :8]
    return b''.join(tile4(a[r * 8:r * 8 + 8, c * 8:c * 8 + 8]) for r in range(2) for c in range(4))
def rawstub(b, data, dstbank):
    src = p2l(b.alloc(data)) | 0x800000; n = len(data)
    code = bytes([0x8B, 0xC2, 0x30, 0xA9]) + (n - 1).to_bytes(2, 'little') + bytes([0xA2]) + (src & 0xFFFF).to_bytes(2, 'little') \
        + bytes([0xA4, 0x20, 0x54, dstbank, src >> 16, 0xAB, 0xE2, 0x20, 0xA2]) + n.to_bytes(2, 'little') + bytes([0x86, 0x0E, 0x6B])
    return p2l(b.alloc(code)) | 0x800000
def apply(b):
    ko = load_ko(); r = b.rom
    # 지명: 자체 헤더(mode1) + 포인터표
    hdr = b.alloc(bytes([1, 4, 0x00, 0x01]) + bytes(0x1000))
    datas = [cmdlabel.encode(x) for x in names(ko)]
    tot = sum(len(x) for x in datas)
    if (b.free & 0x7FFF) + tot > 0x8000: b.free = (b.free | 0x7FFF) + 1
    ptrs = [p2l(b.alloc(x)) for x in datas]; bank = (ptrs[0] >> 16) | 0x80
    assert all(((p >> 16) | 0x80) == bank for p in ptrs)
    pt = p2l(b.alloc(b''.join((p & 0xFFFF).to_bytes(2, 'little') for p in ptrs))) | 0x800000
    H = p2l(hdr) | 0x800000
    o = l2p(0x9BD980); assert r[o:o + 4] == b'\xBF\x8C\x9B\xC0'; r[o + 1:o + 4] = pt.to_bytes(3, 'little')
    o = l2p(0x9BD98F); assert r[o:o + 5] == bytes.fromhex('a2d1a6a9c9'); r[o + 1:o + 3] = (H & 0xFFFF).to_bytes(2, 'little'); r[o + 4] = H >> 16
    o = l2p(0x9BD999); assert r[o:o + 2] == b'\xA9\xC0'; r[o + 1] = bank
    # 날짜
    for addr, data, db, pat in ((0x9BD872, date_img(), 0x7E, 'a232faa9db22b8f981'), (0x9BD8B2, month_sheet(ko), 0x7F, 'a297faa9db22b8f981')):
        o = l2p(addr); assert bytes(r[o:o + 9]) == bytes.fromhex(pat)
        st = rawstub(b, data, db); r[o:o + 9] = bytes([0x22]) + st.to_bytes(3, 'little') + b'\xEA' * 5
