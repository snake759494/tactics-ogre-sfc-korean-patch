"""전체 한글 ROM 빌드"""
import sys, json, re, glob, os
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import build, statfont, kfont, lz
W = build.WORK
def load_ko():
    texts = {}
    for f in sorted(glob.glob(str(W / 'data/tr/ko_*.txt'))):
        cur = None; buf = []
        for line in open(f, encoding='utf-8').read().split('\n') + ['### END']:
            m = re.match(r'### (\d+|END)', line)
            if m:
                if cur is not None: texts[cur] = '\n'.join(buf).rstrip('\n')
                cur = None if line == '### END' else int(m.group(1)); buf = []
            elif cur is not None: buf.append(line)
    for k, v in json.load(open(W / 'data/tr/dups.json')).items():
        if v in texts and int(k) not in texts: texts[int(k)] = texts[v]
    return texts
def load_dict():
    d = {}
    for f in sorted(glob.glob(str(W / 'data/tr/dko_*.txt'))):
        for l in open(f, encoding='utf-8').read().split('\n'):
            if ':' in l:
                i, t = l.split(':', 1); d[int(i, 16)] = t
    return d
FIX = {'屍術師': '사령술사', '달무드': '다르무드', '오벨로': '오베로', '사르디안': '살디안', '레시 리몽': '레시 리몬', '도널트': '도날트', '박스타인': '백스타인', '슈퍼 노바': '슈퍼노바', '무념의 디다로': '원통한 디다로', '다룸': '다르무드', '시술사': '사령술사', '알모리카': '아르모리카', '론웨이': '론웨'}
def fix(t):
    for a, b in FIX.items(): t = t.replace(a, b)
    return t
def cells(s): return len(re.sub(r'\{[^}]*\}', '', s.replace('{18:0D}', '데님')))
def pad_icon(i, t):
    """쪽 넘김 아이콘(창 오른쪽 아래 2칸)이 글자를 덮지 않게 한다.
    창 폭은 가장 긴 줄에 맞춰지므로, 쪽 마지막 줄이 폭에 꽉 차면 원본처럼 줄 끝에 공백을 붙여 창을 넓힌다"""
    ls = t.split('\n'); W = max(map(cells, ls)); over = []
    if 1216 <= i < 1310 or 5273 <= i < 5345: ends = list(range(1, len(ls) - 1, 2)); lim = 22    # 클래스 설명·음악 해설: 2줄 쪽
    elif 5345 <= i < 5362: ends = list(range(3, len(ls) - 1, 4)); lim = 22                          # 시작 설명: 4줄 쪽
    elif 182 <= i < 1000 and (len(ls) > 1 or i < 480):      # 도움말: 2줄(또는 4줄)마다 쪽이 넘어간다. 물건 설명은 뒤에 속성 쪽이 붙는다
        ends = [k for k in range(len(ls)) if k % 2 or len(ls) == 1]; lim = 22
        if i >= 480 and len(ls) % 2 == 0: ends = ends[:-1]
    elif (1360 <= i < 1480 or 1830 <= i < 5579) and any(l[:1] in ('「', '『') for l in ls):
        # 대사 창은 괄호와 관계없이 3줄마다 넘어간다. 괄호는 쪽 첫 줄(첫 쪽은 이름 다음 줄)에만 와야 한다
        ends = list(range(2, len(ls) - 1, 3)); lim = 19
        # 내용이 6칸보다 좁은 창은 여는 그림의 양 끝 반원이 창 밖에 남는다(원본 엔진의 한계). 6칸이 되게 공백을 붙인다
        b0 = 0 if ls[0][:1] in ('「', '『') else 1; w = max(map(cells, ls[b0:]))
        if w < 6: ls[b0] += '　' * (6 - cells(ls[b0]))
        for k, l in enumerate(ls):
            if l[:1] in ('「', '『') and k % 3 and not (k == 1 and ls[0][:1] not in ('「', '『')): print('쪽 어긋남', i, k, l)
    else: return t, over
    for k in ends:
        n = cells(ls[k])
        if n > W - 2:
            if n + 2 > lim: over.append(ls[k])
            else: ls[k] += '　' * 2
    return '\n'.join(ls), over
if __name__ == '__main__':
    b = build.Builder(); bad = []
    texts = {i: fix(t) for i, t in load_ko().items()}
    for i in texts:
        texts[i], ov = pad_icon(i, texts[i])
        for l in ov: print('아이콘 겹침', i, l)
    words = {i: fix(t) for i, t in load_dict().items()}
    grid = json.load(open(W / 'data/namegrid.json', encoding='utf-8'))
    namesyl = set(grid)
    for i in range(0x0D9, 0x4B6):
        namesyl |= {ch for ch in words.get(i, '') if '가' <= ch <= '힣'}
    months = [words[i] + words[0x766] for i in range(0x850, 0x85F)]      # 기본 기사단 이름(생월 + 기사단)
    namesyl |= set(''.join(months))
    b.reserve_low(namesyl)
    ok = {}
    for i, t in texts.items():
        try: b.encode(t); ok[i] = t
        except ValueError as e: bad.append(('T', i, str(e)))
    okw = {}
    for i, t in words.items():
        try: b.encode(t); okw[i] = t
        except ValueError as e: bad.append(('D', i, str(e)))
    grid = json.load(open(W / 'data/namegrid.json', encoding='utf-8'))
    for k, ch in enumerate(grid):
        c = b.code_of(ch); o = 0x11E135 + k * 2; b.rom[o:o + 2] = c.to_bytes(2, 'little')
    b.put_texts(ok); print('dict free', b.put_dict(okw)); b.put_glyphs()
    inv = {c: ch for ch, c in b.hangul.items()}
    def raw(i):
        c = i + 0x100
        if c in inv: return kfont.to2bpp(kfont.bitmap(inv[c]))
        if i < lz.GLYPH_COUNT: g = bytes(lz.glyph(i)[0]); return kfont.crisp(g) if c in build.SYMBOLS else g
        return bytes(32)
    statfont.apply(b, raw)
    import crisp
    crisp.apply(b)
    import savefix
    print('이름 변환표 추가/복구 패턴', savefix.apply(b, [words.get(i, '') for i in range(0x0D9, 0x4B6)], months))
    import cmdlabel, ctitle
    ctitle.apply(b)
    import vcond
    vcond.apply(b)
    import xlabel
    xlabel.apply(b)
    import wmap, slabel
    slabel.apply(b)
    wmap.apply(b)
    import btnlabel
    btnlabel.apply(b)
    cmdlabel.apply(b, [words.get(i, '') for i in range(0x6C6, 0x6E0)])
    out = sys.argv[1] if len(sys.argv) > 1 else str(W / 'out/ko.sfc')
    print('texts', len(ok), 'dict', len(okw), 'hangul', len(b.hangul), 'bad', len(bad), b.finish(out))
    for x in bad[:40]: print(x)
