# SPDX-License-Identifier: GPL-2.0-or-later
"""Reads a WAD file.  Written from the published description of the format; no code of the game is used."""
import struct, hashlib
from collections import namedtuple

Vertex = namedtuple('Vertex', 'x y')
Line = namedtuple('Line', 'a b flags special tag right left')
Side = namedtuple('Side', 'xoff yoff upper lower middle sector')
Sector = namedtuple('Sector', 'floor ceil ftex ctex light special tag')
Thing = namedtuple('Thing', 'x y angle type flags')
Seg = namedtuple('Seg', 'a b angle line side offset')
Node = namedtuple('Node', 'x y dx dy rbox lbox right left')
BLOCKING, BLOCKMON, TWOSIDED, UPEG_TOP, UPEG_BOT, SECRET, BLOCKSOUND, NOMAP, ONMAP = (1 << i for i in range(9))

def name(b): return b.split(b'\0')[0].decode('ascii', 'replace').upper()

class Picture:
    """Columns of posts: w, h, offsets, and a dot list with None for clear dots (row by row)."""
    def __init__(self, w, h, left=0, top=0): self.w, self.h, self.left, self.top = w, h, left, top; self.dots = [None] * (w * h)
    def paste(self, p, ox, oy):
        for y in range(p.h):
            Y = y + oy
            if 0 <= Y < self.h:
                for x in range(p.w):
                    v = p.dots[y * p.w + x]
                    if v is not None and 0 <= x + ox < self.w: self.dots[Y * self.w + x + ox] = v

class Wad:
    def __init__(self, path):
        self.data = open(path, 'rb').read(); self.md5 = hashlib.md5(self.data).hexdigest()
        kind, n, at = struct.unpack_from('<4sii', self.data)
        if kind not in (b'IWAD', b'PWAD'): raise SystemExit('not a WAD file: ' + path)
        self.dir = [];
        for i in range(n):
            o, s, nm = struct.unpack_from('<ii8s', self.data, at + 16 * i)
            if o < 0 or s < 0 or o + s > len(self.data): raise SystemExit('damaged WAD directory')
            self.dir.append((name(nm), o, s))
        self.index = {d[0]: i for i, d in enumerate(self.dir)}
    def lump(self, n):
        i = self.index[n] if isinstance(n, str) else n; _, o, s = self.dir[i]; return self.data[o:o + s]
    def has(self, n): return n in self.index
    def maps(self): return [self.dir[i - 1][0] for i in range(1, len(self.dir)) if self.dir[i][0] == 'THINGS']
    def rows(self, i, fmt): return list(struct.iter_unpack(fmt, self.lump(i)))
    def level(self, m):
        i = self.index[m]; L = type('Map', (), {})(); L.name = m
        at = {self.dir[k][0]: k for k in range(i + 1, min(i + 11, len(self.dir)))}
        L.things = [Thing(*r) for r in self.rows(at['THINGS'], '<5h')]
        L.lines = [Line(*r) for r in self.rows(at['LINEDEFS'], '<7H')]
        L.sides = [Side(a, b, name(u), name(l), name(c), s) for a, b, u, l, c, s in self.rows(at['SIDEDEFS'], '<2h8s8s8sH')]
        L.verts = [Vertex(*r) for r in self.rows(at['VERTEXES'], '<2h')]
        L.sectors = [Sector(f, c, name(a), name(b), l, s, t) for f, c, a, b, l, s, t in self.rows(at['SECTORS'], '<2h8s8s3H')]
        L.segs = [Seg(*r) for r in self.rows(at['SEGS'], '<2HhHHh')]; L.ssectors = self.rows(at['SSECTORS'], '<2H')
        L.nodes = [Node(*r[:4], r[4:8], r[8:12], r[12], r[13]) for r in self.rows(at['NODES'], '<12h2H')]
        L.reject = self.lump(at['REJECT']); L.blockmap = self.lump(at['BLOCKMAP']); return L
    def palette(self): p = self.lump('PLAYPAL')[:768]; return [tuple(p[i * 3:i * 3 + 3]) for i in range(256)]
    def picture(self, n):
        d = self.lump(n); w, h, l, t = struct.unpack_from('<4h', d); p = Picture(w, h, l, t)
        for x in range(w):
            q, = struct.unpack_from('<i', d, 8 + 4 * x)
            while d[q] != 255:
                y, c = d[q], d[q + 1]
                for k in range(c):
                    if y + k < h: p.dots[(y + k) * w + x] = d[q + 3 + k]
                q += c + 4
        return p
    def textures(self):
        """name -> (w, h, [(x, y, patch name)])"""
        b = self.lump('PNAMES'); pn = [name(b[4 + 8 * i:12 + 8 * i]) for i in range(struct.unpack_from('<i', b)[0])]; T = {}
        for t in ('TEXTURE1', 'TEXTURE2'):
            if not self.has(t): continue
            d = self.lump(t)
            for o in struct.unpack_from('<%di' % struct.unpack_from('<i', d)[0], d, 4):
                nm, _, w, h, _, k = struct.unpack_from('<8sihhih', d, o); P = []
                for j in range(k): x, y, p, _, _ = struct.unpack_from('<5h', d, o + 22 + 10 * j); P.append((x, y, pn[p]))
                T.setdefault(name(nm), (w, h, P))
        return T
    def texture(self, n):
        if not hasattr(self, '_t'): self._t = self.textures()
        w, h, P = self._t[n.split('@')[0]]; o = Picture(w, h)
        for x, y, p in P: o.paste(self.picture(p), x, y)
        return o
    def flat(self, n): p = Picture(64, 64); p.dots = list(self.lump(n)); return p
    def sprites(self):
        a, b = self.index['S_START'], self.index['S_END']; return [d[0] for d in self.dir[a + 1:b]]
