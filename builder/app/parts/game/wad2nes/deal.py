# SPDX-License-Identifier: GPL-2.0-or-later
"""Which of the chip's 16 places every piece of wall, floor and ceiling uses, and what is loaded there, so that rooms far away show their own pictures too.
A wall names a place and cannot be rewritten while the game runs.  But one texture may use other places in other rooms; so textures seen together hardly ever have to share.
Places: 0 to 7 hold 16 x 16 dots, 8 to 13 32 x 32; 14 and 15 are the two halves of the sky, and ordinary large ones where no sky is seen.
A unit: (node, 0 lower or 1 upper) or (area, 1 ceiling or 2 floor) with its texture; where a floor goes on unchanged into the next area, the wall behind it says which of the two draws it.  look: dots of every unit for every point of a grid of 64 units and 16 directions.  Views are put together by area, square of 128 units and direction.
find: a place for every unit (engine/deal.c).  rules: for every area what lies in the places most of the time, and boxes of squares and directions where it is something else, the dearest first, down to LEAST; a later box wins; neighbouring areas share a list where it costs little and the list stays short (CAP), for the program goes through it for every new square or direction; in areas of more than 16 squares the last ones count as one.
Weights: a patch counts with its share of the screen to the power of 0.55 times how strikingly the wrong texture differs, so a small red column counts too.  A sky is -1."""
import ctypes, math, os, subprocess, numpy as np
from . import build, slots
SMALL, BIG, SKY, DOTS = 8, 6, 2, 53248
ITS, HEAT, RULE, LEAST = int(float(os.environ.get('DEAL_ITS', 2e6))), 6e6, float(os.environ.get('DEAL_RULE', .1)), float(os.environ.get('LEAST', .1)); CAP = int(os.environ.get('CAP', 16)); WIDER = float(os.environ.get('WIDER', .98)); ONE = 20000 * 255           # weights in 1/20000, errors in 1/255
NOTBLACK = {'E1M4': ('STEP1', 'STEP2', 'STARTAN3', 'BROWN144', 'BRNBIGC', 'SW1DIRT')}          # brightness 0 of these is not black in that map, and the black of the corners comes from places 14 and 15 (convert.py looks)
class Job(ctypes.Structure): _fields_ = [(k, ctypes.c_int) for k in 'CNTA'] + [(k, ctypes.c_void_p) for k in 'vs vu vw us uc tx D areaof as_ aa low high sky'.split()] + [('rule', ctypes.c_longlong)]
def lib():
    s = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'engine', 'deal.c'); o = os.path.join(os.environ.get('W2N_TMP', '/tmp'), 'w2n_deal.so')
    if not os.path.exists(o) or os.path.getmtime(o) < os.path.getmtime(s): subprocess.check_call(['gcc', '-O3', '-shared', '-fPIC', '-w', '-o', o + '.%d' % os.getpid(), s, '-lm']); os.replace(o + '.%d' % os.getpid(), o)
    e = ctypes.CDLL(o); e.deal.restype = e.box.restype = ctypes.c_longlong; return e
def look(B, a, u, step=64):
    """-> units {key: number}, points [(area, x, y)], rows (16 * point + direction, unit, dots), textures of the units; {area: dots of every texture in a view}, views, worst; B.sight: areas seen from an area.  All doors open, then all floors at their lowest, then all doors closed.  B.words must hold textures"""
    S = B.map.sectors; n = len(B.names); keep = u.H.copy(); u.set(TEXON=0); low, pts, shut = slots.eyes(B, step, keep); U, at, tex, R = {}, {}, [], []; B.sight = {}; views = 0; worst = dict(VISN=0, FETCH=0, LINE=0, LATE=0, MISSING=0, LOST=0)
    for down, closed in [(0, 0)] + [(1, 0)] * bool(low) + [(0, 1)] * bool(shut):
        slots.pose(B, u, keep, low, down, closed)
        for s, l in sorted(pts.items()):
            if closed and s in shut: continue
            for x, y in l:
                X, Z = build.eng(B, (x, y)); v = at.setdefault((s, x, y), len(at)) * 16
                for w in range(16):
                    u.camera(X, Z, ((low.get(s, S[s].floor) if down else S[s].floor) + 41) * 2, w * math.pi / 8); st = u.frame(); k = u.kind[:DOTS]; m = k > 0; q, c = np.unique(np.where(k < 3, u.own[:DOTS].astype(int) * 128 + (u.id[:DOTS].astype(int) - 10000 & 127), u.id[:DOTS])[m] * 8 + k[m], return_counts=True)
                    if not w & 1:
                        views += 1; B.sight.setdefault(s, set()).update(int(q) for q in u.vis[:st['VISN'], 24])
                        for e in worst: worst[e] = max(worst[e], st[e])
                    for e, z in zip(q.tolist(), c.tolist()):
                        i, k_ = e >> 3, e & 7
                        if k_ > 2: t = int(a[i, 15 if k_ == 4 else 14]); key = i, int(k_ == 4)
                        else: t = i & 127; w_ = B.nodes[i >> 8]; key = -1 - (w_.B if i >> 7 & 1 else w_.F), k_, t
                        if 0 < t < n and i >= 0:
                            if key not in U: U[key] = len(U); tex.append(t)
                            R.append((v + w, U[key], z))
    for s in B.sight: B.sight[s] = {q for i in B.sight[s] for q in (B.nodes[i].F, B.nodes[i].B) if q is not None} | {s}
    u.H[:] = keep; u.set(TEXON=1); at, R = list(at), np.array(R, np.int32); V = {k[0]: np.zeros(n) for k in at}; A = np.array([k[0] for k in at])[R[:, 0] // 16]; k = R[:, 0] % 2 == 0; T = np.array(tex)[R[:, 1]]
    for s in V: V[s] = np.bincount(T[k & (A == s)], R[k & (A == s), 2] / 8, minlength=n)
    return (U, at, R, tex), V, views, worst
def unlike(B):
    """0 to 255: how strikingly texture j stands in the place of i: difference of the means, and colours i does not have"""
    n = len(B.names); L, W = [None], [None]; D = np.zeros((n, n)); near = lambda a, wa, b, wb: (wa * np.sqrt(((a[:, None] - b[None]) ** 2).sum(-1))[:, wb > .02].min(1)).sum()
    for i in range(1, n): L.append(np.array(B.texlab[i])[:, :3] * [1, 1.6, 1.6]); W.append(np.array([(np.array(B.tex[i]) == c).mean() for c in range(4)]))
    M = np.array([[0, 0, 0]] + [(L[i] * W[i][:, None]).sum(0) for i in range(1, n)])
    for i in range(1, n):
        for j in range(1, n):
            if i != j: D[i, j] = min(1, .12 + 3 * np.sqrt(((M[i] - M[j]) ** 2).sum()) + 5 * near(L[j], W[j], L[i], W[i]) + 2 * near(L[i], W[i], L[j], W[j]))
    d = slots.marks(B); return np.round(np.where(d[:, None] | d[None], np.maximum(D, .8 * (D > 0)), D) * 255).astype(np.int32), d
def alike(B):
    """error of a wall that is drawn from its first 64 x 64 units only; flats 0"""
    e = np.zeros(len(B.names))
    for i in range(1, len(e)):
        if i in B.small: continue
        L = np.array([B.texlab[i][k] for k in range(4)]).reshape(4, -1)[:, :3]; p = L[np.asarray(B.tex[i]).reshape(-1)[:1024].reshape(32, 32)]; e[i] = np.sqrt((((p - np.tile(p[:16, :16], (2, 2, 1))) * [1, 1.6, 1.6]) ** 2).sum(2)).mean()
    return e
class Deal:
    """views by area, square and direction: weight of every unit"""
    def __init__(s, B, seen):
        U, at, R, tex = seen; f = lambda k: (k[0], int(k[1] - B.x0) // 128, int(B.y0 - k[2]) // 128); s.B = B; s.U = U; s.tx = np.array(tex, np.int32); n = len(B.names); s.cells = sorted({f(k) for k in at}); no = {c: i for i, c in enumerate(s.cells)}; idx = np.array([no[f(k)] for k in at]); v, u, z = R[:, 0], R[:, 1], R[:, 2].astype(float); s.at, s.R, s.idx = at, R, idx
        q, inv = np.unique(v.astype(np.int64) * n + s.tx[u], return_inverse=True); p = np.bincount(inv, z)[inv]; w = z / DOTS * (p / DOTS) ** -.45 * np.minimum(1, p / 40)
        c, d = idx[v // 16] * 16, v % 16; K = np.concatenate([(c + (d + e & 15)) * np.int64(len(tex)) + u for e in (0, 1, -1)]); q, inv = np.unique(K, return_inverse=True); w = np.bincount(inv, np.concatenate([w * .7, w * .2, w * .2])) / np.sqrt(np.bincount(idx, minlength=len(s.cells)))[(q // len(tex)) // 16]
        w = np.round(w * 20000).astype(np.int64); ok = w > 0; s.c, s.u, s.w = (q[ok] // len(tex)).astype(np.int32), (q[ok] % len(tex)).astype(np.int32), w[ok].astype(np.int32)
        sky = np.zeros(len(at) * 16); np.add.at(sky, v, z); sky = np.abs(sky - np.round(sky / DOTS) * DOTS) > 60; sky = sky.reshape(-1, 16); sky |= np.roll(sky, 1, 1) | np.roll(sky, -1, 1); s.sky = np.zeros((len(s.cells), 16), bool); np.logical_or.at(s.sky, idx, sky); s.D, s.marks = unlike(B)
    def find(s, seed=1):
        B, n, N, C = s.B, len(s.B.names), len(s.tx), len(s.cells) * 16; e = alike(B); small = np.array([i in B.small for i in range(n)]); glow = s.marks | np.array([str(x).startswith(('LITE', 'TLITE', 'DOOR')) or x in NOTBLACK.get(B.map.name, ()) for x in B.names]); sw = np.array([str(x).startswith(('SW1', 'SW2')) for x in B.names]); may = small | (e <= .0005) & ~s.marks
        s.small = may; low = np.where(may, 0, SMALL)[s.tx].astype(np.uint8); high = np.where(glow, SMALL + BIG, 16)[s.tx].astype(np.uint8); area = np.array([c[0] for c in s.cells]); A, ai = np.unique(area, return_inverse=True); o = np.argsort(s.u, kind='stable'); V = dict(vs=np.searchsorted(s.c, np.arange(C + 1)), vu=s.u, vw=s.w, us=np.searchsorted(s.u[o], np.arange(N + 1)), uc=s.c[o], tx=s.tx, D=s.D, areaof=np.repeat(ai, 16))
        q, inv = np.unique(s.u.astype(np.int64) * len(A) + ai[s.c // 16], return_inverse=True); q = q[np.bincount(inv, s.w) >= 400]; V.update(as_=np.searchsorted(q // len(A), np.arange(N + 1)), aa=q % len(A)); V = {k: np.ascontiguousarray(x, np.int32) for k, x in V.items()}; V.update(low=low, high=high, sky=np.ascontiguousarray(s.sky.ravel(), np.uint8))
        j = Job(C, N, n, len(A), *[V[k].ctypes.data for k in 'vs vu vw us uc tx D areaof as_ aa low high sky'.split()], int(RULE * ONE)); r = np.random.default_rng(seed); first = r.integers(0, 1 << 20, n); a = (low + first[s.tx] % (high - low)).astype(np.int32)
        s.cost = lib().deal(ctypes.byref(j), a.ctypes.data_as(ctypes.c_void_p), ITS, ctypes.c_double(HEAT), ctypes.c_uint64(seed)) / ONE; return a
    def rules(s, a, least=None):
        """-> rows {area: 16 textures}, boxes {area: [(place, texture, y0, y1, x0, x1, first direction, how many)]} counted from the area's first square, {area: that square}, what lies there [square, direction, place]"""
        least = round((LEAST if least is None else least) * ONE); L_ = lib(); C = len(s.cells); area = np.array([c[0] for c in s.cells]); pos = np.array([c[1:] for c in s.cells]); T = len(s.B.names); show = np.zeros((C, 16, 16), int); rows, boxes, first = {}, {}, {}; al = a[s.u]; o = np.zeros(6, np.int32); W = []
        for p in range(16): k = al == p; j, inv = np.unique(s.tx[s.u[k]], return_inverse=True); m = np.zeros((C * 16, len(j)), np.int64); np.add.at(m, (s.c[k], inv), s.w[k]); W.append((j, m.reshape(C, 16, -1)))
        def solve(G):
            q = np.flatnonzero(np.isin(area, G)); x0, y0 = pos[q].min(0); ix, iy = np.minimum(pos[q] - (x0, y0), 15).T; w, h = ix.max() + 1, iy.max() + 1; sk = s.sky[q]; row = [0] * 16; out = []; lie = np.zeros((len(q), 16, 16), int); cost = 3 * least
            for p in range(16):
                j, m = W[p]; m = m[q]; use = m.any((0, 1)); J = j[use].tolist(); m = m[:, :, use]; hs = p >= SMALL + BIG and sk.any()
                if hs: e = np.where(sk[..., None], (m.sum(2) * 230 + ONE // 2)[..., None], m @ s.D[np.ix_(J, J)].astype(np.int64)); e = np.concatenate([e, np.where(sk, 0, m.sum(2) * 230)[..., None]], 2); J.append(-1); b = len(J) - 1
                elif J: e = m @ s.D[np.ix_(J, J)].astype(np.int64); b = int(np.minimum(e, ONE // 2).sum((0, 1)).argmin())
                else: continue
                now = e[:, :, b].copy(); row[p] = J[b]; lay = np.full(now.shape, J[b])
                for _ in range(99):
                    best = 0, 0, None
                    for t in range(len(J)):
                        g = np.zeros((h, w, 16), np.int32); np.add.at(g, (iy, ix), np.clip(now - e[:, :, t], -1 << 28, 1 << 28).astype(np.int32) // 64)
                        if g.max() > 0:
                            v = L_.box(g.ctypes.data_as(ctypes.c_void_p), int(h), int(w), o.ctypes.data_as(ctypes.c_void_p))
                            if v > best[0]: best = v, t, o.tolist()
                    v, t, r = best
                    if r is None or v * 64 < least: break
                    g = np.zeros((16, 16, 16), np.int64); np.add.at(g, (iy, ix), np.clip(now - e[:, :, t], -1 << 28, 1 << 28) // 64)     # as wide as it can be for nothing: such boxes look alike and pack well
                    for k, x in ((4, (0, 16)), (0, (0, r[1])), (1, (r[0], 15)), (2, (0, r[3])), (3, (r[2], 15))):
                        z = list(r)
                        if k == 4: z[4:] = x
                        else: z[k & 2:(k & 2) + 2] = (0, z[k + 1]) if k in (0, 2) else (z[k - 1], 15)
                        if g[np.ix_(range(z[0], z[1] + 1), range(z[2], z[3] + 1), [d & 15 for d in range(z[4], z[4] + z[5])])].sum() >= v * WIDER: r = z
                    m2 = np.zeros(now.shape, bool); m2[np.ix_((iy >= r[0]) & (iy <= r[1]) & (ix >= r[2]) & (ix <= r[3]), [d & 15 for d in range(r[4], r[4] + r[5])])] = 1; now = np.where(m2, e[:, :, t], now); lay[m2] = J[t]; out.append((p, J[t], *r)); cost += least
                lie[:, :, p] = lay; cost += int(np.minimum(now, ONE // 2).sum())
            return cost, row, out, (int(x0), int(y0)), q, lie
        A = np.unique(area).tolist(); G = {k: (x,) for k, x in enumerate(A)}; R = {k: solve(g) for k, g in G.items()}; span = lambda g: pos[np.isin(area, g)]; at = {k: {(int(x) + i, int(y) + j) for x, y in span(g) for i in (0, 1) for j in (0, 1)} for k, g in G.items()}; Q = {}
        def pair(i, k):                                                          # neighbours with one list and one row for both, where that is worth more than it costs
            z = np.array(list(at[i] | at[k])); 
            if at[i] & at[k] and (np.ptp(z, 0) <= 16).all(): r = solve(G[i] + G[k]); d = (R[i][0] + R[k][0] - r[0]) * (len(r[2]) <= max(CAP, len(R[i][2]), len(R[k][2]))); d > 0 and Q.update({(i, k): (d, r)})
        for i in G:
            for k in G: i < k and pair(i, k)
        while Q:
            i, k = max(Q, key=lambda x: (Q[x][0], x)); r = Q[i, k][1]; n = max(G) + 1; G[n] = G.pop(i) + G.pop(k); at[n] = at[i] | at[k]; R[n] = r; Q = {x: v for x, v in Q.items() if not {i, k} & set(x)}
            for x in list(G): x != n and pair(x, n)
        for k, g in G.items():
            _, row, out, f, q, lie = R[k]; show[q] = lie
            for x in g: rows[x] = row; first[x] = f; boxes.update({x: out} if out else {})
        return rows, boxes, first, show
    def wrong(s, a, show):
        """share of the views with a striking wrong patch: dots times error over 12, 36, 120 (40, 120, 400 dots of a middling error)"""
        v, u, z = s.R.T; g = show[s.idx[v // 16], v % 16, a[u]]; e = np.where(g == s.tx[u], 0, np.where(g < 0, 230, s.D[s.tx[u], np.maximum(g, 0)])) / 255; e = np.bincount(v, e * z * (e > .2), minlength=len(s.at) * 16); return [round(float((e > l).mean()), 4) for l in (12, 36, 120)], float((e > 0).mean())
def places(B, V, D, a):
    """-> place of (node, 0 lower or 1 upper) and of (area, 1 ceiling or 2 floor), for textures and units nobody saw too"""
    n = len(B.names); T = B.fnum; S = B.map.sectors; L, _ = unlike(B); got = {}; [got.setdefault(int(t), {}).update({int(p): got.get(int(t), {}).get(int(p), 0) + int(w)}) for t, p, w in zip(D.tx, a, np.bincount(D.u, D.w, minlength=len(a)))]; most = {t: max(sorted(q), key=lambda p: q[p]) for t, q in got.items()}
    for t in range(1, n):
        if t not in most: q = [x for x in got if most[x] < SMALL + BIG and (most[x] < SMALL) == bool(D.small[t])]; most[t] = most[min(q, key=lambda x: (int(L[t, x]), x))]
    at = {k: int(a[i]) for k, i in D.U.items()}; W = {}; F = {}
    for i, w in enumerate(B.nodes):
        for k, t in ((0, w.lt), (1, w.ut)):
            if t and t < n: W[i, k] = at.get((i, k), W[i, 0] if k and t == w.lt else most[t])
    for i, s in enumerate(S):
        for k, t in ((1, T[s.ctex]), (2, T[s.ftex])):
            if t < n: F[i, k] = at.get((-1 - i, k, t), most[t])
    return W, F
