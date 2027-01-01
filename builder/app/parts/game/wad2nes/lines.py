# SPDX-License-Identifier: GPL-2.0-or-later
"""Black lines at corners, wall tops and lintels, drawn by chips 755 (trial), 756 and 765 (final): what the walls have to tell it.
A wall carries two marks, "goes on flat here", at its two corners, so that no line stands where the tree cut it.  They take the two lowest of the six bits of the length factor, which then has steps of 8 in 256."""
import collections, math, os, numpy as np
ON = os.environ.get('MAPPER') in ('753', '755', '756', '765')
def factor(sec): return 256 + 2 * ((sec - 256) // 2 + 2 & ~3) if ON else sec          # nes/walls.s does the same
def marks(a, solid=16):
    v = collections.defaultdict(list); m = np.zeros(len(a), np.uint8)
    for i in range(len(a)):
        x0, z0, x1, z1 = map(int, a[i, :4]); dx, dz = x1 - x0, z1 - z0; n = math.hypot(dx, dz); v[x0, z0].append((i, 0, dx / n, dz / n)); v[x1, z1].append((i, 1, -dx / n, -dz / n))
    for q in v.values():
        for i, end, dx, dz in q:
            if not any(j != i and dx * bx + dz * bz < -0.99985 for j, _, bx, bz in q): continue            # no wall goes straight on beyond this corner
            s = -1 if end else 1; full = {1: False, -1: False}                                             # sides on which a whole wall stands at this corner: it parts the two pieces, which are never seen side by side
            for j, _, bx, bz in q:
                c = s * (dx * bz - dz * bx)
                if abs(c) > 0.0175 and a[j, solid]: full[1 if c > 0 else -1] = True
            if not full[1] or not a[i, solid] and not full[-1]: m[i] |= 1 << end
    return m
