# SPDX-License-Identifier: GPL-2.0-or-later
"""Desktop side: the exact model of the chip (engine/unit.c) and the unlimited reference (engine/ref.c) as shared libraries."""
import ctypes, math, os, subprocess, numpy as np
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine')
NH = 64                # heights; more only for the study of levels the chip cannot hold (wad2nes/inspect.py)
def lib(n):
    s = os.path.join(HERE, n + '.c'); o = os.path.join(os.environ.get('W2N_TMP', '/tmp'), 'w2n_%s%s.so' % (n, '' if NH == 64 else NH))
    if not os.path.exists(o) or os.path.getmtime(o) < max(os.path.getmtime(os.path.join(HERE, f)) for f in ('unit.c', n + '.c')): subprocess.check_call(['gcc', '-O3', '-march=native', '-shared', '-fPIC', *(['-fvisibility=hidden'] if n == 'unit' else []), '-w', '-DNH=%d' % NH, '-o', o, s, '-lm'])
    return ctypes.CDLL(o)
class Unit:
    N = dict(NN=0, EX=1, EZ=2, EY=3, Y0=4, FX=5, FZ=6, RX=7, RZ=8, YAW=9, ROOF=10, SKYH=11, FOG0=12, FLASH=14, ANIM=15, PULSE=16, CAP=17, GUARD=18, LIGHT=19, FOG=20, TEXON=21, TB=22, NF=23, SMALL=25, LAMP=26, HOLE=27, WINDOW=28, FARL=29, OX=30, OZ=31, VISN=32, LOST=33, DROP=34, VISITED=35, CLOCKS=36, OPEN=37, DEEP=38, LINE=39, MISSING=40, MOST=41, PLOST=42, PLINE=43, LATE=44, FETCH=46, JIT=52, FGATE=53, FSH=54)
    def __init__(s):
        e = s.e = lib('unit'); e.ptr.restype = ctypes.c_void_p; e.init()
        def at(n, t, k): return np.ctypeslib.as_array(ctypes.cast(e.ptr(n), ctypes.POINTER(t)), (k,))
        i32, u8, u16, i16 = ctypes.c_int32, ctypes.c_uint8, ctypes.c_uint16, ctypes.c_int16
        s.node = at(0, i32, 4096 * 24); s.runs = at(3, i32, 64); s.H = at(4, i32, NH); s.dyn = at(5, u8, NH); s.grid = at(6, u8, 4096); s.tex = at(7, u8, 256 * 4096); s.flow = at(8, u8, 256); s.mat = at(9, u16, 1024)
        s.shade = at(10, u16, 61440); s.cols = at(11, u16, 256); s.id = at(12, i16, 61440); s.kind = at(14, u8, 61440); s.out = at(15, u8, 61440); s.shtab = at(16, u16, 512); s.pair = at(17, u8, 64 * 12); s.pal = at(18, u8, 13); s.texel = at(19, u8, 512 * 1024); s.clk = at(20, i32, 240); s.P = at(21, i32, 64); s.spal = at(29, u8, 12); s.oam = at(30, u8, 512); s.mark = at(31, u8, 4096); s.vis = at(1, i32, 512 * 27).reshape(512, 27); s.own = at(33, i16, 61440)
        P = s.P; P[s.N['CAP']] = 128; P[s.N['TB']] = 5
        for k in ('GUARD', 'LIGHT', 'FOG', 'TEXON', 'WINDOW'): P[s.N[k]] = 1
        P[48] = 28672; P[s.N['SKYH']] = -1; P[s.N['JIT']] = 1; P[s.N['FGATE']] = 99; P[s.N['FARL']] = 21
    def set(s, **k):
        for a, b in k.items(): s.P[s.N[a]] = b
    def get(s, k): return int(s.P[s.N[k]])
    def heights(s, v, dyn): s.H[:] = 30000; s.H[:len(v)] = [int(round(x * 2)) for x in v]; s.dyn[:] = 0; s.dyn[:len(dyn)] = [1 if d else 0 for d in dyn]
    def camera(s, x, z, y, yaw, pitch=0):          # x, z in 1/256 m, y in 1/128 m; yaw 0 looks towards -z, counterclockwise
        a = round(math.sin(yaw) * 16384); k = round(math.cos(yaw) * 16384); s.set(EX=int(x), EZ=int(z), EY=int(y), Y0=104 + pitch, FX=-a, FZ=-k, RX=k, RZ=-a, YAW=round(-yaw / (2 * math.pi) * 1024) & 1023)
    def frame(s):
        s.e.front(); s.window(); s.set(MISSING=0, MOST=0, LINE=0, PLOST=0, PLINE=0, LATE=0)
        for y in range(208): s.e.line(y)
        return {k: s.get(k) for k in 'VISN LOST DROP FETCH CLOCKS LINE LATE MISSING'.split()}
    light = None
    def window(s):
        """the 32 x 32 squares of light the program keeps in the chip"""
        ox, oz = s.get('OX'), s.get('OZ'); L = s.light; h, w = L.shape; x = np.arange(ox, ox + 32); z = np.arange(oz, oz + 32); g = L[np.clip(z, 0, h - 1)[:, None], np.clip(x, 0, w - 1)[None]]; G = np.zeros((32, 32), np.uint8); G[(z & 31)[:, None], (x & 31)[None]] = g; s.grid[:1024] = G.ravel()
    def picture(s): s.e.pixels(); return s.out[:208 * 256].reshape(208, 256).copy()
