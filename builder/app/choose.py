# SPDX-License-Identifier: GPL-2.0-or-later
"""The converter searches for good colours, places and sizes with fractional numbers, and two processors do not round them alike.  So the outcome of every search is kept in choices/*.json:
which shades a figure uses, which textures share a place, how a picture is moved by a few rows.  These are settings, not pictures; the pictures come from the player's own file.
keep(wad2nes, dir)   the searches run and their outcome is written (needs a compiler; for the authors)
use(wad2nes, dir)    the searches are left out and the kept outcome is taken"""
import json, os
from collections import defaultdict
import numpy as np
DIGITS = 6                             # of the four colours of a texture; the ramps' hues are kept in full, because equally good ways to draw a row of a figure are told apart by the last digits
def modules():
    from wad2nes import art, build, colour, convert, figs, sim, slots, tight
    return art, build, colour, convert, figs, sim, slots, tight
def nearest(X, c): return ((X[:, None] - c[None]) ** 2).sum(2).argmin(1)
def loners(s, V, late):
    """the pieces of eight rows that stand alone, in a fixed order (as Tight.alike finds them)"""
    small = {}; longer = set()
    for n, v in V.items():
        if n[:4] in late: continue
        for r, c in v['copies']:
            for q in c:
                if len(q) == 1: small.setdefault(q[0], 1)
                else: longer.update(q)
    return [x for x in small if x not in longer]
def first(V, late): return [q for n, v in V.items() if n[:4] not in late for r, c in v['copies'] for q in c]
def longer(V, late, live):
    """the distant pictures of two places, in the order of Tight.near"""
    return list(dict.fromkeys(q for n, v in V.items() if n[:4] in live and n[:4] not in late for r, c in v['copies'] for q in c if len(q) == 2))
def file(d, m): return os.path.join(d, m + '.json')
def start(d, m, keeping):
    global now, count; count = 0; now = dict(centres=[], colours={}) if keeping else json.load(open(file(d, m)))
def save(d, m): open(file(d, m), 'w').write(json.dumps(now, separators=(',', ':'), default=lambda o: o.item()) + '\n')
def keep():
    art, build, colour, convert, figs, sim, slots, tight = modules(); means = art.kmeans
    def kmeans(X, k, *a, **o):
        c, n = means(X, k, *a, **o); v = (c if k > 4 else np.round(c, DIGITS)).tolist(); L = now['centres']; L.append(L.index(v) if v in L else v); return c, n
    art.kmeans = kmeans; learn = colour.Ramps.learn
    def learned(s, *a, **k): learn(s, *a, **k); now['shade'] = s.shade.tolist(); now['pair'] = s.pair.ravel().tolist()
    colour.Ramps.learn = learned; colours = figs.Figures.colours
    def chosen(s, group, *a, **k): g = colours(s, group, *a, **k); now['colours'][group] = g.shades; return g
    figs.Figures.colours = chosen; share = figs.share
    def shared(F, sets, *a): W = share(F, sets, *a); now['sets'] = {k: list(sets[k]) for k in ('items', 'gore')}; return W
    figs.share = shared; phases, alike = tight.Tight.phases, tight.Tight.alike
    def moved(s):
        V = phases(s); now['rows'] = {n: next(k for k in range(8) if s.seen[n, k] is v) for n, v in V.items()}
        return V
    def same(s, V, late, room):
        free = loners(s, V, late); at = {x: i for i, x in enumerate(free)}; a = first(V, late); alike(s, V, late, room); now['same'] = sorted({(at[p[0]], at[q[0]]) for p, q in zip(a, first(V, late)) if p != q})
    near = tight.Tight.near
    def shared_(s, V, late, n):
        L = longer(V, late, tight.OUTLINE); at = {q: i for i, q in enumerate(L)}; a = [q for v in V.values() for r, c in v['copies'] for q in c]; near(s, V, late, n)
        now['near'] = sorted({(at[p], at[q]) for p, q in zip(a, [q for v in V.values() for r, c in v['copies'] for q in c]) if p != q})              # a further try starts anew: the last one counts
    tight.Tight.phases, tight.Tight.alike, tight.Tight.near = moved, same, shared_
    from wad2nes import doors; seldom = doors.seldom
    def pairs(B, n, *a): now.setdefault('pairs', []).append([int(q) for q in seldom(B, n, *a)]); return now['pairs'][-1]
    doors.seldom = pairs; from wad2nes import deal; places = deal.places
    def dealt(B, V, D, a): now['deal'] = [int(p) for p in a]; return places(B, V, D, a)
    deal.places = dealt
def find(D):
    """wad2nes/deal.py find(): the place of every piece is kept (45 minutes of search); which textures may lie in a small place is seen again"""
    from wad2nes import deal
    B = D.B; a = np.array(now['deal'], np.int32); assert len(a) == len(D.tx), 'the choices belong to another file'
    D.small = np.array([i in B.small for i in range(len(B.names))]) | (deal.alike(B) <= .0005) & ~D.marks; D.cost = 0.; return a
def use():
    art, build, colour, convert, figs, sim, slots, tight = modules(); from wad2nes import deal, doors; import fast; sim.lib = lambda n: fast.lib(n if sim.NH == 64 else n + str(sim.NH)); deal.look = fast.look; deal.lib = fast.deal; deal.Deal.find = find
    def kmeans(X, k, *a, **o):
        global count
        v = now['centres'][count]; count += 1; c = np.array(now['centres'][v] if isinstance(v, int) else v); assert len(c) == k, 'the choices belong to another file'; return c, nearest(X, c)
    art.kmeans = kmeans
    class Ramps:
        load = colour.Ramps.load
        def __init__(s, chroma, tiles, weight, pals=None, **k): s.chroma = np.array(chroma); s.pals = pals; s.shade = np.array(now['shade'], np.uint16); s.pair = np.array(now['pair'], np.uint8).reshape(64, 4, 3)
        def learn(s, *a): pass
    colour.Ramps = Ramps; convert.scenes = lambda B: (); build.places = lambda B, *a, **k: [(0, 0, 0, 0)]
    def colours(s, group, lumps, weight=None):
        g = s.groups[group] = figs.Group(group); g.shades = list(now['colours'][group]); l = np.array(g.shades); L = colour.lightness(l % 32); r = s.chroma[l // 32]; g.lab = np.stack([L, L * r[:, 0], L * r[:, 1]], 1) / [1, 1.4, 1.4]
        D = np.zeros((16, 16)); d = g.lab[:, None] - g.lab[None]; D[1:, 1:] = 1.0 * d[..., 0] ** 2 + 2 * (d[..., 1:] ** 2).sum(2); D[0, 1:] = D[1:, 0] = .06; g.D = D; g.sprite = lumps[0][:4]; return g
    figs.Figures.colours = colours; figs.share = lambda F, sets, ls, types: sets.update(now['sets']) or {}
    def alike(s, V, late, room):
        free = loners(s, V, late); to = {free[i]: free[j] for i, j in now['same']}
        for n, v in V.items():
            if n[:4] not in late: v['copies'] = [(r, [(to.get(q[0], q[0]),) if len(q) == 1 else q for q in c]) for r, c in v['copies']]
    tight.Tight.phases = lambda s: {n: s.variant(n, now['rows'][n]) for n in s.pics}; tight.Tight.alike = alike
    def settled(s, *a): s.short = 0; s.shared = []; return s.settle(*a, less='near' in now)
    def near(s, V, late, n):
        L = longer(V, late, tight.OUTLINE); to = {L[i]: L[j] for i, j in now['near']}
        for v in V.values(): v['copies'] = [(r, [to.get(q, q) for q in c]) for r, c in v['copies']]
    tight.Tight.settled, tight.Tight.near = settled, near
    doors.seldom = lambda *a: now['pairs'].pop(0)
