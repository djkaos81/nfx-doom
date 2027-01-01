# SPDX-License-Identifier: GPL-2.0-or-later
"""What the kernel needs of a level while it is played, as one 8 KB bank of the work memory (LEVB): light in strips, materials, heights, sets of heights.  Every map has its tables at the same places,
except those behind HEAP, whose places stand in the head.  image(J, where) -> bytes; inc() -> names for the assembler.
Light: a byte stands for four squares, one under the other (number of a pattern), four tables give their values (C1, light/)."""
from .rom import lo, hi, sh6
LEVB = 0xA3
PAT, SEC, TEX, MOV, ROWS = 142, 250, 104, 38, 28                # the most over the nine maps: patterns, areas, textures with the two of the sky (one that lies in small and in large places counts twice), moving heights, rows of strips
A = {}; _p = 0x6000
for _n, _k in [('L_D%d' % i, PAT) for i in range(4)] + [('k_texlo', TEX), ('k_texhi', TEX), ('k_texbk', TEX)] + [('k_mat%d' % i, TEX) for i in range(4)] + [('k_matlo', TEX), ('k_height', 128), ('f_row', SEC), ('f_lo', SEC), ('f_hi', SEC), ('MHUD', 128)]: A[_n] = _p; _p += _k
HEAP = _p
A.update(k_mv2=0x7DC6, k_mv1=0x7EC6, k_head=0x7EEE, k_sets=0x7EEE, k_setof=0x7EEF, k_start=0x7EF1, k_rows=0x7EF2, stlo=0x7FC6, sthi=0x7FE2)      # behind the 198 bytes of a page of a set; k_sets: page of the first, 0 none; k_rows: see far; MHUD: nes/melt.s
def inc(): return '; written by wad2nes.ram\nLEVB = $%02X\n' % LEVB + ''.join('%s = $%04X\n' % q for q in A.items())
def strips(L):
    w, h = len(L[0]), len(L); L = L + [L[-1]] * (-h % 4); s = [tuple(L[4 * r + j][x] for j in range(4)) for r in range(len(L) // 4) for x in range(w)]; U = sorted(set(s)); at = {q: i for i, q in enumerate(U)}
    return bytes(at[q] for q in s), U, w, len(L) // 4
def image(J, where):
    """where: {texels: (bank, address)}.  J['tails']: [bank, first, end] of other free pieces of the work memory -> the bank, bytes left in it, {(bank, address): what is to lie in those pieces}"""
    b = bytearray(8192); top = 0x7DC6; heap = HEAP; used = set()
    def put(a, v, most=8192):
        v = bytes(v); assert len(v) <= most, (hex(a), len(v), most); r = range(a, a + len(v)); assert not used & set(r) and a + len(v) <= 0x8000, hex(a); used.update(r); b[a - 0x6000:a - 0x6000 + len(v)] = v
    S, H, T = len(J['sectors']), J['heights'], J['textures']; put(0x7DC6, bytes(38)) if 0 else None
    if 'height_sets' in J:
        n = len(J['height_sets']); top = 0x8000 - 256 * n; M = [i for i, h in enumerate(H) if h['mover']]; assert M == list(range(len(M))) and len(M) <= MOV; b1 = lambda h: int(H[h]['value']) << 4 & 255; b2 = lambda h: int(H[h]['value']) >> 4 & 255
        for k, s in enumerate(J['height_sets']):
            assert not any(H[h]['mover'] for h in s[32:])
            put(top + 256 * k, bytes([h if H[h]['mover'] else 255 for h in s[:32]] + [b1(h) for h in s[:32]] + [b2(h) for h in s[:32]] + [b1(h) for h in s[32:]] + [b2(h) for h in s[32:]] + [s.index(m) if m in s else 255 for m in M]).ljust(198, b'\xff'), 198)
        put(A['k_mv1'], [b1(m) for m in M]); put(A['k_mv2'], [b2(m) for m in M]); start = J['area_set'][J['start_area']]; shown = [H[h] for h in J['height_sets'][start]]
    else: n = start = 0; shown = H + [dict(value=0, mover=None)] * (64 - len(H))
    def new(v): nonlocal heap; a = heap; heap += len(v); assert heap <= top, ('the bank of the level is full', heap - top); put(a, v); return a
    s, U, w, r = strips([bytes.fromhex(q) for q in J['light']]); a = new(s); put(A['stlo'], lo([a + w * i for i in range(r)]), ROWS); put(A['sthi'], hi([a + w * i for i in range(r)]), ROWS); [put(A['L_D%d' % j], [q[j] for q in U], PAT) for j in range(4)]
    of = new(bytes(J['area_set'])) if n else 0
    T = skies(J); t = [where[bytes.fromhex(q['texels'])] if q else (0, 0x8000) for q in T]; put(A['k_texlo'], lo([x[1] for x in t]), TEX); put(A['k_texhi'], hi([x[1] for x in t]), TEX); put(A['k_texbk'], [x[0] for x in t], TEX)
    m = [[int(v) for v in q['material']] if q else [0] * 4 for q in T]; assert max(map(max, m)) < 512; [put(A['k_mat%d' % k], [q[k] >> 1 for q in m], TEX) for k in range(4)]; put(A['k_matlo'], [sum((q[k] & 1) << 7 - k for k in range(4)) for q in m], TEX)
    w = [sh6(int(h['value'] * 2) * 32 + (h['mover'] is not None)) for h in shown]; assert all(x[0] in (0, 64) and not x[1] & 1 for x in w); put(A['k_height'], [x[1] | x[0] >> 6 for x in w] + [x[2] for x in w]); put(A['k_head'], [(0x80 - n) * (n > 0), of & 255, of >> 8, start]); left, more = far(J, put, [[LEVB & 15, heap, top]] + J['tails']); return bytes(b), left, more
def skies(J): return J['textures'] + [dict(texels=t, material=m) for t, m in zip(J['sky']['texels'], J['sky']['material'])]
def far(J, put, free):
    """what nes/kernel.s (needs) reads: which textures are to be in the 16 places, by area, and boxes of squares and directions where it is something else (wad2nes/deal.py); the two halves of the sky are the numbers behind the map's own.
    f_row: number of an area's row of 16, k_rows: the first row; f_lo, f_hi: its list, f_hi 0: none.  Areas share a row where they agree; a place an area does not use takes what the others want.
    A list: column and row of the area's first square of 128 units; groups: place << 4 | how many boxes (at most 14), each: directions, columns, rows, as first << 4 | how many - 1, directions counterclockwise from north, as v_a and the camera of build.camera count; texture; ends with 255.  Later ones win.
    Rows and lists lie wherever there is room: an upper byte holds the bank in its bits 7 to 5, below them bits 12 to 8 of the address.
    put(address, bytes): into the bank of the level.  free: pieces [bank, first, end], this bank first -> bytes left, {(bank, address): bytes}"""
    n = len(J['textures']); S = len(J['sectors']); assert n + 2 <= TEX, n; R, row = share({int(k): tuple(n + p - 14 if v < 0 else v for p, v in enumerate(r)) for k, r in J['rows'].items()}); assert len(R) <= 256
    free = [list(q) for q in free]; more = {}; big = lambda q: q[2] - q[1]
    def lay(v, q):
        k, a = q[0], q[1]; q[1] += len(v)
        if k == LEVB & 15: put(a, v)
        else: more.setdefault((k, next(x for K, x, _ in J['tails'] if K == k)), bytearray()).extend(v)
        return a & 255, k << 5 | a >> 8 & 31
    L = {}
    for s in range(S):
        if str(s) in J['boxes']: L.setdefault(lists(J['boxes'][str(s)], n), []).append(s)
    r = bytes(v for q in R for v in q); need = len(r) + sum(map(len, L)); q = next((q for q in free if big(q) >= len(r)), None)
    if q is None or need > sum(map(big, free)): raise SystemExit('no room for the lists of textures: %d, free %s' % (need, free))
    put(A['f_row'], [row.get(s, 0) for s in range(S)]); lo_, hi_ = bytearray(S), bytearray(S); put(A['k_rows'], lay(r, q))
    for v in L:
        q = next((q for q in free if big(q) >= len(v)), None)
        if q is None: raise SystemExit('no piece for a list of textures: %d, free %s' % (len(v), free))
        for s, x in zip(L[v], [lay(v, q)] * len(L[v])): lo_[s], hi_[s] = x
    put(A['f_lo'], lo_); put(A['f_hi'], hi_); return sum(map(big, free)), {k: bytes(v) for k, v in more.items()}
def share(rows):
    """rows with free places (0) -> distinct rows, {area: its row}"""
    R, at = [], {}
    for a in sorted(rows, key=lambda a: (-sum(map(bool, rows[a])), a)):
        v = rows[a]; fits = [(sum(bool(y) and not x for x, y in zip(q, v)), i) for i, q in enumerate(R) if all(x == y or not x or not y for x, y in zip(q, v))]
        if fits: i = min(fits)[1]; R[i] = [x or y for x, y in zip(R[i], v)]
        else: i = len(R); R.append(list(v))
        at[a] = i
    o = sorted(range(len(R)), key=lambda i: R[i]); no = {q: i for i, q in enumerate(o)}; return [tuple(R[i]) for i in o], {a: no[i] for a, i in at.items()}
def lists(b, n):
    x0, y0, l = b; o = bytearray((x0, y0)); arc = lambda a, b: a << 4 | b - a
    for p in range(16):
        q = [x for x in l if x[0] == p]
        for i in range(0, len(q), 14):
            o.append(p << 4 | len(q[i:i + 14]))
            for _, t, ya, yb, xa, xb, d, k in q[i:i + 14]: assert max(yb, xb) < 16 and 0 < k <= 16; o += bytes((d << 4 | k - 1, arc(xa, xb), arc(ya, yb), n + p - 14 if t < 0 else t))
    return bytes(o) + b'\xff'
def short(t):
    """dots of 32 x 32 that repeat themselves -> their first part, mark in the bank's number: 128 squares of 16 x 16, 64 two times 32 x 16, 192 few different rows: 32 numbers times 8, then the rows of 8 bytes.
    nes/kernel.s sends it as often as it takes"""
    if len(t) < 256: return t, 0
    r = [t[i * 8:i * 8 + 8] for i in range(32)]; u = list(dict.fromkeys(r)); a = [(t, 0), (bytes(8 * u.index(q) for q in r) + b''.join(u), 192)] if len(u) < 28 else [(t, 0)]
    if r[:16] == r[16:]: a.append((t[:128], 64)); all(x[:4] == x[4:] for x in r) and a.append((b''.join(x[:4] for x in r[:16]), 128))
    return min(a, key=lambda q: len(q[0]))
def pool(Js, banks):
    """the dots of all textures of all maps, each once, whole in one bank.  banks: [(number, first address)] -> {texels: (bank and mark, address)}, {bank: bytes}"""
    A = {bytes.fromhex(t['texels']) for J in Js for t in skies(J) + [q['pressed'] for q in J.get('switches', [])] if t}; T = sorted({short(t)[0] for t in A}, key=lambda t: (-len(t), t)); at, out = {}, {n: bytearray() for n, _ in banks}
    for t in T:
        n, a = next(((n, a) for n, a in banks if a + len(out[n]) + len(t) <= 0xC000), (None, 0))
        if n is None: raise SystemExit('no room for the textures')
        at[t] = n, a + len(out[n]); out[n] += t
    return {t: (at[short(t)[0]][0] | short(t)[1], at[short(t)[0]][1]) for t in A}, {n: bytes(b) for n, b in out.items()}
