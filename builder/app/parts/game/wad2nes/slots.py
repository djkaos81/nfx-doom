# SPDX-License-Identifier: GPL-2.0-or-later
"""Which texture lies in which of the chip's places.  A wall names a place, not a texture, and cannot be rewritten while the game runs; so every texture has one place
for the whole level, and the program loads places when the player enters another sector.  Textures seen from the same sector must not share a place."""
import numpy as np
from . import build, level
def eyes(B, step, keep):
    """points of a grid in every area where somebody can stand -> lowest floors, {area: [(x, y)]}, areas of closed doors"""
    S = B.map.sectors; low = {s: level.lowest(B.map, s) for s, m in B.movers.items() if 'floor' in m}; pts = {}
    def open_(s): return s >= 0 and (S[s].ceil - low.get(s, S[s].floor) >= 56 or 'ceil' in B.movers.get(s, ()))
    for j in range(B.h * 64 // step):
        for i in range(B.w * 64 // step):
            x, y = B.x0 + (i + .5) * step, B.y0 - (j + .5) * step; s = build.sector_at(B, x, y)
            if open_(s): pts.setdefault(s, []).append((x, y))
    for s in range(len(S)):                                                  # steps, doors and other small sectors between the squares
        if s in pts or not open_(s): continue
        v = [(m.verts[l.a], m.verts[l.b]) for m in (B.map,) for l in m.lines if any(0 <= k < len(m.sides) and m.sides[k].sector == s for k in (l.right, l.left))]; xs, ys = [p.x for q in v for p in q], [p.y for q in v for p in q]
        h = [(x, y) for x in np.arange(min(xs) + 4, max(xs), 8) for y in np.arange(min(ys) + 4, max(ys), 8) if build.sector_at(B, x, y) == s]
        if h: pts[s] = [h[len(h) // 4], h[len(h) * 3 // 4]]
    return low, pts, {q[0] for i, q in enumerate(B.H.mover) if q and q[1] == 'ceil' and keep[i] < (S[q[0]].floor + 56) * 2}
def pose(B, u, keep, low, down, closed):
    """floors as they are, or all of them at their lowest (lifts, walls that sink); doors open, so that all rooms behind them count, or closed, so that their own pictures count"""
    u.H[:] = keep
    for q, h in enumerate(B.H.mover):
        if down and h and h[1] == 'floor': u.H[q] = int(low[h[0]] * 2)
        if not closed and h and h[1] == 'ceil': u.H[q] = int((B.map.sectors[h[0]].floor + 72) * 2)
def complete(B, V, a, exact):
    """what the eyes above missed: exact is {area: areas of which something can be seen} (calculated, tools of the rules).  Textures of those areas count with one dot, so their place is loaded
    unless it is wanted for something that was seen"""
    n = len(B.names); S = B.map.sectors; T = [set() for _ in S]; more = 0
    for i, w in enumerate(B.nodes):
        for q in {w.F, w.B} - {None}: T[q] |= {int(a[i, k]) for k in (14, 15)}
    for i, s in enumerate(S): T[i] |= {B.fnum[s.ftex], B.fnum[s.ctex]}
    for s in range(len(S)):
        B.sight.setdefault(s, {s}).update(exact[s])
        if s not in V: continue
        for t in {t for q in exact[s] for t in T[q] if 0 < t < n and not V[s][t]}: V[s][t] = 1; more += 1
    return more
def marks(B):
    """pictures that tell the player something: doors, switches, signs, lamps"""
    return np.array([bool(x) and x.startswith(('DOOR', 'BIGDOOR', 'SPCDOOR', 'EXIT', 'SW1', 'SW2', 'LITE')) and x not in ('DOORSTOP', 'DOORTRAK') for x in B.names])
def likeness(B):
    """how wrong texture j looks in the place of i: mean difference of colour"""
    n = len(B.names); m = np.zeros((n, 3)); 
    for i in range(1, n): m[i] = sum(B.texlab[i][k] * (B.tex[i] == k).mean() for k in range(4))
    return np.minimum(1, .15 + 4 * np.sqrt((((m[:, None] - m[None]) * [1, 1.6, 1.6]) ** 2).sum(2)))
