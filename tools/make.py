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
FIX = {'屍術師': '사령술사', '시술사': '사령술사', '달무드': '다르무드', '오벨로': '오베로', '사르디안': '살디안', '레시 리몽': '레시 리몬', '도널트': '도날트', '박스타인': '백스타인', '슈퍼 노바': '슈퍼노바', '무념의 디다로': '원통한 디다로', '다룸': '다르무드', '시술사': '사령술사', '알모리카': '아르모리카', '론웨이': '론웨'}
def fix(t):
    for a, b in FIX.items(): t = t.replace(a, b)
    return t
if __name__ == '__main__':
    b = build.Builder(); bad = []
    texts = {i: fix(t) for i, t in load_ko().items()}
    words = {i: fix(t) for i, t in load_dict().items()}
    grid = json.load(open(W / 'data/namegrid.json', encoding='utf-8'))
    namesyl = set(grid)
    for i in range(0x0D9, 0x4B6):
        namesyl |= {ch for ch in words.get(i, '') if '가' <= ch <= '힣'}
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
        if i < lz.GLYPH_COUNT: return bytes(lz.glyph(i)[0])
        return bytes(32)
    statfont.apply(b, raw)
    import cmdlabel, ctitle
    ctitle.apply(b)
    import vcond
    vcond.apply(b)
    import xlabel
    xlabel.apply(b)
    import wmap, slabel
    slabel.apply(b)
    wmap.apply(b)
    cmdlabel.apply(b, [words.get(i, '') for i in range(0x6C6, 0x6E0)])
    out = sys.argv[1] if len(sys.argv) > 1 else str(W / 'out/ko.sfc')
    print('texts', len(ok), 'dict', len(okw), 'hangul', len(b.hangul), 'bad', len(bad), b.finish(out))
    for x in bad[:40]: print(x)
