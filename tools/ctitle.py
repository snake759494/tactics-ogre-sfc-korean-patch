"""장 제목 그림: 시트(BC:D600, 81:FA86) + 타일맵 11개(C5:EFAA, 사전 D6:D1ED, 81:F79F)"""
import sys, struct; sys.path.insert(0, 'tools')
from cpu65 import CPU
from dis65 import ROMPATH
ROM = ROMPATH.read_bytes()
def _call(c, pb, pc):
    c.D = 0; c.P = 0x24; c.S = 0x1F00
    c.push(0x80); c.push16(0xFFEF); c.PB = pb; c.PC = pc
    n = 0
    while not (c.PB == 0x80 and c.PC == 0xFFF0):
        c.step(); n += 1
        assert n < 3000000
def extract(state='out/pm.state', rom=ROM):
    c = CPU(rom); c.load_state(open(state, 'rb').read()); w = c.wram
    for i in range(0x2000, 0x6000): w[i] = 0
    w[0x20:0x23] = bytes([0, 0x20, 0x7E]); c.DB = 0x7E; c.A = 0xBC; c.X = 0xD600; c.Y = 0
    _call(c, 0x81, 0xFA86); sheet = bytes(w[0x2000:0x5260])
    maps = []
    for i in range(11):
        p = struct.unpack_from('<H', rom, 0x228000 + 0x6FAA + i * 2)[0]
        for k in range(0x2000, 0x2400): w[k] = 0
        w[0x20:0x23] = bytes([0, 0x20, 0x7E]); w[0x23:0x26] = bytes([0xED, 0xD1, 0xD6])
        mx = [0]
        def wh(a, v):
            if 0x7E2000 <= a < 0x7E3000: mx[0] = max(mx[0], a - 0x7E1FFF)
        c.write_hook = wh
        c.DB = 0x80; c.A = 0xC5; c.X = p; _call(c, 0x81, 0xF79F)
        c.write_hook = None
        maps.append(bytes(w[0x2000:0x2000 + mx[0]]))
    return sheet, maps

# ---------- 한글화 ----------
import pickle, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from dis65 import l2p, p2l
FONTP = Path(__file__).resolve().parent.parent.parent / 'SeoulHangangB.ttf'
TITLES = [
    ['내게 이 손을 더럽히라는 건가'],
    ['뜻대로 되지 않는 게 세상이라며', '단념하고 싶지는 않으니까'],
    ['누구도 나를 탓할 수는 없다'],
    ['다 구하지 못한 것'],
    ['몰아세우는 것은 야심과 욕망,', '가로놓인 것은 개와 돼지'],
    ['속이고 속으며'],
    ['손을 맞잡고'],
]
def _dec(d):
    a = np.zeros((8, 8), np.uint8)
    for y in range(8):
        for x in range(8):
            c = 0
            for p in range(4): c |= ((d[(p // 2) * 16 + y * 2 + (p & 1)] >> (7 - x)) & 1) << p
            a[y, x] = c
    return a
def _enc(a):
    b = bytearray(32)
    for y in range(8):
        for x in range(8):
            c = int(a[y, x])
            for p in range(4):
                if c >> p & 1: b[(p // 2) * 16 + y * 2 + (p & 1)] |= 0x80 >> x
    return bytes(b)
def render_line(text, width):
    for size in range(15, 9, -1):
        f = ImageFont.truetype(str(FONTP), size)
        im = Image.new('L', (400, 24), 0); ImageDraw.Draw(im).text((4, 2), text, font=f, fill=255)
        # 기울임(이탤릭)
        im = im.transform(im.size, Image.AFFINE, (1, 0.2, -4, 0, 1, 0), Image.BICUBIC)
        a = np.array(im); ys, xs = np.nonzero(a > 40)
        if xs.max() - xs.min() + 1 <= width: break
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    return a
def build(sheet, maps):
    sh = bytearray(sheet)
    for mi, lines in enumerate(TITLES):
        e = struct.unpack('<%dH' % (len(maps[mi]) // 2), maps[mi])
        for li, text in enumerate(lines):
            rows = (e[li * 64:li * 64 + 32], e[li * 64 + 32:li * 64 + 64])
            cols = [x for x in range(32) if rows[0][x] != 0x20 and rows[1][x] != 0x20]
            c0, c1 = min(cols), max(cols)
            W = (c1 - c0 + 1) * 8
            g = render_line(text, W)
            canvas = np.zeros((16, 256), np.float32)
            h, w = g.shape; ox = (256 - w) // 2; ox = max(c0 * 8, min(ox, (c1 + 1) * 8 - w)); oy = max(0, (16 - h) // 2)
            canvas[oy:oy + min(h, 16), ox:ox + w] = g[:16]
            q = np.clip(np.round(canvas / 255 * 15), 0, 15).astype(np.uint8)
            for r in range(2):
                for x in range(32):
                    t = rows[r][x]
                    if t == 0x20: continue
                    sh[t * 32:(t + 1) * 32] = _enc(q[r * 8:r * 8 + 8, x * 8:x * 8 + 8])
    return bytes(sh)
def apply(b):
    sheet, maps = pickle.load(open(Path(__file__).resolve().parent.parent / 'data' / 'ctitle.pkl', 'rb'))
    sh = build(sheet, maps)
    src = p2l(b.alloc(sh)) | 0x800000
    assert (src & 0xFFFF) + len(sh) <= 0x10000
    n = len(sh).to_bytes(2, 'little')
    code = bytes([0x5A, 0x8B, 0xC2, 0x30, 0xA9]) + (len(sh) - 1).to_bytes(2, 'little') + bytes([0xA2]) + (src & 0xFFFF).to_bytes(2, 'little') \
        + bytes([0xA4, 0x20, 0x54, 0x7E, src >> 16, 0xAB, 0xE2, 0x20, 0xA2]) + n + bytes([0x86, 0x0C, 0xA9, 0x80, 0x85, 0x0E,
        0xA6, 0x20, 0xA5, 0x22, 0x7A, 0x5C, 0x24, 0x9F, 0x80])
    cl = p2l(b.alloc(code)) | 0x800000
    o = l2p(0x9DDACE); assert bytes(b.rom[o:o + 9]) == bytes.fromhex('a200d6a9bc2286fa81')
    b.rom[o:o + 9] = bytes([0x22]) + cl.to_bytes(3, 'little') + b'\xEA' * 5
