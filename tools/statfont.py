"""정적 문자열 루틴(81:C6DC/81:C719)용 한글 글리프 캐시 패치"""
import struct
from dis65 import l2p, p2l

# 캐시 작업 영역: 7E:C3C0~C7AF (원본이 쓰지 않는 구간. 7F:B000대는 전투 맵 데이터라 쓰면 안 된다)
TMP, RR, FLAG, CNT, TMP2, GCF, MAGIC, TMP3 = 0x7EC3C0, 0x7EC3C2, 0x7EC3C4, 0x7EC3C6, 0x7EC3C8, 0x7EC3CA, 0x7EC3CC, 0x7EC3CE
TBL, STAMP, USED, MARK = 0x7EC3D0, 0x7EC4C0, 0x7EC5B0, 0x7EC6A0

def L(a): return bytes([a & 0xFF, (a >> 8) & 0xFF, a >> 16])
def W(a): return bytes([a & 0xFF, a >> 8])

def asm(items, org):
    """items: bytes | ('lab',n) | ('b',op,n) 상대분기. org: SNES 주소"""
    labs = {}; pc = org
    for it in items:
        if isinstance(it, tuple):
            if it[0] == 'lab': labs[it[1]] = pc
            else: pc += 3 if it[0] == 'j' else 2
        else: pc += len(it)
    out = bytearray(); pc = org
    for it in items:
        if isinstance(it, tuple):
            if it[0] == 'lab': continue
            if it[0] == 'j':
                out += b'\x82' + ((labs[it[1]] - pc - 3) & 0xFFFF).to_bytes(2, 'little'); pc += 3; continue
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
    GC = p2l(new_at) | 0x800000
    scan = []
    def region(start, size, tag, lv=1, setx=None):
        """현재 DB의 start부터 size바이트를 모든 정렬로 훑어 캐시 타일(우선순위 비트 0x2000 있는 것)을 MARK에 표시"""
        r = (setx or [b'\xA2' + W(size - 4)]) + [('lab', tag)]
        tail = []
        for k in range(4):
            r += [b'\xBD' + W(start + 1 + k) + b'\x29\xE3\x49\x22\xC9\x02', ('b', 0x90, '%sm%d' % (tag, k)), ('lab', '%sb%d' % (tag, k))]
            tail += [('lab', '%sm%d' % (tag, k)), b'\xEB\xBD' + W(start + k) + b'\xC2\x20\x38\xE9\xA0\x00\xC9\xF0\x00', ('b', 0xB0, '%sn%d' % (tag, k)),
                     b'\xDA\xAA\xE2\x20\xA9' + bytes([lv]) + b'\x9F' + L(MARK) + b'\xFA', ('lab', '%sn%d' % (tag, k)), b'\xE2\x20', ('j', '%sb%d' % (tag, k))]
        return r + [b'\xCA\xCA\xCA\xCA', ('b', 0x30, tag + 'e'), ('j', tag), ('lab', tag + 'e'), ('j', tag + 'x')] + tail + [('lab', tag + 'x')]
    gc = asm([
        b'\x8B\x08\xE2\x20\xC2\x10\xA9\x7E\x48\xAB\xA2\xEF\x00',
        ('lab', 'z'), b'\x9E' + W(MARK & 0xFFFF) + b'\xCA', ('b', 0x10, 'z'),
        *region(0x2000, 0x4000, 'h', 1, [
            # 대화·전투(힙 한계 0x6000)는 힙을 쓰는 데($5C)까지만, 메뉴 화면은 0x5000까지 훑는다
            b'\xC2\x20\xA2\xFC\x2F\xAD\x5E\x00\xC9\x00\x60', ('b', 0xD0, 'hs'),
            b'\xAD\x5C\x00\x38\xE9\x00\x20\xC9\xFC\x3F', ('b', 0xB0, 'hs'), b'\x29\xFC\xFF\xAA', ('lab', 'hs'), b'\xE2\x20']),      # 창 힙(창에 가린 화면 백업 포함)과 상태 화면 타일맵
        b'\xA9\x7F\x48\xAB', *region(0x1C00, 0x0400, 'u'), b'\xA9\x7E\x48\xAB',
        *region(0xA800, 0x0800, 't', 2),   # 글자 BG 타일맵: 지금 보이는 글자라 가장 높은 등급(2)
        b'\xC2\x30\xA2' + W(N * 2 - 2),
        ('lab', 's'), b'\xBF' + L(ET) + b'\x29\xFF\x03\x38\xE9\xA0\x02\xA8\xB9' + W(MARK & 0xFFFF) + b'\x19' + W((MARK + 1) & 0xFFFF) + b'\x29\x03\x00\x8D' + W(TMP3 & 0xFFFF),
        b'\xAD' + W(CNT & 0xFFFF) + b'\x38\xFD' + W(STAMP & 0xFFFF) + b'\xC9\x28\x00', ('b', 0xB0, 'old'),   # 방금 그린 40자(아직 화면에 안 옮겨졌을 수 있음)는 4
        b'\xAD' + W(TMP3 & 0xFFFF) + b'\x09\x04\x00', ('b', 0x80, 'st'), ('lab', 'old'), b'\xAD' + W(TMP3 & 0xFFFF), ('lab', 'st'), b'\x9D' + W(USED & 0xFFFF) + b'\xCA\xCA', ('b', 0x10, 's'),
        b'\x28\xAB\x6B',
    ], GC)
    b.alloc(gc); new_at = b.free; NEW = p2l(new_at) | 0x800000; assert NEW >> 16 == GC >> 16
    code = asm([
        b'\x08\xC2\x30\xDA\x5A\x48', b'\x22' + L(T2), ('b', 0xB0, 'two'),
        b'\x68\x7A\xFA\x28\x18\x6B',
        ('lab', 'two'), b'\x09\x00\x80\x8F' + L(TMP), b'\x68\xA2\x00\x00',   # 키에 bit15 (초기값 0과 마침표 0번이 겹치지 않게)
        ('lab', 'loop'), b'\xBF' + L(TBL), b'\xCF' + L(TMP), ('b', 0xD0, 'nx'), ('j', 'hit'), ('lab', 'nx'),
        b'\xE8\xE8\xE0' + W(N * 2), ('b', 0x90, 'loop'),
        # 화면에 안 쓰이는 칸 중 가장 오래된 것. 없으면 화면을 훑어 다시 표시(GC)
        b'\xA9\x00\x00\x8F' + L(GCF),
        # 첫 사용(전원 켠 직후나 이전 버전의 강제세이브): 화면에 이미 있는 글자 칸부터 표시
        b'\xAF' + L(MAGIC) + b'\xC9\x5A\xA5', ('b', 0xF0, 'find'), b'\xA9\x5A\xA5\x8F' + L(MAGIC), b'\xA9\x00\x10\x8F' + L(CNT), b'\x22' + L(GC),
        ('lab', 'find'), b'\xA9\xFF\xFF\x8F' + L(RR), b'\xA0\xFF\xFF\xA2\x00\x00',
        ('lab', 'mn'), b'\xBF' + L(USED), ('b', 0xD0, 'mn2'), b'\xBF' + L(STAMP), b'\xCF' + L(RR), ('b', 0xB0, 'mn2'),
        b'\x8F' + L(RR), b'\x9B',
        ('lab', 'mn2'), b'\xE8\xE8\xE0' + W(N * 2), ('b', 0x90, 'mn'),
        b'\xC0\xFF\xFF', ('b', 0xD0, 'got'),
        b'\xAF' + L(GCF), ('b', 0xD0, 'force'),
        b'\x1A\x8F' + L(GCF), b'\x22' + L(GC), ('j', 'find'),
        ('lab', 'force'), b'\xA2' + W(N * 2 - 2) + b'\xA9\x00\x00', ('lab', 'fz'),
        # 1차: 힙에서만 보인 칸(1)을 내준다. 2차: 최근에 그렸지만 화면에 없는 칸(4). 그래도 없으면 전부
        b'\xAF' + L(GCF) + b'\xC9\x03\x00', ('b', 0xB0, 'fa'), b'\xC9\x02\x00', ('b', 0xB0, 'f2'),
        b'\xBF' + L(USED) + b'\x29\x06\x00', ('b', 0x80, 'fs'), ('lab', 'f2'), b'\xBF' + L(USED) + b'\x29\x02\x00', ('b', 0x80, 'fs'), ('lab', 'fa'), b'\xA9\x00\x00', ('lab', 'fs'),
        b'\x9F' + L(USED) + b'\xCA\xCA', ('b', 0x10, 'fz'), b'\xAF' + L(GCF) + b'\x1A\x8F' + L(GCF), ('j', 'find'),
        ('lab', 'got'),
        b'\xBB', b'\xAF' + L(TMP), b'\x9F' + L(TBL),
        b'\xDA\xD4\x0C\xD4\x0E\xA9\x20\x00\x85\x0C\xA9\x80\x00\x85\x0E',
        b'\xBF' + L(VT), b'\xA8', b'\xAF' + L(TMP), b'\x29\xFF\x03\x0A\x0A\x0A\x0A\x0A\x09\x00\x80\xAA',
        b'\xE2\x20\xA9\x01\x8F' + L(FLAG), b'\xAF' + L(TMP + 1), b'\x4A\x4A\x29\x03\x18\x69' + bytes([gb]),
        b'\x22\x24\x9F\x80', b'\xA9\x00\x8F' + L(FLAG), b'\xC2\x30\x68\x85\x0E\x68\x85\x0C\xFA',
        ('lab', 'hit'), b'\xA9\x01\x00\x9F' + L(USED), b'\xAF' + L(CNT) + b'\x1A\x8F' + L(CNT) + b'\x9F' + L(STAMP), b'\xBF' + L(ET), b'\x85\x00\x1A\x85\x02\x7A\xFA\x28\x18\x6B',
    ], NEW)
    b.alloc(code); assert (p2l(b.free - 1) | 0x800000) >> 16 == NEW >> 16
    LO = 0x5000 + min(pairs) * 8; HI = 0x5000 + (max(pairs) + 2) * 8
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
        ('lab', 'cl'), b'\xA9\xFF\xFF\x9F' + L(TBL), b'\xA9\x00\x00\x9F' + L(STAMP) + b'\x9F' + L(USED), b'\xCA\xCA', ('b', 0x10, 'cl'), b'\xA9\x00\x00\x8F' + L(RR),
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
