"""전투 명령 라벨 그래픽(64x16, 2bpp) 한글화"""
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from dis65 import l2p, p2l
FONT = ImageFont.truetype(str(Path(__file__).resolve().parent.parent / 'fonts' / 'Galmuri11-Condensed.ttf'), 12)
def render(text):
    im = Image.new('L', (80, 20), 0); d = ImageDraw.Draw(im)
    d.text((0, 0), text, font=FONT, fill=255)
    a = np.array(im) > 127
    ys, xs = np.nonzero(a)
    if len(xs) == 0: return np.zeros((16, 64), np.uint8)
    a = a[:, xs.min():xs.max() + 1]; a = a[ys.min():ys.max() + 1]
    h, w = a.shape; w = min(w, 62)
    g = np.zeros((16, 64), bool)
    ox = (64 - w) // 2; oy = 2 + (12 - h) // 2
    g[oy:oy + h, ox:ox + w] = a[:, :w]
    out = np.zeros((16, 64), np.uint8)
    pad = np.pad(g, 1)
    nb = np.zeros_like(g)
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            nb |= pad[1 + dy:17 + dy, 1 + dx:65 + dx]
    out[nb] = 1
    sh = np.zeros_like(g); sh[1:, 1:] = g[:-1, :-1]
    out[sh & ~g] = 2
    out[g] = 3
    return out
def to2bpp(a):
    b = bytearray()
    for t in range(16):
        tx, ty = t % 8, t // 8
        for y in range(8):
            p0 = p1 = 0
            for x in range(8):
                c = int(a[ty * 8 + y, tx * 8 + x]); p0 |= (c & 1) << (7 - x); p1 |= (c >> 1) << (7 - x)
            b += bytes([p0, p1])
    return bytes(b)
def encode(data):
    """mode1 플래그 스트림: 0 연속은 사전(전부 0) 참조"""
    out = bytearray(); i = 0
    while i < len(data):
        flag = 0; body = bytearray(); k = 0
        while k < 8 and i < len(data):
            run = 0
            while i + run < len(data) and data[i + run] == 0 and run < 18: run += 1
            if run >= 3:
                body += bytes([((run - 3) << 4), 0]); i += run
            else:
                flag |= 0x80 >> k; body.append(data[i]); i += 1
            k += 1
        out.append(flag); out += body
    return bytes(out)
# 표의 26번 이후: 편성·상점 화면이 쓰는 메뉴 라벨 (26~31, 56~ 은 빈 칸)
MORE = [''] * 6 + ['클래스체인지', '제명', '유닛정리', 'S스테이터스', '주문서', 'L스테이터스', '전투', '상점', '워렌리포트', '트레이닝',
        '인포메이션', '서치', '세이브', '로드', '동지모집', '경매', '맵으로귀환', '구입', '매각', '확대/축소표시', '아이템', '주문서', '동지모집', '경매', '', '']
def apply(b, words):
    """words: 26개 한국어 라벨"""
    words = list(words) + MORE
    hdr = b.alloc(bytes([1, 4, 0x00, 0x01]) + bytes(0x1000))
    datas = [encode(to2bpp(render(t))) for t in words]
    # 데이터는 한 뱅크에
    tot = sum(len(d) for d in datas); assert tot < 0x8000
    b.free = (b.free | 0x7FFF) + 1 if (b.free & 0x7FFF) + tot > 0x8000 else b.free
    ptrs = [p2l(b.alloc(d)) for d in datas]
    bank = (ptrs[0] >> 16) | 0x80
    assert all(((p >> 16) | 0x80) == bank for p in ptrs)
    pt = p2l(b.alloc(b''.join((p & 0xFFFF).to_bytes(2, 'little') for p in ptrs))) | 0x800000
    H = p2l(hdr) | 0x800000
    r = b.rom
    o = l2p(0x8D82E6); assert r[o:o + 3] == b'\xA2\x07\xBC'; r[o + 1:o + 3] = (H & 0xFFFF).to_bytes(2, 'little')
    o = l2p(0x8D82EB); assert r[o:o + 2] == b'\xA9\xA5'; r[o + 1] = H >> 16
    o = l2p(0x8D82FB); assert r[o:o + 4] == b'\xBF\xB9\xBB\xA4'; r[o + 1:o + 4] = pt.to_bytes(3, 'little')
    o = l2p(0x8D8302); assert r[o:o + 2] == b'\xA9\xA4'; r[o + 1] = bank
    # 편성·상점 화면(9E:BA2F)도 같은 표를 쓴다
    o = l2p(0x9EBA2F); assert r[o:o + 3] == b'\xA0\x07\xBC'; r[o + 1:o + 3] = (H & 0xFFFF).to_bytes(2, 'little')
    assert r[o + 5:o + 7] == b'\xA9\xA5'; r[o + 6] = H >> 16
    o = l2p(0x9EBA53); assert r[o:o + 4] == b'\xBF\xB9\xBB\xA4'; r[o + 1:o + 4] = pt.to_bytes(3, 'little')
    o = l2p(0x9EBA5A); assert r[o:o + 2] == b'\xA9\xA4'; r[o + 1] = bank
