import sys, re, json; sys.path.insert(0,'tools')
import script as S
TOK=re.compile(r'\{[^}]*\}')
def width(line): return len(TOK.sub('',line))
ents=[]; first={}
for i in range(S.N_TEXT):
    b=S.text_bytes(i); t=S.decode(b)
    if t.endswith('\n'): t=t  # 유지
    key=b
    if key in first: continue
    first[key]=i
    lines=t.split('\n')
    w=max(width(l) for l in lines) if lines else 0
    dialog=bool(re.match(r'^(\{1[04]:?[0-9A-F]*\})*「',lines[1] if len(lines)>1 else '')) or t.startswith('「')
    if dialog: w=max(w,19)
    ents.append((i,w,t))
dups={i:first[S.text_bytes(i)] for i in range(S.N_TEXT) if first[S.text_bytes(i)]!=i}
json.dump(dups,open('data/tr/dups.json','w'))
# 청크 분할 (일본어 글자 수 기준)
target=int(sys.argv[1]) if len(sys.argv)>1 else 7000
import os,glob
fixed=[]
for f in sorted(glob.glob('data/tr/ja_*.txt')):
    fixed.append([int(x) for x in re.findall(r'^### (\d{4})',open(f,encoding='utf-8').read(),re.M)])
if fixed:
    byid={e[0]:e for e in ents}
    chunks=[[byid[i] for i in ids] for ids in fixed]
    assert sum(map(len,chunks))==len(ents)
    ents=[]
chunks=chunks if fixed else [];cur=[];n=0
for e in ents:
    cur.append(e); n+=len(TOK.sub('',e[2]))
    if n>=target: chunks.append(cur);cur=[];n=0
if cur: chunks.append(cur)
start=int(os.environ.get('FROM','0'))
for k,c in enumerate(chunks):
    if k<start: continue
    with open('data/tr/ja_%02d.txt'%k,'w',encoding='utf-8') as f:
        for i,w,t in c: f.write('### %04d w=%d\n%s\n'%(i,w,t.rstrip('\n')))
print(len(ents),'unique',len(chunks),'chunks')
