"""세이브 이름·대사 버퍼 관련 코드 패치"""
import struct, json
from pathlib import Path
from dis65 import l2p, p2l
TBL = 0x9E8000; N = 1024; LOST = 0x1CC // 2   # 표에 없는 글자는 원본이 이 번호('・')로 바꾼다
SLOTS = Path(__file__).resolve().parent.parent / 'data' / 'nameslots.json'
PREFER = ('오토', '지크', '클라라')           # 깨진 꼴이 여러 이름과 겹칠 때 먼저 고르는 이름(제보 세이브로 확인된 부대원)
RENAME = {'쥬눈': '주넌', '셀리에': '세리에'}                     # 번역이 바뀐 동료 이름: 옛 세이브에 글자로 남은 이름을 불러올 때 바꾼다
def apply(b, names, months=()):
    """names: 사전의 유닛 이름들(옛 세이브에서 깨진 이름 복구용), months: 생월별 기본 기사단 이름 15개"""
    r = b.rom; o = l2p(TBL)
    T = list(struct.unpack_from('<%dH' % N, r, o)); old = list(T)
    # 저장 번호 -> 글자 코드 표: 안 쓰는 한자(0x400 이상) 칸을 이름용 한글 음절로 교체
    low = {ch: c for ch, c in b.hangul.items() if c < 0x400}
    # 칸 번호도 세이브에 남으므로 버전이 바뀌어도 고정한다. 새 음절만 남는 칸에 덧붙인다
    fixed = {int(k): v for k, v in json.load(open(SLOTS, encoding='utf-8')).items()}
    v15 = list(T)
    for i, c in list(fixed.items())[:137]: v15[i] = c        # 앞 137칸이 v1.1~v1.5에서 쓰던 칸
    for i, c in fixed.items(): T[i] = c
    miss = [c for c in sorted(low.values()) if c not in T]
    spare = [i for i, c in enumerate(T) if c >= 0x400]
    for i, c in zip(spare, miss): T[i] = c; fixed[i] = c
    if miss: json.dump(fixed, open(SLOTS, 'w'))
    assert len(spare) >= len(miss)
    r[o:o + N * 2] = struct.pack('<%dH' % N, *T)
    # v1.1 이하 세이브에서 '・'로 깨진 이름 복구: 깨진 꼴이 하나의 이름으로만 정해지는 것만
    ix = lambda t, nm: tuple(t.index(low[ch]) if low[ch] in t else LOST for ch in nm)
    pats = {}
    for t in (old, v15):
        for nm in list(names) + list(months):
            if not (0 < len(nm) <= 8) or any(ch not in low for ch in nm): continue
            lost = ix(t, nm)
            if lost != ix(T, nm): pats.setdefault(lost, set()).add(ix(T, nm))
    for o_, n_ in RENAME.items():
        for t in (old, v15):
            if ix(t, o_) != ix(T, o_): pats.setdefault(ix(t, o_), set()).add(ix(T, n_))
    for nm in PREFER: pats[ix(old, nm)] = {ix(T, nm)}
    mon = {l for l, g in pats.items() if len(g) > 1 and g <= {ix(T, m) for m in months}}      # 생월로 고를 것
    P = [(l, g.copy().pop()) for l, g in pats.items() if l in mon or len(g) == 1]
    P = [(l, g) for l, g in P if any(x != LOST for x in l) or g in {ix(T, nm) for nm in PREFER}]
    pad = lambda t: struct.pack('<8H', *(list(t) + [0] * (8 - len(t))))
    data = b''.join(pad(l) + (struct.pack('<8H', 0xFFFF, *[0] * 7) if l in mon else pad(g)) for l, g in sorted(P))
    d = p2l(b.alloc(data)) | 0x800000
    md = p2l(b.alloc(b''.join(pad(ix(T, m)) for m in months) or bytes(16))) | 0x800000
    from statfont import asm, L, W
    org = p2l(b.free) | 0x800000
    ren = []                                                 # X=이름(번호열). 이름 전체가 같을 때만 바꾼다
    for k, (o_, n_) in enumerate(RENAME.items()):
        assert len(o_) == len(n_) < 8
        for j, v in enumerate(ix(T, o_) + (0,)): ren += [b'\xBD' + W(j * 2) + b'\xC9' + W(v), ('b', 0xD0, 'rn%d' % k)]
        for j, v in enumerate(ix(T, n_)): ren += [b'\xA9' + W(v) + b'\x9D' + W(j * 2)]
        ren += [('lab', 'rn%d' % k)]
    code = [b'\xC2\x30\xA0\x00\x00']                         # Y=글자 오프셋: '・'가 있을 때만 검사
    code += [('lab', 'c'), b'\x84\x00\x8A\x18\x65\x00\xA8\xB9\x00\x00', ('b', 0xF0, 'no'), b'\xC9' + W(LOST), ('b', 0xF0, 'srch'),
             b'\xA4\x00\xC8\xC8\xC0\x10\x00', ('b', 0x90, 'c'), ('lab', 'no')] + ren + [('j', 'end'), ('lab', 'srch')]
    code += [b'\x9B\xDA\xA2\x00\x00', ('lab', 'p')]              # Y=이름, X=패턴
    for k in range(8): code += [b'\xB9' + W(k * 2) + b'\xDF' + L(d + k * 2), ('b', 0xD0, 'ne')]
    code += [('j', 'hit'), ('lab', 'ne'), b'\x8A\x18\x69\x20\x00\xAA\xE0' + W(len(data)), ('b', 0xB0, 'nf'), ('j', 'p'), ('lab', 'nf'), ('j', 'done'), ('lab', 'hit')]
    # 값이 FFFF이면 주인공 생월(7E:FC79 아래 4비트, 1~15)로 기본 기사단 이름을 고른다
    code += [b'\xBF' + L(d + 16) + b'\x1A', ('b', 0xD0, 'cp')]
    code += [b'\xAF' + L(0x7EFC79) + b'\x29\x0F\x00\x3A\xC9\x0F\x00', ('b', 0x90, 'mo'), b'\xA9\x00\x00', ('lab', 'mo'), b'\x0A\x0A\x0A\x0A\xAA']
    for k in range(8): code += [b'\xBF' + L(md + k * 2) + b'\x99' + W(k * 2)]
    code += [('j', 'done'), ('lab', 'cp')]
    for k in range(8): code += [b'\xBF' + L(d + 16 + k * 2) + b'\x99' + W(k * 2)]
    code += [('lab', 'done'), b'\xFA',
             ('lab', 'end'), b'\xC2\x30\xA0\x00\x00\x6B']
    # 81:E69A(이름 풀기: A=뱅크, X=번호열) 호출부 앞에서 실행. A/P/DB/$00 보존
    c = asm([b'\x08\x48\x8B\x48\xAB\xC2\x30\xDA\x5A\xD4\x00'] + code[:-1] + [b'\xC2\x30\x68\x85\x00\x7A\xFA\xE2\x20\xAB\x68\x28\x5C' + L(0x81E69A)], org)
    b.alloc(c); n = 0; p = -1
    while (p := r.find(b'\x22\x9A\xE6\x81', p + 1, 0x100000)) >= 0: r[p:p + 4] = b'\x22' + L(org); n += 1
    assert n == 4
    # 대사 창 원문 버퍼 0x200 -> 0x280 바이트 (한글은 글자당 2바이트라 최대 615바이트)
    o = l2p(0x8191C5); assert bytes(r[o:o + 3]) == b'\x69\x00\x02'; r[o + 1] = 0x80
    for pc in (0x818179, 0x8181FE):
        o = l2p(pc); k = bytes(r[o:o + 6]).index(b'\x69\xC0\x0C'); r[o + k + 1:o + k + 3] = W(0xD40)
    # 작전 지시 창(귀신처럼 싸워라 …): 문구가 12칸이라 창 시작 열을 3칸 왼쪽으로
    o = l2p(0x8D8ACC); assert bytes(r[o:o + 4]) == b'\xA9\x13\x85\x02'; r[o + 1] = 0x10
    return len(miss), len(P)
