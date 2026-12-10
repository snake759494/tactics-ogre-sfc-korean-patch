"""승리 조건 그림(2bpp 시트 DA:9AA4 → VRAM 5000) 한글화"""
import struct, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from dis65 import l2p, p2l
ROOT = Path(__file__).resolve().parent.parent
FONTP = ROOT.parent / 'NanumSquareNeo-dEb.ttf'
SKIP = {0xC4, 0xE4, 0xE6, 0x3EE}
RECS = [(0xD056, '승리 조건'), (0xD07C, '적을 섬멸하라'), (0xD0AA, '적 리더를 쓰러뜨려라')]
SITES = [0x86C88A, 0x86E0A8]
def render(text, W):
    for size in range(26, 10, -1):
        f = ImageFont.truetype(str(FONTP), size)
        im = Image.new('L', (400, 40), 0); ImageDraw.Draw(im).text((4, 4), text, font=f, fill=255)
        im = im.transform(im.size, Image.AFFINE, (1, 0.15, -3, 0, 1, 0), Image.BICUBIC)
        a = np.array(im); ys, xs = np.nonzero(a > 60)
        if xs.max() - xs.min() + 1 <= W - 2 and ys.max() - ys.min() + 1 <= 28: break
    a = a[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    c = np.zeros((32, W), np.float32); h, w = a.shape
    c[(32 - h) // 2:(32 - h) // 2 + h, (W - w) // 2:(W - w) // 2 + w] = a
    return np.clip(np.round(c / 255 * 3), 0, 3).astype(np.uint8)
def enc(a):
    b = bytearray(16)
    for y in range(8):
        for x in range(8):
            v = int(a[y, x])
            if v & 1: b[y * 2] |= 0x80 >> x
            if v & 2: b[y * 2 + 1] |= 0x80 >> x
    return bytes(b)
def build(rom):
    sh = bytearray(open(ROOT / 'data' / 'vcond.bin', 'rb').read())
    for addr, text in RECS:
        o = l2p(0x860000 | addr); h = struct.unpack_from('<H', rom, o)[0]; cols, rows = h & 0xFF, h >> 8
        e = [x & 0x3FF for x in struct.unpack_from('<%dH' % (cols * rows), rom, o + 6)]
        tc = [c for c in range(cols) if e[c] not in SKIP and e[cols + c] not in SKIP]
        c0 = min(tc); n = max(tc) - c0 + 1
        img = render(text, n * 16)
        for r in range(2):
            for k in range(n):
                t = e[r * cols + c0 + k]
                blk = img[r * 16:r * 16 + 16, k * 16:k * 16 + 16]
                for dy in (0, 1):
                    for dx in (0, 1):
                        tt = t + dx + dy * 16; sh[tt * 16:tt * 16 + 16] = enc(blk[dy * 8:dy * 8 + 8, dx * 8:dx * 8 + 8])
    return bytes(sh)
def apply(b):
    sh = build(b.rom)
    src = p2l(b.alloc(sh)) | 0x800000
    stub = bytes([0xDA, 0xA2, 0x00, 0x10, 0x86, 0x0C, 0xFA, 0x48, 0xA9, 0x80, 0x85, 0x0E, 0x68, 0x5C, 0x24, 0x9F, 0x80])
    st = p2l(b.alloc(stub)) | 0x800000
    for s in SITES:
        o = l2p(s); assert bytes(b.rom[o:o + 12]) == bytes.fromhex('a00050a2a49aa9da227b9e80'), hex(s)
        b.rom[o + 4:o + 6] = (src & 0xFFFF).to_bytes(2, 'little'); b.rom[o + 7] = src >> 16
        b.rom[o + 9:o + 12] = st.to_bytes(3, 'little')
