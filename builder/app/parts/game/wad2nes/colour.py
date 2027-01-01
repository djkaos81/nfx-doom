# SPDX-License-Identifier: GPL-2.0-or-later
"""NES colours, brightness ramps, palettes.  A shade is ramp * 32 + level; levels are even steps of lightness."""
import numpy as np
def television(hue=30.):
    """the 64 colours as a plain NTSC decoder makes them from the signal levels of the 2C02 (volts at the video pin).  Hue 30: nearest to photographs of known test pictures on the television these games are made for (17 is a deep orange there, not a brown)"""
    o = np.zeros((64, 3)); t = np.arange(12); a = 2 * np.pi * (t + 3) / 12 + np.deg2rad(hue)
    for c in range(64):
        l, h = c >> 4, c & 15; lo, hi = (.228, .312, .552, .880)[l], (.616, .840, 1.100, 1.100)[l]
        v = np.full(12, .312) if h > 13 else np.where((h + t) % 12 < 6, lo if h == 13 else hi, hi if h == 0 else lo); v = (v - .312) / .788
        y, i, q = v.mean(), 2 * (v * np.cos(a)).mean(), 2 * (v * np.sin(a)).mean(); o[c] = y + .946882 * i + .623557 * q, y - .274788 * i - .635691 * q, y - 1.108545 * i + 1.709007 * q
    return np.round(np.clip(o, 0, 1) * 255)
NES = television()
def linear(c): c = np.asarray(c, float) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)
def srgb(l): l = np.clip(l, 0, 1); return np.where(l <= .0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - .055) * 255
M1 = np.array([[.4122214708, .5363325363, .0514459929], [.2119034982, .6806995451, .1073969566], [.0883024619, .2817188376, .6299787005]])
M2 = np.array([[.2104542553, .793617785, -.0040720468], [1.9779984951, -2.428592205, .4505937099], [.0259040371, .7827717662, -.808675766]])
def lab(lin): return np.cbrt(np.asarray(lin) @ M1.T) @ M2.T
def steps(a, n=65536):
    """whole steps of 1/n: from here on sums and products are exact, so that a nearest colour is the same one on every processor"""
    return np.round(np.asarray(a, float) * n) / n
NLIN = linear(NES); NLAB = lab(NLIN); BLACK = 0x0F
STEP, BASE = .029, .06
def lightness(l): return BASE + STEP * np.asarray(l, float)
def level(L): return (np.asarray(L) - BASE) / STEP
USE = [0x00, 0x10, 0x30, 0x2D, 0x3D] + [h + v for v in (0, 16, 32, 48) for h in range(1, 13)]
WL, WC = 1.0, 2.5                      # weight of lightness and colour in an error
ROUGH = .05  # how much a dither of two far colours counts as an error

def mixes():
    """all dithers of two colours: (dark, light, eighths of light) with their appearance; for a palette only those inside it count"""
    n = [BLACK] + USE; out = []
    for i, a in enumerate(n):
        for b in n[i:]:
            for d in (range(8) if a != b else (0,)):
                p, q = (a, b) if NLAB[a][0] <= NLAB[b][0] else (b, a)
                if a != b and d == 0: continue
                out.append((p, q, d))
    P = np.array(out); f = P[:, 2:3] / 8; L = lab(NLIN[P[:, 0]] * (1 - f) + NLIN[P[:, 1]] * f)
    d = NLAB[P[:, 0]] - NLAB[P[:, 1]]; rough = (d[:, 0] ** 2 + 1.2 * d[:, 1] ** 2 + 1.2 * d[:, 2] ** 2) * (f[:, 0] * (1 - f[:, 0]) * 4) * ROUGH
    return P, L, rough
def err(T, L, rough=0): d = T[:, None, :] - L[None]; return WL * d[..., 0] ** 2 + WC * (d[..., 1] ** 2 + d[..., 2] ** 2) + rough

EVEN = 6.                            # how strongly the levels of a ramp hold together
LOUD = 1.                            # single dots of a loud colour in a dull wall
EACH = 10.                           # how much each of two dithered colours on its own must have the right hue
LIGHT = 3.                           # lightness carries the drawing of a texture
SAT = 4.                             # colours far too strong (a dull brown shown as orange) are worse than colours a little too weak
LOST = 4.                            # blood, slime and skin must not turn white or grey, however light they are
def meaning(strength, turn): """blood and keys 3, slime 2, the rest 1"""; return np.where((strength > .2) & ((turn < 45) | (turn > 330)), 3., np.where((strength > .13) & (turn > 110) & (turn < 165), 2., 1.))
def material(T, L, P, rough=0):
    """error of a mix for a shade by what the shade is made of: greys stay grey in both of the two dithered colours; coloured things keep their hue (each of the two colours on its own too), how strong it is matters less;
    in the dark light counts, not hue; blood, keys and slime count more, for they mean something to the player.  T: shades, 32 to a ramp; L: looks of the mixes P"""
    f = P[:, 2] / 8; size = lambda v: np.hypot(v[..., 1], v[..., 2]); ct, cl, cn = size(T), size(L), size(NLAB); rel = ct / np.maximum(T[:, 0], .15); each = cn[P[:, 0]] ** 2 * (1 - f) + cn[P[:, 1]] ** 2 * f
    dc = (T[:, None, 1] - L[None, :, 1]) ** 2 + (T[:, None, 2] - L[None, :, 2]) ** 2; ds = (ct[:, None] - cl[None]) ** 2; dh = np.maximum(0, dc - ds)      # colour = strength + hue
    grey = np.clip(1.5 - rel / .07, 0, 1)[:, None]; seen = np.clip((T[:, :1] - .12) / .2, 0, 1)
    w = meaning(rel, np.degrees(np.arctan2(T[:, 2], T[:, 1])) % 360); key = (w > 1)[:, None]      # there the hue is what matters
    e = LIGHT * (T[:, None, 0] - L[None, :, 0]) ** 2 + (1 - seen) * 3 * np.maximum(0, L[None, :, 0] - T[:, None, 0]) ** 2 + grey * (10 * dc + 1.5 * each) + (1 - grey) * (np.where(key, 25., 6.) * dh + np.where(key, 2., SAT) * np.where(cl[None] > ct[:, None], ds, ds / 3)) + seen * (1 - grey) * np.where(key, LOST, 1.) * np.maximum(0, rel[:, None] - cl[None] / np.maximum(L[None, :, 0], .15)) ** 2
    h = 2 * np.maximum(0, ct[:, None] * cn[None] - T[:, 1:] @ NLAB[:, 1:].T); e = e + EACH * seen * (1 - grey) * (h[:, P[:, 0]] * (1 - f) + h[:, P[:, 1]] * f)
    x = np.maximum(0, cn[None] - 3 * ct[:, None]) ** 2; e = e + np.where(key, 0, LOUD) * (x[:, P[:, 0]] * (1 - f) + x[:, P[:, 1]] * f)      # single dots of a loud colour in a dull wall
    return e * w[:, None] + rough * np.where(key, .25, 1.)

class Ramps:
    """chroma: list of (a / L, b / L); finds palettes and tables for the shades seen in `tiles` (n x 512 counts of shades in eight dots)"""
    def __init__(s, chroma, tiles, weight, seed=0, npal=4, pals=None):
        s.chroma = np.array(chroma); nr = len(chroma); s.key = meaning(np.hypot(*s.chroma.T), np.degrees(np.arctan2(s.chroma[:, 1], s.chroma[:, 0])) % 360) > 1; l = np.arange(32); Lv = lightness(l); T = np.stack([np.stack([Lv, Lv * a, Lv * b], 1) for a, b in chroma]).reshape(-1, 3); s.T = T
        P, L, rough = mixes(); E = material(T, L, P, rough); E *= (1 + .6 * (lightness(0) + .5 - np.minimum(T[:, :1], .5))); s.P, s.E = P, E; s.usedcount = (tiles * weight[:, None]).sum(0)
        if pals: s.pals = pals; s.cost = 0; s.share = np.zeros(npal); s.even(P, L); s.tables(); return
        # triples of colours: best mix inside a triple for every shade
        cols = sorted({int(c) for c in P[:, :2].ravel()} - {BLACK}); n = len(cols); at = {c: i for i, c in enumerate(cols)}; at[BLACK] = -1; pa = np.array([[at[a], at[b]] for a, b, _ in P]); best2 = np.full((len(T), n + 1, n + 1), 1e9)
        for a in range(-1, n):
            for b in range(a, n):
                k = np.where((pa.min(1) == a) & (pa.max(1) == b))[0]
                if len(k): best2[:, a + 1, b + 1] = E[:, k].min(1)
        one = np.minimum(best2[:, 0, 0][:, None], np.minimum(best2[:, 0, 1:], np.diagonal(best2, axis1=1, axis2=2)[:, 1:]))     # colour i with black
        I, J, K = np.array([(i, j, k) for i in range(n) for j in range(i + 1, n) for k in range(j + 1, n)]).T
        tri = np.minimum.reduce([one[:, I], one[:, J], one[:, K], best2[:, I + 1, J + 1], best2[:, I + 1, K + 1], best2[:, J + 1, K + 1]]); s.tri = np.stack([I, J, K], 1); s.cols = cols
        used = np.where(tiles.sum(0) > 0)[0]; C = (tiles[:, used].astype(np.float32) @ tri[used].astype(np.float32)); r = np.random.default_rng(seed); wt = weight.astype(np.float32); top = None
        for tr in range(3):
            pick = list(r.choice(len(I), npal, replace=False)); now = 1e18
            while True:
                old = now
                for k in range(npal):
                    rest = np.min(C[:, [p for i, p in enumerate(pick) if i != k]], 1); v = wt @ np.minimum(C, rest[:, None]); pick[k] = int(v.argmin()); now = float(v.min())
                if now >= old - 1e-6: break
            if top is None or now < top[0]: top = now, pick
        s.cost = top[0] / wt.sum(); s.pals = [[cols[i] for i in s.tri[p]] for p in top[1]]; s.share = np.bincount(C[:, top[1]].argmin(1), wt, npal) / wt.sum(); s.usedcount = (tiles * weight[:, None]).sum(0); s.tables()
    def even(s, P, L, rounds=4, reach=3., pull=EVEN):
        """neighbouring levels of a ramp must not jump between two hues (one plank orange, the next cream): each is drawn to the mean colour of what its neighbours get"""
        ok = np.any([np.isin(P[:, 0], [BLACK] + list(p)) & np.isin(P[:, 1], [BLACK] + list(p)) for p in s.pals], 0); E0 = s.E.copy(); nr = len(s.chroma); l = np.arange(32); near = np.exp(-.5 * ((l[:, None] - l[None]) / reach) ** 2); w = s.usedcount[:nr * 32].reshape(nr, 32) + 1e-3
        for _ in range(rounds):
            v = L[np.where(ok, s.E, 1e9).argmin(1)]; rel = (v[:, 1:] / np.maximum(v[:, :1], .15)).reshape(nr, 32, 2); k = near[None] * w[:, None]; m = np.einsum('rab,rbc->rac', k / k.sum(2, keepdims=True), rel).reshape(-1, 1, 2) * np.maximum(s.T[:, None, :1], .15); s.E = E0 + pull * ((L[None, :, 1:] - m) ** 2).sum(-1)
    def tables(s):
        """64 pairs: a run of levels of one ramp shares its two colours in every palette; the dither goes with the shade"""
        P, L, rough = mixes(); nr = len(s.chroma); inp = [np.array([{int(a), int(b)} <= set(p) | {BLACK} for a, b, _ in P]) for p in s.pals]; ID = {}; 
        for i, (a, b, d) in enumerate(P): ID.setdefault((int(a), int(b)), {})[int(d)] = i
        E = s.E; W_ = s.usedcount[:nr * 32] + 1e-3; W_ = np.where(np.repeat(s.key, 32), np.maximum(W_, W_.sum() * 4e-4 * (np.arange(nr * 32) % 32 < 28)), W_);      # figures are not in the views: blood must count all the same
        per = np.stack([np.where(m, E, 1e9).min(1) for m in inp]); main = per.argmin(0)                 # nearest palette of each shade
        pairs = []; s.shade = np.zeros(512, np.uint16); s.seg = []
        opts = [[k for k in ID if set(k) <= set(p) | {BLACK}] for p in s.pals]
        def curve(k, q):                                                 # error of pair k with dither 0-7 for shade q (a pair of one colour: any dither)
            m = ID[k]; 
            if len(m) == 1: return np.full(8, E[q, next(iter(m.values()))])
            o = np.empty(8); o[0] = E[q, ID[(k[0], k[0])][0]]; o[1:] = [E[q, m[d]] for d in range(1, 8)]; return o
        CU = [{k: np.stack([curve(k, q) for q in range(nr * 32)]) for k in o} for o in opts]
        alls = [np.stack([CU[p][k] for k in opts[p]]) for p in range(len(s.pals))]                    # pair, shade, dither
        lev = np.arange(nr * 32) % 32; budget = 64
        w = np.stack([np.exp(-(per[p] - per.min(0)) / .004) for p in range(len(s.pals))]); w /= w.sum(0); w = w * W_ 
        def seg(r, a, b):                                                # levels a..b-1 of ramp r -> cost, pairs, dithers
            q = np.arange(r * 32 + a, r * 32 + b); m = int(w[:, q].sum(1).argmax()); A = alls[m][:, q]; k = int((A.min(2) * w[m][q]).sum(1).argmin()); d = A[k].argmin(1); cost = 0; ks = []
            for p in range(len(s.pals)):
                B = alls[p][:, q, :][:, np.arange(len(q)), d]; j = k if p == m else int((B * (w[p][q] + 1e-6)).sum(1).argmin()); ks.append(opts[p][j]); cost += (B[j] * w[p][q]).sum()
            return cost, ks, d
        F = {}
        S = np.full((nr, 9, 33), np.inf); back = {}
        for r in range(nr):
            c = {(a, b): seg(r, a, b) for a in range(32) for b in range(a + 2, 33)}; F[r] = c; S[r, 0, 0] = 0
            for n in range(1, 9):
                for b in range(2, 33):
                    v = [(S[r, n - 1, a] + c[(a, b)][0], a) for a in range(0, b - 1)]; S[r, n, b], back[(r, n, b)] = min(v)
        n = [1] * nr
        while sum(n) < budget:
            g = [(S[r, n[r], 32] - S[r, n[r] + 1, 32] if n[r] < 8 else -1) for r in range(nr)]; r = int(np.argmax(g))
            if g[r] <= 1e-9: break
            n[r] += 1
        s.pair = np.zeros((64, 4, 3), np.uint8); i = 0
        for r in range(nr):
            b = 32
            for k in range(n[r], 0, -1):
                a = back[(r, k, b)]; _, ks, d = F[r][(a, b)]
                for p, kk in enumerate(ks):
                    pal = s.pals[p]; idx = lambda c: 0 if c == BLACK else pal.index(c) + 1; q = np.arange(r * 32 + a, r * 32 + b); e = np.mean([CU[p][kk][x, y] for x, y in zip(q, d)]); s.pair[i, p] = min(15, round(np.sqrt(e) * 60)), idx(kk[0]), idx(kk[1])
                s.shade[r * 32 + a:r * 32 + b] = d << 6 | i; i += 1; b = a
        s.npairs = i
        s.CU = CU
    def learn(s, strips, n, note=None, plain=.1):
        """the costs, fitted as the chip uses them.  strips: k x 8 shades side by side in views of the finished level, figures and weapons in them; n: how often each is seen; plain: weight of surfaces of one shade.
        The chip takes the palette with the lowest sum of the costs; a cost from a formula says how far one shade is off, and at 15 it can say no more, not which palette is best for eight dots together.  So every cost gets the
        value (0 to 15) with the smallest true error of all strips, one after the other until nothing changes.  Palettes, pairs and shades stay"""
        nr = len(s.chroma); have = np.unique(np.concatenate([strips.ravel(), np.flatnonzero(s.key.repeat(32))])); strips = np.vstack([strips, np.repeat(have[:, None], 8, 1)]); w = np.concatenate([n / n.sum(), np.full(len(have), plain / len(have))]); w /= w.sum()
        sh = s.shade[:nr * 32].astype(int); g = (sh & 63)[strips]; pal = [[BLACK] + list(p) for p in s.pals]; e = np.array([[s.CU[p][tuple(pal[p][c] for c in s.pair[v & 63, p, 1:])][q, v >> 6] for p in range(4)] for q, v in enumerate(sh)])
        cost = s.pair[:, :, 0].astype(np.int64); E = e[strips].sum(1); Z = cost[g].sum(1); used = np.unique(g); cnt = {v: (g == v).sum(1) for v in used}; rows = {v: np.flatnonzero(cnt[v]) for v in used}; r = np.random.default_rng(0)          # E, Z: error and cost of each strip in each palette
        now = lambda: float((E[np.arange(len(E)), Z.argmin(1)] * w).sum()); s.error = [now(), 0, float((E.min(1) * w).sum())]
        for _ in range(12):
            ch = 0
            for v, p in [(used[i // 4], i % 4) for i in r.permutation(len(used) * 4)]:
                i = rows[v]; c = cnt[v][i]; y = Z[i].copy(); y[:, p] = 1 << 30; o = y.argmin(1); other = y[np.arange(len(i)), o]; t = (Z[i, p] - c * cost[v, p])[:, None] + c[:, None] * np.arange(16); mine = (t < other[:, None]) | ((t == other[:, None]) & (p < o)[:, None])
                f = (np.where(mine, E[i, p][:, None], E[i, o][:, None]) * w[i][:, None]).sum(0); x = int(f.argmin())
                if f[x] < f[cost[v, p]] * (1 - 1e-6) - 1e-12: Z[i, p] += c * (x - cost[v, p]); cost[v, p] = x; ch += 1
            if not ch: break
        s.error[1] = now(); s.pair[:, :, 0] = cost; note and note('error of the strips %.4f, fitted %.4f, best choice for every strip %.4f' % tuple(s.error))
    def load(s, u): u.shtab[:] = s.shade; u.pair[:] = s.pair.ravel(); u.pal[:] = [BLACK] + sum(s.pals, [])
