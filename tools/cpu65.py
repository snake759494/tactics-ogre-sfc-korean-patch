"""추적용 65816 인터프리터 (LoROM). snes9x 상태에서 RAM/레지스터를 불러와 실행한다.
하드웨어는 최소한만 흉내낸다(곱셈/나눗셈, NMI 플래그, 조이패드, VRAM 포트 기록)."""
import re, struct
from pathlib import Path

class CPU:
    def __init__(self, rom, wram=None, sram=None):
        self.rom = rom
        self.wram = bytearray(wram or bytes(0x20000))
        self.sram = bytearray(sram or bytes(0x8000))
        self.vram = bytearray(0x10000)
        self.A = self.X = self.Y = 0; self.S = 0x1FF; self.D = 0; self.DB = 0; self.PB = 0; self.PC = 0
        self.P = 0x34; self.E = 0
        self.io = {}
        self.mul = [0, 0]; self.div = [0, 0, 0]; self.res = {}
        self.joy = 0
        self.vaddr = 0; self.vinc = 1; self.vmain = 0x80
        self.hooks_exec = {}      # addr -> fn(cpu)
        self.trace = None         # fn(cpu, addr)
        self.read_hook = None     # fn(addr, val)
        self.write_hook = None    # fn(addr, val)
        self.nmi_vec = None
        self.icount = 0
        self.dma = [[0] * 16 for _ in range(8)]
        self.wmadd = 0

    # ---------- memory ----------
    def rd(self, a):
        a &= 0xFFFFFF; bank = a >> 16; lo = a & 0xFFFF
        if bank in (0x7E, 0x7F):
            v = self.wram[a - 0x7E0000]
        elif (bank & 0x7F) < 0x40 or (bank & 0x7F) < 0x70:
            if lo < 0x2000: v = self.wram[lo]
            elif lo >= 0x8000: v = self.rom[((bank & 0x7F) * 0x8000 + (lo & 0x7FFF)) % len(self.rom)]
            else: v = self.ioread(lo)
        elif (bank & 0x7F) in range(0x70, 0x7E):
            if lo < 0x8000: v = self.sram[lo & 0x1FFF]
            else: v = self.rom[((bank & 0x7F) * 0x8000 + (lo & 0x7FFF)) % len(self.rom)]
        else:
            v = self.rom[((bank & 0x7F) * 0x8000 + (lo & 0x7FFF)) % len(self.rom)]
        if self.read_hook: self.read_hook(a, v)
        return v

    def wr(self, a, v):
        a &= 0xFFFFFF; v &= 0xFF; bank = a >> 16; lo = a & 0xFFFF
        if self.write_hook: self.write_hook(a, v)
        if bank in (0x7E, 0x7F):
            self.wram[a - 0x7E0000] = v
        elif (bank & 0x7F) < 0x70:
            if lo < 0x2000: self.wram[lo] = v
            elif lo < 0x8000: self.iowrite(lo, v)
        elif (bank & 0x7F) < 0x7E and lo < 0x8000:
            self.sram[lo & 0x1FFF] = v

    def ioread(self, r):
        if r == 0x4210: v = self.io.get('nmiflag', 0x80); self.io['nmiflag'] = 0x02; return v | 0x02
        if r == 0x4211: return 0
        if r == 0x4212: self.io['hv'] = (self.io.get('hv', 0) + 0x40) & 0xC0; return self.io['hv']
        if r in (0x4214, 0x4215, 0x4216, 0x4217): return self.res.get(r, 0)
        if r == 0x4218: return self.joy & 0xFF
        if r == 0x4219: return (self.joy >> 8) & 0xFF
        if r in (0x421A, 0x421B, 0x421C, 0x421D, 0x421E, 0x421F): return 0
        if r in (0x4016, 0x4017): return 1
        if r == 0x2180:
            v = self.wram[self.wmadd & 0x1FFFF]; self.wmadd += 1; return v
        if r == 0x2139 or r == 0x213A: return 0
        if 0x4300 <= r < 0x4380: return self.dma[(r >> 4) & 7][r & 15]
        return self.io.get(r, 0)

    def iowrite(self, r, v):
        self.io[r] = v
        if r == 0x4202: self.mul[0] = v
        elif r == 0x4203:
            p = self.mul[0] * v; self.res[0x4216] = p & 0xFF; self.res[0x4217] = p >> 8
        elif r == 0x4204: self.div[0] = v
        elif r == 0x4205: self.div[1] = v
        elif r == 0x4206:
            n = self.div[0] | self.div[1] << 8
            q, m = (n // v, n % v) if v else (0xFFFF, n)
            self.res[0x4214] = q & 0xFF; self.res[0x4215] = q >> 8; self.res[0x4216] = m & 0xFF; self.res[0x4217] = m >> 8
        elif r == 0x2115: self.vmain = v; self.vinc = {0: 1, 1: 32, 2: 128, 3: 128}[v & 3]
        elif r == 0x2116: self.vaddr = (self.vaddr & 0xFF00) | v
        elif r == 0x2117: self.vaddr = (self.vaddr & 0xFF) | v << 8
        elif r == 0x2118:
            self.vram[(self.vaddr * 2) & 0xFFFF] = v
            if not self.vmain & 0x80: self.vaddr = (self.vaddr + self.vinc) & 0x7FFF
        elif r == 0x2119:
            self.vram[(self.vaddr * 2 + 1) & 0xFFFF] = v
            if self.vmain & 0x80: self.vaddr = (self.vaddr + self.vinc) & 0x7FFF
        elif r == 0x2181: self.wmadd = (self.wmadd & 0x1FF00) | v
        elif r == 0x2182: self.wmadd = (self.wmadd & 0x100FF) | v << 8
        elif r == 0x2183: self.wmadd = (self.wmadd & 0xFFFF) | (v & 1) << 16
        elif r == 0x2180: self.wram[self.wmadd & 0x1FFFF] = v; self.wmadd += 1
        elif 0x4300 <= r < 0x4380: self.dma[(r >> 4) & 7][r & 15] = v
        elif r == 0x420B: self.do_dma(v)

    def do_dma(self, mask):
        for ch in range(8):
            if not mask >> ch & 1: continue
            d = self.dma[ch]; ctrl = d[0]; bb = d[1]
            src = d[2] | d[3] << 8 | d[4] << 16; n = d[5] | d[6] << 8 or 0x10000
            pat = {0: [0], 1: [0, 1], 2: [0, 0], 3: [0, 0, 1, 1], 4: [0, 1, 2, 3], 5: [0, 1, 0, 1], 6: [0, 0], 7: [0, 0, 1, 1]}[ctrl & 7]
            step = 0 if ctrl & 0x08 else (-1 if ctrl & 0x10 else 1)
            for i in range(n):
                port = 0x2100 + ((bb + pat[i % len(pat)]) & 0xFF)
                if ctrl & 0x80:
                    self.wr((src & 0xFF0000) | (src & 0xFFFF), self.ioread(port))
                else:
                    self.iowrite(port, self.rd(src))
                src = (src & 0xFF0000) | ((src + step) & 0xFFFF)
            d[5] = d[6] = 0

    def r16(self, a): return self.rd(a) | self.rd(a + 1) << 8
    def r16b(self, a): return self.rd(a) | self.rd((a & 0xFF0000) | ((a + 1) & 0xFFFF)) << 8

    # ---------- state ----------
    def load_state(self, data):
        blocks = {}
        for m in re.finditer(rb'([A-Z][A-Z0-9]{2}):(\d{6}):', data):
            blocks.setdefault(m.group(1).decode(), (m.end(), int(m.group(2))))
        o, n = blocks['RAM']; self.wram[:] = data[o:o + n]
        o, n = blocks['VRA']; self.vram[:] = data[o:o + n]
        o, n = blocks['SRA']; self.sram[:] = data[o:o + 0x8000]
        o, n = blocks['REG']; r = data[o:o + n]
        # snes9x REG: PB DB P A D S X Y PC  (big endian 16-bit fields)
        f = struct.unpack('>BBHHHHHHH', r[:16])
        self.PB, self.DB, self.P, self.A, self.D, self.S, self.X, self.Y, self.PC = f
        self.P &= 0xFF
        return blocks

    # ---------- flags ----------
    @property
    def m(self): return self.P >> 5 & 1
    @property
    def x(self): return self.P >> 4 & 1
    def setnz(self, v, w8):
        if w8: v &= 0xFF; n = v >> 7
        else: v &= 0xFFFF; n = v >> 15
        self.P = (self.P & 0x7D) | (n << 7) | (0x02 if v == 0 else 0)
        return v

    def push(self, v):
        self.wr(self.S, v); self.S = (self.S - 1) & 0xFFFF
    def pull(self):
        self.S = (self.S + 1) & 0xFFFF; return self.rd(self.S)
    def push16(self, v): self.push(v >> 8); self.push(v & 0xFF)
    def pull16(self): l = self.pull(); return l | self.pull() << 8

    def fetch(self):
        v = self.rd(self.PB << 16 | self.PC); self.PC = (self.PC + 1) & 0xFFFF; return v
    def fetch16(self): l = self.fetch(); return l | self.fetch() << 8
    def fetch24(self): l = self.fetch16(); return l | self.fetch() << 16

    def nmi(self):
        self.push(self.PB); self.push16(self.PC); self.push(self.P)
        self.P = (self.P | 0x04) & ~0x08
        self.PB = 0; self.PC = self.r16(0xFFEA)
        self.io['nmiflag'] = 0x80

    # ---------- addressing: returns effective 24-bit address ----------
    def ea(self, mode):
        D = self.D; DB = self.DB << 16
        if mode == 'd': return (D + self.fetch()) & 0xFFFF
        if mode == 'dx': return (D + self.fetch() + self.X) & 0xFFFF
        if mode == 'dy': return (D + self.fetch() + self.Y) & 0xFFFF
        if mode == 'a': return DB | self.fetch16()
        if mode == 'ax': return (DB | self.fetch16()) + self.X & 0xFFFFFF
        if mode == 'ay': return (DB | self.fetch16()) + self.Y & 0xFFFFFF
        if mode == 'al': return self.fetch24()
        if mode == 'alx': return self.fetch24() + self.X & 0xFFFFFF
        if mode == 'di': p = (D + self.fetch()) & 0xFFFF; return DB | self.r16(p)
        if mode == 'diy': p = (D + self.fetch()) & 0xFFFF; return (DB | self.r16(p)) + self.Y & 0xFFFFFF
        if mode == 'dxi': p = (D + self.fetch() + self.X) & 0xFFFF; return DB | self.r16(p)
        if mode == 'dil': p = (D + self.fetch()) & 0xFFFF; return self.r16(p) | self.rd(p + 2) << 16
        if mode == 'dily': p = (D + self.fetch()) & 0xFFFF; return (self.r16(p) | self.rd(p + 2) << 16) + self.Y & 0xFFFFFF
        if mode == 'sr': return (self.S + self.fetch()) & 0xFFFF
        if mode == 'sriy': p = (self.S + self.fetch()) & 0xFFFF; return (DB | self.r16(p)) + self.Y & 0xFFFFFF
        raise ValueError(mode)

    def ld(self, a, w8):
        return self.rd(a) if w8 else self.rd(a) | self.rd(a + 1 & 0xFFFFFF) << 8
    def st(self, a, v, w8):
        self.wr(a, v & 0xFF)
        if not w8: self.wr(a + 1 & 0xFFFFFF, v >> 8 & 0xFF)

    def operand(self, mode, w8):
        if mode == 'imm':
            return self.fetch() if w8 else self.fetch16()
        return self.ld(self.ea(mode), w8)

    def step(self):
        pc = self.PB << 16 | self.PC
        if self.trace: self.trace(self, pc)
        h = self.hooks_exec.get(pc)
        if h and h(self): return
        self.icount += 1
        op = self.fetch()
        f = DISPATCH[op]; f(self, op)

    def run(self, n):
        for _ in range(n): self.step()


# ---------- instruction implementations ----------
from dis65 import OPS
MODEMAP = {'#m': 'imm', '#x': 'imm', 'd': 'd', 'dx': 'dx', 'dy': 'dy', 'a': 'a', 'ax': 'ax', 'ay': 'ay', 'al': 'al',
           'alx': 'alx', 'di': 'di', 'diy': 'diy', 'dxi': 'dxi', 'dil': 'dil', 'dily': 'dily', 'sr': 'sr', 'sriy': 'sriy'}

def _adc(c, v):
    w8 = c.m; carry = c.P & 1
    if c.P & 0x08:  # decimal
        a = c.A & (0xFF if w8 else 0xFFFF)
        res = 0; cy = carry
        for sh in range(0, 8 if w8 else 16, 4):
            d = (a >> sh & 15) + (v >> sh & 15) + cy
            cy = 1 if d > 9 else 0
            if cy: d -= 10
            res |= (d & 15) << sh
        r = res; carry_out = cy
        mask = 0xFF if w8 else 0xFFFF
        ov = 0
    else:
        mask = 0xFF if w8 else 0xFFFF; a = c.A & mask
        r = a + v + carry; carry_out = r > mask
        sign = 0x80 if w8 else 0x8000
        ov = (~(a ^ v) & (a ^ r) & sign) != 0
        r &= mask
    c.P = (c.P & ~0x41) | (1 if carry_out else 0) | (0x40 if ov else 0)
    c.setnz(r, w8)
    c.A = (c.A & 0xFF00) | r if w8 else r

def _sbc(c, v):
    w8 = c.m; mask = 0xFF if w8 else 0xFFFF
    if c.P & 0x08:
        a = c.A & mask; borrow = 1 - (c.P & 1); res = 0
        for sh in range(0, 8 if w8 else 16, 4):
            d = (a >> sh & 15) - (v >> sh & 15) - borrow
            borrow = 1 if d < 0 else 0
            if borrow: d += 10
            res |= (d & 15) << sh
        c.P = (c.P & ~0x41) | (0 if borrow else 1)
        c.setnz(res, w8); c.A = (c.A & 0xFF00) | res if w8 else res
        return
    _adc(c, v ^ mask)

def _cmp(c, reg, v, w8):
    mask = 0xFF if w8 else 0xFFFF; r = (reg & mask) - v
    c.P = (c.P & ~1) | (1 if r >= 0 else 0); c.setnz(r & mask, w8)

def make(op):
    mn, mode = OPS[op]
    md = MODEMAP.get(mode)
    def ALU(fn, regw='m'):
        def f(c, _):
            w8 = c.m
            v = c.operand(md, w8); fn(c, v, w8)
        return f
    if mn in ('ORA', 'AND', 'EOR'):
        def fn(c, v, w8):
            mask = 0xFF if w8 else 0xFFFF; a = c.A & mask
            r = a | v if mn == 'ORA' else (a & v if mn == 'AND' else a ^ v)
            c.setnz(r, w8); c.A = (c.A & 0xFF00) | r if w8 else r
        return ALU(fn)
    if mn == 'ADC': return ALU(lambda c, v, w8: _adc(c, v))
    if mn == 'SBC': return ALU(lambda c, v, w8: _sbc(c, v))
    if mn == 'CMP': return ALU(lambda c, v, w8: _cmp(c, c.A, v, w8))
    if mn in ('CPX', 'CPY'):
        def f(c, _):
            w8 = c.x; v = c.operand(md if md else 'imm', w8)
            _cmp(c, c.X if mn == 'CPX' else c.Y, v, w8)
        return f
    if mn == 'BIT':
        def f(c, _):
            w8 = c.m; v = c.operand(md, w8); mask = 0xFF if w8 else 0xFFFF
            z = (c.A & mask & v) == 0
            if mode != '#m':
                sh = 7 if w8 else 15
                c.P = (c.P & 0x3F) | ((v >> sh & 1) << 7) | ((v >> (sh - 1) & 1) << 6)
            c.P = (c.P & ~2) | (2 if z else 0)
        return f
    if mn == 'LDA':
        def f(c, _):
            w8 = c.m; v = c.operand(md, w8); c.setnz(v, w8); c.A = (c.A & 0xFF00) | v if w8 else v
        return f
    if mn in ('LDX', 'LDY'):
        def f(c, _):
            w8 = c.x; v = c.operand(md, w8); c.setnz(v, w8)
            if mn == 'LDX': c.X = v
            else: c.Y = v
        return f
    if mn in ('STA', 'STX', 'STY', 'STZ'):
        def f(c, _):
            w8 = c.m if mn in ('STA', 'STZ') else c.x
            a = c.ea(md); v = {'STA': c.A, 'STX': c.X, 'STY': c.Y, 'STZ': 0}[mn]
            c.st(a, v, w8)
        return f
    if mn in ('ASL', 'LSR', 'ROL', 'ROR', 'INC', 'DEC', 'TSB', 'TRB'):
        def f(c, _):
            w8 = c.m; mask = 0xFF if w8 else 0xFFFF; sign = 0x80 if w8 else 0x8000
            if mode == 'A': v = c.A & mask; a = None
            else: a = c.ea(md); v = c.ld(a, w8)
            if mn == 'ASL': cy = 1 if v & sign else 0; r = (v << 1) & mask
            elif mn == 'LSR': cy = v & 1; r = v >> 1
            elif mn == 'ROL': cy = 1 if v & sign else 0; r = ((v << 1) | (c.P & 1)) & mask
            elif mn == 'ROR': cy = v & 1; r = (v >> 1) | (sign if c.P & 1 else 0)
            elif mn == 'INC': r = (v + 1) & mask; cy = None
            elif mn == 'DEC': r = (v - 1) & mask; cy = None
            elif mn == 'TSB':
                c.P = (c.P & ~2) | (2 if (c.A & mask & v) == 0 else 0); r = v | (c.A & mask); cy = -1
            else:
                c.P = (c.P & ~2) | (2 if (c.A & mask & v) == 0 else 0); r = v & ~(c.A & mask) & mask; cy = -1
            if cy is not None and cy >= 0: c.P = (c.P & ~1) | cy
            if cy != -1: c.setnz(r, w8)
            if a is None: c.A = (c.A & 0xFF00) | r if w8 else r
            else: c.st(a, r, w8)
        return f
    if mode == 'r':
        cond = {'BPL': lambda p: not p & 0x80, 'BMI': lambda p: p & 0x80, 'BVC': lambda p: not p & 0x40,
                'BVS': lambda p: p & 0x40, 'BCC': lambda p: not p & 1, 'BCS': lambda p: p & 1,
                'BNE': lambda p: not p & 2, 'BEQ': lambda p: p & 2, 'BRA': lambda p: True}[mn]
        def f(c, _):
            d = c.fetch()
            if cond(c.P): c.PC = (c.PC + (d - 256 if d > 127 else d)) & 0xFFFF
        return f
    def simple(fn):
        def f(c, _): fn(c)
        return f
    def setx(c, v, isx):
        w8 = c.x; v &= 0xFF if w8 else 0xFFFF; c.setnz(v, w8)
        if isx: c.X = v
        else: c.Y = v
    def seta(c, v):
        w8 = c.m
        if w8: v &= 0xFF; c.A = (c.A & 0xFF00) | v
        else: v &= 0xFFFF; c.A = v
        c.setnz(v, w8)
    T = {
        'INX': lambda c: setx(c, c.X + 1, True), 'DEX': lambda c: setx(c, c.X - 1, True),
        'INY': lambda c: setx(c, c.Y + 1, False), 'DEY': lambda c: setx(c, c.Y - 1, False),
        'TAX': lambda c: setx(c, c.A, True), 'TAY': lambda c: setx(c, c.A, False),
        'TXY': lambda c: setx(c, c.X, False), 'TYX': lambda c: setx(c, c.Y, True),
        'TSX': lambda c: setx(c, c.S, True),
        'TXA': lambda c: seta(c, c.X), 'TYA': lambda c: seta(c, c.Y),
        'TXS': lambda c: setattr(c, 'S', c.X),
        'TCS': lambda c: setattr(c, 'S', c.A), 'TSC': lambda c: (setattr(c, 'A', c.S), c.setnz(c.S, 0)),
        'TCD': lambda c: (setattr(c, 'D', c.A), c.setnz(c.A, 0)), 'TDC': lambda c: (setattr(c, 'A', c.D), c.setnz(c.D, 0)),
        'XBA': lambda c: (setattr(c, 'A', (c.A >> 8) | (c.A & 0xFF) << 8), c.setnz(c.A & 0xFF, 1)),
        'CLC': lambda c: setattr(c, 'P', c.P & ~1), 'SEC': lambda c: setattr(c, 'P', c.P | 1),
        'CLI': lambda c: setattr(c, 'P', c.P & ~4), 'SEI': lambda c: setattr(c, 'P', c.P | 4),
        'CLD': lambda c: setattr(c, 'P', c.P & ~8), 'SED': lambda c: setattr(c, 'P', c.P | 8),
        'CLV': lambda c: setattr(c, 'P', c.P & ~0x40), 'NOP': lambda c: None, 'WDM': lambda c: c.fetch(),
        'XCE': lambda c: None, 'WAI': lambda c: c.nmi(), 'STP': lambda c: None,
        'PHA': lambda c: c.push(c.A & 0xFF) if c.m else c.push16(c.A),
        'PHX': lambda c: c.push(c.X & 0xFF) if c.x else c.push16(c.X),
        'PHY': lambda c: c.push(c.Y & 0xFF) if c.x else c.push16(c.Y),
        'PLA': lambda c: seta(c, c.pull() if c.m else c.pull16()),
        'PLX': lambda c: setx(c, c.pull() if c.x else c.pull16(), True),
        'PLY': lambda c: setx(c, c.pull() if c.x else c.pull16(), False),
        'PHB': lambda c: c.push(c.DB), 'PLB': lambda c: (setattr(c, 'DB', c.pull()), c.setnz(c.DB, 1)),
        'PHK': lambda c: c.push(c.PB), 'PHD': lambda c: c.push16(c.D),
        'PLD': lambda c: (setattr(c, 'D', c.pull16()), c.setnz(c.D, 0)),
        'PHP': lambda c: c.push(c.P),
        'PLP': lambda c: plp(c, c.pull()),
        'RTS': lambda c: setattr(c, 'PC', (c.pull16() + 1) & 0xFFFF),
        'RTL': lambda c: rtl(c),
        'RTI': lambda c: rti(c),
        'REP': lambda c: plp(c, c.P & ~c.fetch()),
        'SEP': lambda c: plp(c, c.P | c.fetch()),
        'BRL': lambda c: brl(c),
        'PER': lambda c: per(c),
        'PEA': lambda c: c.push16(c.fetch16()),
        'PEI': lambda c: c.push16(c.r16((c.D + c.fetch()) & 0xFFFF)),
        'BRK': lambda c: None, 'COP': lambda c: None,
        'MVN': lambda c: mv(c, 1), 'MVP': lambda c: mv(c, -1),
    }
    if mn in T: return simple(T[mn])
    if mn == 'JMP':
        def f(c, _):
            if mode == 'a': c.PC = c.fetch16()
            elif mode == 'al': a = c.fetch24(); c.PC = a & 0xFFFF; c.PB = a >> 16
            elif mode == 'ai': c.PC = c.r16(c.fetch16())
            elif mode == 'axi': c.PC = c.r16(c.PB << 16 | ((c.fetch16() + c.X) & 0xFFFF))
            elif mode == 'ail': p = c.fetch16(); c.PC = c.r16(p); c.PB = c.rd(p + 2)
        return f
    if mn == 'JSR':
        def f(c, _):
            if mode == 'a': t = c.fetch16(); c.push16((c.PC - 1) & 0xFFFF); c.PC = t
            else: t = c.fetch16(); c.push16((c.PC - 1) & 0xFFFF); c.PC = c.r16(c.PB << 16 | ((t + c.X) & 0xFFFF))
        return f
    if mn == 'JSL':
        def f(c, _):
            t = c.fetch24(); c.push(c.PB); c.push16((c.PC - 1) & 0xFFFF); c.PC = t & 0xFFFF; c.PB = t >> 16
        return f
    if mn == 'JML':
        def f(c, _):
            if mode == 'al': t = c.fetch24(); c.PC = t & 0xFFFF; c.PB = t >> 16
            else: p = c.fetch16(); c.PC = c.r16(p); c.PB = c.rd(p + 2)
        return f
    raise ValueError(mn)

def plp(c, v):
    c.P = v & 0xFF
    if c.P & 0x10: c.X &= 0xFF; c.Y &= 0xFF
def rtl(c):
    c.PC = (c.pull16() + 1) & 0xFFFF; c.PB = c.pull()
def rti(c):
    plp(c, c.pull()); c.PC = c.pull16(); c.PB = c.pull()
def brl(c):
    d = c.fetch16(); c.PC = (c.PC + (d - 65536 if d > 32767 else d)) & 0xFFFF
def per(c):
    d = c.fetch16(); c.push16((c.PC + (d - 65536 if d > 32767 else d)) & 0xFFFF)
def mv(c, step):
    dst = c.fetch(); src = c.fetch(); c.DB = dst
    c.wr(dst << 16 | c.Y, c.rd(src << 16 | c.X))
    c.X = (c.X + step) & (0xFF if c.x else 0xFFFF); c.Y = (c.Y + step) & (0xFF if c.x else 0xFFFF)
    c.A = (c.A - 1) & 0xFFFF
    if c.A != 0xFFFF: c.PC = (c.PC - 3) & 0xFFFF

DISPATCH = [make(i) for i in range(256)]
