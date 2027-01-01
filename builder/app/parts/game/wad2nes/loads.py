# SPDX-License-Identifier: GPL-2.0-or-later
"""What the loader (nes/load.s) unpacks for a level, and the steps it takes.   python3 -m wad2nes.loads OUT LEVEL.pkl ... shell.chr   (walls.pkl of tools/nine.py; the title comes last)
A list: 1 ram low high (next stream there), 2 ram page pages (steps into sums), 3 origin and number (walls), 6 ram page block (tiles of the title), 5 address bank next address, bank (where the streams lie), 0 end.  RZ: folder with rz.py of the storage tools."""
import os, pickle, sys
sys.path.insert(0, os.environ['RZ']); import rz
lo = lambda v: bytes(int(x) & 255 for x in v)
hi = lambda v: bytes(int(x) >> 8 & 255 for x in v)
def steps(c): return bytes((b - a) & 255 for a, b in zip(b'\0' + bytes(c), c))
def walls(D):
    """streams and steps for the walls of one level: what nes/walls.s wants in banks 3 to 5"""
    s, V, L = D['s'], D['verts'], D['lines']; S, P = [], []
    def put(bank, cols, sums=()):                                                      # columns at pages; one stream for each bank, the gaps are zeros and cost next to nothing
        b = bytearray(max(a + len(c) for a, c in cols) - 0x6000)
        for a, c in cols: b[a - 0x6000:a - 0x6000 + len(c)] = c
        for a, n in sums: k = (a - 0x6000); b[k:k + n] = steps(b[k:k + n]) if n % 256 == 0 else None
        S.append(bytes(b)); P.append(bytes((1, 0xA0 + bank, 0, 0x60)))
        for a, n in sums: P.append(bytes((2, 0xA0 + bank, a >> 8, n >> 8)))
    four = lambda b, k: [b[i * (len(b) // k):(i + 1) * (len(b) // k)] for i in range(k)]
    x, y = [v[0] for v in V], [v[1] for v in V]; e = len(s['end']) // 2; up = lambda n: -(-n // 256) * 256
    put(3, [(0x6000, lo(x)), (0x6500, hi(x)), (0x6A00, lo(y)), (0x6F00, hi(y))] + [(0x7400 + 256 * i, c) for i, c in enumerate(four(s['points'], 4))] + [(0x7800 + 256 * i, c) for i, c in enumerate(four(s['looks'], 3))] + [(0x7B00, s['cut']), (0x7D00, s['end'][:e]), (0x7D80, s['end'][e:])], [(0x6000, up(len(V))), (0x6A00, up(len(V)))])
    a, b = [l[0] for l in L], [l[1] for l in L]
    put(4, [(0x6000, lo(a)), (0x6600, lo(b)), (0x6C00, bytes(p >> 8 | q >> 8 << 4 for p, q in zip(a, b))), (0x7200, bytes(l[2] for l in L)), (0x7800, bytes(l[3] for l in L))], [(0x6000, up(len(L))), (0x6600, up(len(L)))])
    n = len(s['line']); put(5, [(0x6000, s['line']), (0x6600, s['flags']), (0x6C00, s['look'])] + [(0x7200 + 256 * i, c) for i, c in enumerate(four(s['areas'], 4))], [(0x6000, up(n))])
    P.append(bytes([3]) + b''.join((int(v) & 65535).to_bytes(2, 'little') for v in (D['x0'], D['y0'], n))); 
    if 'ram' in D: from .ram import LEVB; S.append(D['ram']); P.append(bytes((1, LEVB, 0, 0x60)))                      # last, because the walls need the bank before
    if 'page' in D: S.append(D['page']); P.append(bytes((1, 0xA1, 0, 0x60)))                                                 # the tables of its music
    return S, P
def title(chr_, page=None):
    """the tiles of the title: upper table of the block that wad2nes.shell made"""
    from .shell import BLOCK; S, P = [chr_[4096:]], [bytes((1, 0xA3, 0, 0x60)), bytes((6, 0xA3, 0x10, 0x80 | BLOCK))]
    if page: S.append(page); P.append(bytes((1, 0xA1, 0, 0x60)))
    return S, P
def write(out, levels):
    data = b''; t = 'N_LISTS = %d\n' % len(levels); at = []; tot = []
    for D in levels:
        S, P = title(*D) if isinstance(D, tuple) else walls(D); at.append((len(data), P)); q = [rz.pack(s) for s in S]; tot.append([len(x) for x in q]); data += b''.join(q)
    names = ['list%d' % i for i in range(len(levels))]; row = lambda b: '        .byte   ' + ','.join(map(str, b)) + '\n'
    body = 'list_lo: .byte %s\nlist_hi: .byte %s\n' % (', '.join('<' + n for n in names), ', '.join('>' + n for n in names))
    for n, (o, P) in zip(names, at):                                                    # a ribbon over two banks: the second piece begins with the three bytes that would name a third
        k, q = divmod(o, 0x4000); q += 3 * k; assert k < 2 and q < 0x4000
        body += '%s: .byte 5, $%02X, $%02X, B_DATA + %d, 0, $80, B_DATA + 1\n' % (n, q & 255, 0x80 + (q >> 8), k) + ''.join(map(row, P)) + '        .byte   0\n'
    assert len(data) <= 0x7FFD, 'packed levels need a third bank'
    for i, x in enumerate((data[:0x4000], bytes(3) + data[0x4000:] if len(data) > 0x4000 else b'')): open(os.path.join(out, 'loads%d.bin' % i), 'wb').write(x)
    open(os.path.join(out, 'loads.inc'), 'w').write(t); open(os.path.join(out, 'lists.inc'), 'w').write(body); return tot
if __name__ == '__main__':
    out, *a = sys.argv[1:]; os.makedirs(out, exist_ok=True)
    for x, t in zip(a, write(out, [pickle.load(open(x, 'rb')) if x.endswith('.pkl') else (open(x, 'rb').read(),) for x in a])): print(os.path.basename(x), t, sum(t))
