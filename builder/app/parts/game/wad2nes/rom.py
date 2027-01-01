# SPDX-License-Identifier: GPL-2.0-or-later
"""level.json + chr.bin -> the program banks with data for the NES kernel (nes/*.s).   python3 -m wad2nes.rom LEVELDIR OUTDIR [--path path.json]
Bank 1: logarithms and pictures.  Banks 2, 3: everything that depends on the direction.  Bank 4: light, textures.  Bank 5: tables for the start, status bar, weapons."""
import json, math, os, sys, numpy as np
from . import chip, hud
KX, KY, H0 = 160, 183, 208
HIGHBAR = os.environ.get('MAPPER') in ('753', '765')         # the chip draws 192 lines, the status bar stands 16 lines higher (nes/zp.inc)
def lo(v): return bytes(int(x) & 255 for x in v)
def hi(v): return bytes(int(x) >> 8 & 255 for x in v)
def sh6(v): v = (int(v) & 0x3FFFF) << 6; return bytes((v & 255, v >> 8 & 255, v >> 16))
def l2(v): return round(256 * math.log2(v))
def enc8(d):
    """1/distance of the chip, upper 8 bits, for d map units"""
    v = min(67108863, int(4194304 * 64 / max(d, .01))); e = v.bit_length() - 12; return (v if v < 4096 else e << 12 | v >> e - 1 & 4095) >> 8
class Bank:
    def __init__(s, n, at=0x8000, size=0x4000): s.n, s.b, s.at, s.size, s.names = n, bytearray(), at, size, {}
    def put(s, name, data, align=1):
        while len(s.b) % align: s.b.append(0xFF)
        s.names[name] = s.at + len(s.b); s.b += bytes(data)
        if len(s.b) > s.size: raise SystemExit('bank %d is full at %s: %d' % (s.n, name, len(s.b)))
    def end(s): return bytes(s.b) + b'\xFF' * (s.size - len(s.b))
FIRST, PARTS = 96, 7                # nearest distance of a figure in 1/8 unit; the tables over the distance have a part of 256 places for every doubling
def reach(b):
    """tables over the distance d in 1/8 unit: d itself below 512, then d / 2, d / 4 ...  See figures.s"""
    D = [max(FIRST, i) for i in range(512)] + [((256 + i) << p) + ((1 << p) - 1) / 2 for p in range(1, PARTS - 1) for i in range(256)]
    x = [min(32767, round(10240 * 256 / d)) for d in D]; y = [min(32767, round(10240 * 256 * KY / KX / d)) for d in D]                                   # dots and lines for 1/8 unit * 64 * 256
    for n, v in (('rlo', lo(x)), ('rhi', hi(x)), ('rvlo', lo(y)), ('rvhi', hi(y)), ('rz', bytes(min(254, enc8(d / 8) + 1) for d in D))): b.put(n, v, 256)
    q = [round(32767 * math.sin(i * math.pi / 512)) for i in range(256)]; b.put('sinelo', lo(q), 256); b.put('sinehi', hi(q), 256)                              # a quarter of a turn, for the chip's multiplication
    b.put('part', bytes(max(0, i).bit_length() for i in range(64))); b.put('reach', bytes(int((256 * (i + 1) * 128 / KX + 264) // 256) + 1 for i in range(64)))       # part for the upper byte of the distance; from which upper byte on a thing is beside the picture
    b.put('wofx', lo([round(-13 * math.sin(i * math.pi / 128)) - 16 for i in range(256)])); b.put('wofz', lo([round(-13 * math.cos(i * math.pi / 128)) - 16 for i in range(256)]))        # corner of the light window from the eye's square
    return b
SIZES = 'ptop', 'pkind', 'pcopies', 'phlo', 'phhi', 'pwlo', 'pwhi', 'pdvlo', 'pdvhi', 'pdulo', 'pduhi'
def both(T, other, b):
    """tables for two sets of pictures, T and the level.json other, that differ only in the first numbers: those of the other set stand 256 places on.
    The sizes are the same for many pictures: they are stored once, pshape has the row"""
    c = Bank(1); pictures(other, c); n = len(T['ptop']); O = {k: c.b[c.names[k] - c.at:][:n] for k in T}; k = max([i + 1 for i in range(n) if any(T[t][i] != O[t][i] for t in T)], default=0)
    row = lambda S, i: tuple(S[t][i] for t in SIZES); rows = sorted({row(S, i) for S in (T, O) for i in range(n)}); assert n <= 256 and len(rows) <= 256
    join = lambda x, y: bytes(x).ljust(256, b'\xff') + bytes(y[:k])
    b.put('pshape', join([rows.index(row(T, i)) for i in range(n)], [rows.index(row(O, i)) for i in range(n)]))
    for j, t in enumerate(SIZES): b.put(t, [r[j] for r in rows])
    for t in T:
        if t not in SIZES: b.put(t, join(T[t], O[t]))
    b.other = k
def spot(a): return (a & 7) << 5 | (a >> 11 & 1) << 1 | a >> 12 & 1, (a & 2047) >> 3
def pictures(J, b, other=None):
    """what the kernel must know of a picture, a table for every number"""
    order = list(J['pictures']); first = {}; T = {}; add = lambda n, v: T.setdefault(n, bytearray()).append(int(v))
    for i, c in enumerate(J['colour_sets']): first.setdefault(c['group'], i)
    for k in order:
        p = J['pictures'][k]; W, H = p['width'], p['height']; cs = sorted(p['copies'], key=lambda c: -c['rows']); wide = len(cs[0]['place']) == 2; s = first[p['set']]; assert len(cs) in (2, 3, 4) and all(len(c['place']) == 1 for c in cs[1:]) and (W == 64 or not wide)
        assert all(cs[0]['rows'] == c['rows'] << i for i, c in enumerate(cs)), k                                                                       # every copy has half the rows of the one before
        dark = s + 1 < len(J['colour_sets']) and J['colour_sets'][s + 1]['group'] == p['set']; add('ptop', p['top']); add('pkind', wide << 7 | dark << 6 | s); add('pcopies', len(cs) - 1)
        for n, v in (('ph', H * 8), ('pw', W * 4), ('pdv', cs[0]['rows'] * 128 * 16 * 32 / (H * KY)), ('pdu', 4096 * 64 * 32 / (W * KX))): v = int(round(v)); add(n + 'lo', v & 255); add(n + 'hi', v >> 8)      # height and half width in 1/8 unit; rows a line * 16, texels a dot * 64, both * 256 for 1/8 unit of distance
        for i in range(4): a = spot(cs[min(i, len(cs) - 1)]['place'][0]); add('c10_%d' % i, a[0]); add('c11_%d' % i, a[1])
        a = spot(cs[0]['place'][-1]); add('c10b', a[0]); add('c11b', a[1])
    if other is None:
        for n, v in T.items(): b.put(n, v)
    else: both(T, other, b)
    return {k: i for i, k in enumerate(order)}
def turns():
    """what the chip needs for each of 1,024 directions, 32 bytes: words 68, 69, 70 (without its highest byte), 71, 72 of the line unit, then 89 to 94 of the finder"""
    C = chip.Level.camera; s = type('S', (), {})(); o = []
    for i in range(1024):
        c = C(s, 0, 0, 0, i * 2 * math.pi / 1024); dx, dz = c['dx'] & 0x7FFFFF, c['dz'] & 0x7FFFFF; w70 = sh6(dz >> 18 << 5 | dx >> 18); assert w70[2] == 0
        o.append(sh6(dx) + sh6(dz) + w70[:2] + sh6(c['sx'] & 32767) + sh6(c['sz'] & 32767) + b''.join(sh6(v) for v in (c['sn'], c['cs'], c['sx'], c['sz'], c['dx'] >> 5, c['dz'] >> 5))); assert len(o[-1]) == 32
    return o
def turn():
    """the same for 256 directions, from which the kernel makes the others (turnto): word 70 of all four quarters in place of 71 and 72"""
    t = turns(); return b''.join(t[i][:6] + b''.join(t[i + 256 * q][6:8] for q in range(4)) + t[i][14:] for i in range(256))
ROOM = {}                           # several levels in one program: the most squares, rows, columns, sectors, textures of them, so that all tables lie at the same places
def pad(b, k, one=1): return bytes(b).ljust(ROOM.get(k, 0) * one, b'\0')
def level(J):
    b = Bank(4); T = J['textures']; h = len(J['light']); w = len(J['light'][0]) // 2; S = len(J['sectors'])
    b.put('light', pad(b''.join(bytes.fromhex(r) for r in J['light']), 'cells'), 256); b.put('lightlo', pad(lo([b.names['light'] + w * i for i in range(h)]), 'h')); b.put('lighthi', pad(hi([b.names['light'] + w * i for i in range(h)]), 'h'))
    b.put('loads', pad(b''.join(bytes(max(0, J['rows'].get(str(s), [0] * 16)[p]) for s in range(S)) for p in range(1, 14)), 'sectors', 13))      # programs without the loader: what an area wants most of the time (far.py), no exceptions
    at = [0] * len(T); keep = bytearray()
    for i, t in enumerate(T):
        if t and t['texels']: at[i] = len(keep); keep += bytes.fromhex(t['texels'])
    X = 'textures'; n = 10 * max(len(T), ROOM.get(X, 0)); own = len(b.b) + len(keep) + n > b.size                                  # many textures: their dots get a bank of their own,
    c = Bank(24) if own else b; c.b += bytes(ROOM.get('head', 0) if own else 0); first = c.at + len(c.b)                              # behind the last walls of a level that has more than fit in one bank
    if own or not ROOM: c.put('texels', keep)
    else: first += n                                                                                                                   # several levels: the tables come first, so they lie at the same places in all
    b.put('texlo', pad(lo([first + a for a in at]), X)); b.put('texhi', pad(hi([first + a for a in at]), X))
    for k in range(4): m = [t['material'][k] << 7 if t else 0 for t in T]; b.put('mat%dlo' % k, pad(lo(m), X)); b.put('mat%dhi' % k, pad(hi(m), X))
    if ROOM and not own: b.put('texels', keep); assert b.names['texels'] == first
    J['_size'] = w, h; return b, c
def sets(b, J):
    """numbers whose height depends on the area: the set of every area, and a page for every set (nes/kernel.s, movers): 32 moving heights by number or $FF, two bytes of the word of the
    lower 32 numbers, of the upper 32, then the number of every moving height or $FF.  First the words of all moving heights at the start"""
    H = J['heights']; M = [i for i, h in enumerate(H) if h['mover']]; assert M == list(range(len(M))) and len(M) <= 64; b1 = lambda h: int(H[h]['value']) << 4 & 255; b2 = lambda h: int(H[h]['value']) >> 4 & 255
    o = bytearray()
    for s in J['height_sets']:
        assert not any(H[h]['mover'] for h in s[32:]); no = [s.index(m) if m in s else 255 for m in M]
        o += bytes([h if H[h]['mover'] else 255 for h in s[:32]] + [b1(h) for h in s[:32]] + [b2(h) for h in s[:32]] + [b1(h) for h in s[32:]] + [b2(h) for h in s[32:]] + no).ljust(256, b'\xff')
    b.put('t_setof', J['area_set'], 256); b.put('t_sets', o, 256); b.put('t_move1', [b1(m) for m in M]); b.put('t_move2', [b2(m) for m in M]); return ['REGIONS = %d' % len(J['height_sets']), 'START_SET = %d' % J['area_set'][J['start_area']]]
def start(J, inc):
    b = Bank(5); L = [bytes.fromhex(r) for r in J['light']]; b.put('tlight', pad(b''.join(bytes(r[x] for r in L) for x in range(len(L[0]))), 'cells')); b.put('tlightlo', pad(lo([0x8000 + x * len(L) for x in range(len(L[0]))]), 'w')); b.put('tlighthi', pad(hi([0x8000 + x * len(L) for x in range(len(L[0]))]), 'w')); b.put('t_shade', b''.join(lo([v << 7]) + hi([v << 7]) for v in J['shades']), 256); b.put('t_colour', b''.join(lo([v << 7]) + hi([v << 7]) for v in J['colours']), 256)
    b.put('t_pair', bytes(c << 4 | l << 2 | d for q in J['pairs'] for c, d, l in q), 256); b.put('t_sky', bytes.fromhex(''.join(J['sky']['texels'])), 256); b.put('t_skymat', b''.join(lo([v << 7]) + hi([v << 7]) for m in J['sky']['material'] for v in m))
    H = J['heights'] + [dict(value=0, mover=None)] * (64 - len(J['heights']))
    if 'height_sets' in J: inc += sets(b, J); H = [J['heights'][h] for h in J['height_sets'][J['area_set'][J['start_area']]]]
    b.put('t_height', b''.join(sh6(int(h['value'] * 2) * 32 + (h['mover'] is not None)) for h in H))
    P = [15] + J['palettes'][0] + [15] + J['palettes'][1] + [15] + J['palettes'][2] + [15] + J['palettes'][3]; b.put('t_pal', P + sum(([15] + list(p) for p in J['sprite_palettes']), []))
    st = J['status']; at = st['attributes']; b.put('t_hud', sum(st['map'], []) + st['map'][4]); inc.append('.define M_LOW ' + ', '.join(map(str, st['map'][4])))
    q = [at[0][2 * i] | at[0][2 * i + 1] << 2 for i in range(8)], [at[1][2 * i] | at[1][2 * i + 1] << 2 for i in range(8)]
    b.put('t_hudat', ([x | y << 4 for x, y in zip(*q)] + [5] * 8) * HIGHBAR + [x << 4 for x in q[0]] + q[1])      # rows 24 to 27, or 26 to 29: then the bar begins in the middle of a block of 32 x 32 dots
    b.put('t_face', sum((sum(f['map'], []) for f in st['faces']), []))
    inc += ['T_BIG = %d' % st['big'], 'T_ARMS = %d' % st['arms'], 'S_FACE = %d' % st['sprites']['face'], 'S_KEY = %d' % st['sprites']['key']] + ['T_BLANK%d = %d' % q for q in enumerate(st['blank'])] + ['T_SMALL%d%d = %d' % (r, c, v) for r, q in enumerate(st['small']) for c, v in enumerate(q)] + ['HUD_%s = %d' % (k.upper(), v) for k, v in hud.COL.items()] + ['HUD_KEY%d = %d' % (i, x) for i, x in enumerate(hud.KEY_X)] + ['HUD_KEYY = %d' % hud.KEY_Y]; names = []; o = bytearray()
    if 'melt' in J: from .tight import DRIPS; inc += ['M_SET = %d' % next(i for i, c in enumerate(J['colour_sets']) if c['group'] == 'items')] + ['M_%s%d = %d' % (n, k, v) for n, p in zip(('OUT', 'IN'), J['melt']) for k, v in enumerate(spot(p))] + ['.define M_EDGE ' + ', '.join(str(4 * v) for v in DRIPS)]
    for k, fr in J['weapons'].items():
        for i, p in enumerate(fr):
            names.append('%s_%d' % (k.upper(), i)); h = p['rows'] * 208 / 168; w = 32 * .8 * p['step']; du = min(511, int(round(4096 / w))); dv = min(112, max(1, int(p['rows'] * 128 / h))); q = [spot(c['place']) for c in (p['pieces'] * 3)[:3]]; w2 = lambda v: [v & 255, v >> 8 & 255]
            r = bytes([len(p['pieces']) << 4 | J['weapon_set'][k], round(p['y'] * 208 / 168) - 16 * HIGHBAR] + w2(dv * 64) + w2(du * 64) + w2(math.ceil(4096 / du) * 64) + w2(round(p['pieces'][0]['x'] * .8) * 64) + [a for a, _ in q] + [b for _, b in q]); assert len(r) == 16; o += r
    b.put('t_weapon', o, 16); inc += ['WF_%s = %d' % (n, i) for i, n in enumerate(names)]; return b
def main():
    if '--room' in sys.argv: ROOM.update(json.load(open(sys.argv[sys.argv.index('--room') + 1]))); ROOM['head'] = int(sys.argv[sys.argv.index('--room') + 2])
    d, out = sys.argv[1:3]; J = json.load(open(os.path.join(d, 'level.json'))); os.makedirs(out, exist_ok=True); inc = open(os.path.join(d, 'level.inc')).read().split('\n'); B = {}
    B[1] = reach(Bank(1)); pic = pictures(J, B[1]); B[2] = Bank(2); B[2].put('turn', turn()); B[4], c = level(J); B[c.n] = c; B[5] = start(J, inc)
    for b in B.values(): open(os.path.join(out, 'bank%d.bin' % b.n), 'wb').write(b.end()); inc += ['; bank %d, %d bytes free' % (b.n, b.size - len(b.b))] + ['%s = $%04X' % kv for kv in b.names.items()]
    inc += ['B_TEXEL = %d' % c.n, 'LIGHT_W = %d' % J['_size'][0], 'LIGHT_H = %d' % J['_size'][1]]; inc += ['PIC_%s = %d' % kv for kv in pic.items()]; open(os.path.join(out, 'data.inc'), 'w').write('\n'.join(inc) + '\n')
    m = {t: {k: [pic[v['picture']], v['mirrored']] for k, v in f.items()} for t, f in J['monsters'].items()}; json.dump(dict(pictures=pic, monsters=m, things={k: [pic[x] for x in v['pictures']] for k, v in J['things'].items()}, effects={k: [pic[x] for x in v] for k, v in J['effects'].items()}), open(os.path.join(out, 'pics.json'), 'w'))
    if '--path' in sys.argv:
        P = json.load(open(sys.argv[sys.argv.index('--path') + 1])); o = bytearray()                                   # stand-in for the game: 96 bytes a view
        for v in P:
            r = b''.join((int(round(q)) & 65535).to_bytes(2, 'little') for q in (v['x'] * 8, v['y'] * 8, v['z'], v['a'])) + bytes([v['sec'], len(v['things']), v['weapon'], 0, 0, 0, 0, v['face'], v['nums'][0], v['nums'][1], v['nums'][2], 0])
            q = [b''.join((int(round(z)) & 65535).to_bytes(2, 'little') for z in (t[0] * 8, t[1] * 8, t[2])) + bytes([pic[t[3]], t[4] << 7 | (t[5] < 17)]) for t in v['things'][:9]]; o += (r.ljust(24, b'\0') + b''.join(q)).ljust(96, b'\0')
        n = len(P); assert n <= 170 * 4
        for i in range(0, len(o), 170 * 96): open(os.path.join(out, 'path%d.bin' % (i // (170 * 96))), 'wb').write(o[i:i + 170 * 96].ljust(16384, b'\0'))
        open(os.path.join(out, 'data.inc'), 'a').write('N_VIEWS = %d\nN_PATHS = %d\n' % (n, -(-n // 170)))
    print({b.n: b.size - len(b.b) for b in B.values()}, 'bytes free')
if __name__ == '__main__': main()
