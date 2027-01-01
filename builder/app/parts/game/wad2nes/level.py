# SPDX-License-Identifier: GPL-2.0-or-later
"""Doom map -> walls of the line-walked sector engine (milestone M11) -> tree of walls.

World: SCALE map units are one metre of the engine; x to the right, z = -y; stored in 1/256 m, heights in 1/128 m.
Wall: the first corner is on the left as seen from the front.  Every wall of a two-sided line joins two areas."""
import math, random
from . import wad as W
SKY, OPEN = 255, 63
NOWALL = 65535
ROOM = 63                                                                     # height numbers of the chip, without the one for 'none'
DOORS = {1: 'raise', 26: 'raise', 27: 'raise', 28: 'raise', 31: 'open', 32: 'open', 33: 'open', 34: 'open', 117: 'raise', 118: 'open'}
# tagged specials that move a ceiling / a floor
STAIRS = {7, 8, 100, 127}
CEIL_TAG = {2, 3, 4, 16, 29, 42, 46, 50, 61, 63, 75, 76, 86, 90, 103, 105, 106, 107, 108, 109, 110, 111, 112, 113, 114, 115, 116, 6, 25, 40, 41, 43, 44, 49, 57, 72, 73, 74, 77, 141}
FLOOR_TAG = {5, 8, 7, 10, 14, 15, 18, 19, 20, 21, 22, 23, 24, 30, 36, 37, 38, 45, 47, 53, 54, 55, 56, 58, 59, 60, 62, 64, 65, 66, 67, 68, 69, 70, 71, 82, 83, 84, 87, 88, 89, 91, 92, 93, 94, 95, 96, 98, 100, 101, 102, 119, 120, 121, 122, 123, 127, 128, 129, 130, 131, 132, 140}

class Wall:
    __slots__ = 'a b F B lt ut ltp utp peg solid mid xoff f n line o tree'.split()
    def __init__(s, **k):
        for q in s.__slots__: setattr(s, q, k.get(q))
    def copy(s, **k): w = Wall(**{q: getattr(s, q) for q in s.__slots__}); [setattr(w, a, b) for a, b in k.items()]; return w

class Heights:
    """Every height in use has a number.  Moving ones come first (the program sends 0 to 31 every picture)."""
    def __init__(s): s.v = []; s.mover = []; s.key = {}
    def moving(s, h, sector, what): s.v.append(h); s.mover.append((sector, what)); return len(s.v) - 1
    def fixed(s, h):
        if h not in s.key: s.key[h] = len(s.v); s.v.append(h); s.mover.append(None)
        return s.key[h]
    def twin(s, i): s.v.append(s.v[i]); s.mover.append(s.mover[i]); return len(s.v) - 1

def movers(L):
    """sector -> 'ceil' or 'floor' for everything a line or a sector special can move"""
    M = {}; L.steps = set()                                                   # steps: areas of rising stairs, each to a height of its own
    for l in L.lines:
        if l.special in DOORS and l.left != NOWALL: M.setdefault(L.sides[l.left].sector, set()).add('ceil')
        for k, T in (('ceil', CEIL_TAG), ('floor', FLOOR_TAG)):
            if l.special in T and l.tag:
                for i, s in enumerate(L.sectors):
                    if s.tag == l.tag: M.setdefault(i, set()).add(k)
    for i, s in enumerate(L.sectors):
        if s.special in (10, 14): M.setdefault(i, set()).add('ceil')
    if any(t.type == 3003 for t in L.things):                                 # the floor that sinks with the last baron
        for i, s in enumerate(L.sectors):
            if s.tag == 666: M.setdefault(i, set()).add('floor')
    for l in L.lines:                                                         # rising stairs: from the tagged sector on through lines that lead to a floor of the same picture
        if l.special in STAIRS and l.tag:
            for i, s in enumerate(L.sectors):
                seen = {i}
                while s.tag == l.tag and i is not None:
                    M.setdefault(i, set()).add('floor'); L.steps.add(i); i = next((k for q in L.lines if q.left != NOWALL and L.sides[q.right].sector == i for k in (L.sides[q.left].sector,) if k not in seen and L.sectors[k].ftex == L.sectors[i].ftex), None); seen.add(i)
    return M
def lowest(L, i):
    """lowest floor around a sector"""
    v = [L.sectors[k].floor for q in L.lines if q.left != NOWALL for a, k in ((L.sides[q.right].sector, L.sides[q.left].sector), (L.sides[q.left].sector, L.sides[q.right].sector)) if a == i]; return min(v + [L.sectors[i].floor])

def together(L, M):
    """areas that always move as one: the same tag and nothing else that moves them, the same start and the same stops -> area: the one whose number it shares"""
    S = L.sectors; own = {L.sides[l.left].sector for l in L.lines if l.special in DOORS and l.left != NOWALL}; near = {}; first, T = {}, {}
    for l in L.lines:
        if l.left != NOWALL: a, b = L.sides[l.right].sector, L.sides[l.left].sector; near.setdefault(a, set()).add(b); near.setdefault(b, set()).add(a)
    for i, m in M.items():
        s = S[i]
        if not s.tag or i in L.steps or i in own or len(m) > 1 or s.special in (10, 14) or i not in near: continue
        what, = m; v = [s.floor, s.ceil] + sorted({(S[n].floor if what == 'floor' else S[n].ceil) for n in near[i] - {i}}); k = (s.tag, what, s.ftex if what == 'floor' else s.ctex, *v)
        if first.setdefault(k, i) != i: T[i] = first[k]
    return T
def walls(L, tex, note):
    """tex(name) -> number of a texture, SKY for the sky, 0 for none"""
    H = Heights(); M = movers(L); T = together(L, M); L.shared = len(T); S = L.sectors; ff, fc = {}, {}
    for i, m in M.items():
        if i in T: continue
        if 'ceil' in m: fc[i] = H.moving(S[i].ceil, i, 'ceil')
        if 'floor' in m: ff[i] = H.moving(S[i].floor, i, 'floor')
    for i, k in T.items():
        for t in (ff, fc):
            if k in t: t[i] = t[k]
    for i, s in enumerate(S):
        ff.setdefault(i, None); fc.setdefault(i, None)
        if ff[i] is None: ff[i] = H.fixed(s.floor)
        if fc[i] is None: fc[i] = H.fixed(s.ceil)
    out = []; gone = 0
    for n, l in enumerate(L.lines):
        r = L.sides[l.right]; a = L.verts[l.a]; b = L.verts[l.b]
        if a == b: continue
        w = Wall(a=(a.x, a.y), b=(b.x, b.y), F=r.sector, line=n, mid=0, solid=0, lt=0, ut=0, xoff=r.xoff, peg=0)
        if l.left == NOWALL or not l.flags & W.TWOSIDED:
            w.solid = 1; w.lt = w.ut = tex(r.middle); w.peg = 1 if l.flags & W.UPEG_BOT else 0; w.ltp = w.utp = r.middle; w.B = None; out.append(w); continue
        q = L.sides[l.left]; w.B = q.sector; f, g = S[w.F], S[w.B]; mv = M.get(w.F, set()) | M.get(w.B, set())
        if w.F == w.B and r.middle == '-' == q.middle: gone += 1; continue
        same = f.floor == g.floor and f.ceil == g.ceil and f.ftex == g.ftex and f.ctex == g.ctex and not mv
        if same and r.middle == '-' == q.middle: gone += 1; continue
        # lower part: seen from the lower side; upper part: seen from the higher ceiling
        up = 0 if g.floor > f.floor else 1; lo = (r, q)[up].lower; 
        if lo == '-': lo = (q, r)[up].lower if 'floor' in mv else lo
        dn = 0 if g.ceil < f.ceil else 1; hi = (r, q)[dn].upper
        if hi == '-': hi = (q, r)[dn].upper
        lh, uh = abs(f.floor - g.floor), abs(f.ceil - g.ceil); skyb = f.ctex == g.ctex == 'F_SKY1'
        if lh and lo == '-' : note('line %d: step without a texture' % n)
        w.ltp, w.utp = lo, hi; w.lt = tex(lo) if lo != '-' else 0; w.ut = SKY if skyb else tex(hi) if hi != '-' else 0
        big = 1 if (uh if not skyb else 0) > lh else 0                    # the larger part decides about the shared bits
        if 'ceil' in mv: big = 1
        if big: w.peg = 1 if l.flags & W.UPEG_TOP else 0; w.xoff = (r, q)[dn].xoff if (r, q)[dn].upper != '-' else (q, r)[dn].xoff
        else: w.peg = 1 if l.flags & W.UPEG_BOT else 0; w.xoff = (r, q)[up].xoff
        if r.middle != '-': w.mid = 1; w.lt = tex(r.middle); w.ltp = r.middle; w.xoff = r.xoff; w.peg = 1 if l.flags & W.UPEG_BOT else 0
        out.append(w)
    note('%d lines draw nothing and are left out' % gone); return out, H, ff, fc, M

def join(L, ws, tw, fields):
    """walls joined again where nothing changes along a straight line"""
    joined = 0; again = True
    while again:
        again = False; at = {}
        for w in ws: at.setdefault(w.a, []).append(w)
        for w in ws:
            if w.a is None: continue
            for v in at.get(w.b, []):
                if v is w or v.a is None or not all(fields(v)[i] == fields(w)[i] for i in range(len(fields(w)))): continue
                (ax, ay), (bx, by), (cx, cy) = w.a, w.b, v.b
                if (bx - ax) * (cy - by) != (by - ay) * (cx - bx) or (bx - ax) * (cx - bx) + (by - ay) * (cy - by) <= 0: continue
                if (v.xoff - w.xoff - math.dist(w.a, w.b)) % (tw(w) or 4) > 1e-6: continue
                w.b = v.b; v.a = None; joined += 1; again = True; break
        ws = [w for w in ws if w.a is not None]
    return ws, joined

def regions(L, ff, fc, sight, H, top=32, room=ROOM):
    """More heights than numbers, and none given up: a number stands for one height here and for another there.  Heights seen from one area, or from the areas beside it, never share one, so the
    program can change the meaning while the player walks from an area to the next.  Moving heights get numbers below `top`, which the program sends all the time.
    Returns number of each height, set of each area, and the sets: number -> height."""
    S = range(len(L.sectors)); near = {s: set() for s in S}
    for l in L.lines:
        if l.left != NOWALL: a, b = L.sides[l.right].sector, L.sides[l.left].sector; near[a].add(b); near[b].add(a)
    see = {s: {h for q in sight.get(s, ()) for h in (ff[q], fc[q])} for s in S}; rings = [see]
    for _ in range(4): see = {s: set().union(see[s], *(see[n] for n in near[s])) for s in S}; rings.append(see)
    foe = {h: set() for h in range(len(H.v)) if h != OPEN}
    for v in rings[1].values():
        for h in v: foe[h] |= v - {h}
    no = {}
    while len(no) < len(foe):
        h = max((h for h in foe if h not in no), key=lambda h: (H.mover[h] is not None, len({no[f] for f in foe[h] if f in no}), len(foe[h]), -h)); u = {no.get(f) for f in foe[h]}
        no[h] = next((i for i in range(top if H.mover[h] else room) if i not in u), None)
        if no[h] is None: return None
    sets, of = [], {}
    for s in sorted(S, key=lambda s: -len(rings[1][s])):
        v = {no[h]: h for h in rings[1][s]}; k = next((k for k, q in enumerate(sets) if all(q.get(n, h) == h for n, h in v.items())), None)
        if k is None: k = len(sets); sets.append({})
        sets[k].update(v); of[s] = k
    for r in rings[2:] + [{s: set(foe) for s in S}]:                           # numbers that nobody needs there: what lies nearest
        for s in S:
            for h in sorted(r[s]): sets[of[s]].setdefault(no[h], h)
    return no, [of[s] for s in S], sets
def tree(ws, cost_cut=5, pool=60, dice=None):
    """dice: a random.Random, for a tree that comes out a little different each time"""
    cuts = [0]
    def dist(w, p): (ax, ay), (bx, by) = w.a, w.b; return ((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)) / math.dist(w.a, w.b) * -1     # > 0: in front (on the right)
    E = .3
    def build(S):
        # returns nested (wall, front, back)
        if not S: return None
        best = None; bs = 1e9; st = max(1, math.ceil(len(S) / pool))
        for p in S[::st] if dice is None or len(S) < pool else dice.sample(S, pool):
            f = b = c = 0; (ax, ay), (bx, by) = p.a, p.b; n = math.dist(p.a, p.b); nx, ny = (by - ay) / n, -(bx - ax) / n; k = nx * ax + ny * ay
            for w in S:
                if w is p: continue
                u = nx * w.a[0] + ny * w.a[1] - k; v = nx * w.b[0] + ny * w.b[1] - k
                if u > E and v < -E or u < -E and v > E: c += 1; f += 1; b += 1
                elif u + v >= 0: f += 1
                else: b += 1
            s = (c * cost_cut + abs(f - b)) * (1 if dice is None else 1 + dice.random() / 2)
            if s < bs: bs = s; best = p
        F, B = [], []
        for w in S:
            if w is best: continue
            u, v = dist(best, w.a), dist(best, w.b)
            if u > E and v < -E or u < -E and v > E:
                t = u / (u - v); q = 4; p = (round((w.a[0] + (w.b[0] - w.a[0]) * t) * q) / q, round((w.a[1] + (w.b[1] - w.a[1]) * t) * q) / q); cuts[0] += 1; o = w.o or w
                for x, y in ((w.a, p), (p, w.b)):
                    if x != y: (F if (u > 0) == (y == p) else B).append(w.copy(a=x, b=y, o=o))
            elif abs(u) <= E and abs(v) <= E: 
                # on the same line: the front of a wall looking the other way lies behind
                (F if (w.b[0] - w.a[0]) * (best.b[0] - best.a[0]) + (w.b[1] - w.a[1]) * (best.b[1] - best.a[1]) >= 0 else B).append(w)
            elif u + v >= 0: F.append(w)
            else: B.append(w)
        return best, build(F), build(B)
    out = []
    def flat(t):
        if t is None: return 0
        i = len(out); w = t[0].copy(); out.append(w); w.f = flat(t[1]); b = flat(t[2]); w.n = w.f + b + 1; return w.n
    import sys; sys.setrecursionlimit(10000); flat(build(ws)); return out, cuts[0]

DEEP = 23                                                                     # walls on one way down the tree: the finder remembers 22 of them
def deep(t):
    """the longest way down a tree as `tree` gives it: after a wall come the f walls in front of it, then those behind it"""
    most = 0; todo = [(0, len(t), 1)]
    while todo:
        i, end, d = todo.pop()
        while i < end:
            most = max(most, d); todo.append((i + 1, i + 1 + t[i].f, d + 1)); i += 1 + t[i].f; d += 1
    return most
PLACES = 1023                                                                 # walls the chip can address
def best(ws, tries=60):
    """the smallest tree that is not too deep"""
    key = lambda t: (deep(t[0]) > DEEP, len(t[0])); t = min((tree(ws, c) for c in (3, 5, 8, 12, 20)), key=key)
    if len(t[0]) <= PLACES: return t
    return min([t] + [tree(ws, (30, 45, 60)[i % 3], 200, random.Random(i)) for i in range(tries)], key=key)
def ease(ws, n):
    """n corners less: where two walls of the same kind meet and nothing else does, one straight wall takes their place, first where that moves the corner least -> walls, the distances"""
    ws = [w.copy() for w in ws]; far = []
    for _ in range(n):
        at = {}
        for w in ws: at.setdefault(w.a, []).append(w); at.setdefault(w.b, []).append(w)
        c = None
        for p, l in at.items():
            if len(l) != 2: continue
            a, b = l if l[0].b == p else l[::-1]
            if a.b != p or b.a != p or any(getattr(a, k) != getattr(b, k) for k in ('F', 'B', 'lt', 'ut', 'solid', 'mid', 'peg')): continue
            x, z = a.a, b.b; k = math.dist(x, z)
            if k < 8 or any(q.a == x and q.b == z or q.a == z and q.b == x for q in at[x]): continue
            turn = lambda i, j, q: (j[0] - i[0]) * (q[1] - i[1]) - (j[1] - i[1]) * (q[0] - i[0])
            d = abs(turn(x, z, p)) / k
            if c and d >= c[0]: continue
            if any(q not in (x, p, z) and len({turn(x, p, q) > 0, turn(p, z, q) > 0, turn(z, x, q) > 0}) == 1 for q in at): continue      # another corner between the old walls and the new one
            c = d, a, b
        if not c: break
        c[1].b = c[2].b; ws = [w for w in ws if w is not c[2]]; far.append(round(c[0], 1))
    return ws, far
def twins(nodes, H, ff, fc, S):
    """The chip leaves a floor open where its number goes on behind the wall; so one height with two textures side by side needs two numbers.  Returns per-sector numbers."""
    ff, fc = dict(ff), dict(fc)
    for tab, tex in ((ff, lambda i: S[i].ftex), (fc, lambda i: S[i].ctex)):
        foes = {}
        for w in nodes:
            if w.B is None: continue
            k, l = (tab[w.F], tex(w.F)), (tab[w.B], tex(w.B))
            if k[0] == l[0] and k[1] != l[1]: foes.setdefault(k, set()).add(l); foes.setdefault(l, set()).add(k)
        no, more = {}, {}
        for k in sorted(foes, key=lambda k: (k[0], -len(foes[k]), k[1])):
            used = {no.get(f) for f in foes[k]}; opts = [k[0]] + more.setdefault(k[0], [])
            c = next((i for i in opts if i not in used), None)
            if c is None:
                if H.mover[k[0]]: raise SystemExit('a moving height with two textures side by side')
                c = H.twin(k[0]); more[k[0]].append(c)
            no[k] = c
        for i in tab: tab[i] = no.get((tab[i], tex(i)), tab[i])
    return ff, fc

def fit(nodes, H, ff, fc, S, M, room=ROOM):
    """More heights than numbers: fixed heights of little area take the value of a near one, where no step, door sill or lift stop changes its kind.  Only the picture changes, the
    rules keep the heights of the map.  Returns per-sector numbers and what was moved: (sector, 'floor' or 'ceil', units)."""
    if len(H.v) <= room: return ff, fc, []
    area = {}
    for w in nodes:
        for s in {w.F, w.B} - {None}: area.setdefault(s, []).append((w.a, w.b) if w.F == s else (w.b, w.a))
    size = {s: abs(sum(a[0] * b[1] - a[1] * b[0] for a, b in e)) / 2 + 256 for s, e in area.items()}
    user = {i: [] for i in range(len(H.v))}                                   # number -> its surfaces; those on which nothing depends weigh little
    for s in sorted(size): user[ff[s]].append((s, 'floor')); user[fc[s]].append((s, 'ceil'))
    sky = lambda s: S[s].ctex == 'F_SKY1'; near = {}
    for w in nodes:
        if w.B is not None: near.setdefault(w.F, set()).add(w.B); near.setdefault(w.B, set()).add(w.F)
    held = {ff[s] for s, m in M.items() if 'ceil' in m and s in size} | {ff[n] for s, m in M.items() if 'floor' in m for n in near.get(s, ())}
    val = list(H.v); group = {i: [i] for i, q in enumerate(H.mover) if not q}; gone = {}; sign = lambda v: (v > 0) - (v < 0)
    def cost(i, j):
        """number i takes the value of j; rooms stay as high as `air`"""
        if any(k in held for k in group[i]): return None
        c = 0; own = set(group[i]) | set(group[j])
        for k in group[i]:
            d = val[j] - H.v[k]
            for s, what in user[k]:
                tab = ff if what == 'floor' else fc
                for n in near.get(s, ()):
                    if what == 'ceil' and sky(s) and sky(n): continue
                    o = tab[n]
                    if H.mover[o]: continue
                    new = val[j] if o in own else val[gone.get(o, o)]
                    if sign(H.v[k] - H.v[o]) != sign(val[j] - new) or o in own and H.v[k] == H.v[o] and k != o: return None
                if fc[s] != ff[s] and not H.mover[fc[s]] and not H.mover[ff[s]]:
                    a, b = (val[gone.get(fc[s], fc[s])], val[j]) if what == 'floor' else (val[j], val[gone.get(ff[s], ff[s])])
                    if sign(a - b) != sign(H.v[fc[s]] - H.v[ff[s]]) or a - b < min(air, H.v[fc[s]] - H.v[ff[s]]): return None
                c += abs(d) * size[s] * (.1 if what == 'ceil' and sky(s) else 1 if what == 'floor' else .7)
        return c
    left = len(H.v); air = 72
    while left > room:
        c, i, j = min(((cost(i, j), i, j) for i in group for j in group if i != j and abs(val[i] - val[j]) <= 64 and cost(i, j) is not None), default=(None, 0, 0))
        if c is None and air > 56: air -= 8; continue
        if c is None: break                                                   # the caller sees it: more numbers than the chip has
        for k in group[i]: gone[k] = j
        group[j] += group.pop(i); left -= 1
    no = {}; v, m = [], []
    for i, q in enumerate(H.mover):
        if q or i in group: no[i] = len(v); v.append(val[i]); m.append(q)
    moved = [(s, what, val[g] - H.v[k]) for k, g in gone.items() for s, what in user[k] if val[g] != H.v[k]]
    H.v, H.mover, H.key = v, m, {}; at = lambda i: no[gone.get(i, i)]
    return {s: at(i) for s, i in ff.items()}, {s: at(i) for s, i in fc.items()}, moved
