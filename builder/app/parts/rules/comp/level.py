# SPDX-License-Identifier: GPL-2.0-or-later
"""level.py: a neutral map -> everything the 6502 rules need: lists of squares in program banks and the first contents of the game tables (one image of cartridge RAM bank 2).
python3 comp/level.py MAP.json|DOOM1.WAD NAME LEVEL.json|- OUTDIR [MAPBANKS TABLEBANK]        GPL-2.0-or-later"""
import fast, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import geo, compact, rules, sight
HAND, WALK, SHOT, MON, AGAIN = 1, 2, 4, 8, 16
DOOR, DSTAY, DSHUT, LIFT, FLOOR = 1, 2, 3, 4, 5
LIVE = 0x6AC0           # from here on in the last bank of the map: the living things (src/cache.inc); 128 bytes of the program before that
LIE = 1000              # numbers of lying things in the lists of this file begin here
T = {}
def put(ns, trig, act, arg=None):
    for n in ns: T[n] = (trig, act, arg)
put([1], HAND | MON | AGAIN, 'manual', DOOR); put([26], HAND | AGAIN | 1 << 5, 'manual', DOOR); put([27], HAND | AGAIN | 2 << 5, 'manual', DOOR); put([28], HAND | AGAIN | 4 << 5, 'manual', DOOR)
put([31], HAND, 'manual', DSTAY); put([32], HAND | 1 << 5, 'manual', DSTAY); put([33], HAND | 4 << 5, 'manual', DSTAY); put([34], HAND | 2 << 5, 'manual', DSTAY)
for (w1, wr, s1, sr), k in (((2, 86, 103, 61), DSTAY), ((3, 75, 50, 42), DSHUT), ((4, 90, 29, 63), DOOR)): put([w1], WALK | (MON if w1 == 4 else 0), 'door', k); put([wr], WALK | AGAIN, 'door', k); put([s1], HAND, 'door', k); put([sr], HAND | AGAIN, 'door', k)
put([46], SHOT | AGAIN, 'door', DSTAY); put([10], WALK | MON, 'lift'); put([88], WALK | MON | AGAIN, 'lift'); put([21], HAND, 'lift'); put([62], HAND | AGAIN, 'lift')
for (w1, wr, s1, sr), k in (((36, 98, 71, 70), 'turbo'), ((19, 83, 102, 45), 'highest'), ((38, 82, 23, 60), 'lowest'), ((5, 91, 101, 64), 'ceiling'), ((119, 128, 18, 69), 'next'), ((22, 95, 20, 68), 'plat'), ((58, 92, 0, 0), '+24'), ((59, 93, 0, 0), '+24')): put([w1], WALK, 'floor', k); put([wr], WALK | AGAIN, 'floor', k); put([s1], HAND, 'floor', k); put([sr], HAND | AGAIN, 'floor', k)
put([37], WALK, 'floor', 'lowest'); put([47], SHOT, 'floor', 'plat'); put([24], SHOT, 'floor', 'ceiling'); put([30], WALK, 'floor', '+24'); put([7], HAND, 'stairs', 8); put([8], WALK, 'stairs', 8); put([9], HAND, 'donut')
put([11], HAND, 'exit', 1); put([52], WALK, 'exit', 1); put([51], HAND, 'exit', 2); put([124], WALK, 'exit', 2); put([97], WALK | MON | AGAIN, 'tele'); put([39], WALK | MON, 'tele')
put([12], WALK, 'light', 'most'); put([13], WALK, 'light', 255); put([35], WALK, 'light', 35); put([17], WALK, 'light', 'blink'); put([104], WALK, 'light', 'least'); put([16], WALK, 'door', DSHUT + .5); put([76], WALK | AGAIN, 'door', DSHUT + .5); T.pop(0, None)
def squeeze(m, notes):
    """a level that is higher than 510 units: its deepest pits are lifted, as rooms, by what is too much; the table says how much deeper each height is in truth.
    Only where no way that could not be climbed becomes one that can.  -> (map, [(height, true height)])"""
    S = m['sectors']; F = sorted({q['floor'] for q in S}); D = F[-1] + 56 - (F[0] - 4) - 510
    if D <= 0: return m, []
    D += D % 2; lift = {i for i, q in enumerate(S) if q['tag'] and any(l['tag'] == q['tag'] for l in m['lines'])}
    for a, b in zip(F, F[1:]):
        if b - a <= D or b - F[0] > 200: continue
        N = [dict(q, floor=q['floor'] + D, ceil=q['ceil'] + D) if q['floor'] <= a else q for q in S]; ways = [(l['front'], l['back']) for l in m['lines'] if l['back'] >= 0 and (S[l['front']]['floor'] <= a) != (S[l['back']]['floor'] <= a)]
        if all(abs(N[p]['floor'] - N[q]['floor']) > 24 or {p, q} & lift for p, q in ways):
            notes.append(f'heights span {F[-1] + 60 - F[0]} units, 510 fit: floors up to {a} are lifted by {D} for the rules, not for the picture'); return dict(m, sectors=N), [(F[0] + D, F[0]), (a + D, a), (b, b)]
    return m, []
class Level:
    def __init__(s, m, fine=()):
        s.fine = fine; s.notes = []; m, s.deep = squeeze(m, s.notes); s.m = m; S, Ls = m['sectors'], m['lines']; s.nb = [set() for _ in S]; s.of = [[] for _ in S]
        for i, l in enumerate(Ls):
            for a, b in ((l['front'], l['back']), (l['back'], l['front'])):
                if a >= 0: s.of[a].append(i)
                if a >= 0 and b >= 0 and a != b: s.nb[a].add(b)
        s.rules, s.moves, s.rule_of, s.trig, seen = [], [], {}, [], {}
        for i, l in enumerate(Ls):
            sp = l['special']
            if not sp or sp == 48: continue
            if sp not in T: s.notes.append(f'line {i}: special {sp} is not supported'); continue
            trig, act, arg = T[sp]; key = (sp, l['tag'], l['back'] if act in ('manual', 'tele') else -1)
            if key not in seen:
                mv = s.movers(act, arg, l); what = {'exit': 2, 'light': 3, 'tele': 5}.get(act, 1); a, b = (arg, 0) if act == 'exit' else (len(s.moves), len(mv))
                if act == 'exit' and arg == 2: what = 4
                if act == 'light': mv = [(x, 6, s.lamp(x, arg), 0, 0, 0) for x in range(len(S)) if S[x]['tag'] == l['tag']]; b = len(mv)
                if act == 'tele': mv = s.exits(l)[:1]; b = mv[0][5] if mv else 0; s.notes += [] if mv else [f'line {i}: a teleporter without a place to go to']; what = 5 if mv else 0
                s.moves += mv; s.rules.append((trig, what, a, b)); seen[key] = len(s.rules)
            s.rule_of[i] = seen[key]
            if trig & WALK: s.trig.append((seen[key], i))
        s.boss = 0; low = [i for i, q in enumerate(S) if q['tag'] == 666]
        if low and any(t['type'] == 3003 for t in m['things']): s.rules.append((WALK, 1, len(s.moves), len(low))); s.boss = len(s.rules); s.moves += s.movers('floor', 'lowest', {'tag': 666})      # sinks when the last baron dies
        if len(s.rules) > 63 or len(s.moves) > 56: raise ValueError('too many rules of lines')
        if s.deep:                                      # what moves into a pit that was lifted takes as long as before
            for i, (x, k, lo, hi, v, w) in enumerate(s.moves):
                if k in (LIFT, FLOOR):
                    ends = (lo, S[x]['floor']); short, true = abs(ends[0] - ends[1]), abs(s.true(ends[0]) - s.true(ends[1]))
                    if short and true != short: s.moves[i] = (x, k, lo, hi, max(1, round(v * short / true)), w)
        s.dyn = {q[0] for q in s.moves if q[1] <= FLOOR}; s.doors = {q[0] for q in s.moves if q[1] in (DOOR, DSTAY, DSHUT)}
        M = s.M = geo.Map(m, s.dyn, s.rule_of); top = max(q['floor'] for q in S) + 56 - M.h0; s.notes += [f'heights span {top} units, 510 fit: bodies cannot move in the highest rooms'] if top > 510 else []; s.things(); s.zones()
    def true(s, v):
        """true height of a height of the rules"""
        if not s.deep or v >= s.deep[-1][0]: return v
        (a, ta), (b, tb), (c, tc) = s.deep; return ta + v - a if v <= a else ta + (v - a) * (tb - ta) // max(b - a, 1) if v <= b else tb + (v - b) * (tc - tb) // (c - b)
    def exits(s, l):
        """where a teleporter leads: (area behind the line, 7, x, y, direction, area)"""
        M = geo.Map(s.m); out = [(l['back'], 7, t['x'] - M.x0, t['y'] - M.y0, t['angle'], M.sector(t['x'] - M.x0 + .01, t['y'] - M.y0 + .013)) for t in s.m['things'] if t['type'] == 14]; return [q for q in out if q[5] >= 0 and s.m['sectors'][q[5]]['tag'] == l['tag']]
    def lamp(s, x, arg): L = [s.m['sectors'][n]['light'] for n in s.nb[x]] or [128]; return max(L) if arg == 'most' else min(L) if arg == 'least' else min(L) if arg == 'blink' else arg
    def movers(s, act, arg, l):
        """(area, kind, low, high, speed / 16 of 2 units a tic, tics to wait), heights in map units"""
        S = s.m['sectors']; to = [l['back']] if act == 'manual' else [i for i, q in enumerate(S) if q['tag'] == l['tag'] and l['tag']]; out = []
        for x in to:
            q = S[x]; F, C = [S[n]['floor'] for n in s.nb[x]] or [q['floor']], [S[n]['ceil'] for n in s.nb[x]] or [q['ceil']]
            if act in ('manual', 'door'): out.append((x, int(arg), q['floor'], min(C) - 4 if arg != 3.5 else q['ceil'], 16, 0 if arg == DSHUT else 150 if arg != 3.5 else 255))
            elif act == 'lift': out.append((x, LIFT, min(F + [q['floor']]), q['floor'], 32, 105))
            elif act == 'floor':
                h, v = {'turbo': (max(F) + (8 if max(F) != q['floor'] else 0), 32), 'highest': (max(F), 8), 'lowest': (min(F + [q['floor']]), 8), 'ceiling': (min(C + [q['ceil']]), 8), 'next': (min([f for f in F if f > q['floor']] or [q['floor']]), 8), 'plat': (min([f for f in F if f > q['floor']] or [q['floor']]), 4), '+24': (q['floor'] + 24, 8)}[arg]; out.append((x, FLOOR, h, h, v, 0))
            elif act == 'stairs':
                h, y, done = q['floor'], x, {x}
                while True:
                    h += arg; out.append((y, FLOOR, h, h, 2, 0)); nx = [s.m['lines'][i]['back'] for i in s.of[y] if s.m['lines'][i]['front'] == y and s.m['lines'][i]['back'] >= 0 and S[s.m['lines'][i]['back']]['ft'] == q['ft'] and s.m['lines'][i]['back'] not in done]
                    if not nx: break
                    y = nx[0]; done.add(y)
            elif act == 'donut':
                r = next(iter(s.nb[x])); o = [n for n in s.nb[r] if n != x]; h = S[o[0]]['floor'] if o else q['floor']; out += [(x, FLOOR, h, h, 4, 0), (r, FLOOR, h, h, 4, 0)]
        return out
    def things(s):
        M = s.M; s.mob, s.lie, s.starts, s.solids = [], [], [], []
        for n, t in enumerate(s.m['things']):
            k, x, y = t['type'], t['x'] - M.x0, t['y'] - M.y0
            if t['flags'] & 16: continue                    # only for several players
            if k == 1: s.starts.append(t); continue
            if k in (2, 3, 4, 11, 14): continue
            a = M.sector(x + .01, y + .013); e = dict(t, n=n, lx=x, ly=y, sec=a, z=M.h(M.S[a]['floor']) if a >= 0 else 0)
            if k in rules.KIND: s.mob.append(e)
            elif k in rules.ITEM: s.lie.append(e)
            elif k in rules.DECO:
                s.lie.append(e)
                if k in rules.SOLIDDECO: s.solids.append((x, y, rules.SOLIDDECO[k]))
            else: s.notes.append(f'thing {k} is not known')
        more = len(s.lie) - 240
        if more > 0:                                    # what is only to be looked at may stand among the living (crowd.s)
            only = [t for t in s.lie if t['type'] in rules.DECO and t['sec'] >= 0][:more]; s.lie = [t for t in s.lie if t not in only]; s.mob += only; s.notes.append(f'{len(only)} things that only lie there stand in the table of the living')
        if len(s.mob) > 255 or len(s.lie) > 240: raise ValueError(f'{len(s.mob)} living, {len(s.lie)} lying things: too many')
        s.mob.sort(key=lambda t: t['ly'] >> 7)              # (the maker of lists finds them by rows)
        s.slot = {i: 128 + i for i in range(len(s.lie))}; s.need = {}; s.group = {}
    def groups(s):
        """more than 120 things that lie about: eight groups, two for each quarter of the places, so that no square needs both of a pair"""
        N = len(s.lie)
        if N <= 120: return
        for t in s.lie:                                 # squares from which something can be taken, though hardly anybody can stand there
            for cx in range(int(t['lx'] - 110) // 128, int(t['lx'] + 110) // 128 + 1):
                for cy in range(int(t['ly'] - 110) // 128, int(t['ly'] + 110) // 128 + 1): s.vis.setdefault((cx, cy), [])
        sq = list(s.vis); W = np.zeros((len(sq), N)); rng = np.random.default_rng(1); at = np.array([(t['lx'], t['ly']) for t in s.lie], float)
        for i, (cx, cy) in enumerate(sq):
            v = [q - LIE for q in s.vis[cx, cy] if q >= LIE]; W[i, v] = 1 / (1 + (np.hypot(at[v, 0] - cx * 128 - 64, at[v, 1] - cy * 128 - 64) / 400) ** 2); d = np.maximum(abs(at[:, 0] - cx * 128 - 64), abs(at[:, 1] - cy * 128 - 64)); W[i, d < 110] = 100
        cap = [32] * 6 + [24] * 2; cl = np.zeros(N, int); p = 0
        for c in (0, 2, 4, 6, 1, 3, 5, 7): k = min(cap[c], math.ceil(cap[c] * N / 240)); cl[np.argsort(at @ [1, .3])[p:p + k]] = c; p += k
        kept = fast.groups(s.m['name']); cl = cl if kept is None else kept; cost = lambda S: np.minimum(S[:, 0::2], S[:, 1::2]).sum(); S = np.stack([W[:, cl == c].sum(1) for c in range(8)], 1); cur = cost(S); it = 0
        while kept is None and cur > 1e-6 and it < 600000:               # exchanges two things, or moves one, colder and colder
            T = 5 * .5 ** (it / 30000); it += 1; a, b = rng.integers(N, size=2); c = cl[b] if rng.random() < .7 else rng.integers(8); one = c != cl[b] or cl[a] == cl[b]
            if c == cl[a] or one and (cl == c).sum() >= cap[c]: continue
            d = W[:, a] if one else W[:, a] - W[:, b]; S2 = S.copy(); S2[:, cl[a]] -= d; S2[:, c] += d; k = cost(S2)
            if k <= cur or rng.random() < math.exp((cur - k) / max(T, 1e-9)): S, cur = S2, k; (cl.__setitem__(a, c) if one else cl.__setitem__([a, b], cl[[b, a]]))
        fast.groups_are(s.m['name'], cl); lost = 0; n = [0] * 8
        for i in range(N): c = int(cl[i]); s.slot[i] = 128 + c // 2 * 32 + n[c]; s.group[i] = c; n[c] += 1
        for i, k in enumerate(sq):
            pick = [int(W[i][cl == 2 * f + 1].sum() > W[i][cl == 2 * f].sum()) for f in range(4)]; mask = [int(W[i][cl // 2 == f].sum() > 0) for f in range(4)]; s.need[k] = sum(p << f | q << f + 4 for f, (p, q) in enumerate(zip(pick, mask)))
            keep = [q for q in s.vis[k] if q < LIE or cl[q - LIE] == 2 * (cl[q - LIE] // 2) + pick[cl[q - LIE] // 2]]; lost += len(s.vis[k]) - len(keep); s.vis[k] = keep
        s.notes.append(f'{N} things that lie about in 8 groups; {lost} views of far things left out')
    def zones(s):
        S = s.m['sectors']; z = list(range(len(S)))
        def f(a):
            while z[a] != a: a = z[a]
            return a
        for l in s.m['lines']:
            a, b = l['front'], l['back']
            if b < 0 or a in s.doors or b in s.doors or l['flags'] & 64: continue
            if min(S[a]['ceil'], S[b]['ceil']) > max(S[a]['floor'], S[b]['floor']) or a in s.dyn or b in s.dyn: z[f(a)] = f(b)
        n = {}; s.zone = [n.setdefault(f(i), len(n)) for i in range(len(S))]; s.gates = []
        for d in s.doors:
            o = sorted({s.zone[b] for b in s.nb[d]}); s.gates += [(s.zone[d], q, d, 0) for q in o if q != s.zone[d]]
        damp = {}                                       # lines that dampen: noise goes through one of them, not through two
        for l in s.m['lines']:
            a, b = l['front'], l['back']
            if l['flags'] & 64 and b >= 0 and s.zone[a] != s.zone[b] and not {a, b} & s.doors and (min(S[a]['ceil'], S[b]['ceil']) > max(S[a]['floor'], S[b]['floor']) or a in s.dyn or b in s.dyn): damp[tuple(sorted((s.zone[a], s.zone[b])))] = a if b not in s.dyn else b
        s.gates += [(a, b, d, 1) for (a, b), d in damp.items()]
        for i, (a, b, d, w) in enumerate(s.gates):
            if not w and all(l['flags'] & 64 for l in s.m['lines'] if d in (l['front'], l['back']) and l['back'] >= 0 and s.zone[l['front'] if l['back'] == d else l['back']] == b): s.gates[i] = (a, b, d, 1)
        if len(n) > 64 or len(s.gates) > 64: s.notes.append(f'noise: {len(n)} parts, {len(s.gates)} doors: too many, some left out'); s.zone = [min(q, 63) for q in s.zone]; s.gates = [g for g in s.gates if g[0] < 64 and g[1] < 64][:64]
    def seen(s):
        """for every square: which sleepers could see a player there, which lying things a player there could see.  Rays on the plane; doors open, heights left out, so rather too many than too few"""
        M, S = s.M, s.m['sectors']; W = np.array([[*l['a'], *l['b']] for l in M.L if l['back'] < 0 or l['front'] not in s.dyn and l['back'] not in s.dyn and min(S[l['front']]['ceil'], S[l['back']]['ceil']) <= max(S[l['front']]['floor'], S[l['back']]['floor'])], float); s.wake, s.vis = {}, {}
        Q = [(i, t['lx'], t['ly'], t) for i, t in enumerate(s.mob)] + [(LIE + i, t['lx'], t['ly'], t) for i, t in enumerate(s.lie)]
        if not Q: return
        q = np.array([[x, y] for _, x, y, _ in Q], float) + .37; W = np.vstack([W, np.full((max(0, 16 - len(W)), 4), 1e7)]); walls_ = np.stack([W[:, 0], W[:, 1], W[:, 2] - W[:, 0], W[:, 3] - W[:, 1]]); an = np.radians([w[3]['angle'] for w in Q])
        for cy in range(M.ny):
            for cx in range(M.nx):
                P = [(cx * 128 + 8 + 28 * i, cy * 128 + 8 + 28 * j) for i in range(5) for j in range(5)]; P = [p for p in P if M.sector(*p) >= 0] if (cx, cy) in M.near or M.sector(cx * 128 + 64, cy * 128 + 64) >= 0 else []
                if not P: continue
                ok = np.zeros(len(Q), bool); fr = np.zeros(len(Q), bool); way = np.maximum(np.hypot(q[:, 0] - cx * 128 - 64, q[:, 1] - cy * 128 - 64) - 91, 0)
                for p in P:
                    d = q - p; c = fast.rays(p, q, walls_); ok |= c
                    fr |= c & ((-(d[:, 0] * np.cos(an) + d[:, 1] * np.sin(an)) > -40) | (np.hypot(d[:, 0], d[:, 1]) < 120))
                ok &= way < 2600; fr &= way < 1550              # farther a figure is 3 dots high; nobody looks farther than 1,500 units
                s.vis[cx, cy] = [Q[i][0] for i in sorted(np.nonzero(ok)[0], key=lambda i: (Q[i][0] >= LIE) * 1e6 + math.hypot(Q[i][1] - cx * 128 - 64, Q[i][2] - cy * 128 - 64))]; s.wake[cx, cy] = [Q[i][0] for i in np.nonzero(fr)[0] if Q[i][0] < LIE and Q[i][3]['type'] != 2035]
    def runs(s):
        """need of every square, in runs along the rows: addresses are added by ibank.  Squares where nobody stands, and quarters that do not matter, take what comes"""
        out = []
        for y in range(s.M.ny):
            row = []
            for x in range(s.M.nx):
                v = s.need.get((x, y))
                if v is None: continue
                m, q = v >> 4, v & 15 & v >> 4
                if row and not (row[-1][2] & m & (row[-1][1] ^ q)): row[-1][1] |= q; row[-1][2] |= m
                else: row.append([x, q, m])
            out.append(b''.join(bytes([row[i + 1][0] if i + 1 < len(row) else 255, q | m << 4]) for i, (x, q, m) in enumerate(row)) or bytes([255, 0]))
        return out
    def image(s, lab, pics=None):
        """first contents of cartridge RAM bank 2"""
        M, I = s.M, bytearray(8192)
        def put(n, v, i=0):
            for k, x in enumerate(v): I[lab[n] - 0x6000 + i + k] = int(x) & 255
        S = M.S; put('secf', [M.h(q['floor']) for q in S]); put('secc', [M.h(q['ceil']) for q in S]); put('sspec', [q['special'] for q in S]); put('slight', [q['light'] for q in S]); put('pzone', s.zone)
        put('gatea', [g[0] | g[3] << 7 for g in s.gates]); put('gateb', [g[1] for g in s.gates]); put('gates', [g[2] for g in s.gates]); put('ngate', [len(s.gates)]); put('nzone', [max(s.zone) + 1])
        for i, (tr, w, a, b) in enumerate(s.rules): put('rtrig', [tr], i + 1); put('rwhat', [w], i + 1); put('rfrom', [a], i + 1); put('rnum', [b], i + 1)
        for i, (x, k, lo, hi, v, w) in enumerate(s.moves):
            if k == 7: put('dsec', [x], i); put('dkind', [v * 256 // 360], i); [put(n, [q >> h], i) for n, q, h in (('dlow', lo * 8, 0), ('dhigh', lo * 8, 8), ('dspd', hi * 8, 0), ('dwait', hi * 8, 8))]; continue
            put('dsec', [x], i); put('dkind', [k], i); put('dspd', [v], i); put('dwait', [w], i); put('dlow', [M.h(lo) if k <= 5 else lo], i); put('dhigh', [M.h(hi) if k <= 5 else hi], i)
            if k <= 5: P = [p for l in M.L if x in (l['front'], l['back']) for p in (l['a'], l['b'])]; q = [f(p[j] for p in P) * 8 for j in (0, 1) for f in (min, max)]; put('dbox', [v >> 8 for v in q], 4 * i); put('dboxl', q, 4 * i)
        base = 128
        for i, t in enumerate(s.lie):
                if s.group.get(i, 0) & 1: continue
                i = s.slot[i] - 128; x, y = t['lx'] * 8, t['ly'] * 8; put('txl', [x], base + i); put('txh', [x >> 8], base + i); put('tyl', [y], base + i); put('tyh', [y >> 8], base + i); put('tz', [t['z']], base + i); put('tflag', [t['flags']], base + i)
                put('tkind', [rules.ITEM.get(t['type']) or rules.DECO[t['type']]], base + i)
        mt = []                                         # lines that monsters set off: known by the areas on both sides
        for r, i in s.trig:
            l = s.m['lines'][i]
            if s.rules[r - 1][0] & MON and s.rules[r - 1][1] in (1, 5):
                if (l['front'], l['back'], r) in mt: continue
                if l['front'] == l['back'] or len(mt) == 8: s.notes.append(f'line {i}: monsters do not set it off')
                else: mt.append((l['front'], l['back'], r))
        put('ngrp', [bool(s.group)]); put('brule', [s.boss]); put('nmtr', [len(mt)]); [put(n, [q[k] for q in mt]) for k, n in enumerate(('mtra', 'mtrb', 'mtrr'))]
        put('nliv', [len(s.mob)]); put('nmo', [min(len(s.mob), 127)]); put('nlie', [min(len(s.lie), 120)]); p = s.starts[0]; x, y = (p['x'] - M.x0) * 8, (p['y'] - M.y0) * 8; put('px', [0, x, x >> 8]); put('py', [0, y, y >> 8]); put('yaw', [0, p['angle'] * 256 // 360]); a = M.sector(p['x'] - M.x0 + .01, p['y'] - M.y0 + .013); put('pz', [0, M.h(S[a]['floor'])]); put('gridx', [M.nx, M.ny]); put('skill', [int(os.environ.get('SKILL', 2))])
        [put('tsec', [max(t['sec'], 0)], s.slot[i]) for i, t in enumerate(s.lie) if not s.group.get(i, 0) & 1]
        CI = {2014, 2015, 2013, 2023, 2022, 2024, 2026, 2045}; put('xtoti', [sum(1 for i, t in enumerate(s.lie) if t['type'] in CI and t['flags'] & k) for k in (1, 2, 4)])
        for n, v in (('lvx', M.x0 * 8), ('lvy', M.y0 * 8), ('lvz', M.h0)): put(n, [v, v >> 8])
        n = (s.deep[-1][0] - M.h0) // 2 if s.deep else 0; put('dpk', [n]); put('dpt', [M.h0 + 2 * i - s.true(M.h0 + 2 * i) for i in range(n)])
        if n > 32: raise ValueError('the pits are too deep')
        P = pics or {}; mv = P.get('movers') or [(x, int(k <= 3)) for x, k in dict.fromkeys((x, k) for x, k, *_ in s.moves if k <= 5)]; more = [q for q in dict.fromkeys((x, int(k <= 3)) for x, k, *_ in s.moves if k <= 5) if q not in mv]; s.notes += [f'heights that move but are not in the converter\'s list: {more}'] if more else []; mv = mv + more
        if len(mv) > 40: raise ValueError(f'{len(mv)} heights that move')
        put('vmn', [len(mv)]); put('vmsec', [a for a, _ in mv]); put('vmwhat', [b for _, b in mv]); s.pictures(P, put); return bytes(I)
    def crowd(s):
        """the living things of the map as crowd.s reads them: eight tables of 256 bytes"""
        b = bytearray(2048)
        for i, t in enumerate(s.mob):
            k = rules.KIND.get(t['type'], (0,))[0]
            for j, v in enumerate((t['lx'] * 8, t['lx'] * 8 >> 8, t['ly'] * 8, t['ly'] * 8 >> 8, t['flags'] & 15 | k << 4, t['angle'] * 256 // 360 if k else rules.DECO[t['type']], max(t['sec'], 0), s.zone[max(t['sec'], 0)])): b[j * 256 + i] = int(v) & 255
        return b
    def pictures(s, P, put):
        """numbers of pictures by what is to be seen.  P: number{} name -> number, monsters{} type -> 'A1' .. -> [name, mirrored], things{} type -> names, effects{}"""
        nr, at, F, R, PL = P.get('number', {}), {}, [], [], []; kfr = [0] * 8; put('kpn', [255] * 96); K = {v[0]: (t, v[1]) for t, v in rules.KIND.items()}; there = {t['type'] for t in s.mob}
        for k, (t, name) in K.items():
            if t not in there or k == 7: continue
            m = {q: v for q, v in P.get('monsters', {}).get(str(t), {}).items()}; kfr[k] = len(F); dead = [f for f in 'HIJKLMNOPQRSTU' if f + '0' in m]
            for i in range({'zom': 21, 'ser': 21, 'imp': 21, 'dem': 14, 'bar': 15}[name]):
                f = chr(65 + i)
                if f + '1' in m:
                    b = nr[m[f + '1'][0]]; F.append(b); R.append(1); q = [(nr[m[f + str(j)][0]] - b, m[f + str(j)][1]) for j in range(1, 9)]
                    if q == [(j, 0) for j in range(8)]: R[-1] = 2                      # eight different sides
                    elif q != [(0, 0), (1, 0), (2, 0), (3, 0), (4, 0), (3, 1), (2, 1), (1, 1)]: raise ValueError(f'pictures {t}{f}: sides are not in order {q}')
                elif f + '0' in m: F.append(nr[m[f + '0'][0]]); R.append(0)
                elif dead: x = 'M' if name in ('zom', 'ser') else 'N'; F.append(nr[m[dead[min(max(i - ord(x) + 65, 0), len(dead) - 1)] + '0'][0]]); R.append(0)     # torn to pieces, without its own pictures: falls
                else: F.append(255); R.append(0)
        kfr[7] = len(F); e = P.get('effects', {}); b = [nr[n] for n in e.get('BEXP', [])] or [255] * 5; r = [nr[n] for n in P.get('things', {}).get('2035', [])] or [255] * 2; F += b[:5] + [255] + (r * 2)[:2]; R += [0] * 8
        if len(F) > 128: raise ValueError('too many pictures of monsters')
        put('kfr', kfr); put('frp', F); put('frr', R)
        for t, k in list(rules.ITEM.items()) + list(rules.DECO.items()) + [(2007, 62), (2001, 63)]:
            n = P.get('things', {}).get(str(t)); 
            if not n or t not in {q['type'] for q in s.lie} | {2007, 2001}: continue
            n = [nr[q] for q in n]; n = n + n[1:-1][::-1] if len(n) not in (1, 2, 4, 8) else n; n = (n * 8)[:{1: 1, 2: 2, 4: 4, 6: 8, 8: 8}.get(len(n), 1)]; q = tuple(n)
            if q not in at: at[q] = len(PL); PL += n
            put('kpl', [at[q]], k - 32); put('kpn', [len(n) - 1], k - 32)
        ep = []
        for n, k in (('PUFF', 4), ('BLUD', 3), ('BAL1', 5), ('TFOG', 5), ('BAL7', 5), (None, 0), ('MISL', 5)):         # what a converter does not have looks like the imp's fireball; the flash of a teleporter is left out then
            q = [nr[x] for x in e.get(n, [])] if n else []
            if n in ('BAL7', 'MISL') and not q: ep.append(ep[2]); continue
            ep.append(len(PL)); PL += (q + [255] * k)[:k]
        put('epl', ep)
        if len(PL) > 64: raise ValueError('too many pictures of things')
        put('plst', PL)
    def pages(s):
        """the groups, a page each: txl, txh, tyl, tyh, tz, kind, area, difficulty"""
        b = bytearray(2048)
        for i, t in enumerate(s.lie):
            o = s.group.get(i, 0) * 256 + (s.slot[i] & 31)
            for k, v in enumerate((t['lx'] * 8, t['lx'] * 8 >> 8, t['ly'] * 8, t['ly'] * 8 >> 8, t['z'], rules.ITEM.get(t['type']) or rules.DECO[t['type']], max(t['sec'], 0), t['flags'])): b[o + 32 * k] = int(v) & 255
        return b
    def plan(s):
        """corners and lines as sees.c takes them: a line is a wall if it has one side or is shut and never moves"""
        V, S = {}, s.m['sectors']; at = lambda p: V.setdefault(p, len(V))
        l = np.array([(at(q['a']), at(q['b']), q['front'], q['back'], q['back'] < 0 or q['front'] not in s.dyn and q['back'] not in s.dyn and min(S[q['front']]['ceil'], S[q['back']]['ceil']) <= max(S[q['front']]['floor'], S[q['back']]['floor'])) for q in s.M.L], np.int32); return np.array(list(V), np.int32), l
    def sees(s, things=()):
        """-> for every area a row of bits for the areas, and one for the things (x, y, half width), of which something can be seen from anywhere in it.  On the plane, doors and lifts open: may be too many, never too few"""
        _, a, t = sight.sees(s.M, *s.plan(), things)
        return a, t
    def pairs(s):
        """{area: areas of which something can be seen from it}"""
        a, _ = s.sees(); n = len(a); return {i: np.nonzero(np.unpackbits(a[i], bitorder='little')[:n])[0].tolist() for i in range(n)}
    def rows(s, size=None, lam=1000):
        """regions, what can be seen from each: [area, cells, row of areas, row of things]; things: living ones by their numbers, then what lies about: by place, or with groups 8 times 4 bytes.
        size: areas are divided into cells of so many units (256, as src/lev.s counts, or None: not at all), which are joined again as long as that shows few things in vain (lam: things times walkable points)"""
        l = (len(s.mob) + 7) // 8; Q = [(i, t) for i, t in enumerate(s.mob)] + [(l * 8 + (s.group[i] * 32 + (s.slot[i] & 31) if s.group else i), t) for i, t in enumerate(s.lie)]; w = l + (32 if s.group else (len(s.lie) + 7) // 8)
        assert w <= 64; R, a, t = sight.sees(s.M, *s.plan(), [(q['lx'], q['ly'], 64 if q['type'] == 54 else 32) for _, q in Q], size); o = np.unpackbits(t, axis=1, bitorder='little')[:, :len(Q)]; C = sight.join(s.M, R, np.unpackbits(a, axis=1, bitorder='little'), o, size, lam); r = np.zeros((len(C), w * 8), np.uint8); r[:, [k for k, _ in Q]] = [c[3] for c in C]      # (the big tree is wider)
        return [(c[0], c[1], np.packbits(c[2], bitorder='little').tobytes(), np.packbits(q, bitorder='little').tobytes()) for c, q in zip(C, r)]
    def place(s):
        """the file that is read in place (src/lev.s): areas in sight and things that can be seen from every region, lying things in groups.  No address in it, it may stand anywhere in one bank"""
        b = bytearray(10); s.sizes = {}; s.R = s.rows(*s.fine); w16 = lambda v: int(v).to_bytes(2, 'little'); at = len(b); b[0], b[1] = (len(s.R[0][k]) for k in (2, 3)); b[2:4] = w16(at); b += bytes(2 * len(s.M.S)); of = {}; one = [r[0] for r in s.R] == list(range(len(s.M.S)))
        for i, r in enumerate(s.R): of.setdefault(r[0], []).append(i)
        if one: del b[at:]; b[2:4] = bytes(2); of = {}             # region = area
        for a, I in of.items():
            if len(I) == 1: b[at + 2 * a:at + 2 * a + 2] = w16(I[0]); continue
            c = {q: i - I[0] for i in I for q in s.R[i][1]}; x0, y0 = (min(q[k] for q in c) for k in (0, 1)); x1, y1 = (max(q[k] for q in c) for k in (0, 1)); b[at + 2 * a:at + 2 * a + 2] = w16(len(b) | 0x8000)
            b += bytes([x0, y0, x1 - x0 + 1]) + w16(I[0]) + bytes(c.get((x, y), 0) for y in range(y0, y1 + 1) for x in range(x0, x1 + 1))
        s.sizes['areas'] = len(b) - at; at = len(b); b[4:6] = w16(at); b += bytes(4 * len(s.R)); s.sizes['regions'] = 4 * len(s.R)
        for k in (0, 1):
            n = len(b); d, W = rowpack([r[2 + k] for r in s.R], n); b += d; s.sizes[('sight', 'things')[k]] = len(d)
            for i, w in enumerate(W): b[at + 4 * i + 2 * k:at + 4 * i + 2 * k + 2] = w16(w)
        if s.group:
            at = len(b); b[6:8] = w16(at); Q = s.runs(); b += bytes(2 * len(Q))
            for i, q in enumerate(Q): assert len(q) <= 64 and len(b) < 8192; b[at + 2 * i:at + 2 * i + 2] = w16(len(b) | (len(q) - 1 >> 3) << 13); b += q
            s.sizes['need'] = len(b) - at; b[8:10] = w16(len(b)); b += s.pages(); s.sizes['groups'] = 2048
        b += bytes(-len(b) % 8); return bytes(b)
def rowpack(R, base=0, deep=2):
    """rows of bytes, each as its difference to the most similar earlier one (after C1's form, phase3/c1/sight): the word of that row (bits 0..12 place, 13..15 length / 8 - 1, rounded up), high byte first, or only 255; then steps: 0 end, else bytes that are the same * 8 + bytes that differ (7 at most), those bytes.  base = place of the first row.  -> bytes, words of the rows"""
    def steps(v):
        o = bytearray(); i = skip = 0; n = len(v.rstrip(b'\0'))
        while i < n:
            if not v[i] and skip < 31: skip += 1; i += 1; continue
            j = i
            while j < n and j - i < 7 and (v[j] or j == i): j += 1
            o.append(skip << 3 | j - i); o += v[i:j]; i = j; skip = 0
        return bytes(o) + b'\0'
    out, words, own, seen = bytearray(), [], [], {}; A = np.zeros((len(R), len(R[0])), np.uint8)         # own: (word, how deep) of all different rows
    for r in R:
        if r in seen: words.append(seen[r]); continue
        n = len(own); A[n] = np.frombuffer(r, np.uint8); d = A[:n] ^ A[n]; near = [k for k in np.argsort((d != 0).sum(1), kind='stable')[:24] if own[k][1] < deep]
        q, k = min([(b'\xff' + steps(r), -1)] + [(own[k][0].to_bytes(2, 'big') + steps(d[k].tobytes()), k) for k in near], key=lambda q: len(q[0])); w = base + len(out) | (len(q) - 1 >> 3) << 13
        assert len(q) <= 64 and base + len(out) < 7936, (len(q), base + len(out)); seen[r] = w; words.append(w); own.append((w, own[k][1] + 1 if k >= 0 else 0)); out += q
    return bytes(out), words
def pics(path):
    """what the converter's level.json says about pictures, moving heights and sight"""
    d = json.load(open(path)); mv = [None] * sum(1 for h in d['heights'] if h['mover'])
    for i, h in enumerate(d['heights'][:len(mv)]): mv[i] = (h['mover']['sector'], int(h['mover']['what'] == 'ceil'))
    return dict(number={n: i for i, n in enumerate(d['pictures'])}, monsters={t: {f: (v['picture'], v['mirrored']) for f, v in m.items()} for t, m in d['monsters'].items()}, things={t: v['pictures'] for t, v in d['things'].items()}, effects=d['effects'], movers=mv)
def labels(path): return {l.split()[2][1:]: int(l.split()[1], 16) for l in open(path)}
FINE = {n: (256, 1000) for n in ('E1M3', 'E1M5', 'E1M6', 'E1M7')}               # maps with finer tables of what can be seen: together 6 KB more, a third to a seventh of the things hidden wrongly
def files(m, src, name, lab, P=None, first=5, fine=None):
    """a level as the program needs it.  m = neutral map (wad.load), src, name = the WAD (for its search tree), lab = names of the program (labels), P = pics(level.json).
    fine = (256, 1000): finer tables of what can be seen (Level.rows), () none, None: as in FINE.
    -> Level, dict(image = 8 KB, first contents of work memory bank GRAM; map = {bank of work memory: bytes}, from `first` (LBANK) on, three; place = file that is read in place, in one program bank)"""
    L = Level(m, FINE.get(name, ()) if fine is None else fine); L.seen() if len(L.lie) > 120 else None; L.groups(); L.small = compact.compact(L, src, name); B = compact.image(L.small, first); m_ = {k: bytes(B[k][:n]) for k, n in L.small.used.items()}
    last = m_.get(first + 2, b''); assert max(m_) <= first + 2 and len(last) <= LIVE - 0x80 - 0x6000, 'map too large'; m_[first + 2] = last + bytes(0x1000 - len(last)) + L.crowd()
    return L, dict(image=L.image(lab, P), map=m_, place=L.place())
if __name__ == '__main__':
    if sys.argv[1] == 'sight': import wad; json.dump(Level(wad.load(*sys.argv[2:4])).pairs(), open(sys.argv[4], 'w')); sys.exit()
    import wad; D = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/build/'; src, n, pj, out = sys.argv[1:5]; lab = labels(D + 'q.lab'); m = json.load(open(src)) if src.endswith('.json') else wad.load(src, n); L, f = files(m, src, n, lab, None if pj == '-' else pics(pj), lab['LBANK'] - 0xA0); o = f'{out}/{n}'; os.makedirs(o, exist_ok=True); M = L.M
    for k, v in {'image.bin': f['image'], 'place.bin': f['place'], **{f'map{k}.bin': v for k, v in f['map'].items()}}.items(): open(f'{o}/{k}', 'wb').write(v)
    json.dump(dict(map=n, image='image.bin', place='place.bin', work_memory={str(k): f'map{k}.bin' for k in f['map']}, bytes=dict(place=len(f['place']), parts=L.sizes, map={str(k): len(v) for k, v in f['map'].items()}), local_origin=[M.x0, M.y0], height_0=M.h0, squares=[M.nx, M.ny], rules=L.rules, moves=L.moves, notes=L.notes), open(o + '/manifest.json', 'w'), indent=1); print(n, len(f['place']), L.sizes, {k: len(v) for k, v in f['map'].items()}, L.notes, flush=True)
