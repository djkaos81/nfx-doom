# SPDX-License-Identifier: GPL-2.0-or-later
"""Sprites of the map -> rows of at most eight runs of 15 colours, as pl_runs.v draws them.
A near figure is drawn as two halves of 32 texels, one texel a map unit; from a distance on, one picture of 32 texels for the whole width with 32, 16 or 8 rows.
Picture: 'wide' halves (rows 64 or 32) or one narrow one, then the copies."""
import numpy as np
from . import colour as C, art as A
# thing type -> (sprite, frames shown in turn, tics a frame)
THINGS = {2035: ('BAR1', 'AB', 6), 2014: ('BON1', 'ABCDCB', 6), 2015: ('BON2', 'ABCDCB', 6), 2011: ('STIM', 'A', 0), 2012: ('MEDI', 'A', 0), 2018: ('ARM1', 'AB', 6), 2019: ('ARM2', 'AB', 6), 2007: ('CLIP', 'A', 0), 2048: ('AMMO', 'A', 0), 2008: ('SHEL', 'A', 0), 2049: ('SBOX', 'A', 0),
          2001: ('SHOT', 'A', 0), 2002: ('MGUN', 'A', 0), 2003: ('LAUN', 'A', 0), 2005: ('CSAW', 'A', 0), 2010: ('ROCK', 'A', 0), 2046: ('BROK', 'A', 0), 8: ('BPAK', 'A', 0), 2013: ('SOUL', 'ABCDCB', 6), 2023: ('PSTR', 'A', 0), 2024: ('PINS', 'ABCD', 6), 2025: ('SUIT', 'A', 0), 2026: ('PMAP', 'ABCDCB', 6), 2045: ('PVIS', 'AB', 6),
          5: ('BKEY', 'AB', 10), 6: ('YKEY', 'AB', 10), 13: ('RKEY', 'AB', 10), 2028: ('COLU', 'A', 0), 48: ('ELEC', 'A', 0), 35: ('CBRA', 'A', 0), 34: ('CAND', 'A', 0), 46: ('TRED', 'ABCD', 4), 44: ('TBLU', 'ABCD', 4), 45: ('TGRN', 'ABCD', 4), 10: ('PLAY', 'W', 0), 12: ('PLAY', 'W', 0), 15: ('PLAY', 'N', 0), 24: ('POL5', 'A', 0), 18: ('POSS', 'L', 0), 19: ('SPOS', 'L', 0), 20: ('TROO', 'M', 0), 47: ('SMIT', 'A', 0), 43: ('TRE1', 'A', 0), 54: ('TRE2', 'A', 0)}
MONSTERS = {3004: ('POSS', 'ABCDEFG', 'HIJKL'), 9: ('SPOS', 'ABCDEFG', 'HIJKL'), 3001: ('TROO', 'ABCDEFGH', 'IJKLM'), 3002: ('SARG', 'ABCDEFGH', 'IJKLMN'), 3003: ('BOSS', 'ABCDEFGH', 'IJKLMNO'), 58: ('SARG', 'ABCDEFGH', 'IJKLMN')}
EXTRA = [('PUFF', 'ABCD'), ('BLUD', 'ABC'), ('BAL1', 'ABCDE'), ('BEXP', 'ABCDE')]
ON_CEILING = {'TLMP'}
def lump(names, spr, fr, rot):
    """-> (lump, mirrored) for a frame seen from rotation 1-8 (0: from everywhere)"""
    for n in names:
        if n[:4] != spr: continue
        if n[4] == fr and n[5] in ('0', str(rot)): return n, 0
        if len(n) == 8 and n[6] == fr and n[7] == str(rot): return n, 1
def dots(p, x0, x1, y0, y1, w, h, pal):
    """texel grid w x h over the rectangle (in dots of the picture) -> linear colour and cover"""
    D = np.full((y1 - y0, x1 - x0), -1); P = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); a, b = max(0, y0), min(p.h, y1); c, d = max(0, x0), min(p.w, x1)
    if a < b and c < d: D[a - y0:b - y0, c - x0:d - x0] = P[a:b, c:d]
    lin = C.linear(np.array(pal)); m = D >= 0; R = lin[np.maximum(D, 0)] * m[..., None]; H, W = D.shape; out = np.zeros((h, w, 3)); cov = np.zeros((h, w))
    ys = np.arange(h + 1) * H / h; xs = np.arange(w + 1) * W / w
    if H == h and W == w: return R, m.astype(float)
    cy = np.zeros((h, H)); cx = np.zeros((w, W))
    for M, s in ((cy, ys), (cx, xs)):
        for i in range(len(M)):
            for k in range(int(s[i]), min(M.shape[1], int(np.ceil(s[i + 1])))): M[i, k] = max(0, min(s[i + 1], k + 1) - max(s[i], k))
    cov = cy @ m @ cx.T; out = np.einsum('ia,abc,jb->ijc', cy, R, cx); return out / np.maximum(cov, 1e-9)[..., None], cov / (H / h * W / w)
def rows_of_runs(col, E):
    """col: (n, 32) numbers 0 (hole) to 15; E (16, 16) error of showing j for i.  Best split of every row in at most eight runs of at most 16 -> n x 8 bytes, error"""
    n = len(col); cost = E[col]; S = np.zeros((n, 33, 16)); S[:, 1:] = np.cumsum(cost, 1); INF = 1e9; T = np.full((n, 9, 33), INF); T[:, 0, 0] = 0; F = np.zeros((n, 9, 33), np.int8); G = np.zeros((n, 33, 33), np.int8); K = np.full((n, 33, 33), INF)
    for a in range(32):
        for b in range(a + 1, min(32, a + 16) + 1): d = S[:, b] - S[:, a]; G[:, a, b] = d.argmin(1); K[:, a, b] = d.min(1)
    tail = S[:, 32, 0][:, None] - S[:, :, 0]                             # the rest of the row a hole: no run needed
    for r in range(1, 9):
        for b in range(1, 33):
            a0 = max(0, b - 16); v = T[:, r - 1, a0:b] + K[:, a0:b, b]; k = v.argmin(1); T[:, r, b] = v[np.arange(n), k]; F[:, r, b] = k + a0
    tot = (T + tail[:, None]).reshape(n, -1); e = tot.argmin(1); out = np.full((n, 8), 0xF0, np.uint8); err = tot[np.arange(n), e]
    for i in range(n):
        r, b = divmod(int(e[i]), 33); L = []
        while r: a = int(F[i, r, b]); L.append((b - a - 1) << 4 | int(G[i, a, b])); b = a; r -= 1
        out[i, :len(L)] = L[::-1]
    return out, err
def unrun(b):
    o = np.zeros((len(b), 32), np.uint8)
    for i, r in enumerate(b):
        x = 0
        for v in r:
            n = (v >> 4) + 1; o[i, x:x + n] = v & 15; x += n
            if x >= 32: break
    return o
class Group:
    """one set of 15 colours for one kind of figure"""
    def __init__(s, name): s.name = name; s.px = []
class Figures:
    def __init__(s, wad, chroma, gain=1.0): s.wad = wad; s.pal = wad.palette(); s.names = wad.sprites(); s.groups = {}; s.pics = {}; s.data = bytearray(); s.at = {}; s.err = []; s.chroma = np.array(chroma); s.gain = gain
    def colours(s, group, lumps, weight=None):
        """15 colours for all pictures of a group, as shades (ramp, level) of the level's ramps.  weight: how much a picture counts"""
        n = np.zeros(256)
        for l in lumps: v = np.array([d for d in s.wad.picture(l).dots if d is not None]); n += np.bincount(v, minlength=256) / len(v) * (weight or {}).get(l, 1)
        use = np.where(n > 0)[0]; L = C.lab(C.linear(np.array(s.pal)[use])); q = np.hypot(L[:, 1], L[:, 2]) / np.maximum(L[:, 0], .12); X = L.copy(); X[:, 0] = np.where(L[:, 0] > .02, .10 * np.clip(1.4 - 2 * q, 0, 1) + 1.08 * L[:, 0], .03) * s.gain
        lv = np.arange(32); Lv = C.lightness(lv); T = np.concatenate([np.stack([Lv, Lv * a, Lv * b], 1) for a, b in s.chroma]); w = n[use]; e = C.err(X * [1, 1.4, 1.4], T)
        # pick 15 of the shades: greedy, then swaps
        pick = []; now = np.full(len(use), 1e9)
        for _ in range(15): v = (w[:, None] * np.minimum(now[:, None], e)).sum(0); k = int(v.argmin()); pick.append(k); now = np.minimum(now, e[:, k])
        for _ in range(3):
            for i in range(15): rest = e[:, [p for j, p in enumerate(pick) if j != i]].min(1); pick[i] = int((w[:, None] * np.minimum(rest[:, None], e)).sum(0).argmin())
        pick = sorted(set(pick), key=lambda k: k % 32); pick += pick[-1:] * (15 - len(pick)); g = s.groups[group] = Group(group); g.shades = [k // 32 * 32 + k % 32 for k in pick]; g.lab = T[pick] / [1, 1.4, 1.4]
        D = np.zeros((16, 16)); d = g.lab[:, None] - g.lab[None]; D[1:, 1:] = 1.0 * d[..., 0] ** 2 + 2 * (d[..., 1:] ** 2).sum(2); D[0, 1:] = D[1:, 0] = .06; g.D = D; g.sprite = lumps[0][:4]; return g
    def index(s, g, lin, cov):
        L = C.lab(lin); q = np.hypot(L[..., 1], L[..., 2]) / np.maximum(L[..., 0], .12); L[..., 0] = np.where(L[..., 0] > .02, .10 * np.clip(1.4 - 2 * q, 0, 1) + 1.08 * L[..., 0], .03) * s.gain
        d = L[..., None, :] - g.lab; k = (d[..., 0] ** 2 + 2 * (d[..., 1:] ** 2).sum(-1)).argmin(-1) + 1; return np.where(cov >= .5, k, 0)
    def place(s, b):
        """rows, a multiple of eight -> number of its first 64 bytes; equal pieces are stored once"""
        b = bytes(b); assert len(b) % 64 == 0
        if b in s.at: return s.at[b]
        a = len(s.data) // 64; s.data += b; s.at[b] = a; return a
    def add(s, name, group, l, wide=True, rect=None):
        """rect: x0, x1 (from the middle), top (above the foot), rows; near copy has a row a unit"""
        if name in s.pics: return s.pics[name]
        g = s.groups[group]; p = s.wad.picture(l); L, T = p.left, p.top
        if rect is None:
            half = max(L, p.w - L); wide = wide and half > 12; W = 64 if wide else 32; 
            if not wide and p.w > 32: W = -(-p.w // 8) * 8
            top = max(8, min(128, -(-max(T, 1) // 8) * 8)); H = -(-(top + max(0, p.h - T)) // 8) * 8
        else: W, top, H = rect
        x0 = L - W // 2; y0 = T - top; pic = dict(w=W, top=top, h=H, copies=[], lump=l, set=group)
        # near: halves
        R = H if H <= 64 else 64
        for k, (rows, halves) in enumerate(((R, wide), (R // 2, False), (R // 4, False), (R // 8, False))):
            if rows < 4: break
            put = -(-rows // 8) * 8; c = []
            for h in range(2 if halves else 1):
                a, b = (x0 + h * W // 2, x0 + (h + 1) * W // 2) if halves else (x0, x0 + W)
                lin, cov = dots(p, a, b, y0, y0 + H, 32, rows, s.pal); q = s.index(g, lin, cov); r, e = rows_of_runs(q, g.D); u = unrun(r); s.err.append((name, k, float((u != q).mean()), int(((u > 0) != (q > 0)).sum()))); f = np.full((put, 8), 0xF0, np.uint8); f[:rows] = r; f[rows:, 0] = 0xF0; c.append(s.place(f))
            pic['copies'].append(dict(rows=rows, place=c))
        s.pics[name] = pic; return pic
    def image(s, name, copy=0):
        """for looking at: RGB of a copy as stored"""
        p = s.pics[name]; g = s.groups[p['set']]; c = p['copies'][copy]; o = []
        for a in c['place']: o.append(unrun(np.frombuffer(bytes(s.data[a * 64:a * 64 + c['rows'] * 8]), np.uint8).reshape(-1, 8)))
        q = np.hstack(o); M = np.vstack([[0, 0, 0], g.lab]); inv = np.linalg.inv(C.M2.T); rgb = C.srgb((M[q] @ inv) ** 3 @ np.linalg.inv(C.M1.T)); rgb[q == 0] = [255, 0, 255]; return rgb.astype(np.uint8)
ROOM = 4096 - 128                                                           # places of 64 bytes the chip can address, less the first 8 KB
def saving(B, F, more=0):
    """too much for the picture memory: walking steps to leave out, the kinds with the fewest monsters first: step D is shown as B, then B as A and D as C; at last the middle one of three attack pictures"""
    over = len(F.data) // 64 - ROOM + more; drop = {}; kind = {MONSTERS[t][0]: t for t in F.mon}; n = {k: sum(q.type in F.mon and MONSTERS[q.type][0] == k for q in getattr(B, 'things', B.map.things)) for k in kind}
    cost = lambda k, f: len({p for r in range(1, 6) for c in F.pics[F.mon[kind[k]][f + str(r)][0]]['copies'] for a in c['place'] for p in range(a, a + -(-c['rows'] // 8))})
    for f in 'DBF':
        for k in sorted(kind, key=lambda k: n[k]):
            if f == 'F' and len(MONSTERS[kind[k]][1]) < 8: continue
            if over <= 0: return drop
            over -= cost(k, f); drop.setdefault(k, {})[f] = {'D': 'B', 'B': 'A', 'F': 'E'}[f]
            if f == 'B' and 'D' in drop[k]: drop[k]['D'] = 'C'
    if over > 0: raise SystemExit('figures do not fit: %d KB too much' % (over // 16 + 1))
    return drop
def recolour(F, chroma):
    """the same pictures in another map: for each of the 15 colours of a group the nearest shade of that map's ramps"""
    import copy
    F = copy.copy(F); F.groups = {k: copy.copy(g) for k, g in F.groups.items()}; Lv = C.lightness(np.arange(32)); T = np.concatenate([np.stack([Lv, Lv * a, Lv * b], 1) for a, b in np.array(chroma)])
    for g in F.groups.values(): g.shades = [int(((T - l * [1, 1.4, 1.4]) ** 2 @ [1, 2, 2]).argmin()) for l in g.lab]
    return F
def share(F, sets, ls, types):
    """with the things of all maps: what is met often counts more for the colours, and each thing goes to that one of the two sets of colours that suits it better.  Changes sets, -> weights"""
    from collections import Counter
    n = Counter(types); W = {}
    for t, v in ls.items():
        for l in v: W[l] = max(W.get(l, 0), max(1, n[t]) ** .5) * (2 if t == 2035 else 1)      # barrels stand large in the picture
    move = sorted({l for l in sets['items'] + sets['gore'] if l in W}); lab = {}
    def far(g, l):
        if l not in lab:
            v = np.bincount([d for d in F.wad.picture(l).dots if d is not None], minlength=256); u = np.flatnonzero(v); L = C.lab(C.linear(np.array(F.pal)[u])); q = np.hypot(L[:, 1], L[:, 2]) / np.maximum(L[:, 0], .12); L[:, 0] = np.where(L[:, 0] > .02, .10 * np.clip(1.4 - 2 * q, 0, 1) + 1.08 * L[:, 0], .03) * F.gain; lab[l] = L, v[u] / v.sum()
        L, w = lab[l]; d = L[:, None] - F.groups[g].lab; return float(w @ (d[..., 0] ** 2 + 2 * (d[..., 1:] ** 2).sum(-1)).min(1))
    for _ in range(8):
        for g in ('items', 'gore'): F.colours(g, sorted(set(sets[g])), W)
        new = {l: min(('items', 'gore'), key=lambda g: far(g, l)) for l in move}; k = {g: sorted({l for l in sets[g] if l not in new} | {l for l in move if new[l] == g}) for g in ('items', 'gore')}
        if k == {g: sorted(set(sets[g])) for g in k}: break
        sets.update(k)
    F.note = {l: (new[l], round(far(new[l], l) * 1000, 2)) for l in move}; return W
def level_figures(B, chroma, skill=None, drop={}, kind=None):
    F = (kind or Figures)(B.wad, chroma); T = {t.type for t in getattr(B, 'things', B.map.things) if not t.flags & 16}; N = F.names; B.figs = F; F.mon = {}; F.deco = {}
    for t in sorted(T & set(MONSTERS)):
        spr, live, dead = MONSTERS[t]; ls = [n for n in N if n[:4] == spr and n[4] in live + dead]; F.colours(spr, ls); m = F.mon[t] = {}
        same = {}
        less = drop.get(spr, {})
        for f in [f for f in live if f not in less]:                         # a frame whose five sides equal those of an earlier one is stored once
            v = [lump(N, spr, f, r) for r in range(1, 6)]; v += [(l, 1 - mir) for l, mir in v[3:0:-1]]; v = same.setdefault(tuple((B.wad.lump(l), mir) for l, mir in v), v)
            for r, (l, mir) in enumerate(v): F.add(l, spr, l); m[f + str(r + 1)] = (l, mir)
        for f, g in less.items(): m.update({f + str(r): m[g + str(r)] for r in range(1, 9)})
        for f in dead: l, mir = lump(N, spr, f, 0); F.add(l, spr, l); m[f + '0'] = (l, mir)
    use = {}
    for t in sorted(T & set(THINGS)): use[t] = THINGS[t]
    if 9 in T: use[2001] = THINGS[2001]
    if 3004 in T: use[2007] = THINGS[2007]
    ls = {t: [lump(N, spr, f, 0)[0] for f in fr] for t, (spr, fr, _) in use.items() if all(lump(N, spr, f, 0) for f in fr)}
    ex = {s: [lump(N, s, f, 0)[0] for f in fr] for s, fr in EXTRA}
    sets = {'items': [l for t, v in ls.items() if use[t][0] not in ('PLAY', 'POL5', 'POSS', 'SPOS', 'TROO') for l in v], 'gore': [l for t, v in ls.items() if use[t][0] in ('PLAY', 'POL5') for l in v] + ex['BLUD'], 'fire': ex['PUFF'] + ex['BAL1'] + ex['BEXP']}
    thin = {l for l in sets['items'] if B.wad.picture(l).w <= 40}
    W = share(F, sets, ls, [t.type for t in getattr(B, 'things', B.map.things) if not t.flags & 16]) if kind else None
    for g, v in sets.items():
        if v: F.colours(g, sorted(set(v)), W)
        for l in sorted(set(v)): F.add(l, g, l, wide=l not in thin)
    for t, v in ls.items():
        for l in v:
            if l not in F.pics: F.add(l, l[:4], l)
        F.deco[t] = v
    F.extra = ex; return F

# ---- weapons: drawn by the same circuit as the figures, always nearest.  Places are those of the game's 320 x 168 view.
WEAPONS = {'pistol': ('PISG', ['A', 'B+PISFA', 'B', 'C']), 'shotgun': ('SHTG', ['A', 'A+SHTFA', 'A+SHTFB', 'B', 'C', 'D']), 'fist': ('PUNG', ['A', 'B', 'C', 'D']), 'chaingun': ('CHGG', ['A', 'A+CHGFA', 'B+CHGFB']), 'launcher': ('MISG', ['A', 'B+MISFB', 'B+MISFB', 'A']), 'chainsaw': ('SAWG', ['A', 'A', 'C', 'D'])}
WSET = dict(pistol='arms', shotgun='arms', chaingun='guns', launcher='guns', fist='hand', chainsaw='hand')                       # three sets of colours for all weapons
ALL = ('pistol', 'shotgun', 'fist', 'chaingun', 'launcher', 'chainsaw')                                                         # pictures 0 to 3, 4 to 9, 10 to 13, 14 to 16, 17 to 20, 21 to 24
def weapons(F, which=('pistol', 'shotgun', 'fist')):
    F.weapons = {}; name = lambda w: sorted({WEAPONS[w][0] + f[0] + '0' for f in WEAPONS[w][1]} | {f[2:] + '0' for f in WEAPONS[w][1] if '+' in f}); F.wset = {w: WSET[w] if len(which) > 3 else w for w in which}
    for k in dict.fromkeys(F.wset.values()): v = [l for w in which if F.wset[w] == k for l in name(w) if l in F.names]; v and F.colours(k, v)
    for w in which:
        spr, frames = WEAPONS[w]; ls = sorted({spr + f[0] + '0' for f in frames} | {f[2:] + '0' for f in frames if '+' in f}); ls = [l for l in ls if l in F.names]
        if not ls: continue
        g = F.groups[F.wset[w]]; F.weapons[w] = []; pal = np.array(F.pal)
        for f in frames:
            parts = [spr + f[0] + '0'] + ([f[2:] + '0'] if '+' in f else []); box = np.full((168, 320), -1)
            for l in parts:
                p = F.wad.picture(l); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); x, y = 1 - p.left, 16 - p.top
                for j in range(p.h):
                    for i in range(p.w):
                        if D[j, i] >= 0 and 0 <= y + j < 168 and 0 <= x + i < 320: box[y + j, x + i] = D[j, i]
            m = box >= 0; X = np.where(m.any(0))[0]; Y = np.where(m.any(1))[0]; x0, x1, y0 = X[0], X[-1] + 1, Y[0]; H = -(-(168 - y0) // 8) * 8; n = max(1, round((x1 - x0) / 34)); n = min(n, 3); st = max(1, (x1 - x0) / (32 * n)); st = 1 if st <= 1.06 else st; pic = dict(pieces=[], step=st, y=int(y0), rows=int(H))
            lin = C.linear(pal); 
            for k in range(n):
                a = x0 + 32 * st * k; W = int(round(32 * st)); q = np.zeros((H, 32), int)
                R = lin[np.maximum(box, 0)] * m[..., None]; xs = a + np.arange(33) * st; O = np.zeros((H, 32, 3)); V = np.zeros((H, 32))
                for i in range(32):
                    for c in range(int(xs[i]), min(320, int(np.ceil(xs[i + 1])))):
                        w_ = min(xs[i + 1], c + 1) - max(xs[i], c); O[:168 - y0, i] += R[y0:, c] * w_; V[:168 - y0, i] += m[y0:, c] * w_
                q = F.index(g, O / np.maximum(V, 1e-9)[..., None], V / st); r, e = rows_of_runs(q, g.D); F.err.append((w + f, 0, float((unrun(r) != q).mean()), 0)); pic['pieces'].append(dict(x=float(a), place=F.place(r)))
            F.weapons[w].append(pic)
    return F.weapons
