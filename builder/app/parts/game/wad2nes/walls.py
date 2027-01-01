# SPDX-License-Identifier: GPL-2.0-or-later
"""The walls of a level without their 20-byte records: what nes/walls.s needs to make them from the map's corners, lines and areas while the level loads.

Streams, the walls in reverse order of the tree (a wall, those in front of it, those behind it):
  line    low byte of the line's number
  flags   bits 0-2 the rest of it, 3 the first corner is a cut, 4 the second, 5 walls in front, 6 walls behind, 7 the wall ends at another corner than its line
  look    number of a look
  cut     one byte for each cut corner, in the order the walls are read, the first corner first: number of a point
  end     number of that corner, low and high part, in the same order; at most 128
Points: x and z in 1/256 m, 16 bits.  Looks: lower texture << 1 | peg, from bit 6 on the marks of lines.py;  upper texture << 1 | peg;  way of the texture & 127 | middle << 7.
Areas: number of the floor's height, of the ceiling's, place of the floor's texture, of the ceiling's.   A wall is solid if its line has no area behind (255)."""
from . import lines
def streams(B):
    L = B.map; S = L.sectors; no = (lambda h: int(B.no[h])) if B.hsets else int
    pts, looks, line, flags, look, cut, end = {}, {}, [], [], [], [], []; num = {}; [num.setdefault((v.x, v.y), i) for i, v in enumerate(L.verts)]
    at = lambda p: (int((p[0] - B.x0) * 4), int((B.y0 - p[1]) * 4))
    for i, w in reversed(list(enumerate(B.nodes))):
        o = w.o or w; l = L.lines[o.line]; f = o.line >> 8
        if (L.verts[l.a].x, L.verts[l.a].y) != tuple(o.a): raise SystemExit('wall that does not start at the first corner of its line')
        if L.sides[l.right].sector != w.F or bool(w.solid) != (l.left == 65535) or not w.solid and L.sides[l.left].sector != w.B: raise SystemExit('wall with other areas than its line')
        if (L.verts[l.b].x, L.verts[l.b].y) != tuple(o.b): f |= 128; end.append(num[tuple(o.b)])
        for b, c, p in ((8, o.a, w.a), (16, o.b, w.b)):
            if tuple(c) != tuple(p): f |= b; cut.append(pts.setdefault(at(p), len(pts)))
        f |= (32 if w.f else 0) | (64 if w.n - 1 - w.f > 0 else 0); peg = 1 if w.peg else 0
        T = [31 if t == 255 else int(B.wallplace[i, k]) if t else 0 for k, t in ((0, w.lt), (1, w.ut))]; k = T[0] << 1 | peg | (int(B.words[i][20]) >> 1 & 3) << 6 if lines.ON else T[0] << 1 | peg, T[1] << 1 | peg, int(w.xoff) & 127 | (128 if w.mid else 0)
        line.append(o.line & 255); flags.append(f); look.append(looks.setdefault(k, len(looks)))
    if len(pts) > 256 or len(looks) > 256 or len(end) > 128: raise SystemExit('too many cuts, looks or ends')
    p, k = list(pts), list(looks); C = lambda g: bytes(g)
    return dict(line=C(line), flags=C(flags), look=C(look), cut=C(cut), end=C([e & 255 for e in end] + [e >> 8 for e in end]), points=C([q[0] & 255 for q in p] + [q[0] >> 8 for q in p] + [q[1] & 255 for q in p] + [q[1] >> 8 for q in p]), looks=C([v[i] for i in range(3) for v in k]),
        areas=C([no(B.ff[i]) for i in range(len(S))] + [no(B.fc[i]) for i in range(len(S))] + [int(B.flatplace.get((i, 2), 31)) for i in range(len(S))] + [int(B.flatplace.get((i, 1), 31)) for i in range(len(S))]))
