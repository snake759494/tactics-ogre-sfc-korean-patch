"""대사 검사: 창 폭, 쪽 끝 아이콘 자리(오른쪽 2칸), 쪽당 줄 수, 원문 버퍼 크기"""
import sys, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import make, build
def L(s): return len(re.sub(r'\{[^}]*\}', '', s.replace('{18:0D}', '데님')))
def main():
    b = build.Builder(); T = {i: make.fix(t) for i, t in make.load_ko().items()}; n = 0
    for i, t in sorted(T.items()):
        ls = t.split('\n')
        if not any(l[:1] in '「『' and l for l in ls): continue
        W = max(map(L, ls)); pg = [[]]
        for l in ls:
            if l[:1] in ('「', '『') and any(x[:1] in ('「', '『') for x in pg[-1]): pg.append([])
            pg[-1].append(l)
        e = []
        if W > 19: e.append('폭%d' % W)
        for k, p in enumerate(pg):
            if len(p) > 3: e.append('줄%d' % len(p))
            if k < len(pg) - 1 and len(p) == 3 and L(p[-1]) > W - 2: e.append('아이콘:' + p[-1])
        if e: n += 1; print(i, W, e)
    print('문제', n)
if __name__ == '__main__': main()
