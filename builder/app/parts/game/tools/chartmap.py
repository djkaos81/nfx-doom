# SPDX-License-Identifier: GPL-2.0-or-later
"""chartmap.py: where the rows of the map's screen (nes/chart.s, nes/chartv.s) lie in picture memory.
A row of 31 squares takes the tiles 8 c + 5 of one table of 256; tile 8 * 31 + 5 of every table stays empty.  From wall 1,024 on the walls themselves need these tiles, four walls a page of 2 KB,
so a map may only use the tables behind its last wall.  E1M6 has 1,381 walls and too few tables are left: there two rows share a table, each with the squares that its map really has, one of them moved."""
KEEP = {*range(42, 51), 53, 56}                                       # blocks: barons, torch, letters
ROWS, COLS, COMMON = 25, 31, 1100                                    # maps up to 1,100 walls share one arrangement
def tables(nodes):
    """free tables, block * 2 + half: a table is two pages of 2 KB"""
    first = (max(nodes - 1024, 0) + 3) // 4; barons = KEEP if nodes <= COMMON else {53, 56}
    return [t for b in range(32, 64) if b not in barons for t in (2 * b, 2 * b + 1) if (t - 64) * 2 >= first]
def masks(w, at):
    """for each row the squares that hold a dot of the map or a place inside it.  (The tip of the player's arrow can reach 4 dots farther: it is cut off there).  at: corner -> dot"""
    L = 254; g = bytearray(256 * 256); P = [at(*v) for v in w['verts']]
    for a, b, *_ in w['lines']:
        (x, y), (u, v) = P[a], P[b]; n = max(abs(u - x), abs(v - y), 1)
        for i in range(2 * n + 1): g[(round(y + (v - y) * i / 2 / n) + 4) * 256 + round(x + (u - x) * i / 2 / n) + 4] = 1
    todo = [0]; g[0] = 2                                              # what is reached from outside is no place for the player
    while todo:
        p = todo.pop()
        for q in (p - 1, p + 1, p - 256, p + 256):
            if 0 <= q < 65536 and abs((q & 255) - (p & 255)) < 2 and not g[q]: g[q] = 2; todo.append(q)
    m = [0] * ROWS
    for y in range(200):
        for x in range(248):
            if g[(y + 4) * 256 + x + 4] != 2:
                m[y >> 3] |= 1 << (x >> 3)
    return m
def turn(m, s): return sum(1 << (c + s) % COLS for c in range(COLS) if m >> c & 1)
def place(nodes, m):
    """-> for every row (table, shift, mask)"""
    T = tables(nodes); full = (1 << COLS) - 1
    if len(T) >= ROWS: return [(T[r], 0, full) for r in range(ROWS)]
    need = ROWS - len(T); fit = {(a, b): s for a in range(ROWS) for b in range(a + 1, ROWS) for s in range(COLS) if not m[a] & turn(m[b], s)}
    order = sorted(range(ROWS), key=lambda r: sum(r in k for k in fit))
    def seek(rest, k, used):
        if not k: return []
        for i, r in enumerate(rest):
            if r in used: continue
            for q in rest[i + 1:]:
                e = (min(r, q), max(r, q))
                if q not in used and e in fit:
                    x = seek(rest[i + 1:], k - 1, used | {r, q})
                    if x is not None: return [e] + x
        return None
    pairs = seek(order, need, frozenset()); assert pairs is not None, 'the rows of the map do not fit into the free tables'
    R = {}; T = list(T)
    for a, b in pairs: t = T.pop(0); R[a] = (t, 0, m[a]); R[b] = (t, fit[a, b], m[b])
    for r in range(ROWS):
        if r not in R: R[r] = (T.pop(0), 0, full)
    return [R[r] for r in range(ROWS)]
def files(maps):
    """maps: for each level (nodes, walls.pkl, corner -> dot).  -> text of nes/chartmap.inc, for each level the first row of its arrangement"""
    kinds, of = [place(COMMON, [0] * ROWS)], []
    for n, w, at in maps:
        if n <= COMMON: of.append(0)
        else: of.append(len(kinds) * ROWS); kinds.append(place(n, masks(w, at)))
    R = sum(kinds, []); assert len(R) <= 64; line = lambda n, v: n + ':\n' + ''.join(' .byte ' + ', '.join(map(str, v[i:i + 25])) + '\n' for i in range(0, len(v), 25))
    t = '; written by tools/chartmap.py: arrangements of the map\'s rows, 25 rows each\n.macro CHARTMAP\n' + line('ct_blk', [r[0] >> 1 for r in R]) + line('ct_half', [0x81 | (r[0] & 1) << 4 for r in R]) + line('ct_shift', [r[1] for r in R]) + line('ct_mask', [r[2] >> 8 * i & 255 for r in R for i in range(4)]) + '.endmacro\n'
    return t + '.macro CHARTKIND\n' + line('ct_kind', of) + '.endmacro\n', of
