"""1바이트 글자(숫자·괄호·빗금) 타일의 그림자와 중간색 제거. 글자판 DA:9758, DA:8865를 풀어 고친 뒤 무압축 토큰으로 다시 넣는다"""
from dis65 import l2p, p2l
import kfont
# 글자판: (SNES 주소, 첫 타일 번호, 고칠 타일들, 참조 위치)
SHEETS = [
    (0xDA9758, 0x220, [*range(0x240, 0x249), *range(0x250, 0x259)], [0x1B9C5A, 0x1B9C75], [0x1BB78F, 0x1ECE8A, 0x1EF6D9]),
    (0xDA8865, 0x2A0, [0x39C, 0x39D, 0x3DE, 0x3DF, 0x39F, 0x3AF], [0x1B9C52, 0x1B9C6D], [0x1BB77B, 0x1ECE76]),
]
def unpack(r, o):
    """81:F9B8 형식"""
    n = r[o] | r[o + 1] << 8; o += 2; out = bytearray()
    def copy(dist, k):
        for _ in range(k): out.append(out[-dist])
    while len(out) < n:
        t = r[o]; assert t
        if t & 0x80: copy(((r[o] << 8 | r[o + 1]) & 0x7FF) + 1, ((t >> 3) & 15) + 3); o += 2
        elif t & 0x40: k = (t & 63) + 1; out += r[o + 1:o + 1 + k]; o += 1 + k
        elif t & 0x20: out += bytes((t & 31) + 2); o += 1
        else: copy(((r[o + 1] << 8 | r[o + 2]) & 0x3FFF) + 1, ((t & 15) | (r[o + 1] & 0xC0) >> 2) + 4); o += 3
    assert len(out) == n
    return bytes(out)
def pack(d):
    out = bytearray(len(d).to_bytes(2, 'little'))
    for k in range(0, len(d), 64): out += bytes([0x3F + len(d[k:k + 64])]) + d[k:k + 64]
    return bytes(out)
def apply(b):
    r = b.rom
    for addr, base, tiles, tab, imm in SHEETS:
        d = bytearray(unpack(r, l2p(addr)))
        for t in tiles:
            o = (t - base) * 16; assert 0 <= o < len(d), hex(t); d[o:o + 16] = kfont.crisp(d[o:o + 16])
        a = p2l(b.alloc(pack(d))) | 0x800000; lo = (a & 0xFFFF).to_bytes(2, 'little')
        old = (addr & 0xFFFF).to_bytes(2, 'little')
        for x in tab:
            o = l2p(x); assert bytes(r[o:o + 3]) == old + b'\xDA'; r[o:o + 3] = lo + bytes([a >> 16])
        for x in imm:
            o = l2p(x); assert bytes(r[o:o + 5]) == b'\xA2' + old + b'\xA9\xDA'; r[o + 1:o + 3] = lo; r[o + 4] = a >> 16
