"""택틱스 오우거 LZ (헤더: mode, nbits / 정적 사전 참조)"""
import sys; sys.path.insert(0,__file__.rsplit('\\',1)[0])
from dis65 import ROMPATH, l2p
rom=ROMPATH.read_bytes()
def decomp(rom, off, dict_off, nbits, size=None):
    """mode4 형식: size(2) + flag 스트림. size=None이면 앞 2바이트에서 읽음"""
    p=off
    if size is None: size=rom[p]|rom[p+1]<<8; p+=2
    out=bytearray(); shift=8-nbits; mask=0xff>>nbits
    while len(out)<size:
        fl=rom[p];p+=1
        for b in range(8):
            if len(out)>=size: break
            if fl&0x80: out.append(rom[p]);p+=1
            else:
                b0,b1=rom[p],rom[p+1];p+=2
                n=(b0>>shift)+3;o=((b0&mask)<<8)|b1
                out+=rom[dict_off+o:dict_off+o+n]
            fl=(fl<<1)&0xff
    return bytes(out[:size]),p-off

def decomp1(rom, off, dict_off, nbits):
    """mode1: size(2) + 토큰(bit7=1: 리터럴 (b&7f)+1개 / 0: 사전참조)"""
    p=off; size=rom[p]|rom[p+1]<<8; p+=2; out=bytearray()
    mask=0xff>>(nbits+1)
    while len(out)<size:
        b=rom[p]
        if b&0x80:
            n=(b&0x7f)+1; out+=rom[p+1:p+1+n]; p+=1+n
        else:
            n=(((b<<1)&0xff)>>(8-nbits))+3; o=((b&mask)<<8)|rom[p+1]; p+=2
            out+=rom[dict_off+o:dict_off+o+n]
    return bytes(out[:size]),p-off

GLYPH_TABLE=0x11C1B5; GLYPH_COUNT=2688; GLYPH_HDR=0x126FED
GLYPH_SIZE=rom[GLYPH_HDR+2]|rom[GLYPH_HDR+3]<<8; GLYPH_DICT=GLYPH_HDR+4
TEXT_HDR=0x10D400; TEXT_DICT=0x10D402
def glyph_off(i):
    a=GLYPH_TABLE+i*3; return l2p(rom[a+2]<<16|rom[a]|rom[a+1]<<8)
def glyph(i):
    return decomp(rom,glyph_off(i),GLYPH_DICT,4,GLYPH_SIZE)
