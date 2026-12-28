"""택틱스 오우거 한글 ROM 빌더"""
import sys, re, json, hashlib
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import script as S
from lz import rom as ROM0, GLYPH_TABLE, GLYPH_COUNT, glyph
from dis65 import l2p, p2l
import kfont

WORK = Path(__file__).resolve().parents[1]
ROOT = WORK.parent
TOK = re.compile(r'\{([0-9A-F]{2})((?::[0-9A-F]{2})*)\}')

# ---------------- 문자 매핑 ----------------
ONEBYTE = {'「': 0xD4, '」': 0xD5, '『': 0xD6, '』': 0xD7, '/': 0xD9, '／': 0xD9, '　': 0x20, ' ': 0x20, 'ー': 0xC4}
for i in range(10):
    ONEBYTE[str(i)] = 0xC5 + i
    ONEBYTE[chr(0xFF10 + i)] = 0xC5 + i
TWOBYTE = {'.': 0x100, '．': 0x100, '。': 0x100, ',': 0x101, '，': 0x101, '、': 0x101, '・': 0x102, '·': 0x102, ':': 0x103, '：': 0x103,
           ';': 0x104, '?': 0x105, '？': 0x105, '!': 0x106, '！': 0x106, '_': 0x107, '%': 0x108, '％': 0x108,
           '—': 0x109, '~': 0x10A, '～': 0x10A, '〜': 0x10A, '※': 0x10B, '…': 0x10C, '∞': 0x10D, '♪': 0x10F,
           '♂': 0x110, '♀': 0x111, '♥': 0x113, '+': 0x114, '＋': 0x114, '-': 0x115, '－': 0x115, '±': 0x116,
           '×': 0x117, '÷': 0x118, '=': 0x119, '＝': 0x119, '(': 0x11B, '（': 0x11B, ')': 0x11C, '）': 0x11C}
for i in range(26):
    TWOBYTE[chr(65 + i)] = 0x127 + i
    TWOBYTE[chr(97 + i)] = 0x141 + i
    TWOBYTE[chr(0xFF21 + i)] = 0x127 + i
    TWOBYTE[chr(0xFF41 + i)] = 0x141 + i
SYMBOLS = set(TWOBYTE.values())   # 문장부호·영문: 중간색 없이 다시 넣는다
# 한글 코드 풀: 비어 있는 0x800~0xA7F, 확장 0xB80~0xFFF
POOL = list(range(0x800, 0xA80)) + list(range(0xB80, 0x1000))
import os
if os.environ.get('POOLTEST'): POOL = list(range(0x600, 0x700))

HIGH = WORK / 'data' / 'hicodes.json'


class Builder:
    def __init__(self):
        self.rom = bytearray(ROM0) + bytearray(b'\xFF' * (0x400000 - len(ROM0)))
        self.hangul = {}      # 글자 -> 코드
        # 번역문용 글자 번호도 버전이 바뀌어도 고정한다(에뮬레이터 상태 저장에 남은 글자가 바뀌지 않게)
        self.high = json.load(open(HIGH, encoding='utf-8')) if HIGH.exists() else {}
        self.free = 0x300000  # 확장 영역 할당 포인터

    def alloc(self, data, align_bank=False):
        n = len(data)
        if (self.free & 0x7FFF) + n > 0x8000:   # 뱅크 경계 넘지 않게
            self.free = (self.free | 0x7FFF) + 1
        off = self.free; self.rom[off:off + n] = data; self.free += n
        assert self.free <= 0x400000, '확장 영역 부족'
        return off

    def code_of(self, ch):
        if ch in TWOBYTE: return TWOBYTE[ch]
        if '가' <= ch <= '힣':
            if ch not in self.hangul:
                if ch not in self.high:
                    used = set(self.high.values())
                    self.high[ch] = next(c for c in POOL if c not in used)
                    json.dump(self.high, open(HIGH, 'w', encoding='utf-8'), ensure_ascii=False)
                self.hangul[ch] = self.high[ch]
            return self.hangul[ch]
        raise ValueError('사용할 수 없는 글자: %r' % ch)

    def reserve_low(self, chars):
        """세이브 데이터의 이름은 글자당 10비트(코드 0x3FF 이하)로 저장되므로
        유닛 이름에 쓰일 수 있는 음절은 0x160~0x3FF(번역문에서 쓰지 않는 한자 코드)에 배정"""
        used = set(TWOBYTE.values()) | {0x11E}
        # 코드 배정은 세이브에 저장되므로 버전이 바뀌어도 고정한다(data/lowcodes.json). 새 음절만 뒤에 덧붙인다
        fix = WORK / 'data' / 'lowcodes.json'
        self.hangul.update(json.load(open(fix, encoding='utf-8')))
        low = [c for c in range(0x160, 0x400) if c not in used and c not in self.hangul.values()]
        new = [ch for ch in sorted(chars) if ch not in self.hangul]
        for ch in new: self.hangul[ch] = low.pop(0)
        if new: json.dump(self.hangul, open(fix, 'w', encoding='utf-8'), ensure_ascii=False)

    def encode(self, text):
        out = bytearray(); i = 0
        while i < len(text):
            m = TOK.match(text, i)
            if m:
                c = int(m.group(1), 16)
                out.append(c)
                for a in m.group(2).split(':')[1:]: out.append(int(a, 16))
                i = m.end(); continue
            ch = text[i]; i += 1
            if ch == '\n': out.append(0x16); continue
            if ch in ONEBYTE: out.append(ONEBYTE[ch]); continue
            code = self.code_of(ch)
            out += bytes([code >> 8, code & 0xFF])
        return bytes(out)

    @staticmethod
    def lz_literal(data):
        """모든 바이트를 리터럴로 (플래그 0xFF + 8바이트)"""
        out = bytearray()
        for k in range(0, len(data), 8):
            blk = data[k:k + 8]
            out.append((0xFF00 >> len(blk)) & 0xFF if len(blk) < 8 else 0xFF)
            out += blk
        return bytes(out)

    # ---------------- 대사 ----------------
    def put_texts(self, texts):
        """texts: {index: 한국어 문자열}. 지정 안 된 항목은 원본 유지."""
        cache = {}
        for i, t in texts.items():
            orig = S.text_bytes(i)
            trail = len(orig) - len(orig.rstrip(b'\x16'))  # 원문 끝 줄바꿈 수 유지
            trail = max(0, trail - max(0, t.rstrip('\n').count('\n') - orig.rstrip(b'\x16\x00').count(b'\x16')))   # 번역이 늘어난 만큼 줄인다(빈 쪽 방지)
            if 1470 <= i < 1830: trail = min(trail, -(t.rstrip('\n').count('\n') + 1) % 6)      # 리포트는 6줄 쪽: 끝 줄바꿈이 새 쪽을 만들지 않게
            if 5575 <= i < 5607: trail = 0      # 힌트는 끝 줄바꿈이 빈 쪽을 만든다
            body = self.encode(t.rstrip('\n')) + b'\x16' * trail
            if orig.endswith(b'\x00') or True:
                pass
            data = body + b'\x00' if orig[-1:] == b'\x00' else body
            if data not in cache:
                blob = len(data).to_bytes(2, 'little') + self.lz_literal(data)
                cache[data] = p2l(self.alloc(blob)) | 0x800000
            a = cache[data]; t3 = S.TBL_TEXT + i * 3
            self.rom[t3:t3 + 3] = bytes([a & 0xFF, (a >> 8) & 0xFF, a >> 16])

    # ---------------- 사전 단어 (뱅크 $8C, 16비트 포인터) ----------------
    def put_dict(self, words):
        """words: {index: 한국어}. 지정 안 된 항목은 원문 바이트 유지."""
        regions = [[0x60031, 0x640C7], [0x65463, 0x68000]]
        for r in regions: self.rom[r[0]:r[1]] = b'\xFF' * (r[1] - r[0])
        cache = {}
        for i in range(S.N_DICT):
            data = (self.encode(words[i]) if i in words else S.dict_bytes(i)) + b'\x00'
            if data not in cache:
                for r in regions:
                    if r[1] - r[0] >= len(data):
                        off = r[0]; r[0] += len(data); break
                else:
                    raise RuntimeError('사전 뱅크 공간 부족 (%d번)' % i)
                self.rom[off:off + len(data)] = data
                cache[data] = 0x8000 + (off - 0x60000)
            p = cache[data]; t = S.DICT_TBL + i * 2
            self.rom[t:t + 2] = p.to_bytes(2, 'little')
        return sum(r[1] - r[0] for r in regions)

    # ---------------- 글리프 ----------------
    def put_glyphs(self):
        n = 0x1000 - 0x100
        table = bytearray(n * 3)
        table[:GLYPH_COUNT * 3] = self.rom[GLYPH_TABLE:GLYPH_TABLE + GLYPH_COUNT * 3]
        blank = None
        for ch, code in sorted({(h, c) for h, c in self.high.items()} | set(self.hangul.items())):
            g = kfont.to2bpp(kfont.bitmap(ch))
            a = p2l(self.alloc(self.lz_literal(g))) | 0x800000
            k = (code - 0x100) * 3; table[k:k + 3] = bytes([a & 0xFF, (a >> 8) & 0xFF, a >> 16])
        for code in sorted(SYMBOLS):
            a = p2l(self.alloc(self.lz_literal(kfont.crisp(glyph(code - 0x100)[0])))) | 0x800000
            k = (code - 0x100) * 3; table[k:k + 3] = bytes([a & 0xFF, (a >> 8) & 0xFF, a >> 16])
        # 빈 칸은 첫 글리프(마침표) 대신 공백 글리프로
        sp = p2l(self.alloc(self.lz_literal(bytes(32)))) | 0x800000
        for idx in range(n):
            if idx >= GLYPH_COUNT and table[idx * 3:idx * 3 + 3] == b'\0\0\0':
                table[idx * 3:idx * 3 + 3] = bytes([sp & 0xFF, (sp >> 8) & 0xFF, sp >> 16])
        ta = p2l(self.alloc(bytes(table))) | 0x800000
        # 81:C87F LDA $A3C1B5,x / 81:C886 LDA $A3C1B7,x
        for pc, add in ((0x81C87F, 0), (0x81C886, 2)):
            o = l2p(pc); assert self.rom[o] == 0xBF
            v = ta + add; self.rom[o + 1:o + 4] = bytes([v & 0xFF, (v >> 8) & 0xFF, v >> 16])

    def finish(self, path):
        r = self.rom
        # 헤더 체크섬
        r[0x7FDC:0x7FE0] = b'\xFF\xFF\x00\x00'
        s = sum(r) & 0xFFFF
        r[0x7FDC:0x7FDE] = (s ^ 0xFFFF).to_bytes(2, 'little'); r[0x7FDE:0x7FE0] = s.to_bytes(2, 'little')
        Path(path).write_bytes(r)
        return hashlib.sha1(r).hexdigest()


if __name__ == '__main__':
    b = Builder()
    test = {1402: '「튜토리얼 모드에 오신 것을\n　환영합니다. 전투의 규칙과\n　기본 조작을 설명하지요.'}
    b.put_texts(test)
    words = {0xDA: '아이언사이드'}
    for i, l in enumerate(open(WORK / 'data' / 'dict_ja.txt', encoding='utf-8').read().split('\n')):
        if l.split(':', 1)[1] == 'ナイト': words[i] = '나이트'
    print('dict free', b.put_dict(words))
    b.put_glyphs()
    print(len(b.hangul), b.finish(WORK / 'out' / 'test.sfc'))
