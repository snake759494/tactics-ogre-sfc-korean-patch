"""스크립트 바이트 <-> 텍스트 변환"""
import sys, json; sys.path.insert(0, __file__.rsplit('\\',1)[0])
from lz import rom, decomp, TEXT_DICT
from dis65 import l2p
from pathlib import Path
WORK=Path(__file__).resolve().parents[1]
TBL_TEXT=0x118000; N_TEXT=5607
DICT_TBL=0x640C7; N_DICT=2510
ARGLEN={0x12:0,0x13:0,0x14:1,0x15:0,0x16:0,0x17:0,0x18:1,0x19:0,0x1A:1,0x1B:1,0x1C:1,0x1D:1,0x1E:1,0x1F:1}
ONE={}
for c in range(0x21,0x6E): ONE[c]=chr(0x3020+c)
ONE[0x6E]='わ';ONE[0x6F]='を';ONE[0x70]='ん'
for c in range(0x71,0xBE): ONE[c]=chr(0x3030+c)
ONE.update({0xBE:'ワ',0xBF:'ヲ',0xC0:'ン',0xC1:'ヴ',0xC2:'、',0xC3:'。',0xC4:'ー',0x20:'　',
            0xD1:'斬',0xD2:'波',0xD3:'剣',0xD4:'「',0xD5:'」',0xD6:'『',0xD7:'』',0xD8:'拳',0xD9:'／'})
for i in range(10): ONE[0xC5+i]=chr(0xFF10+i)
KANJI={}
kp=WORK/'data'/'kanji.json'
if kp.exists(): KANJI={int(k,16):v for k,v in json.load(open(kp,encoding='utf-8')).items()}
def text_off(i):
    a=TBL_TEXT+i*3; return l2p(rom[a+2]<<16|rom[a]|rom[a+1]<<8)
def text_bytes(i):
    return decomp(rom,text_off(i),TEXT_DICT,3)[0]
def dict_bytes(i):
    p=0x60000+((rom[DICT_TBL+i*2]|rom[DICT_TBL+i*2+1]<<8)-0x8000)
    return rom[p:scan_end(rom,p)]
def scan_end(buf,p):
    while True:
        c=buf[p]
        if c==0: return p
        if c<0x10 or c>=0xF0: p+=2
        elif c<0x20: p+=1+ARGLEN.get(c,0)
        else: p+=1
def decode(b, expand=True):
    out=[];i=0
    while i<len(b):
        c=b[i]
        if c==0: out.append('{END}' if i!=len(b)-1 else ''); i+=1; continue
        if c<0x10:
            code=c<<8|b[i+1]; out.append(KANJI.get(code,'[%03X]'%code)); i+=2
        elif c in (0x10,0x11): out.append('{%02X}'%c); i+=1
        elif c<0x20:
            n=ARGLEN[c]
            if c==0x16: out.append('\n')
            else: out.append('{%02X%s}'%(c,''.join(':%02X'%x for x in b[i+1:i+1+n])))
            i+=1+n
        elif c>=0xF0:
            w=(c<<8|b[i+1])-0xF000
            out.append(decode(dict_bytes(w)) if expand else '<W%03X>'%w); i+=2
        else:
            out.append(ONE.get(c,'{%02X}'%c)); i+=1
    return ''.join(out)
if __name__=='__main__':
    import collections
    out=[]
    for i in range(N_TEXT):
        out.append('#%04d @%06X\n%s\n'%(i,text_off(i),decode(text_bytes(i))))
    (WORK/'data').mkdir(exist_ok=True)
    open(WORK/'data'/'script_ja_raw.txt','w',encoding='utf-8').write('\n'.join(out))
    dw=['#W%03X\n%s\n'%(i,decode(dict_bytes(i))) for i in range(N_DICT)]
    open(WORK/'data'/'dict_ja_raw.txt','w',encoding='utf-8').write('\n'.join(dw))
