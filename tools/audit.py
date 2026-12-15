"""전수 검사: 원문·번역 대조(미번역, 제어 코드, 폭, 줄 수, 조사, 표기). 원문이 있는 작업 폴더에서만 돈다"""
import sys, re, glob, json, collections
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make
W = make.W
def load(pat):
    t = {}; w = {}; cur = None
    for f in sorted(glob.glob(str(W / 'data/tr' / pat))):
        cur = None
        for l in open(f, encoding='utf-8').read().split('\n'):
            m = re.match(r'### (\d+)(?: w=(\d+))?', l)
            if m: cur = int(m[1]); t[cur] = []; w[cur] = int(m[2] or 0)
            elif cur is not None: t[cur].append(l)
    return {k: '\n'.join(v).rstrip('\n') for k, v in t.items()}, w
def ddict(pat):
    d = {}
    for f in sorted(glob.glob(str(W / 'data/tr' / pat))):
        for l in open(f, encoding='utf-8').read().split('\n'):
            if ':' in l: i, t = l.split(':', 1); d[int(i, 16)] = t
    return d
JA, WID = load('ja_*.txt'); KO = {i: make.fix(t) for i, t in make.load_ko().items()}
DJ, DK = ddict('dja_*.txt'), {i: make.fix(t) for i, t in ddict('dko_*.txt').items()}
for k, v in json.load(open(W / 'data/tr/dups.json')).items():
    if v in JA: JA.setdefault(int(k), JA[v]); WID.setdefault(int(k), WID[v])
JAP = re.compile('[ぁ-ゖァ-ヺ一-鿿々]')
code = lambda s: collections.Counter(re.findall(r'\{[^}]*\}', s))
def report(name, rows, n=60):
    print('==', name, len(rows))
    for r in rows[:n]: print('  ', *r)
if __name__ == '__main__':
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 60
    report('번역 없음', [(i,) for i in range(5607) if i not in KO], n)
    report('일본어 남음', [(i, repr(t)[:80]) for i, t in KO.items() if JAP.search(t)], n)
    report('단어 일본어 남음', [(hex(i), t) for i, t in DK.items() if JAP.search(t)], n)
    report('단어 없음', [(hex(i), DJ[i]) for i in DJ if i not in DK], n)
    report('제어 코드 다름', [(i, dict(code(JA[i]) - code(KO[i])), dict(code(KO[i]) - code(JA[i]))) for i in sorted(KO) if i in JA and code(JA[i]) != code(KO[i])], n)
    report('단어 제어 코드 다름', [(hex(i), DJ[i], DK[i]) for i in DJ if i in DK and code(DJ[i]) != code(DK[i])], n)
    report('원문보다 넓음', [(i, WID[i], make.cells(l), l) for i in sorted(KO) if i in WID and WID[i] for l in KO[i].split('\n') if make.cells(l.rstrip('　 ')) > max(WID[i], 1)], n)
