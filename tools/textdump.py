import sys; sys.path.insert(0,'tools')
from dis65 import ROMPATH, l2p
rom=ROMPATH.read_bytes()
DICT=0x10D402
def decomp(off):
    size=rom[off]|rom[off+1]<<8; p=off+2; out=bytearray()
    while len(out)<size:
        fl=rom[p];p+=1
        for b in range(8):
            if len(out)>=size: break
            if fl&0x80:
                out.append(rom[p]);p+=1
            else:
                b0,b1=rom[p],rom[p+1];p+=2
                n=(b0>>5)+3;o=((b0&0x1f)<<8)|b1
                out+=rom[DICT+o:DICT+o+n]
            fl=(fl<<1)&0xff
    return bytes(out[:size]),p-off
ents=[]
for i in range(8295):
    a=0x118000+i*3; lo=rom[a]|rom[a+1]<<8; bank=rom[a+2]
    if lo<0x8000 or not (0x80<=bank<0xC0): print('stop',i,hex(lo),hex(bank)); break
    ents.append((lo,bank))
print(len(ents), hex(min(l2p(b<<16|l) for l,b in ents)), hex(max(l2p(b<<16|l) for l,b in ents)))
if __name__=='__main__':
    tot=0;ctot=0
    for i,(lo,b) in enumerate(ents):
        d,cl=decomp(l2p(b<<16|lo)); tot+=len(d);ctot+=cl
    print('decompressed',tot,'compressed',ctot)
    print(decomp(l2p(0xAE<<16|0xE2A5))[0].hex(' '))
