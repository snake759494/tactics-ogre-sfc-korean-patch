"""정적 문자열 루틴(81:C6DC/81:C719)용 한글 글리프 캐시 패치"""
import struct
from dis65 import l2p, p2l

TMP, RR, FLAG, TBL, CNT, STAMP = 0x7FB3F0, 0x7FB3F2, 0x7FB3F4, 0x7FB400, 0x7FB3F6, 0x7FB600

def L(a): return bytes([a & 0xFF, (a >> 8) & 0xFF, a >> 16])
def W(a): return bytes([a & 0xFF, a >> 8])

def asm(items, org):
    """items: bytes | ('lab',n) | ('b',op,n) 상대분기. org: SNES 주소"""
    labs = {}; pc = org
    for it in items:
        if isinstance(it, tuple):
            if it[0] == 'lab': labs[it[1]] = pc
            else: pc += 2
        else: pc += len(it)
    out = bytearray(); pc = org
    for it in items:
        if isinstance(it, tuple):
            if it[0] == 'lab': continue
            d = labs[it[2]] - (pc + 2); assert -128 <= d < 128, it
            out += bytes([it[1], d & 0xFF]); pc += 2
        else: out += it; pc += len(it)
    return bytes(out)

def free_pairs(rom):
    keep = set(); fr = set()
    for c in range(0x20, 0xE0):
        t, u = struct.unpack_from('<HH', rom, 0xD6EB + (c - 0x20) * 4)
        (fr if 0x21 <= c <= 0xC1 else keep).update([t & 0x3FF, u & 0x3FF])
    f = [t for t in range(0x2A0, 0x390) if t not in keep]   # 가나 글리프 타일만 (0x390~ 은 창 테두리·아이콘)
    return [t for t in f if t % 2 == 0 and t + 1 in f]

def apply(b, rawglyph):
    """b: Builder. rawglyph(idx)->32바이트 (idx = 코드-0x100)"""
    rom = b.rom
    pairs = free_pairs(rom); N = len(pairs)
    # 비압축 글리프 배열 (뱅크당 1024개)
    b.free = (b.free | 0x7FFF) + 1 if b.free & 0x7FFF else b.free
    raw0 = b.free; gb = (p2l(raw0) >> 16) | 0x80
    for k in range(0, 0xF00, 1024):
        blk = b''.join(rawglyph(i) for i in range(k, min(k + 1024, 0xF00)))
        o = b.alloc(blk); assert p2l(o) & 0xFFFF == 0x8000
    vt = b.alloc(b''.join(W(0x5000 + t * 8) for t in pairs))
    et = b.alloc(b''.join(W(0x2000 | t) for t in pairs))
    VT = p2l(vt) | 0x800000; ET = p2l(et) | 0x800000
    T1, T2 = 0x81FFC4, 0x81FFC9
    new_at = b.free
    NEW = p2l(new_at) | 0x800000
    code = asm([
        b'\x08\xC2\x30\xDA\x5A\x48', b'\x22' + L(T2), ('b', 0xB0, 'two'),
        b'\x68\x7A\xFA\x28\x18\x6B',
        ('lab', 'two'), b'\x09\x00\x80\x8F' + L(TMP), b'\x68\xA2\x00\x00',   # 키에 bit15 (초기값 0과 마침표 0번이 겹치지 않게)
        ('lab', 'loop'), b'\xBF' + L(TBL), b'\xCF' + L(TMP), ('b', 0xF0, 'hit'),
        b'\xE8\xE8\xE0' + W(N * 2), ('b', 0x90, 'loop'),
        # LRU: 최소 스탬프 슬롯 찾기 (RR=최소값 임시, Y=후보)
        b'\xA9\xFF\xFF\x8F' + L(RR), b'\xA0\x00\x00\xA2\x00\x00',
        ('lab', 'mn'), b'\xBF' + L(STAMP), b'\xCF' + L(RR), ('b', 0xB0, 'mn2'),
        b'\x8F' + L(RR), b'\x9B',
        ('lab', 'mn2'), b'\xE8\xE8\xE0' + W(N * 2), ('b', 0x90, 'mn'),
        b'\xBB', b'\xAF' + L(TMP), b'\x9F' + L(TBL),
        b'\xDA\xD4\x0C\xD4\x0E\xA9\x20\x00\x85\x0C\xA9\x80\x00\x85\x0E',
        b'\xBF' + L(VT), b'\xA8', b'\xAF' + L(TMP), b'\x29\xFF\x03\x0A\x0A\x0A\x0A\x0A\x09\x00\x80\xAA',
        b'\xE2\x20\xA9\x01\x8F' + L(FLAG), b'\xAF' + L(TMP + 1), b'\x4A\x4A\x29\x03\x18\x69' + bytes([gb]),
        b'\x22\x24\x9F\x80', b'\xA9\x00\x8F' + L(FLAG), b'\xC2\x30\x68\x85\x0E\x68\x85\x0C\xFA',
        ('lab', 'hit'), b'\xAF' + L(CNT) + b'\x1A\x8F' + L(CNT) + b'\x9F' + L(STAMP), b'\xBF' + L(ET), b'\x85\x00\x1A\x85\x02\x7A\xFA\x28\x18\x6B',
    ], NEW)
    b.alloc(code)
    LO = 0x5000 + min(pairs) * 8; HI = 0x5000 + (max(pairs) + 2) * 8; TMP2 = 0x7FB3F8
    HOOK = p2l(b.free) | 0x800000
    hook = asm([
        b'\xEB\x48\xA3\x02\x83\x01\xA3\x03\x83\x02\xA3\x04\x83\x03\xEB\x83\x04',
        # DMA 범위가 캐시 타일 범위 [LO, HI)와 겹칠 때만 캐시 무효화
        # 시작 주소가 [LO, HI) 안이거나, [0x6000, LO)에서 시작해 크기($0C 바이트)가 LO까지 닿을 때만
        b'\xC0' + W(HI), ('b', 0xB0, 'skip'),
        b'\xC0' + W(LO), ('b', 0xB0, 'clr'),
        b'\xC0\x00\x60', ('b', 0x90, 'skip'),
        b'\x08\xC2\x20\xA5\x0C\x4A\x8F' + L(TMP2) + b'\x98\x18\x6F' + L(TMP2) + b'\xC9' + W(LO + 1), ('b', 0x90, 'skipp'),
        b'\x28',
        ('lab', 'clr'),
        b'\xAF' + L(FLAG), ('b', 0xD0, 'skip'),
        b'\x08\xC2\x30\xDA\xA2' + W(N * 2 - 2) + b'\xA9\xFF\xFF',
        ('lab', 'cl'), b'\xA9\xFF\xFF\x9F' + L(TBL), b'\xA9\x00\x00\x9F' + L(STAMP), b'\xCA\xCA', ('b', 0x10, 'cl'), b'\xA9\x00\x00\x8F' + L(RR),
        b'\xFA\x28',
        ('b', 0x80, 'skip'),
        ('lab', 'skipp'), b'\x28',
        ('lab', 'skip'), b'\xAF\x6A\x05\x80\x6B',
    ], HOOK)
    b.alloc(hook)
    # 뱅크 81 트램펄린
    o = l2p(T1); assert rom[o:o + 9] == b'\xFF' * 9
    rom[o:o + 9] = b'\x22' + L(NEW) + b'\x60' + b'\x20\xBC\xC8\x6B'
    for pc in (0x81C6F5, 0x81C753):
        o = l2p(pc); assert rom[o:o + 3] == b'\x20\xBC\xC8'; rom[o + 1:o + 3] = W(T1 & 0xFFFF)
    for pc in (0x81C5D3, 0x81C672, 0x81C55B):   # 동적(구역 할당식) 루틴과 대사·메뉴 줄 그리기(C54D)도 캐시 사용
        o = l2p(pc); assert rom[o:o + 3] == b'\x20\x71\xC8'; rom[o + 1:o + 3] = W(T1 & 0xFFFF)
    # 글자 수 계산(C8A3)은 2바이트 글자도 고정 타일처럼 취급: 창이 글자 타일 영역을 따로 잡지 않게
    o = l2p(0x81FFD0); assert rom[o:o + 5] == b'\xFF' * 5; rom[o:o + 5] = b'\x20\xBC\xC8\x18\x60'
    o = l2p(0x81C8AC); assert rom[o:o + 3] == b'\x20\xBC\xC8'; rom[o + 1:o + 3] = W(0xFFD0)
    o = l2p(0x809F2C); assert rom[o:o + 4] == b'\x48\xAD\x6A\x05'
    rom[o:o + 4] = b'\x22' + L(HOOK)
    return N
