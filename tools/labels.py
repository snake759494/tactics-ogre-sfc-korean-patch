"""전투 명령 라벨(2bpp 64x16) 원본 추출: 81:F79F 호출 에뮬레이션"""
import sys, struct; sys.path.insert(0, 'tools')
from cpu65 import CPU
from dis65 import ROMPATH
ROM = ROMPATH.read_bytes()
PT = 0x120000 + 0x3BB9
def count():
    p = struct.unpack_from('<200H', ROM, PT); n = 1
    while p[n] > p[n - 1] and p[n] < 0xFF00: n += 1
    return n
def extract(state):
    c = CPU(ROM); c.load_state(open(state, 'rb').read())
    out = []
    for i in range(count()):
        ptr = struct.unpack_from('<H', ROM, PT + i * 2)[0]
        w = c.wram
        w[0x20:0x23] = bytes([0x00, 0x20, 0x7E]); w[0x23:0x26] = bytes([0x07, 0xBC, 0xA5])
        c.D = 0; c.DB = 0x80; c.P = 0x30 | 0x04  # M8 X8? 아래서 설정
        c.P = 0x24  # M=1(8bit) X=0(16bit), I
        c.A = 0xA4; c.X = ptr; c.S = 0x1F00
        # 복귀 주소 0x80FFF0 (정지용)
        c.push(0x80); c.push16(0xFFEF)
        c.PB = 0x81; c.PC = 0xF79F
        for _ in range(400000):
            if c.PB == 0x80 and c.PC == 0xFFF0: break
            c.step()
        out.append(bytes(c.wram[0x2000:0x2100]))
    return out
