# SPDX-License-Identifier: GPL-2.0-or-later
"""compact.py: a level in its small runtime form for cartridge RAM, from which the 6502 (src/build.s) makes the list of a square when it is needed; and the same lists worked out here, byte for byte.
Lists: tree "which area" and one list of lines and bodies for everybody (player, monsters, rays): boxes are bare, the one who asks adds its own half width.  docs/COMPACT.md      GPL-2.0-or-later"""
import math, struct
import geo, rules
R = 20                                                                              # the widest body that asks
WALL, WALLR, OPEN, OPENB, OPENM, DYN, DYNB, DYNM, BLOCK, THING = range(10)                # + R rule, B in the way of all bodies, M of monsters; BLOCK a solid decoration.  type byte = kind * 3 + shape + 1; shape 0 upright, 1 falling, 2 rising
PAY = [0, 1, 3, 3, 3, 3, 3, 3, 0, 1]
MAXB = 480
BANK = 8192
def nodes(path, name, m, x0, y0):
    """the map's own search tree: (point, way of the partition line, right, left) or an area; both sides alike: one"""
    d = open(path, 'rb').read(); n, o = struct.unpack_from('<ii', d, 4); L = [(d[o+i*16+8:o+i*16+16].split(b'\0')[0].decode('latin1'),) + struct.unpack_from('<ii', d, o+i*16) for i in range(n)]; k = next(i for i, l in enumerate(L) if l[0] == name)
    G = {q: d[a:a+s] for q, a, s in L[k+1:k+11]}; N = list(struct.iter_unpack('<4h8h2H', G['NODES'])); SS = list(struct.iter_unpack('<2H', G['SSECTORS'])); SG = list(struct.iter_unpack('<6h', G['SEGS']))
    def area(s): g = SG[SS[s][1]]; l = m['lines'][g[3]]; return l['back'] if g[4] else l['front']
    def go(i):
        if i & 0x8000: return area(i & 0x7fff)
        q = N[i]; r, l = go(q[12]), go(q[13]); return r if r == l and isinstance(r, int) else (q[0] - x0, q[1] - y0, q[2], q[3], r, l)
    return go(len(N) - 1)
def grow(M):
    """a search tree for a map that brings none: (point, way, right, left) from the lines themselves"""
    P0 = [(0, 0), (M.nx * 128, 0), (M.nx * 128, M.ny * 128), (0, M.ny * 128)]
    def go(P, L):
        use = []
        for l in L:
            (ax, ay), (bx, by) = l['a'], l['b']; dx, dy = bx - ax, by - ay; n = math.hypot(dx, dy); C = geo.clip(geo.clip(P, dx / n, dy / n, (ax * dx + ay * dy) / n), -dx / n, -dy / n, -(bx * dx + by * dy) / n)
            if len(C) < 3: continue
            e = [((x - ax) * dy - (y - ay) * dx) / n for x, y in C]
            if min(e) < -.05 and max(e) > .05: use.append(l)
        if not use: return max(0, M.sector(sum(p[0] for p in P) / len(P) + .013, sum(p[1] for p in P) / len(P) + .0171))
        l = min(use, key=lambda l: abs(sum((x - l['a'][0]) * (l['b'][1] - l['a'][1]) - (y - l['a'][1]) * (l['b'][0] - l['a'][0]) > 0 for k in use for x, y in (k['a'], k['b'])) - len(use))); (ax, ay), (bx, by) = l['a'], l['b']; dx, dy = bx - ax, by - ay; rest = [k for k in use if k is not l]
        a, b = go(geo.clip(P, dy, -dx, ax * dy - ay * dx), rest), go(geo.clip(P, -dy, dx, ay * dx - ax * dy), rest); return a if a == b and isinstance(a, int) else (ax, ay, dx, dy, a, b)
    return go(P0, [l for l in M.L if l['front'] != l['back']])
class Compact:
    def __init__(s, L, tree):
        s.L, s.M, s.tree = L, L.M, tree; M = s.M; s.dirs, s.pairs, s.nx, s.ny = [], [], M.nx, M.ny; s.levels = [[[[] for _ in range((M.nx >> k) + 1)] for _ in range((M.ny >> k) + 1)] for k in range(4)]; s.count = 0
        for l in M.L:
            for (ax, ay), (bx, by) in s.pieces(l['a'], l['b']):
                x, y, w, h = min(ax, bx), min(ay, by), abs(bx - ax), abs(by - ay); q = s.kind(l)
                if q is None: continue
                kind, rule = q; shape = 0 if not w or not h else 2 if (bx > ax) == (by > ay) else 1; k = next(k for k in range(4) if max(w, h) + 2 * R <= 128 << k)
                f = s.dir(w, h) if shape else 0
                if kind in (WALLR, DYN, DYNB, DYNM): f = rule if not shape else s.pair(f, rule)
                a, b = x - R, y - R; assert a >= 0 and b >= 0; cx, cy = a >> 7 + k, b >> 7 + k
                s.levels[k][cy][cx].append((a - (cx << 7 + k), w, b - (cy << 7 + k), h, kind * 3 + shape + 1, l['front'], max(l['back'], 0), f)); s.count += 1
        for x, y, w in L.solids:
            a, b = x - w - R, y - w - R; s.levels[0][b >> 7][a >> 7].append((a & 127, 2 * w, b & 127, 2 * w, BLOCK * 3 + 1, 0, 0, 0)) if 2 * w + 2 * R <= 128 else s.levels[1][b >> 8][a >> 8].append((a & 255, 2 * w, b & 255, 2 * w, BLOCK * 3 + 1, 0, 0, 0)); s.count += 1
    def pieces(s, a, b):
        n = max(abs(a[0] - b[0]), abs(a[1] - b[1]))
        if n + 2 * R <= 1024: return [(a, b)]
        c = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2); assert a[0] == b[0] or a[1] == b[1] or (a[0] + b[0]) % 2 == (a[1] + b[1]) % 2 == 0; return s.pieces(a, c) + s.pieces(c, b)
    def kind(s, l):
        M, f, b, F, r = s.M, l['front'], l['back'], l['flags'], s.M.sid.get(l['i'], 0)
        if b < 0: return (WALLR, r) if r else (WALL, 0)
        t = 1 if F & 1 else 2 if F & 2 else 0
        if f in M.dyn or b in M.dyn or r: return DYN + t, r
        p, q = M.S[f], M.S[b]
        return None if not t and p['floor'] == q['floor'] and p['ceil'] == q['ceil'] else (OPEN + t, 0)
    def dir(s, w, h):
        g = math.gcd(w, h); q = (w // g, h // g)
        if q not in s.dirs: s.dirs.append(q)
        return s.dirs.index(q)
    def pair(s, d, r):
        if (d, r) not in s.pairs: s.pairs.append((d, r))
        return s.pairs.index((d, r))
    def norm(s, d):
        """A, B: parts of the normal, 181 = 1; the same times 128, finely"""
        w, h = s.dirs[d]; n = math.hypot(w, h); return max(1, round(h / n * 181)), max(1, round(w / n * 181)), round(h / n * 181 * 128), round(w / n * 181 * 128)
    def dist(s, d, rising, px, py, X, Y):
        """how far the middle of the square is over the line through p, 181 = 1 unit"""
        A, B, NX, NY = s.norm(d); xc, yc = X + 64, Y + 64; return (NX * ((px - xc) if rising else (xc - px)) - NY * (py - yc)) >> 7
    def mid(s, d, rising): A, B, *_ = s.norm(d); return A * (159 if rising else 96) + B * 96
    # ---- what the 6502 makes
    def beam(s, t, X, Y):
        if isinstance(t, int): return [0, t]
        x, y, dx, dy, r, l = t
        if not dx or not dy:
            p, o = (x, X) if not dx else (y, Y); less, rest = (l, r) if (dy > 0 if not dx else dx < 0) else (r, l)
            if p <= o: return s.beam(rest, X, Y)
            if p >= o + 128: return s.beam(less, X, Y)
            H = [1 if not dx else 2, p - o + 32]
        else:
            rising = (dx > 0) == (dy > 0); d = s.dir(abs(dx), abs(dy)); less, rest = (r, l) if dx > 0 else (l, r); A, B, *_ = s.norm(d); q = s.dist(d, rising, x, y, X, Y)
            if q >= 64 * (A + B): return s.beam(rest, X, Y)
            if q < -64 * (A + B): return s.beam(less, X, Y)
            c = s.mid(d, rising) - q; assert 0 <= c < 65536; H = [3 + rising, A, B, c & 255, c >> 8]
        a, b = s.beam(less, X, Y), s.beam(rest, X, Y)
        if a[0] == 0 and a == b: return a
        assert len(a) < 256; return H + [len(a)] + a + b
    def lines(s, cx, cy):
        X, Y = cx * 128, cy * 128; out = []; s.looked = 0
        for k, G in enumerate(s.levels):
            for gy in (cy >> k, (cy >> k) - 1):
                if gy < 0: continue
                for gx in ((cx >> k) - 1, cx >> k):
                    if gx < 0: continue
                    bx, by = (gx << 7 + k) - X + 32 + R, (gy << 7 + k) - Y + 32 + R
                    for ox, w, oy, h, t, f, b, d in G[gy][gx]:
                        s.looked += 1; x0, y0 = bx + ox, by + oy; x1, y1 = x0 + w, y0 + h
                        if x0 >= 160 + R or x1 <= 32 - R or y0 >= 160 + R or y1 <= 32 - R: continue
                        kind, shape = (t - 1) // 3, (t - 1) % 3; rule = d; c8 = lambda v: max(0, min(255, v)); r = [t, c8(x0), c8(x1), c8(y0), c8(y1)]
                        if shape:
                            if kind in (WALLR, DYN, DYNB, DYNM): d, rule = s.pairs[d]
                            A, B, *_ = s.norm(d); q = s.dist(d, shape == 2, x0 - 32 + X, (y0 if shape == 2 else y1) - 32 + Y, X, Y)
                            if q >= (64 + R) * (A + B) or q < -(64 + R) * (A + B): continue
                            c = s.mid(d, shape == 2) - q; assert 0 <= c < 65536; r += [A, B, c & 255, c >> 8]
                        S = s.M.S; H = s.M.h
                        r += [] if kind in (WALL, BLOCK) else [rule] if kind == WALLR else [f, b, rule] if kind >= DYN else [H(max(S[f]['floor'], S[b]['floor'])), H(min(S[f]['ceil'], S[b]['ceil'])), H(min(S[f]['floor'], S[b]['floor']))]; out.append(r)
        return out
    def bodies(s, cx, cy, there=lambda i: True):
        out = []; X, Y = cx * 128 - 32, cy * 128 - 32
        for i, t in enumerate(s.L.mob):
            if t['type'] in rules.DECO: continue
            w = 10 if t['type'] == 2035 else 20; x, y = t['lx'] - X, t['ly'] - Y
            if there(i) and abs(x - 96) < 64 + R + w and abs(y - 96) < 64 + R + w: out.append([THING * 3 + 1] + [max(0, min(255, v)) for v in (x - w, x + w, y - w, y + w)] + [i])
        return out
    def square(s, cx, cy, there=lambda i: True):
        t = s.beam(s.tree, cx * 128, cy * 128); b = [1 + len(t)] + t; assert b[0] < 250; n = 0
        for r in s.lines(cx, cy) + s.bodies(cx, cy, there):
            if n + len(r) > 230: b += [255]; n = 0
            b += r; n += len(r)
        assert len(b) + 4 <= MAXB; return bytes(b + [0])
def image(s, first=5):
    """the banks of cartridge RAM: {number: bytes}; first = bank of the tables, lines go on in the banks after it"""
    B = {first: bytearray(BANK)}; T = B[first]; at = 0x348; lines = []
    def w16(a, v): T[a], T[a + 1] = v & 255, v >> 8 & 255
    s.square(0, 0); [s.square(x, y) for y in range(s.ny) for x in range(s.nx)]          # (so that every direction has its number)
    assert len(s.dirs) <= 127 and len(s.pairs) <= 63
    for d in range(len(s.dirs)): A, C, NX, NY = s.norm(d); T[at:at + 14] = struct.pack('<BB6H', A, C, NX, NY, (A + C) * (64 + R), (A + C) * 64, s.mid(d, 0), s.mid(d, 1)); at += 14
    for i, (d, r) in enumerate(s.pairs): T[0x280 + i], T[0x2C0 + i] = d, r
    ys = [t['ly'] >> 7 for t in s.L.mob]; assert ys == sorted(ys), 'living things are not sorted by rows'
    for y in range(66): T[0x300 + y] = sum(q < y for q in ys)
    w16(0x346, 0x6000 + at)
    def node(t):
        nonlocal at
        if isinstance(t, int): T[at:at + 2] = [0, t]; at += 2; return
        x, y, dx, dy, r, l = t; a = at
        if not dx or not dy: less, rest = (l, r) if (dy > 0 if not dx else dx < 0) else (r, l); T[a:a + 3] = struct.pack('<BH', 1 if not dx else 2, x if not dx else y); at += 5
        else: less, rest = (r, l) if dx > 0 else (l, r); rising = (dx > 0) == (dy > 0); T[a:a + 6] = struct.pack('<BBhh', 3 + rising, s.dir(abs(dx), abs(dy)), x, y); at += 8
        p = at - 2; node(less); w16(p, 0x6000 + at); node(rest)
    node(s.tree); n = 0
    for k, G in enumerate(s.levels):
        T[0x342 + k] = n
        for row in G:
            c = [0]
            for q in row: c.append(c[-1] + len(q))
            assert c[-1] < 256
            if c[-1]:
                T[0x180 + n], T[0x200 + n] = (0x6000 + at) & 255, (0x6000 + at) >> 8; T[at:at + len(c)] = c; at += len(c)
                lines.append((n, b''.join(bytes([ox & 255, w & 255, oy & 255, h & 255, t, f, b, d] + ([ox >> 8 | w >> 8 << 2 | oy >> 8 << 4 | h >> 8 << 6] if k > 1 else [])) for q in row for ox, w, oy, h, t, f, b, d in q)))
            n += 1
    assert n <= 128 and at <= BANK; free = {first: at}
    for n, q in sorted(lines, key=lambda e: -len(e[1])):
        b = next((b for b in sorted(free) if free[b] + len(q) <= BANK), None)
        if b is None: b = max(free) + 1; free[b] = 0; B[b] = bytearray(BANK)
        T[n], T[0x80 + n], T[0x100 + n] = 0xA0 + b, free[b] & 255, 0x60 + (free[b] >> 8); B[b][free[b]:free[b] + len(q)] = q; free[b] += len(q)
    s.used = free; return B
def compact(L, path, name): return Compact(L, nodes(path, name, L.m, L.M.x0, L.M.y0) if name.startswith('E') else grow(L.M))
