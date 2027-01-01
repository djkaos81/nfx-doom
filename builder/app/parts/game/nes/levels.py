"""levels.py OUTDIR LEVEL ... : levels.inc and levels.bin, what the kernel must know of each level.  LEVEL is DATADIR[,name=number...]: banks other than those of a program with one level.  SPDX-License-Identifier: GPL-2.0-or-later"""
import os, re, sys
F = 'level texel start tabs page pageh music nodes blocks x0 x0h y0 y0h movers w h sect many'.split()
def entry(spec):
    d, *o = spec.split(','); v = {k: int(q, 0) for k, q in re.findall(r'^(\w+) = (\$?-?\w+)', open(os.path.join(d, 'data.inc')).read().replace('$', '0x'), re.M) if re.match(r'-?(0x)?[0-9A-Fa-f]+$', q)}; x, y = v['LEVEL_X0'] * 8, v['LEVEL_Y0'] * 8
    e = dict(level=4, texel=v['B_TEXEL'], start=5, tabs=23, page=10, pageh=0x80, music=8, nodes=0, blocks=-(-v['N_NODES'] // 8) & 255, x0=x & 255, x0h=x >> 8 & 255, y0=y & 255, y0h=y >> 8 & 255, movers=v['N_MOVERS'], many=v.get('N_MOVING', v['N_MOVERS']) > 16, w=v['LIGHT_W'], h=v['LIGHT_H'], sect=v['N_SECTORS'])
    for q in o: k, n = q.split('='); assert k in e, k; e[k] = int(n)
    return bytes(int(e[k]) for k in F)
def write(out, specs):
    L = [entry(s) for s in specs]; open(os.path.join(out, 'levels.bin'), 'wb').write(b''.join(L)); open(os.path.join(out, 'levels.inc'), 'w').write('N_LEVELS = %d\nLV_SIZE = %d\n' % (len(L), len(F)))
if __name__ == '__main__': write(sys.argv[1], sys.argv[2:])
