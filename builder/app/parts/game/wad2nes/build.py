# SPDX-License-Identifier: GPL-2.0-or-later
"""One map, converted: walls, heights, light, textures, colours."""
import copy, math, numpy as np
from . import wad as W, level as V, colour as C, art as A, doors, switches, lines
SCALE = 64
class Built: pass
def octant(dx, dz): return round(math.atan2(-dz, dx) / (math.pi / 4)) % 8
def numbers(a, b, xoff):
    """texture numbers of a wall whose first corner is a (1/256 m): along x or z, stretch, offset"""
    dx, dz = b[0] - a[0], b[1] - a[1]; vert = abs(dz) > abs(dx); sec = min(2 * round(128 * math.hypot(dx, dz) / abs(dz if vert else dx)), 382); sec = lines.factor(sec); o = octant(dx, dz)
    neg = (0x0E if vert else 0x38) >> o & 1; u = int((a[1] if vert else a[0]) * sec) >> 8; u = ~u if neg else u; off = round((xoff * 4 - u) / 16) & 63; return int(vert), sec, off, o
def level_light(l): 
    s = 1 - min(31, (15 - (min(255, l) >> 4)) * 4) / 32; return max(1, A.FULL - 14 * (1 - s ** (1 / 3)))
def convert(wad, m, note=print, gain=1.12):
    B = Built(); L = B.map = switches.split(doors.strips(wad.level(m))); B.wad = wad; B.names = [None]; B.log = []
    def tex(n):
        if n == 'F_SKY1': return V.SKY
        if n == '-': return 0
        if n not in B.names: B.names.append(n)
        return B.names.index(n)
    ws, H, ff, fc, B.movers = V.walls(L, tex, B.log.append); ws, joined = V.join(L, ws, lambda w: 128, lambda w: (w.F, w.B, w.lt, w.ut, w.peg, w.solid, w.mid))
    t = V.best(ws); B.eased = []
    while len(t[0]) > V.PLACES and len(B.eased) < 40:                                                     # too many walls: some corners go
        ws, far = V.ease(ws, max(1, len(t[0]) - V.PLACES)); B.eased += far; t = V.best(ws)
        if not far: break
    B.nodes, B.cuts = t; B.ff, B.fc = V.twins(B.nodes, H, ff, fc, L.sectors); n = len(H.v); B.hsets = None; J = copy.deepcopy(H); t = V.fit(B.nodes, J, B.ff, B.fc, L.sectors, B.movers)
    if len(J.v) <= V.ROOM and sum(q is not None for q in J.mover) <= 32: H = J; B.ff, B.fc, B.shifted = t
    else:                                                                                                  # too many to join: numbers that change their meaning from area to area (level.regions, after the walk through the level)
        B.shifted = []; B.hsets = (); H.v.insert(V.OPEN, 0); H.mover.insert(V.OPEN, None); B.ff, B.fc = ({s: i + (i >= V.OPEN) for s, i in q.items()} for q in (B.ff, B.fc))
    B.H = H; B.walls = ws
    B.fnum = {n: tex(n) for s in L.sectors for n in (s.ftex, s.ctex)}
    X = [v.x for v in L.verts]; Y = [v.y for v in L.verts]; B.x0 = min(X) // 64 * 64; B.y0 = -(-max(Y) // 64) * 64; B.w = -(-(max(X) - B.x0) // 64); B.h = -(-(B.y0 - min(Y)) // 64)
    B.light = light(B); B.report = dict(lines=len(L.lines), walls=len(ws), joined=joined, nodes=len(B.nodes), cuts=B.cuts, corners_less=B.eased, deep=V.deep(B.nodes), heights=n, numbers=min(len(H.v), 63), moving=sum(1 for q in H.mover if q)); return B
def eng(B, p): return ((p[0] - B.x0) * 4, (B.y0 - p[1]) * 4)
def sector_at(B, x, y):
    if not hasattr(B, 'lineidx'): L = B.map; B.lineidx = np.array([(L.verts[l.a].x, L.verts[l.a].y, L.verts[l.b].x, L.verts[l.b].y, L.sides[l.right].sector, L.sides[l.left].sector if l.left != 65535 else -1) for l in L.lines], float)
    q = B.lineidx; ax, ay, bx, by = q[:, 0], q[:, 1], q[:, 2], q[:, 3]; hit = (ay > y) != (by > y)
    if not hit.any(): return -1
    with np.errstate(all='ignore'): t = ax + (y - ay) / (by - ay) * (bx - ax)
    k = np.where(hit & (t > x))[0]
    if not len(k): return -1
    i = k[t[k].argmin()]; return int(q[i, 4] if by[i] < ay[i] else q[i, 5])       # going up: the left side is on the left
def light(B, n=4):
    L = B.map; g = np.full((B.h, B.w), np.nan); st = (np.arange(n) + .5) * 64 / n; B.cell = {}
    for j in range(B.h):
        for i in range(B.w):
            v = [sector_at(B, B.x0 + i * 64 + a, B.y0 - j * 64 - b) for a in st for b in st]; v = [s for s in v if s >= 0]
            if v: g[j, i] = np.median([level_light(L.sectors[s].light) for s in v]); B.cell[(j, i)] = max(set(v), key=v.count)
    for _ in range(3):
        o = g.copy()
        for j in range(B.h):
            for i in range(B.w):
                if np.isnan(o[j, i]):
                    q = [o[b, a] for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < B.w and 0 <= b < B.h and not np.isnan(o[b, a])]
                    if q: g[j, i] = np.mean(q)
    return np.clip(np.round((np.nan_to_num(g, nan=11) - 1) / 2), 0, 15).astype(np.uint8)
def node_words(B, u):
    a = np.zeros((len(B.nodes), 24), np.int32); S = B.map.sectors
    for i, w in enumerate(B.nodes):
        o = w.o or w; p, q = eng(B, w.a), eng(B, w.b); vert, sec, off, oc = numbers(eng(B, o.a), eng(B, o.b), w.xoff)
        f = (B.ff[w.F], B.fc[w.F], 63); b = (B.ff[w.B], B.fc[w.B], 63) if not w.solid else (f[0], f[0], 63); T = B.fnum; F = S[w.F]; G = S[w.B] if not w.solid else F
        a[i] = [*map(int, p), *map(int, q), *f, *b, T[F.ftex], T[F.ctex], T[G.ftex], T[G.ctex], w.lt, w.ut, w.solid, (w.mid or 0) | (w.peg or 0) << 1, w.f, w.n, sec, vert, off, oc]
    if lines.ON: a[:, 20] += 2 * lines.marks(a)
    u.node[:a.size] = a.ravel(); u.set(NN=len(a)); return a
def hangs(B, n):
    """is the texture mostly counted from its lower edge (doors, walls pegged at the floor)?"""
    L = B.map; c = 0
    for l in L.lines:
        for s in (l.right, l.left):
            if s != 65535: q = L.sides[s]; d = np.hypot(L.verts[l.a].x - L.verts[l.b].x, L.verts[l.a].y - L.verts[l.b].y); c += d * ((q.upper == n) * (-1 if l.flags & W.UPEG_TOP else 1) + (q.middle == n) * (1 if l.flags & W.UPEG_BOT else -1) - (q.lower == n))
    return c > 0
def textures(B, gain=1.12, contrast=1.25, chroma=1.0, merge=0):
    """every texture in use as 32 x 32 values and four colours; merge: how far the hues of its colours move to their mean (few colours fit an eight dot cell), hues far from it stay"""
    pal = B.wad.palette(); T = B.wad.textures(); B.tex = [None]; B.texlab = [None]
    for n in B.names[1:]:
        flat = n in B.fnum; p = B.wad.flat(n) if flat else B.wad.texture(n)
        if flat: a, m = A.shrink(p, pal, 16, 16, 4, 4); v, c = A.quantise(a, None, gain, contrast); v = np.tile(v, (2, 2))
        else:
            if p.h < 128 and p.h not in (8, 16, 32, 64): q = W.Picture(p.w, 128); q.dots = p.dots[:p.w] * (128 - p.h) + list(p.dots) if hangs(B, n) else list(p.dots) + p.dots[-p.w:] * (128 - p.h); p = q      # the engine repeats every 128 units
            a, m = A.shrink(p, pal, 32, 32, 4, 4); v, c = A.quantise(a, m, gain, contrast)
        q = np.hypot(c[:, 1], c[:, 2]) / np.maximum(c[:, 0], .12); k = 1 + (chroma - 1) * np.clip(2 - q / .12, 0, 1); c = c * np.stack([k * 0 + 1, k, k], 1)
        if merge: wt = np.array([(v == j).mean() for j in range(4)]); l = np.maximum(c[:, 0], .12)[:, None]; r = c[:, 1:] / l; mean = (r * wt[:, None] * l).sum(0) / (wt[:, None] * l).sum(); k = merge * np.clip(1.5 - np.hypot(*(r - mean).T) / .12, 0, 1); c[:, 1:] = (r + (mean - r) * k[:, None]) * l
        B.tex.append(v); B.texlab.append(c)
APART = 3                              # levels between two neighbouring values of a texture
def revised(B):
    """the texels and values the game shows, after palettes and tables are found with the plain ones: the four values of a texture stay at least APART levels apart round the same mean, and its hues move together, so that boards,
    joints and stones do not fall into one mixture of the few NES colours.  The error in lightness grows (2.2 -> 3.1), areas without any drawing left shrink from 7 to 1 %; chosen by eye on films"""
    keep = B.tex, B.texlab; textures(B, 1.0, 1.1, 1.2, 1.0); tex, lab = B.tex, B.texlab; B.tex, B.texlab = keep; u = B.u; hues = np.array(B.chroma)
    for i in range(1, len(tex)):
        t = np.tile(tex[i][:16, :16], (2, 2)) if i in B.small else tex[i]; l = lab[i]; rel = l[:, 1:] / np.maximum(l[:, :1], .12); ramp = ((rel[:, None] - hues[None]) ** 2).sum(-1).argmin(1)
        v = C.level(l[:, 0]) - A.FULL; share = np.array([(t == k).mean() for k in range(4)]); k = [j for j in range(4) if share[j] > .03]          # values hardly used stay where they are
        if len(k) > 1:
            w = v.copy()
            for p, q in zip(k, k[1:]): w[q] = w[p] + max(v[q] - v[p], APART if v[q] - v[p] > .7 else 0)
            w[k] += ((v[k] - w[k]) * share[k]).sum() / share[k].sum(); v = w
        u.mat[i << 2:(i << 2) + 4] = ramp << 8 | 128 + np.clip(np.round(v), -16, 15).astype(int); u.tex[i * 4096:i * 4096 + 1024] = t.ravel(); B.tex[i] = t
def sky(B, u):
    """the sky as 64 x 32 texels; its colours use the grey ramp"""
    p = B.wad.texture('SKY1'); a, m = A.shrink(p, B.wad.palette(), 64, 32, 4, 4); v, c = A.quantise(a, None, 1.0, 1.0); grey = int((B.chroma ** 2).sum(1).argmin())
    for h in range(2):
        t = 253 + h; u.tex[t * 4096:t * 4096 + 1024] = v[:, h * 32:h * 32 + 32].ravel()
        for k in range(4): u.mat[t << 2 | k] = grey << 8 | 128 + int(np.clip(round(float(C.level(c[k][0]))) - 21, -16, 15))
def ramps(B, u, views, nr=12, seed=0, pals=None):
    """groups the colours of all textures into ramps by hue, looks at the views, chooses palettes"""
    X, wt = [], []
    first = [0] + [B.names.index(n.split('@')[0]) for n in B.names[1:]]; own = [i for i in range(1, len(B.tex)) if first[i] == i]     # a switch with a name of its own has the hues of the first one
    for i in own:
        for k in range(4): X.append([B.texlab[i][k][1] / max(.12, B.texlab[i][k][0]), B.texlab[i][k][2] / max(.12, B.texlab[i][k][0])]); wt.append((B.tex[i] == k).mean())
    X = np.array(X); c, a = A.kmeans(X * 10, nr, seed=seed); c /= 10; a = a.reshape(-1, 4); a = [a[own.index(first[i])] for i in range(1, len(B.tex))]; B.chroma = c
    for i in range(1, len(B.tex)):
        for k in range(4): u.mat[i << 2 | k] = int(a[i - 1][k]) << 8 | 128 + int(np.clip(round(float(C.level(B.texlab[i][k][0]))) - A.FULL, -16, 15))
        u.tex[i * 4096:i * 4096 + 1024] = B.tex[i].ravel()
    sky(B, u); H = []
    for v in views: u.camera(*v); u.frame(); s = u.shade[:208 * 256].reshape(-1, 8); H.append(s.copy())
    H = np.vstack(H); H = np.sort(H, 1); q, n = np.unique(H, axis=0, return_counts=True)
    if len(q) > 12000: k = np.random.default_rng(0).choice(len(q), 12000, replace=False, p=n / n.sum()); q, n = q[k], n[k]
    t = np.zeros((len(q), 512), np.uint8); np.add.at(t, (np.repeat(np.arange(len(q)), 8), q.ravel()), 1); B.R = C.Ramps(c, t[:, :nr * 32], n, pals=pals); B.R.load(u); return B.R
def places(B, n=60, seed=1):
    """views spread over the map: random places inside, eye 41 above the floor, away from walls"""
    r = np.random.default_rng(seed); o = []
    while len(o) < n:
        x, y = B.x0 + r.random() * B.w * 64, B.y0 - r.random() * B.h * 64; s = sector_at(B, x, y)
        if s < 0 or any(sector_at(B, x + a, y + b) < 0 for a in (-24, 24) for b in (-24, 24)): continue
        S = B.map.sectors[s]
        if S.ceil - S.floor < 56: continue
        X, Z = eng(B, (x, y)); o.append((X, Z, (S.floor + 41) * 2, r.random() * 2 * math.pi))
    return o
