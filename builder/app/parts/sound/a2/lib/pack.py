# SPDX-License-Identifier: GPL-2.0-or-later
"""Song data of the A2 driver: event lists -> patterns, phrases, tables -> 6502 bytes; runs them in a 6502 simulator and gives back every register write.
Events of a voice: ("n", pitch, instrument, attenuation, length) | ("l", pitch, length) legato or pitch change | ("a", attenuation, length) | ("h", length) | ("r", length) | ("x", length) cut.
pitch: 0-95 = note of the table, or ("f", register value).  A song is dict(voices=[[events of voice 0], ...], bounds=[pictures where a bar starts], loads=[(picture, waveform, slot, copy)], loop=picture or None).
Everything here is lossless: expand() turns the bytes back into the events and is compared with them after every build."""
import sys, pathlib, subprocess, collections, math, bisect, numpy as np
R = pathlib.Path(__file__).resolve().parents[2]; WREG, WAVES, DATA = 0x5580, 0x5400, 0x6000
def length(e): return e[-1]
def split(ev, cuts):
    """Cut the event list at the pictures in cuts; the part of an event behind a cut becomes a hold."""
    out = [[] for _ in range(len(cuts) - 1)]; t = 0; k = 0
    for e in ev:
        L = e[-1]; first = True
        while L > 0:
            while t >= cuts[k + 1]: k += 1
            n = min(L, cuts[k + 1] - t, 250); out[k].append(e[:-1] + (n,) if first else ("h", n)); first = False; t += n; L -= n
    return [merge_holds(x) for x in out]
def merge_holds(x):
    o = []
    for e in x:
        if o and e[0] == "h" and o[-1][-1] + e[1] <= 250: o[-1] = o[-1][:-1] + (o[-1][-1] + e[1],)
        else: o.append(e)
    return o
def pitches(x): return [e[1] for e in x if e[0] in "nl" and not isinstance(e[1], tuple)]
def canon(x, ibase=None, transpose=True):
    """(key, transpose, instrument offset): the same phrase at another pitch or with another instrument has the same key."""
    p = pitches(x); raw = any(e[0] in "nl" and isinstance(e[1], tuple) for e in x); t = p[0] if p and transpose and not raw else 0; i = min((e[2] for e in x if e[0] == "n"), default=0)
    return tuple(("n", e[1] if isinstance(e[1], tuple) else e[1] - t, e[2] - i) + e[3:] if e[0] == "n" else ("l", e[1] if isinstance(e[1], tuple) else e[1] - t) + e[2:] if e[0] == "l" else e for e in x), t, i
class Table:
    def __init__(s, size): s.n = collections.Counter(); s.size = size; s.ix = {}
    def freeze(s, base): s.ix = {v: base + i for i, (v, k) in enumerate(s.n.most_common(s.size)) if k > 1}; s.list = [v for v, _ in sorted(s.ix.items(), key=lambda a: a[1])]
def tokens(x, durs, atts, nf=None):
    """One pattern as a list of tokens (tuples of bytes)."""
    o = []; ins = 0; att = 0; dur = None; fr = None
    for e in x:
        L = e[-1]
        if L != dur: o.append((durs[L],) if L in durs else (0x67, L)); dur = L
        k = e[0]
        if k == "n":
            if e[2] != ins: o.append((0xC0 + e[2],) if e[2] < 32 else (0x62, e[2])); ins = e[2]
            if e[3] != att: o.append((atts[e[3]],) if e[3] in atts else (0x63, e[3])); att = e[3]
            if isinstance(e[1], tuple): fr = e[1][1]; o.append((0x69, fr & 255, fr >> 8))
            else: o.append((e[1],)); fr = nf and nf[e[1]]
        elif k == "l":
            if isinstance(e[1], tuple):
                f = e[1][1]; d = None if fr is None else f - fr; o.append((0x6A, d & 255) if d is not None and -128 <= d < 128 else (0x64, f & 255, f >> 8)); fr = f
            else: o.append((0x66, e[1])); fr = nf and nf[e[1]]
        elif k == "a": o.append((0x65, e[1])); att = e[1]
        else: o.append((dict(h=0x61, r=0x60, x=0x6B)[k],))
    q = []; i = 0
    while i < len(o):
        j = i
        while j < len(o) and o[j][0] == 0x6A and j - i < 100: j += 1
        if j - i > 1: q.append((0x6C, j - i - 1) + tuple(t[1] for t in o[i:j])); i = j
        else: q.append(o[i]); i += 1
    return q
def plan(songs, step, transpose=True, instruments=True, whole=True):
    """Patterns of `step` bars, shared, and the order lists."""
    pats = {}; orders = []; key2 = []
    for s in songs:
        end = sum(length(e) for e in s["voices"][0]); b = sorted({x for x in s["bounds"] if x < end} | {0} | ({s["loop"]} if s.get("loop") is not None else set()) | set(s.get("entries") or ()))
        if step >= 1: b = [x for i, x in enumerate(b) if i % int(step) == 0 or x == s.get("loop") or x in (s.get("entries") or ())]
        else: k = int(round(1 / step)); b = [x + (y - x) * j // k for x, y in zip(b, b[1:] + [end]) for j in range(k)]
        cuts = sorted(set(b)) + [end]; o = []
        for v in s["voices"]:
            l = []
            for x in split(v, cuts):
                k, t, i = canon(x, transpose=transpose and not s.get("still")) if whole else canon(x, transpose=False)
                if k not in pats: pats[k] = len(pats)
                l.append((pats[k], t, i))
            o.append(l)
        orders.append(o); key2.append(cuts)
    return list(pats), orders, key2
def join(pats, orders, loops):
    """Patterns that always follow each other become one."""
    pats = [list(p) for p in pats]; seqs = [(o, lp) for os, lp in zip(orders, loops) for o in os]
    while True:
        nxt = {}; prv = {}
        for o, lp in seqs:
            for a, b, j in zip([None] + o, o + [None], range(len(o) + 1)):
                A = a and a[0]; Z = b and b[0]; rel = (Z, b[1] - a[1], b[2] - a[2]) if a and b and j != lp else None
                if a: nxt.setdefault(A, set()).add(rel)
                if b: prv.setdefault(Z, set()).add(A if rel else None)
        pair = None; used = set(); ren = {}
        for a, n in nxt.items():
            if len(n) == 1:
                z = next(iter(n))
                if z and z[0] != a and len(prv[z[0]]) == 1 and a not in used and z[0] not in used and sum(map(tok_len, pats[a])) + sum(map(tok_len, pats[z[0]])) < 4000: ren[a] = z; used |= {a, z[0]}
        if not ren: break
        gone = set()
        for a, (z, dt, di) in ren.items():
            has = bool(pitches(pats[a])); hz = bool(pitches(pats[z])); hi = any(e[0] == "n" for e in pats[a])
            pats[a] = merge_holds(pats[a] + [("n", e[1] if isinstance(e[1], tuple) else e[1] + dt, e[2] + di) + e[3:] if e[0] == "n" else ("l", e[1] if isinstance(e[1], tuple) else e[1] + dt) + e[2:] if e[0] == "l" else e for e in pats[z]]); gone.add(z)
        for o, lp in seqs: o[:] = [x for x in o if x[0] not in gone]
        if any(lp is not None for _, lp in seqs): pass
    # patterns that now begin with a rest or hold may have a new lowest instrument or first pitch: normalise again
    fix = {}
    for i, p in enumerate(pats): k, t, n = canon(p); fix[i] = (k, t, n)
    ids = {}; 
    for o, _ in seqs: o[:] = [(ids.setdefault(fix[a][0], len(ids)), t + fix[a][1], n + fix[a][2]) for a, t, n in o]
    return list(ids), orders
def tok_len(e): return 2
def phrases(P, most=256, maxlen=48):
    """Repeated runs of tokens inside patterns become phrases (one level, no phrase inside a phrase)."""
    ph = []; P = [list(p) for p in P]
    while len(ph) < most:
        tab = collections.defaultdict(list)
        for i, p in enumerate(P):
            n = len(p)
            for a in range(n):
                sz = 0; h = ()
                for b in range(a, min(n, a + maxlen)):
                    if p[b][0] == "call": break
                    sz += len(p[b]); h = hash((h, p[b]))
                    if sz >= 3: tab[h].append((i, a, b + 1, sz))
        best = []; cost = 1 if len(ph) < 31 else 2
        for h, l in tab.items():
            if len(l) < 2: continue
            m = 0; li = la = -1
            for i, a, b, sz in l:
                if i != li or a >= la: m += 1; li, la = i, b
            g = m * (l[0][3] - cost) - (l[0][3] + 1 + 2)
            if g > 0: best.append((g, l))
        if not best: break
        best.sort(key=lambda x: -x[0]); taken = collections.defaultdict(list); did = 0
        for g, l in best[:400]:
            if len(ph) >= most or did >= 12: break
            if g < best[0][0] * .6: break
            ok = [x for x in l if all(x[2] <= a or x[1] >= b for a, b, _ in taken[x[0]])]; use = []; li = la = -1
            for i, a, b, sz in ok:
                if i != li or a >= la: use.append((i, a, b)); li, la = i, b
            sz = l[0][3]
            if len(use) * (sz - cost) - (sz + 3) <= .7 * g: continue
            i, a, b = use[0]; ph.append(P[i][a:b]); did += 1
            for i, a, b in use: taken[i].append((a, b, len(ph) - 1))
        if not did: break
        for i, t in taken.items():
            for a, b, k in sorted(t, reverse=True): P[i][a:b] = [("call", k)]
    return P, ph
def bytes_of(toks, end=True):
    assert all(0 <= x < 256 for t in toks for x in (t[1:] if t[0] == "call" else t)), "a value does not fit into a byte"
    o = []
    for t in toks: o += [0xE0 + t[1]] if t[0] == "call" and t[1] < 31 else [0x68, t[1]] if t[0] == "call" else list(t)
    return o + ([255] if end else [])
def order_bytes(o, lp, entries=()):
    """-> (bytes, offset of the loop entry, offsets of the other entries).  An adaptive piece may start at an entry with transposition and instrument offset 0, so both are said again there unless they are 0 anyway."""
    b = []; tr = 0; io = 0; i = 0; at = None; ent = {}
    while i < len(o):
        if i in entries: ent[i] = len(b); tr = tr and None; io = io and None
        if i == lp: at = len(b); tr = io = None
        p, t, k = o[i]; n = 1
        while i + n < len(o) and o[i + n] == o[i] and i + n != lp and i + n not in entries and n < 250: n += 1
        if t != tr: b += [0xFD, t & 255]; tr = t
        if k != io: b += [0xFC, k]; io = k
        if p < 192:
            if n > 2: b += [0xFB, n - 1]
            elif n == 2: n = 1
            b += [p]
        else: n = 1; b += [0xFA, p - 192]
        i += n
    return b, at, [ent[k] for k in entries]
NF = {}                                                                                              # register value of every note, by kind of voice (set by the caller)
def encode(songs, step=1, transpose=True, use_phrases=True, use_join=True, share=True):
    pats, orders, cuts = plan(songs, step, transpose)
    loops = [None if s.get("loop") is None else c.index(s["loop"]) for s, c in zip(songs, cuts)]; ents = [[c.index(x) for x in s.get("entries") or ()] for s, c in zip(songs, cuts)]
    if not share: pats, orders = [list(pats[a]) for os in orders for o in os for a, _, _ in o], (lambda it: [[[(next(it), t, i) for _, t, i in o] for o in os] for os in orders])(iter(range(10 ** 9)))
    if use_join and not any(ents) and all(l is None or l == 0 for l in loops): pats, orders = join(pats, orders, [0 if l == 0 else None for l in loops])
    used = collections.Counter(a for os in orders for o in os for a, _, _ in o); rank = {a: i for i, (a, _) in enumerate(used.most_common())}; pats = [pats[a] for a in rank]; orders = [[[(rank[a], t, i) for a, t, i in o] for o in os] for os in orders]
    base = [collections.Counter() for _ in pats]                                                 # the pattern is stored at the pitch it is used at most often
    for os, s in zip(orders, songs):                                                             # (a "still" song is moved as a whole by the program, so its own transposition must stay 0)
        for o in os:
            for a, t, _ in o: base[a][t] += 1 << 20 if s.get("still") else 1
    base = [b.most_common(1)[0][0] for b in base]; pats = [[(e[0], e[1] + b) + e[2:] if e[0] in "nl" and not isinstance(e[1], tuple) else e for e in p] for p, b in zip(pats, base)]; orders = [[[(a, t - base[a], i) for a, t, i in o] for o in os] for os in orders]
    for p in pats: assert all(0 <= x < 96 for x in pitches(p)), pitches(p)
    D, A = Table(64), Table(16)
    for p in pats:
        dur = att = None
        for e in p:
            if e[-1] != dur: D.n[e[-1]] += 1; dur = e[-1]
            if e[0] == "n" and e[3] != (att or 0): A.n[e[3]] += 1; att = e[3]
    D.freeze(0x80); A.freeze(0x70); users = [set() for _ in pats]
    for s, os in zip(songs, orders):
        for v, o in enumerate(os):
            for a, t, _ in o: users[a].add((s["kinds"][v] if s.get("kinds") else None, t))
    T = [tokens(p, D.ix, A.ix, NF.get(next(iter(u))[0]) if len(u) == 1 else None) for p, u in zip(pats, users)]; P, ph = phrases(T) if use_phrases else (T, [])
    one = quiet = None
    if any(l is None for l in loops): quiet = len(P); P = P + [[(0x67, 250), (0x60,)]]
    P = [bytes_of(p) for p in P]; ph = [bytes_of(p) for p in ph]; O = [[order_bytes(o, lp, en) for o in os] for os, lp, en in zip(orders, loops, ents)]
    size = dict(patterns=sum(map(len, P)), phrases=sum(map(len, ph)), pointers=2 * (len(P) + len(ph)), orders=sum(len(b) + 3 for os in O for b, _, _ in os), tables=len(D.list) + len(A.list)); size["music"] = sum(size.values())
    return dict(one=one, quiet_id=quiet or 0, late=[s.get('late') or [0] * 99 for s in songs], pats=P, phr=ph, orders=O, durs=D.list, atts=A.list, size=size, counts=dict(patterns=len(P), phrases=len(ph), step=step), loops=loops)
def best(songs, steps=(.5, 1, 2, 4, 8), **kw):
    r = []
    for st in steps:
        z = encode(songs, st, **kw)
        if len(z["pats"]) <= 192 + 256: r.append(z)
    return min(r, key=lambda z: z["size"]["music"])
