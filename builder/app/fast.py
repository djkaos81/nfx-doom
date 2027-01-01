# SPDX-License-Identifier: GPL-2.0-or-later
"""What the changed tools (changes.py) ask for: a step in C, and the kept outcome of a search with chance in it."""
import ctypes, json, os
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); BIN = os.environ.get('BUILDER_BIN') or os.path.join(H, 'bin'); KEEP = os.environ.get('BUILDER_KEEP'); _libs = {}
def lib(n):
    if n not in _libs: _libs[n] = ctypes.CDLL(os.path.join(BIN, n + '.lib'))
    return _libs[n]
def rays(p, q, w):
    """can the points q be seen from p past the walls w (corners x, y, ways x, y)?"""
    f = lib('rays').clear_ways; f.restype = None; q = np.ascontiguousarray(q, float); w = np.ascontiguousarray(w, float); o = np.empty(len(q), np.uint8); P = lambda a: ctypes.c_void_p(a.ctypes.data); f(ctypes.c_double(p[0]), ctypes.c_double(p[1]), len(q), P(q), w.shape[1], P(w), P(o)); return o.astype(bool)
def pack(b):
    import hashlib, rz
    f = os.path.join(os.environ['M20_TMP'], 'packed-' + hashlib.sha256(b).hexdigest()[:32])
    if os.path.exists(f): return open(f, 'rb').read()
    z = rz.pack(b); open(f, 'wb').write(z); return z
def _file(m): return os.path.join(H, 'choices', 'groups-%s.json' % m)
def groups(m): return None if KEEP else np.array(json.load(open(_file(m))))
def groups_are(m, cl):
    if KEEP: json.dump([int(v) for v in cl], open(_file(m), 'w'), separators=(',', ':'))
    return cl
def palettes(page):
    """the colours of the page between the levels: kept too"""
    f = os.path.join(H, 'choices', 'page.json'); plain = page.palettes; kept = [] if KEEP else json.load(open(f))
    def g(*a, **k):
        if not KEEP: return kept.pop(0)
        kept.append(plain(*a, **k)); json.dump(kept, open(f, 'w'), separators=(',', ':')); return kept[-1]
    page.palettes = g
def _c(f, *a):
    g = getattr(lib('effects'), f); g.restype = None; g(*[ctypes.c_void_p(x.ctypes.data) if isinstance(x, np.ndarray) else ctypes.c_double(x) if isinstance(x, float) else ctypes.c_longlong(int(x)) for x in a])
def chip(T, vol, nz, first, S, once, same): T, vol, nz = (np.ascontiguousarray(a, np.int64) for a in (T, vol, nz)); o = np.zeros(S); _c('chip', *T.shape[:2], nz.shape[1], T, vol, nz, float(first), S, once, same, o); return o
def steps(x, h, up, down, skip, n): x, h = (np.ascontiguousarray(a, float) for a in (x, h)); o = np.zeros(n); _c('steps', len(x), x, len(h), h, up, down, skip, n, o); return o
def sections(sos, x, z): x = np.array(x, float); z = np.array(z, float); _c('sections', len(sos), np.ascontiguousarray(sos, float), len(x), x, z); return x
def icm(A, b, l, x): A, b, l = (np.ascontiguousarray(q, float) for q in (A, b, l)); x = np.array(x, np.int64); z = np.zeros(len(b)); _c('icm', len(b), len(l), A, b, l, x, z); return z, x
def deal():
    e = lib('deal'); e.box.restype = ctypes.c_longlong; return e
def look(B, a, u, step=64):
    """wad2nes/deal.py look() with the counting in C (walk.c)"""
    import math
    from wad2nes import build, slots
    S = B.map.sectors; n = len(B.names); keep = u.H.copy(); u.set(TEXON=0); low, pts, shut = slots.eyes(B, step, keep); at = lambda x: ctypes.c_void_p(x.ctypes.data); U, P, tex, R = {}, {}, [], []; B.sight = {}; views = 0
    turns, spot = u.e.turns, u.e.spot; turns.restype = spot.restype = None; turns(at(np.array([[round(f(w * math.pi / 8) * 16384) for f in (math.sin, math.cos)] for w in range(16)], np.int32)))
    T = a[:, 14:16].tolist(); worst = np.zeros(6, np.int32); seen = {}; o = np.zeros((1 << 16, 2), np.int32); many = np.zeros(16, np.int32); F = [(-1 - (w.F if w.F is not None else -1), -1 - (w.B if w.B is not None else -1)) for w in B.nodes]; known = {}
    def unit(e):
        """number of the piece that these dots belong to, None: sky and the like"""
        i, k = e >> 3, e & 7
        if k > 2: t = T[i][k == 4]; key = i, int(k == 4)
        else: t = i & 127; key = F[i >> 8][i >> 7 & 1], k, t
        if not 0 < t < n: return None
        if key not in U: U[key] = len(U); tex.append(t)
        return U[key]
    for down, closed in [(0, 0)] + [(1, 0)] * bool(low) + [(0, 1)] * bool(shut):
        slots.pose(B, u, keep, low, down, closed)
        for s, l in sorted(pts.items()):
            if closed and s in shut: continue
            for x, y in l:
                X, Z = build.eng(B, (x, y)); v = P.setdefault((s, x, y), len(P)) * 16; views += 8; spot(int(X), int(Z), int(((low.get(s, S[s].floor) if down else S[s].floor) + 41) * 2), at(o), len(o), at(many), at(seen.setdefault(s, np.zeros(4096, np.uint8))), at(worst)); i = 0
                for w, m in enumerate(many.tolist()):
                    for e, z in o[i:i + m].tolist():
                        q = known[e] if e in known else known.setdefault(e, unit(e))
                        if q is not None: R.append((v + w, q, z))
                    i += m
    for s, q in seen.items(): B.sight[s] = {x for i in np.flatnonzero(q) for x in (B.nodes[i].F, B.nodes[i].B) if x is not None} | {s}
    u.H[:] = keep; u.set(TEXON=1); P, R = list(P), np.array(R, np.int32); A = np.array([k[0] for k in P])[R[:, 0] // 16]; k = R[:, 0] % 2 == 0; T = np.array(tex)[R[:, 1]]
    V = {s: np.bincount(T[k & (A == s)], R[k & (A == s), 2] / 8, minlength=n) for s in dict.fromkeys(k[0] for k in P)}
    return (U, P, R, tex), V, views, dict(zip(('VISN', 'FETCH', 'LINE', 'LATE', 'MISSING', 'LOST'), map(int, worst)))
