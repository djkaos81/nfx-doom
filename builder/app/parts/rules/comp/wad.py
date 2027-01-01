# SPDX-License-Identifier: GPL-2.0-or-later
"""wad.py: a WAD map -> the neutral map of the game compiler (JSON).  Written for this project from the published description of the format. GPL-2.0-or-later
python3 -I comp/wad.py DOOM1.WAD E1M1 out.json"""
import json, struct, sys
def lumps(d):
    n, o = struct.unpack_from('<ii', d, 4); return [(d[o+i*16+8:o+i*16+16].split(b'\0')[0].decode('latin1'),) + struct.unpack_from('<ii', d, o+i*16) for i in range(n)]
def load(path, name):
    d = open(path, 'rb').read(); L = lumps(d); k = next(i for i, l in enumerate(L) if l[0] == name); G = {n: d[a:a+s] for n, a, s in L[k+1:k+11]}
    rec = lambda n, f: list(struct.iter_unpack(f, G[n])); sd = rec('SIDEDEFS', '<hh8s8s8sh'); s = lambda b: b.split(b'\0')[0].decode('latin1')
    n = len(G['SECTORS']) // 26; R = G.get('REJECT', b''); see = {a: [b for b in range(n) if not R[(a * n + b) // 8] >> ((a * n + b) % 8) & 1] for a in range(n)} if len(R) * 8 >= n * n else None
    return {'name': name, 'see': see, 'vertices': [list(v) for v in rec('VERTEXES', '<hh')],
        'lines': [{'v1': a, 'v2': b, 'flags': f, 'special': sp, 'tag': t, 'front': sd[r][5] if r >= 0 else -1, 'back': sd[l][5] if l >= 0 else -1, 'side': r, 'side2': l} for a, b, f, sp, t, r, l in rec('LINEDEFS', '<hhhhhhh')],
        'sides': [{'x': a, 'y': b, 'up': s(u), 'low': s(l), 'mid': s(m)} for a, b, u, l, m, _ in sd],
        'sectors': [{'floor': f, 'ceil': c, 'ft': s(a), 'ct': s(b), 'light': li, 'special': sp, 'tag': t} for f, c, a, b, li, sp, t in rec('SECTORS', '<hh8s8shhh')],
        'things': [{'x': x, 'y': y, 'angle': a, 'type': t, 'flags': f} for x, y, a, t, f in rec('THINGS', '<hhhhh')]}
if __name__ == '__main__': json.dump(load(*sys.argv[1:3]), open(sys.argv[3], 'w'))
