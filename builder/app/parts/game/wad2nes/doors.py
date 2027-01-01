# SPDX-License-Identifier: GPL-2.0-or-later
"""Doors that can be told from walls: the strips beside a key door shine in the colour of the key, in dark rooms too, and the doors' own pictures get more contrast.
Whole numbers only, so every processor gives the same bytes."""
import numpy as np
from . import colour as C
KEY = {26: 'BLU', 32: 'BLU', 27: 'YEL', 34: 'YEL', 28: 'RED', 33: 'RED'}
GLOW = {'BLU': (13, 0x02), 'YEL': (14, 0x27), 'RED': (15, 0x16)}               # ramps 13 to 15 of the chip do not depend on the light; the colours are in the palettes of every map
LEVELS = -12, -3, 1, 7                                                          # of the four values of a door; before they lay only 7 to 10 levels apart
def strips(L):
    """key doors without a strip in their colour nearby: the short walls beside them (at most 16 units) become one.  In Doom's first episode that is one door of E1M7.  Doors marked as secret stay as they are"""
    V = L.verts; near = lambda l, P: any((V[k].x - x) ** 2 + (V[k].y - y) ** 2 <= 1600 for k in (l.a, l.b) for x, y in P); doors = {}
    for l in L.lines:
        if l.special in KEY and l.left != 65535: doors.setdefault(L.sides[l.left].sector, []).append(l)
    for sec, D in doors.items():
        P = [(V[k].x, V[k].y) for l in D for k in (l.a, l.b)]; c = KEY[D[0].special]; N = [l for l in L.lines if near(l, P)]
        if any(l.flags & 32 for l in D) or any(L.sides[s].middle.startswith('DOOR' + k) for l in N for s in (l.right, l.left) if s != 65535 for k in GLOW): continue
        for l in N:
            if l.left == 65535 and (V[l.a].x - V[l.b].x) ** 2 + (V[l.a].y - V[l.b].y) ** 2 <= 256 and L.sides[l.right].middle != 'DOORTRAK': L.sides[l.right] = with_(L.sides[l.right], 'DOOR' + c)
    return L
def with_(s, n):
    if hasattr(s, '_replace'): return s._replace(middle=n)
    s.middle = n; return s
def art(B, n):
    """the picture of a door as 32 x 32 values 0 to 3: lightness of the WAD's dots, a little sharper, cut at an eighth, the half and seven eighths of its dots"""
    p = B.wad.texture(n); lum = [299 * r + 587 * g + 114 * b for r, g, b in B.wad.palette()]; a = np.array([0 if d is None else lum[d] for d in p.dots], np.int64).reshape(p.h, p.w); a = np.tile(a, (1, -(-128 // p.w)))[:, :128]; h = min(p.h, 128)
    q = np.zeros((128, 128), np.int64); q[128 - h:] = a[-h:]                    # a door hangs from its lower edge
    if h < 128: q[:128 - h] = a[-(128 - h):] if 128 - h <= p.h else 0
    s = q.reshape(32, 4, 32, 4).sum((1, 3)); e = np.pad(s, 2, mode='edge'); v = 225 * s - 4 * sum(e[2 + i:34 + i, 2 + j:34 + j] for i in range(-2, 3) for j in range(-2, 3)); t = np.sort(v.ravel())
    return sum((v >= t[1024 * k // 100]).astype(np.uint8) for k in (12, 50, 88))
def seldom(B, n, taken=()):
    """the n pairs of the shade table that this map needs least: 60 views, those with figures and weapons, and all colours of figures.  taken: pairs that shine already.  -> their numbers"""
    from . import build
    u, s = B.u, B.R.shade; use = np.bincount(np.concatenate(B.scenes).ravel(), minlength=512)[:512].astype(np.int64)
    for v in build.places(B, 60, seed=5): u.camera(*v); u.frame(); use += np.bincount(u.shade[:208 * 256], minlength=512)[:512]
    use[np.unique(B.cols) & 511] += 400; use[384:] = 0; count = np.bincount((s & 63).astype(int), use, minlength=64); free = []
    for q in np.argsort(count, kind='stable'):                                  # every ramp keeps another one
        q = int(q)
        if q not in taken and all(any(int(s[w]) & 63 not in free + [q] for w in range(r * 32, r * 32 + 32)) for r in range(12)): free.append(q)
        if len(free) == n: break
    B.log.append('pairs for the shining strips %s, met %s times in %d dots' % (free, [int(count[q]) for q in free], use.sum())); return free
def clear(s, free):
    """the shades that used these pairs take the look of the nearest one of their ramp"""
    for v in range(384):
        if int(s[v]) & 63 in free: r = v & ~31; s[v] = s[min((w for w in range(r, r + 32) if int(s[w]) & 63 not in free), key=lambda w: (abs(w - v), w))]
def shine(B, q, ramp, c):
    """pair q and a ramp that does not depend on the light show colour c, in palettes without it the nearest one"""
    own = next(p for p, l in enumerate(B.pals) if c in l)
    for p, l in enumerate(B.pals): L = [C.BLACK] + list(l); b = L.index(c) if p == own else int(((C.NLAB[L] - C.NLAB[c]) ** 2).sum(1).argmin()); B.R.pair[q, p] = 0 if p == own else 12, b, b
    B.R.shade[ramp * 32:ramp * 32 + 32] = q
def paint(B):
    """after build.revised: the pictures, then the strips; only colours that the map has take a pair of the table"""
    u = B.u
    for i, n in enumerate(B.names):
        if n and n.startswith(('BIGDOOR', 'DOOR1', 'DOOR3')):
            v = art(B, n); r = np.bincount(u.mat[i * 4:i * 4 + 4] >> 8, np.bincount(B.tex[i].ravel(), minlength=4)).argmax(); u.tex[i * 4096:i * 4096 + 1024] = v.ravel(); u.mat[i * 4:i * 4 + 4] = [int(r) << 8 | 128 + k for k in LEVELS]; B.tex[i] = v
    want = {n[4:7]: i for i, n in enumerate(B.names) if n and n[:4] == 'DOOR' and n[4:7] in GLOW}
    if not want: return B
    s = B.R.shade; free = seldom(B, len(want))
    clear(s, free)
    for (k, i), q in zip(sorted(want.items()), free): shine(B, q, *GLOW[k]); u.mat[i * 4 + 1:i * 4 + 4] = GLOW[k][0] << 8 | 132
    B.R.load(u); return B
