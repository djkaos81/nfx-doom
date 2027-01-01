# SPDX-License-Identifier: GPL-2.0-or-later
"""The rules' map without its lines: nes/squares.s makes them while the level loads, from the corners and lines the walls are made of.  The records of a line and their order are those of comp/compact.py in the rules' repository."""
FIRST, RECORDS = 5, 0x7400 - 0x6000                                                      # bank of the tables; where in the bank of the corners the rest is unpacked
def split(c, files, lines):
    """c: Compact of the rules' level.  files: {bank: bytes} of its map.  lines: those of the walls maker, (corner, corner, area in front, area behind, ..)
    -> files without lines, bytes for W_BANKA from $7400 on, what the step tells: added to x and y, number of lines, squares from west to east"""
    F = {k: bytearray(v) for k, v in files.items()}; T = F[FIRST]; n = 0; end = len(T); w = lambda k: 9 if k > 1 else 8; base = []
    for k, G in enumerate(c.levels):
        base.append(n)
        for row in G:
            z = sum(map(len, row)) * w(k)
            if z:
                b, a = T[n] - 0xA0, (T[0x80 + n] | T[0x100 + n] << 8) - 0x6000
                if b == FIRST: end = min(end, a)
                else: F[b][a:a + z] = bytes(z)
            n += 1
    F[FIRST] = T[:end]; F = {k: bytes(v) for k, v in F.items() if any(v)}
    M = c.M; assert len(M.L) == len(lines) <= 1536; kinds, nums, given = bytearray(), bytearray(), bytearray(); at = {}
    def cell(a, b):
        x, y = min(a[0], b[0]) - 20, min(a[1], b[1]) - 20; s = max(abs(a[0] - b[0]), abs(a[1] - b[1])) + 40; k = next(k for k in range(4) if s <= 128 << k); return k, y >> 7 + k, x >> 7 + k
    def give(k, cy, cx, r): given.extend([base[k] + cy, cx]); given.extend(v & 255 for v in r); given.extend([(r[0] >> 8 | r[1] >> 8 << 2 | r[2] >> 8 << 4 | r[3] >> 8 << 6)] if k > 1 else [])
    for l, v in zip(M.L, lines):
        q = c.kind(l); P = c.pieces(l['a'], l['b'])
        if q is None: kinds.append(255); continue
        assert (l['front'], l['back'] if l['back'] >= 0 else 255) == (v[2], v[3] if v[3] >= 0 else 255), (l, v)
        R = []
        for p in P: s = cell(*p); i = at.get(s, 0); at[s] = i + 1; R.append((s, c.levels[s[0]][s[1]][s[2]][i]))
        if len(P) > 1: kinds.append(128 + len(P)); [give(*s, r) for s, r in R]; continue
        r = R[0][1]; assert (r[4] - 1) // 3 == q[0]; kinds.append(q[0])
        if (r[4] - 1) % 3 or q[0] in (1, 5, 6, 7): nums.append(r[7])
        else: assert r[7] == 0
    for k, G in enumerate(c.levels):                                                        # what is left: things that stand in the way
        for cy, row in enumerate(G):
            for cx, q in enumerate(row): [give(k, cy, cx, r) for r in q[at.get((k, cy, cx), 0):]]
    given.append(255); assert len(nums) <= 512 and len(given) <= 1024, (len(nums), len(given)); x0, y0 = origin(M, lines)
    return F, bytes(kinds).ljust(1536, b'\0') + bytes(nums).ljust(512, b'\0') + bytes(given), (x0, y0, len(lines), c.nx)
def origin(M, lines): return -M.x0, -M.y0
def step(p): x, y, n, w = p; return bytes([9]) + b''.join((v & 65535).to_bytes(2, 'little') for v in (x, y, n)) + bytes([w])
