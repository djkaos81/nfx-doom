# SPDX-License-Identifier: GPL-2.0-or-later
"""sight.py: what can be seen from every region of a map: an area, or what of it lies in one cell of a grid.  Calculated in sees.c, exactly, on the plane.  GPL-2.0-or-later"""
import ctypes, os, subprocess, tempfile
from multiprocessing import Pool, current_process
import numpy as np
def csees():
    """sees.c, compiled when needed"""
    h = os.path.dirname(os.path.abspath(__file__)) + '/sees.c'; o = f'{tempfile.gettempdir()}/sees-{int(os.path.getmtime(h))}.so'
    if not os.path.exists(o): subprocess.check_call([os.environ.get('CC', 'gcc'), '-O2', '-ffp-contract=off', '-shared', '-fPIC', '-o', f'{o}.{os.getpid()}', h, '-lm']); os.replace(f'{o}.{os.getpid()}', o)
    return ctypes.CDLL(o)
def regions(M, v, l, size=None):
    """-> regions (area, box x0, y0, x1, y1, cell x, y), more corners to look from.  The boxes are a unit larger than the cells: corners on slanted lines are rounded.  size None: areas as they are"""
    n = len(M.S); big = 1 << 20
    if not size: return [(s, -big, -big, big, big, 0, 0) for s in range(n)], []
    E = [[] for _ in range(n)]; cells = [set() for _ in range(n)]; cor = set(); R = []
    for a, b, f, k, _ in l.tolist():
        for s in {f, k} - {-1}: E[s].append((v[a].tolist(), v[b].tolist()))
    def meets(a, b, box):
        t0, t1 = 0., 1.
        for d, o, u, w in ((b[0] - a[0], a[0], box[0], box[2]), (b[1] - a[1], a[1], box[1], box[3])):
            if d == 0:
                if o < u or o > w: return False
                continue
            p, q = sorted(((u - o) / d, (w - o) / d)); t0 = max(t0, p); t1 = min(t1, q)
        return t0 <= t1
    for s in range(n):
        if not E[s]: R.append((s, -big, -big, big, big, 0, 0)); continue
        X, Y = zip(*(p for e in E[s] for p in e)); box = lambda x, y: (x * size - 1, y * size - 1, x * size + size + 1, y * size + size + 1)
        for x in range((min(X) - 1) // size, (max(X) + 1) // size + 1):
            for y in range((min(Y) - 1) // size, (max(Y) + 1) // size + 1):
                if any(meets(a, b, box(x, y)) for a, b in E[s]) or M.sector(x * size + size / 2 + .3, y * size + size / 2 + .3) == s: cells[s].add((x, y))
        if len(cells[s]) > 1:
            for a, b in E[s]:
                for i in (0, 1):
                    p, q = sorted((a[i], b[i]))
                    for g in range(p // size * size, q + 1, size):
                        if p < g < q: o = round(a[1 - i] + (b[1 - i] - a[1 - i]) * (g - a[i]) / (b[i] - a[i])); cor.add((g, o) if i == 0 else (o, g))
            cor |= {(x * size, y * size) for x, y in cells[s] if M.sector(x * size + .1, y * size + .1) == s}
        R += [(s, *box(x, y), x, y) for y, x in sorted((y, x) for x, y in cells[s])]
    return R, sorted(cor - {tuple(p) for p in v.tolist()})
def part(a):
    v, l, n, R, cor, q, k, N = a; aa = np.zeros((len(R), (n + 7) // 8), np.uint8); at = np.zeros((len(R), (len(q) + 7) // 8 or 1), np.uint8); r = np.array([z[:5] for z in R], np.int32); c = np.array(cor or [(0, 0)], np.int32); p = lambda a: ctypes.c_void_p(a.ctypes.data)
    csees().sees(len(v), p(v), len(l), p(l), n, len(R), p(r), len(cor), p(c), len(q), p(q), p(aa), p(at), k, N); return aa, at
def sees(M, v, l, things=(), size=None):
    """-> regions, for each a row of bits for the areas, and one for the things (x, y, half width), of which something can be seen from anywhere in it"""
    n = len(M.S); R, cor = regions(M, v, l, size); q = np.array([tuple(int(k) for k in t) for t in things], np.int32).reshape(-1, 3); csees()
    if size and not current_process().daemon:
        with Pool() as p: o = p.map(part, [(v, l, n, R, cor, q, k, 16) for k in range(16)], chunksize=1)
    else: o = [part((v, l, n, R, cor, q, 0, 1))]
    a, t = (np.bitwise_or.reduce([r[k] for r in o]) for k in (0, 1))
    for i, r in enumerate(R): a[i, r[0] >> 3] |= 1 << (r[0] & 7)
    return R, a, t
def join(M, R, A, B, size, lam):
    """cells of an area that see nearly the same become one.  A, B: bits of every region, areas and things.  -> [area, cells, areas, things]"""
    of = {}; out = []; A = A.astype(bool); B = B.astype(bool)
    for i, r in enumerate(R): of.setdefault(r[0], []).append(i)
    for s, I in of.items():
        C = [[[R[i][5:]], A[i], B[i], sum(M.sector(R[i][5] * size + x + .3, R[i][6] * size + y + .3) == s for x in range(16, size, 32) for y in range(16, size, 32)) if len(I) > 1 else 0] for i in I]
        vain = lambda p, q: p[3] * ((q[2] & ~p[2]).sum() + .15 * (q[1] & ~p[1]).sum()) + q[3] * ((p[2] & ~q[2]).sum() + .15 * (p[1] & ~q[1]).sum())
        while len(C) > 1:
            v, i, j = min((vain(C[i], C[j]), i, j) for i in range(len(C)) for j in range(i))
            if v > lam: break
            p, q = C[j], C.pop(i); C[j] = [p[0] + q[0], p[1] | q[1], p[2] | q[2], p[3] + q[3]]
        out += [[s, *c[:3]] for c in C]
    return out
