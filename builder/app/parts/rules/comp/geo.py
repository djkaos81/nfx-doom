# SPDX-License-Identifier: GPL-2.0-or-later
"""geo.py: from a neutral map to squares of 128 units with ready lists.
Lists for walking (radius R): what a body whose centre is in this square may touch.  Local coordinates there: whole units, square = 32..159 (margin 32).
Lists for sight: walls and openings cut at the square.  Local coordinates there: half units, square = 0..255.
Heights: 8 bits in steps of 2 units.  GPL-2.0-or-later"""
import math
CELL, MARG, SC = 128, 32, 181
SOLID, OPEN, DYN, THING, ITEM, TRIG = 0, 1, 2, 3, 4, 5            # kinds of records; type byte = kind * 3 + shape + 1, shape 0 upright rectangle, 1 slanted, 2 slanted with x mirrored
class Map:
    def __init__(s, m, dyn=(), special=None):
        s.m = m; V = m['vertices']; used = {v for l in m['lines'] for v in (l['v1'], l['v2'])}; xs = [V[i][0] for i in used]; ys = [V[i][1] for i in used]; s.dyn = set(dyn); s.sid = special or {}
        ax = [V[l['v1']][0] for l in m['lines'] if V[l['v1']][0] == V[l['v2']][0]]; ay = [V[l['v1']][1] for l in m['lines'] if V[l['v1']][1] == V[l['v2']][1]]
        pick = lambda lo, A: next(o for o in [4, 12, 20, 28, 36, 44, 52, 60, 2, 6, 3, 5, 7, 1] + list(range(8, 128)) if not any((a - (lo - CELL + o)) % CELL == 0 for a in A))       # no upright wall on the border of a square
        s.x0 = min(xs) - CELL; s.x0 += pick(min(xs), ax); s.y0 = min(ys) - CELL; s.y0 += pick(min(ys), ay); s.V = [(x - s.x0, y - s.y0) for x, y in V]
        s.nx = (max(xs) - s.x0) // CELL + 2; s.ny = (max(ys) - s.y0) // CELL + 2; assert s.nx <= 63 and s.ny <= 63, 'map too large'
        s.S = m['sectors']; F = [q['floor'] for q in s.S]; s.h0 = min(F) - 4
        if max(F) - s.h0 > 508: raise ValueError('floors span more than 504 units')
        s.L = [dict(l, i=i, a=s.V[l['v1']], b=s.V[l['v2']]) for i, l in enumerate(m['lines']) if V[l['v1']] != V[l['v2']]]
        s.near, s.block = {}, []                  # block: solid decorations (x, y, half width)
        for l in s.L:
            for cy in range((min(l['a'][1], l['b'][1]) - 40) // CELL, (max(l['a'][1], l['b'][1]) + 40) // CELL + 1):
                for cx in range((min(l['a'][0], l['b'][0]) - 40) // CELL, (max(l['a'][0], l['b'][0]) + 40) // CELL + 1): s.near.setdefault((cx, cy), []).append(l)
    def h(s, v): return max(0, min(255, (v - s.h0) // 2))
    def sector(s, x, y):
        best = None
        for l in s.L:
            (ax, ay), (bx, by) = l['a'], l['b']
            if (ax > x) == (bx > x): continue
            yy = ay + (x - ax) / (bx - ax) * (by - ay)
            if yy >= y and (best is None or yy < best[0]): best = (yy, l)
        if not best: return -1
        l = best[1]; (ax, ay), (bx, by) = l['a'], l['b']
        return l['front'] if (bx - ax) * (y - ay) - (by - ay) * (x - ax) < 0 else l['back']
    # ---- payload of a line: (kind, bytes) or None when nobody notices it
    def opening(s, l, mon):
        f, b = l['front'], l['back']; F = l['flags']
        if b < 0 or F & 1 or mon and F & 2: return SOLID, []
        if f in s.dyn or b in s.dyn or l['i'] in s.sid: return DYN, [f, b, s.sid.get(l['i'], 0)]
        p, q = s.S[f], s.S[b]
        if p['floor'] == q['floor'] and p['ceil'] == q['ceil']: return None
        return OPEN, [s.h(max(p['floor'], q['floor'])), s.h(min(p['ceil'], q['ceil']))] + ([s.h(min(p['floor'], q['floor']))] if mon else [])
    def rect(s, X, Y, x0, x1, y0, y1):
        q = [max(0, min(255, int(v))) for v in (x0 - X, x1 - X, y0 - Y, y1 - Y)]
        return q if q[1] > MARG and q[0] < MARG + CELL and q[3] > MARG and q[2] < MARG + CELL else None
    def walk(s, cx, cy, R, mon, things=(), items=(), trig=()):
        """records of one square; things: (id, x, y, half width) in local map units, items the same"""
        X, Y = cx * CELL - MARG, cy * CELL - MARG; out = []
        for l in s.near.get((cx, cy), []):
            o = s.opening(l, mon)
            if o is None: continue
            (ax, ay), (bx, by) = l['a'], l['b']; r = s.rect(X, Y, min(ax, bx) - R, max(ax, bx) + R, min(ay, by) - R, max(ay, by) + R)
            if not r: continue
            if ax == bx or ay == by: out.append([o[0] * 3 + 1] + r + o[1]); continue
            d = s.slant(X, Y, l, R)
            if d is None: continue
            out.append([o[0] * 3 + 2 + d[0]] + r + d[1] + o[1])
        for x, y, w in s.block:
            r = s.rect(X, Y, x - w - R, x + w + R, y - w - R, y + w + R)
            if r: out.append([SOLID * 3 + 1] + r)
        for i, x, y, w in things:
            r = s.rect(X, Y, x - w - R, x + w + R, y - w - R, y + w + R)
            if r: out.append([THING * 3 + 1] + r + [i])
        for i, x, y, w in items:
            r = s.rect(X, Y, x - w - R, x + w + R, y - w - R, y + w + R)
            if r: out.append([ITEM * 3 + 1] + r + [i])
        for i, l in trig:
            (ax, ay), (bx, by) = l['a'], l['b']; r = s.rect(X, Y, min(ax, bx) - 12 * (ax == bx), max(ax, bx) + 12 * (ax == bx), min(ay, by) - 12 * (ay == by), max(ay, by) + 12 * (ay == by))
            if not r: continue
            if ax == bx: out.append([TRIG * 3 + 1] + r + [0, ax - X, i])
            elif ay == by: out.append([TRIG * 3 + 1] + r + [1, ay - Y, i])
            else:
                n = math.hypot(bx - ax, by - ay); nx, ny = -(by - ay) / n, (bx - ax) / n
                if ny < 0: nx, ny = -nx, -ny
                mir = nx < 0; A, B = max(1, round(abs(nx) * SC)), max(1, round(ny * SC)); c = round(A * (255 - (ax - X) if mir else ax - X) + B * (ay - Y))
                if 0 <= c < 65536: out.append([TRIG * 3 + 2 + mir] + r + [A, B, c & 255, c >> 8, i])
        return out
    def slant(s, X, Y, l, R):
        """|nx| u' + |ny| v >= c0 and < c0 + w: inside the strip.  u' = u or 255 - u"""
        (ax, ay), (bx, by) = l['a'], l['b']; n = math.hypot(bx - ax, by - ay); nx, ny = -(by - ay) / n, (bx - ax) / n
        if ny < 0: nx, ny = -nx, -ny
        mir = nx < 0; A, B = max(1, round(abs(nx) * SC)), max(1, round(ny * SC)); u = lambda x: 255 - (x - X) if mir else x - X
        # constant from the point of the line nearest to the square, so that the rounding of the normal does no harm there
        t = max(0, min(1, ((X + 96 - ax) * (bx - ax) + (Y + 96 - ay) * (by - ay)) / n / n)); px, py = ax + t * (bx - ax), ay + t * (by - ay)
        c, w = A * u(px) + B * (py - Y), round((A + B) * R) or 1; e = [A * u(X + MARG + i * CELL) + B * (MARG + j * CELL) - c for i in (0, 1) for j in (0, 1)]
        if min(e) >= w or max(e) <= -w: return None
        c0 = round(c) - w; W = 2 * w
        if c0 < 0: W += c0; c0 = 0
        assert c0 < 65536 and 0 < W < 65536; return int(mir), [A, B, c0 & 255, c0 >> 8, W & 255, W >> 8]
    # ---- which area: a small tree of half planes for one square.  0 leaf area | 1 x | 2 y: threshold, skip, less..., rest | 3, 4 slanted: a, b, c lo, c hi, skip
    def tree(s, cx, cy):
        X, Y = cx * CELL - MARG, cy * CELL - MARG; sq = [(X + MARG, Y + MARG), (X + MARG + CELL, Y + MARG), (X + MARG + CELL, Y + MARG + CELL), (X + MARG, Y + MARG + CELL)]
        L = [l for l in s.near.get((cx, cy), []) if l['front'] != l['back']]
        def go(P, L):
            use = []
            for l in L:
                (ax, ay), (bx, by) = l['a'], l['b']; dx, dy = bx - ax, by - ay; n = math.hypot(dx, dy); e = [((x - ax) * dy - (y - ay) * dx) / n for x, y in P]; t = [((x - ax) * dx + (y - ay) * dy) / n for x, y in P]
                # does the wall itself run through the inside of this piece?
                C = clip(clip([(ax, ay), (bx, by)], 1, 0, -1e9) if 0 else P, dx / n, dy / n, (ax * dx + ay * dy) / n); C = clip(C, -dx / n, -dy / n, -(bx * dx + by * dy) / n) if len(C) > 2 else C
                if len(C) < 3: continue
                e = [((x - ax) * dy - (y - ay) * dx) / n for x, y in C]
                if min(e) < -.05 and max(e) > .05 and area(C) > .5: use.append((max(max(t) - min(t), 1), l, min(e), max(e)))
            if not use:
                mx, my = sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P); return [0, max(0, s.sector(mx + .013, my + .0171)) if s.sector(mx + .013, my + .0171) >= 0 else 255]
            def cost(q): l = q[1]; a, b = l['a'], l['b']; return (a[0] != b[0] and a[1] != b[1]) * 2 + sum(min(((x - a[0]) * (b[1] - a[1]) - (y - a[1]) * (b[0] - a[0])) for x, y in (k[1]['a'], k[1]['b'])) < 0 < max(((x - a[0]) * (b[1] - a[1]) - (y - a[1]) * (b[0] - a[0])) for x, y in (k[1]['a'], k[1]['b'])) for k in use) - min(1, math.hypot(b[0] - a[0], b[1] - a[1]) / 256)
            l = min(use, key=cost)[1]; (ax, ay), (bx, by) = l['a'], l['b']; rest = [q[1] for q in use if q[1] is not l]
            if ax == bx: lo, hi = go(clip(P, -1, 0, -ax), rest), go(clip(P, 1, 0, ax), rest); H = [1, ax - X]
            elif ay == by: lo, hi = go(clip(P, 0, -1, -ay), rest), go(clip(P, 0, 1, ay), rest); H = [2, ay - Y]
            else:
                d = s.slant(X, Y, l, 0.01) or s.slant(X, Y, l, 64); mir, (A, B, *_) = d; n = math.hypot(bx - ax, by - ay); t = max(0, min(1, ((X + 96 - ax) * (bx - ax) + (Y + 96 - ay) * (by - ay)) / n / n)); px, py = ax + t * (bx - ax), ay + t * (by - ay)
                c = max(0, min(65535, round(A * (255 - (px - X) if mir else px - X) + B * (py - Y)))); nx, ny = (-A if mir else A), B; k = nx * px + ny * py; lo, hi = go(clip(P, -nx, -ny, -k), rest), go(clip(P, nx, ny, k), rest); H = [3 + mir, A, B, c & 255, c >> 8]
            if lo == hi and lo[0] == 0: return lo
            if lo[0] == 0 and lo[1] == 255 and hi[0] == 0: return hi             # nobody stands behind a solid wall
            if hi[0] == 0 and hi[1] == 255 and lo[0] == 0: return lo
            assert len(lo) < 256; return H + [len(lo)] + lo + hi
        return go(sq, L)
    def sight(s, cx, cy):
        """1 upright x: x, y0, y1 | 2 level y: y, x0, x1 | 3, 4 slanted: x0, x1, y0, y1, a, b, c lo, c hi; then kind and what belongs to it: 0 wall: special | 1 opening: floor, ceiling | 2 moving: area, area, special"""
        X, Y = cx * CELL, cy * CELL; out = []
        for l in s.near.get((cx, cy), []):
            o = s.opening(dict(l, flags=0), 0); sp = s.sid.get(l['i'], 0)
            if o is None: continue
            pay = [0, sp] if o[0] == SOLID else [o[0]] + o[1]; (ax, ay), (bx, by) = l['a'], l['b']; t0, t1 = 0., 1.
            for p, d, lo in ((ax, bx - ax, X), (ay, by - ay, Y)):
                if d == 0:
                    if not lo <= p < lo + CELL: t0, t1 = 1, 0
                else: q = sorted(((lo - p) / d, (lo + CELL - p) / d)); t0, t1 = max(t0, q[0]), min(t1, q[1])
            if t1 <= t0: continue
            b8 = lambda v: max(0, min(255, round(v))); q = [((ax + t * (bx - ax) - X) * 2, (ay + t * (by - ay) - Y) * 2) for t in (t0, t1)]; x0, x1 = sorted((q[0][0], q[1][0])); y0, y1 = sorted((q[0][1], q[1][1]))
            if ax == bx: out.append([1, b8(x0), b8(y0), b8(y1)] + pay)
            elif ay == by: out.append([2, b8(y0), b8(x0), b8(x1)] + pay)
            else:
                n = math.hypot(bx - ax, by - ay); nx, ny = -(by - ay) / n, (bx - ax) / n
                if ny < 0: nx, ny = -nx, -ny
                mir = nx < 0; A, B = max(1, round(abs(nx) * 180)), max(1, round(ny * 180)); mx, my = (q[0][0] + q[1][0]) / 2, (q[0][1] + q[1][1]) / 2; c = max(0, min(65535, round(A * (255 - mx if mir else mx) + B * my)))
                out.append([3 + mir, b8(x0), b8(x1), b8(y0), b8(y1), A, B, c & 255, c >> 8] + pay)
        return out
def clip(P, a, b, c):
    out = []
    for i in range(len(P)):
        p, q = P[i], P[(i + 1) % len(P)]; u, v = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if u >= -1e-9: out.append(p)
        if u > 1e-9 and v < -1e-9 or u < -1e-9 and v > 1e-9: t = u / (u - v); out.append((p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1])))
    return out
def area(P): return abs(sum(P[i][0] * P[(i + 1) % len(P)][1] - P[(i + 1) % len(P)][0] * P[i][1] for i in range(len(P)))) / 2 if len(P) > 2 else 0
