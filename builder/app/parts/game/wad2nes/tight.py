# SPDX-License-Identifier: GPL-2.0-or-later
"""Figures of all maps in less picture memory, with no picture left out and no change in the chip or the kernel.
1. `top` is the figure's real top, not the next multiple of eight, so a near figure has at most seven empty rows (its near copy keeps every dot; the smaller copies are sampled again from the new top).
2. Pieces found inside others, or whose end is another's beginning, are stored once.
3. Pieces of one place (8 rows) go into the places left free between the walls, 4096 + 32 page + 3, 7 .. 31, in pages that the longest map does not use for walls 1,024 and up.
4. The free places of block 0 behind the status bar are used too.
Use: T = Tight(wad, chroma); T.colours(...), T.add(...) as in figs.Figures; figs.weapons(T); T.settle(rooms) fills T.pics, T.weapons and returns {place: 64 bytes}."""
import multiprocessing
from collections import defaultdict
import numpy as np
from . import figs
OUTLINE = {spr: live for spr, live, _ in figs.MONSTERS.values()}              # living monsters get a black outline
PICKUPS = {figs.THINGS[t][0] for t in (2014, 2015, 2011, 2012, 2018, 2019, 2007, 2048, 2008, 2049, 2001, 2002, 2003, 2005, 2010, 2046, 8, 2013, 2022, 2023, 2024, 2025, 2026, 2045, 5, 6, 13, 38, 39, 40, 2004, 2006, 17, 2047, 83) if t in figs.THINGS}      # "Outline all pickups"; barrels, lamps and bodies stay without
def places(rows):
    """n x 8 bytes, n a multiple of eight -> tuple of 64-byte places"""
    b = rows.tobytes(); return tuple(b[i:i + 64] for i in range(0, len(b), 64))
def canon(u):
    """dots -> the one shortest spelling, so that equal rows are equal bytes"""
    o = np.full((len(u), 8), 0xF0, np.uint8)
    for i, row in enumerate(u):
        e = np.flatnonzero(row); n = int(e[-1]) + 1 if len(e) else 0; x = k = 0
        while x < n:
            j = x
            while j < n and row[j] == row[x] and j - x < 16: j += 1
            o[i, k] = (j - x - 1) << 4 | row[x]; k += 1; x = j
    return o
def join(ps):
    """distinct pieces -> chains of places holding all of them, {piece: (chain, offset)}"""
    keep, idx, at = [], defaultdict(list), {}
    for p in sorted(set(ps), key=lambda p: (-len(p), p)):
        w = next(((i, j) for i, j in idx.get(p[0], ()) if keep[i][j:j + len(p)] == p), None)
        if w: at[p] = w; continue
        i = len(keep); keep.append(p); at[p] = i, 0
        for j, x in enumerate(p): idx[x].append((i, j))
    first = defaultdict(list); [first[p[0]].append(j) for j, p in enumerate(keep)]; ov = []
    for i, a in enumerate(keep):
        for m in range(1, len(a)): ov += [(m, i, j) for j in first.get(a[-m], ()) if j != i and keep[j][:m] == a[-m:]]
    nxt, prv, root = {}, {}, list(range(len(keep)))
    def f(x):
        while root[x] != x: x = root[x]
        return x
    for m, i, j in sorted(ov, key=lambda t: (-t[0], t[1], t[2])):
        if i not in nxt and j not in prv and f(i) != f(j): nxt[i] = j, m; prv[j] = i; root[f(i)] = f(j)
    chains, pos = [], {}
    for i in range(len(keep)):
        if i in prv: continue
        c = list(keep[i]); pos[i] = len(chains), 0
        while i in nxt: i, m = nxt[i]; pos[i] = len(chains), len(c) - m; c += keep[i][m:]
        chains.append(tuple(c))
    return chains, {p: (pos[i][0], pos[i][1] + j) for p, (i, j) in at.items()}
def outline(q):
    """one black dot around the body (colour 1 of a monster is black); where the picture ends with the body, its own last dots turn black"""
    e = np.pad(q, 1); b = e > 0; n = np.zeros_like(b); n[1:] |= b[:-1]; n[:-1] |= b[1:]; n[:, 1:] |= b[:, :-1]; n[:, :-1] |= b[:, 1:]; o = np.where(n & ~b, 1, e)[1:-1, 1:-1]
    for r in (0, -1): o[r] = np.where(q[r] > 0, 1, o[r]); o[:, r] = np.where(q[:, r] > 0, 1, o[:, r])
    return o
class Short(Exception): pass
DRIPS = (1, 0, 1, 3, 2, 0, 2, 2, 2, 2, 4, 5, 5, 4, 4, 3, 4, 2, 1, 0, 0, 0, 0, 0, 2, 3, 4, 5, 5, 4, 5, 4)      # at most eight runs a row.   how many steps of 8 lines each column of 8 dots of the melt (nes/melt.s) is behind
def drips():
    """the ragged edge: black down to the drips' ends, and everything below them; colour 1 is black in the sets of OUTLINE and of what lies about"""
    a = np.array([[r < 6 - e for e in DRIPS] for r in range(8)], np.uint8); b = np.array([[6 - e <= r < 6 for e in DRIPS] for r in range(8)], np.uint8); return [places(canon(u)) for u in (a, b)]
class Tight(figs.Figures):
    def settled(s, *a):
        """settle(), with as few shared distant pictures as it takes"""
        for n in range(0, 33, 2):
            try: s.short = 0; return s.settle(*a, less=n)
            except Short: pass
    def outlined(s, name): return name[:4] in PICKUPS or name[:4] in OUTLINE and name[4] in OUTLINE[name[:4]]        # living monsters; the dead lie there without
    def __init__(s, *a, **k): super().__init__(*a, **k); s.raw = {}; s.wide = {}; s.seen = {}
    def place(s, b): return b if isinstance(b, bytes) else bytes(b)                      # weapons: bytes until settle()
    def job(s, name, shift): return name, shift, s.variant(name, shift)
    def variant(s, name, shift):
        if (name, shift) in s.seen: return s.seen[name, shift]
        group, l, W, wide = s.raw[name]; g = s.groups[group]; p = s.wad.picture(l); y = [i for i in range(p.h) if any(d is not None for d in p.dots[i * p.w:i * p.w + p.w])]; h = y[-1] - y[0] + 1; H = -(-h // 8) * 8; r = None
        line = s.outlined(name)
        if shift <= H - h:
            x0 = p.left - W // 2; y0 = y[0] - shift; R = min(H, 64); r = dict(top=p.top - y0, h=H, copies=[])
            for rows, halves in ((R, wide), (R // 2, False), (R // 4, False), (R // 8, False)):
                if rows < 4: break
                c = []; q = [s.index(g, *figs.dots(p, a, b, y0, y0 + H, 32, rows, s.pal)) for a, b in ([(x0, x0 + W // 2), (x0 + W // 2, x0 + W)] if halves else [(x0, x0 + W)])]
                if line and rows > 8: q = np.split(outline(np.hstack(q)), len(q), 1)                # eight rows are too few for a line
                for v in q: u = np.zeros((-(-rows // 8) * 8, 32), np.uint8); u[:rows] = figs.unrun(figs.rows_of_runs(v, g.D)[0]); c.append(places(canon(u)))
                r['copies'].append((rows, c))
        s.seen[name, shift] = r; return r
    def add(s, name, group, l, wide=True, rect=None):
        assert rect is None
        if name in s.pics: return s.pics[name]
        p = s.wad.picture(l); half = max(p.left, p.w - p.left); wide = wide and half > 16;          # up to 16 to each side one piece of 32 columns shows as much as two
        W = 64 if wide else 32 if p.w <= 32 else -(-p.w // 8) * 8; s.raw[name] = group, l, W, wide; s.pics[name] = dict(w=W, lump=l, set=group); return s.pics[name]
    def phases(s):
        """up to seven empty rows on top are free: take the number that makes most places equal to places of other pictures"""
        blank = places(np.full((8, 8), 0xF0, np.uint8))[0]
        with multiprocessing.get_context('fork').Pool() as pool: s.seen.update(((n, k), v) for n, k, v in pool.starmap(s.job, [(n, k) for n in s.pics for k in range(8)], 16))       # 100 seconds on one core
        A = {n: [v for v in (s.variant(n, k) for k in range(8)) if v] for n in s.pics}; ch = dict.fromkeys(A, 0); P = lambda v: [p for _, c in v['copies'] for p in c]; use = defaultdict(int)
        def count(n, d):
            for x in {x for p in P(A[n][ch[n]]) for x in p}: use[x] += d
        def worth(v): q = P(v); return 10 * sum(len(p) for p in q if all(x == blank or use[x] > 0 for x in p)) + sum((p[0] == blank) + (p[-1] == blank) for p in q) + .1 * sum(use[x] > 0 for p in q for x in p)
        for n in A: count(n, 1)
        for n in A:
            if len(A[n]) > 1:
                count(n, -1); w = [worth(v) for v in A[n]]; k = max(range(len(w)), key=lambda k: (w[k], -k))
                if w[k] > w[ch[n]]: ch[n] = k
                count(n, 1)
        return {n: A[n][ch[n]] for n in A}
    def alike(s, V, late, room):
        """the smallest copies, eight rows for figures at most eight lines high: there are more of them than gaps between the walls.  Those of the same kind of monster that differ least share one place, until the gaps are enough"""
        small = defaultdict(list); longer = set()
        for n, v in V.items():
            if n[:4] in late: continue
            for r, c in v['copies']:
                for q in c: small[q[0]].append((n[:4], n)) if len(q) == 1 else longer.update(q)
        free = [x for x in small if x not in longer]; want = len(free) - room; s.shared = []
        if want <= 0: return
        g = {x: s.groups[s.raw[small[x][0][1]][0]] for x in free}; dots = {x: figs.unrun(np.frombuffer(x, np.uint8).reshape(-1, 8)) for x in free}; kind = {x: {k for k, _ in small[x]} for x in free}
        P = sorted((float(g[a].D[dots[a], dots[b]].sum()), i, j) for i, a in enumerate(free) for j, b in enumerate(free) if i != j and kind[a] == kind[b] and len(kind[a]) == 1 and next(iter(kind[a])) in ('POSS', 'SPOS', 'TROO', 'SARG')); gone, keep = {}, set()
        for d, i, j in P:
            if len(gone) >= want: break
            if i in gone or j in gone or i in keep: continue
            gone[i] = j; keep.add(j); s.shared.append(d)
        to = {free[i]: free[j] for i, j in gone.items()}
        for n, v in V.items():
            if n[:4] not in late: v['copies'] = [(r, [(to.get(q[0], q[0]),) if len(q) == 1 else q for q in c]) for r, c in v['copies']]
    def near(s, V, late, n):
        """the n distant pictures of two places (9 to 16 rows) that differ least from another one of the same monster take that one's place"""
        T = {}
        for m, v in V.items():
            if m[:4] in OUTLINE and m[:4] not in late:
                for r, c in v['copies']:
                    for q in c: len(q) == 2 and T.setdefault(q, []).append(m)
        L = list(T); dots = [figs.unrun(np.frombuffer(b''.join(q), np.uint8).reshape(-1, 8)) for q in L]; kind = [{m[:4] + str(m[4] in OUTLINE[m[:4]]) for m in T[q]} for q in L]
        P = sorted((float(s.groups[s.raw[T[L[i]][0]][0]].D[dots[i], dots[j]].sum()), i, j) for i in range(len(L)) for j in range(len(L)) if i != j and kind[i] == kind[j] and len(kind[i]) == 1); gone, keep = {}, set()
        for d, i, j in P:
            if len(gone) == n: break
            if i in gone or j in gone or i in keep: continue
            gone[i] = j; keep.add(j); s.shared.append((round(d, 2), T[L[i]][0], T[L[j]][0]))
        to = {L[i]: L[j] for i, j in gone.items()}
        for m, v in V.items(): v['copies'] = [(r, [to.get(q, q) for q in c]) for r, c in v['copies']]
    def settle(s, low, gaps, late={}, less=0):
        """low, gaps: free places (lists of ranges; gaps: a list of single places).  late: kinds of pictures (first four letters) that lie somewhere else, for the few maps that have them"""
        V = {n: dict(v) for n, v in s.phases().items()}                                  # copies: what is shared here must not be there when settled() tries again
        for n, v in V.items(): s.pics[n].update(top=v['top'], h=v['h'])
        s.alike(V, late, sum(len(g) for g in [gaps])); s.shared = getattr(s, 'shared', []); less and s.near(V, late, less)
        wp = [(q, places(canon(figs.unrun(np.frombuffer(q['place'], np.uint8).reshape(-1, 8))))) for f in s.weapons.values() for p in f for q in p['pieces']]; out = {}; where = {}
        def lay(ps, rooms, singles):
            chains, at = join(ps); rooms = [[r.start, r.stop] for r in rooms]; start = {}; singles = list(singles)
            for i in sorted(range(len(chains)), key=lambda i: -len(chains[i])):
                c = chains[i]
                if len(c) == 1 and singles: a = singles.pop(0)
                else:
                    r = min((r for r in rooms if r[1] - r[0] >= len(c)), key=lambda r: r[1] - r[0], default=None)
                    if r is None: s.short = getattr(s, 'short', 0) + len(c); continue
                    a = r[0]; r[0] += len(c)
                start[i] = a; out.update((a + k, x) for k, x in enumerate(c))
            if getattr(s, 'short', 0) and less < 32: raise Short
            if getattr(s, 'short', 0): raise SystemExit('figures do not fit: %d places of 64 bytes are missing' % s.short)
            for p, (i, o) in at.items(): where[p] = start[i] + o
            return sum(b - a for a, b in rooms), len(singles)
        first = [p for n, v in V.items() if n[:4] not in late for _, c in v['copies'] for p in c] + [p for _, p in wp] + (drip := drips()); s.left = lay(first, low, gaps)
        for k, rooms in late.items():
            more = [p for n, v in V.items() if n[:4] == k for _, c in v['copies'] for p in c if p not in where]
            if more: lay(more, rooms, ())
        for n, v in V.items(): s.pics[n]['copies'] = [dict(rows=r, place=[where[p] for p in c]) for r, c in v['copies']]                   # places as the chip counts them: no 128 to add
        for q, p in wp: q['place'] = where[p]
        s.melt = [where[p] for p in drip]
        return out
def address(P, r, k):
    """of byte k of row r of place P in the 512 KB"""
    return P >> 5 << 11 | (k & 1) << 10 | (P & 31) << 5 | k >> 1 << 3 | r
LOW = None                                                                           # the lower half behind the status bar: hud.make().room
GAPS = [4096 + 32 * p + i for p in range(90, 128) for i in range(3, 32, 4)]            # E1M6 has 1,381 walls: those from 1,024 on use the gaps of pages 0 to 89
UPPER = [range(4096 + 32 * 43, 4096 + 32 * 76)]                                       # behind the 342 walls of E1M8
TORCH = [range(4096 + 32 * 84, 4096 + 32 * 88)]                                       # the red torch, only in E1M8 and E1M9: behind the 665 walls of E1M9
LATE = {'BOSS': UPPER, 'TRED': TORCH}                                               # barons only in E1M8
