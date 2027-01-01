# SPDX-License-Identifier: GPL-2.0-or-later
"""The chip's library (engine/sector.c) from Python, and what a program must write into it: the Python form of milestone 15's encode.js.  Works from level.json and chr.bin alone."""
import ctypes, json, math, os, numpy as np
from . import sim
class Chip:
    def __init__(s, chr_):
        e = s.e = sim.lib('sector'); s.mem = ctypes.create_string_buffer(bytes(chr_), 1 << 19); e.sector_reset(s.mem, 1 << 19)
        e.sector_read.restype = ctypes.c_uint8
    def w(s, a, v): s.e.sector_write(a, int(v) & 255)
    def at(s, t, i): s.w(0x12, t); s.w(0x13, i); s.w(0x14, i >> 8)
    def bytes(s, t, i, v):
        s.at(t, i)
        for b in v: s.w(0x16, b)
    def word16(s, v): s.w(0x15, v); s.w(0x16, v >> 8)
    def word18(s, v): v = (v & 0x3FFFF) << 6; s.w(0x15, v); s.w(0x15, v >> 8); s.w(0x16, v >> 16)
    def picture(s):
        c = np.zeros(53248, np.uint8); s.e.sector_picture(c.ctypes.data_as(ctypes.c_void_p), None); return c.reshape(208, 256)
class Level(Chip):
    """a converted level with everything a program keeps in the chip"""
    def __init__(s, folder):
        super().__init__(open(os.path.join(folder, 'chr.bin'), 'rb').read()); J = s.J = json.load(open(os.path.join(folder, 'level.json')))
        s.at(3, 0); [s.word16(v << 7) for v in J['shades']]
        s.at(4, 0); [s.w(0x16 if k == 3 else 0x15, c << 4 | l << 2 | d) for q in J['pairs'] for k, (c, d, l) in enumerate(q)]
        s.at(2, 256); [s.word16(v << 7) for v in J['colours']]
        for k in (0, 1): s.bytes(5, 2048 + (6 + k) * 256, bytes.fromhex(J['sky']['texels'][k])); s.material(14 + k, J['sky']['material'][k])
        s.light = np.array([list(bytes.fromhex(r)) for r in J['light']], np.uint8); s.h = [int(h['value'] * 2) for h in J['heights']]; s.moves = [h['mover'] is not None for h in J['heights']]; s.now = {}; s.first = True; s.fig = [(0, 0, 255 << 8, 0)] * 12
    def material(s, p, m): s.at(2, p * 4); [s.word16(v << 7) for v in m]
    def load(s, sector):
        """textures of a sector into their places; returns how many had to change"""
        n = 0
        for p, t in s.J['load'][str(sector)].items():
            p = int(p); q = s.J['textures'][t]
            if s.now.get(p) == t: continue
            s.now[p] = t; n += 1; s.bytes(5, p * 64 if p < 8 else 2048 + (p & 7) * 256, bytes.fromhex(q['texels'])); s.material(p, q['material'])
        return n
    def camera(s, X, Z, y, a, y0=104):
        """X, Z in 1/256 m, y in 1/128 m, a in radians"""
        half = lambda v: int((v * 64 + (80 if v >= 0 else -80)) / 160); sn, cs = round(math.sin(a) * 16384), round(math.cos(a) * 16384); sx, sz = half(cs), half(-sn); dx = -sn * 64 - sx * 128 + (sx >> 1); dz = -cs * 64 - sz * 128 + (sz >> 1)
        s.cam = dict(x=int(X), z=int(Z), y=int(y), sn=sn, cs=cs, sx=sx, sz=sz, dx=dx, dz=dz, y0=y0, yaw=round(-a / (2 * math.pi) * 1024) & 1023, ox=(int(X) + (-sn * 13 >> 6) >> 8) - 16, oz=(int(Z) + (-cs * 13 >> 6) >> 8) - 16); return s.cam
    def lines(s, c, high, flash=0): dx, dz = c['dx'] & 0x7FFFFF, c['dz'] & 0x7FFFFF; return [c['x'] & 16383, c['z'] & 16383, c['y'] & 8191, c['y0'] & 1023, dx & 0x3FFFF, dz & 0x3FFFF, dz >> 18 << 5 | dx >> 18, c['sx'] & 32767, c['sz'] & 32767, (c['oz'] & 63) << 12 | (c['ox'] & 63) << 6 | 1, 21 << 10 | c['yaw'], (flash & 63) << 9, high << 4]
    def finder(s, c, small=0): return [c['y0'] & 1023, small, 0, 0, 0, 0] + [c['x'], c['z'], c['y'] * 32, c['sn'], c['cs'], c['sx'], c['sz'], c['dx'] >> 5, c['dz'] >> 5]
    def window(s, c):
        h, w = s.light.shape; x, z = np.arange(c['ox'], c['ox'] + 32), np.arange(c['oz'], c['oz'] + 32); g = s.light[np.clip(z, 0, h - 1)[:, None], np.clip(x, 0, w - 1)[None]]; G = np.zeros((32, 32), np.uint8); G[(z & 31)[:, None], (x & 31)[None]] = g; s.bytes(1, 0, G.ravel())
    def send(s, line, find, high=0):
        s.at(0, 0); H = s.h + [0] * (64 - len(s.h)); M = s.moves + [False] * 64
        for f in s.fig: [s.word18(v) for v in f]
        for v in [0] * 16 + s.lines(line, high) + [0] * 3 + s.finder(find) + [0]: s.word18(v)
        for i in range(32): k = i + 32 * high; s.word18(H[k] * 32 + M[k])
        s.w(0x17, 0)
    def still(s):
        """the picture of the camera that was set, as if it had stood there for a while"""
        c = s.cam; s.window(c)
        if s.first: s.send(c, c, 1); s.w(0x10, 1); s.picture(); s.first = False
        for _ in range(3): s.send(c, c); o = s.picture()
        return o
    def colours(s, o): P = np.array([[15] + p for p in s.J['palettes']] + [[15] + list(p) for p in s.J['sprite_palettes']]); return P[o >> 2, o & 3]
