"""헤드리스 snes9x libretro 래퍼 (창 없이 백그라운드 실행)."""
import ctypes as C
from pathlib import Path
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
ROM_ORIG = HERE.parents[1] / 'Tactics Ogre - Let Us Cling Together (Japan) (Rev 2).sfc'

class Info(C.Structure):
    _fields_ = [('path', C.c_char_p), ('data', C.c_void_p), ('size', C.c_size_t), ('meta', C.c_char_p)]
class Var(C.Structure):
    _fields_ = [('key', C.c_char_p), ('value', C.c_char_p)]
ENV = C.CFUNCTYPE(C.c_bool, C.c_uint, C.c_void_p)
VIDEO = C.CFUNCTYPE(None, C.c_void_p, C.c_uint, C.c_uint, C.c_size_t)
AUDIO = C.CFUNCTYPE(None, C.c_int16, C.c_int16)
BATCH = C.CFUNCTYPE(C.c_size_t, C.c_void_p, C.c_size_t)
POLL = C.CFUNCTYPE(None)
INPUT = C.CFUNCTYPE(C.c_int16, C.c_uint, C.c_uint, C.c_uint, C.c_uint)
BTN = {'b': 0, 'y': 1, 'select': 2, 'start': 3, 'up': 4, 'down': 5, 'left': 6, 'right': 7,
       'a': 8, 'x': 9, 'l': 10, 'r': 11}

class Emu:
    def __init__(self, rom=ROM_ORIG, sysdir=None):
        self.core = core = C.CDLL(str(HERE / 'libretro' / 'snes9x_libretro.dll'))
        self.vars = {}
        self.dirs = C.create_string_buffer(str(sysdir or (HERE.parent / 'out')).encode())
        self.pixfmt = 0
        self.last = None
        self.pressed = set()
        self.frame = 0

        @ENV
        def env(cmd, data):
            if cmd in (9, 30, 31):
                C.cast(data, C.POINTER(C.c_char_p))[0] = C.cast(self.dirs, C.c_char_p); return True
            if cmd == 10:
                self.pixfmt = C.cast(data, C.POINTER(C.c_int))[0]; return self.pixfmt in (0, 1, 2)
            if cmd == 15:
                v = C.cast(data, C.POINTER(Var)).contents; v.value = self.vars.get(v.key); return bool(v.value)
            if cmd == 16:
                vv = C.cast(data, C.POINTER(Var)); i = 0
                while vv[i].key:
                    self.vars[vv[i].key] = vv[i].value.split(b'; ')[-1].split(b'|')[0]; i += 1
                return True
            if cmd in (17, 3):
                C.cast(data, C.POINTER(C.c_bool))[0] = False; return True
            if cmd in (18, 37):
                return True
            return False

        @VIDEO
        def video(data, w, h, pitch):
            if data and data != C.c_void_p(-1).value:
                self.last = (C.string_at(data, pitch * h), w, h, pitch, self.pixfmt)

        @INPUT
        def inp(port, device, index, ident):
            return int(port == 0 and ident in self.pressed)
        self._cb = [env, video, AUDIO(lambda a, b: None), BATCH(lambda d, n: n), POLL(lambda: None), inp]
        for name, fn in zip(['environment', 'video_refresh', 'audio_sample', 'audio_sample_batch',
                             'input_poll', 'input_state'], self._cb):
            getattr(core, 'retro_set_' + name)(fn)
        core.retro_init()
        core.retro_load_game.argtypes = [C.POINTER(Info)]; core.retro_load_game.restype = C.c_bool
        data = Path(rom).read_bytes() if not isinstance(rom, (bytes, bytearray)) else bytes(rom)
        self._rombuf = C.create_string_buffer(data)
        self._info = Info(b'game.sfc', C.cast(self._rombuf, C.c_void_p), len(data), None)
        assert core.retro_load_game(C.byref(self._info))
        core.retro_get_memory_size.argtypes = [C.c_uint]; core.retro_get_memory_size.restype = C.c_size_t
        core.retro_get_memory_data.argtypes = [C.c_uint]; core.retro_get_memory_data.restype = C.c_void_p
        core.retro_serialize_size.restype = C.c_size_t
        core.retro_serialize.argtypes = [C.c_void_p, C.c_size_t]; core.retro_serialize.restype = C.c_bool
        core.retro_unserialize.argtypes = [C.c_void_p, C.c_size_t]; core.retro_unserialize.restype = C.c_bool

    def mem(self, kind):
        size = self.core.retro_get_memory_size(kind); ptr = self.core.retro_get_memory_data(kind)
        return (C.c_ubyte * size).from_address(ptr)
    @property
    def wram(self): return self.mem(2)
    @property
    def vram(self): return self.mem(3)
    @property
    def sram(self): return self.mem(0)

    def run(self, n=1, keys=()):
        self.pressed = {BTN[k] for k in keys}
        for _ in range(n):
            self.core.retro_run(); self.frame += 1
        self.pressed = set()

    def press(self, key, hold=4, after=20):
        self.run(hold, key.split('+')); self.run(after)

    def save(self):
        n = self.core.retro_serialize_size(); b = C.create_string_buffer(n)
        assert self.core.retro_serialize(b, n); return b.raw
    def load(self, data):
        b = C.create_string_buffer(data, len(data)); assert self.core.retro_unserialize(b, len(data))

    def image(self):
        raw, w, h, pitch, fmt = self.last
        bpp = 4 if fmt == 1 else 2
        a = np.frombuffer(raw, dtype=np.uint32 if bpp == 4 else np.uint16).reshape(h, pitch // bpp)[:, :w].astype(np.uint32)
        if fmt == 1:
            r, g, b = (a >> 16) & 255, (a >> 8) & 255, a & 255
        elif fmt == 2:
            r, g, b = ((a >> 11) & 31) * 255 // 31, ((a >> 5) & 63) * 255 // 63, (a & 31) * 255 // 31
        else:
            r, g, b = ((a >> 10) & 31) * 255 // 31, ((a >> 5) & 31) * 255 // 31, (a & 31) * 255 // 31
        return Image.fromarray(np.dstack([r, g, b]).astype(np.uint8))

    def shot(self, path, scale=2):
        im = self.image(); im.resize((im.width * scale, im.height * scale), Image.NEAREST).save(path)
        return path

    def close(self):
        self.core.retro_unload_game(); self.core.retro_deinit()
