#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""flag.py NINE AUDIOPARTS RULES WAD WORK OUT.NES : the file with all nine maps of the episode.
NINE: output of tools/nine.py.  AUDIOPARTS: a set of parts of the storage tools whose music parts are taken as they are.  RULES: the repository of the game's rules.  M20: folder of the storage tools (tools/fit.py, pack/rz.py, doom/audio_link.py).
Writes every part and parts.json into WORK/parts, has fit.py place them, link everything for the places (tools/flag_link.py) and link the file; twice, because the loader must know where the packed parts lie.  Private: holds data of the WAD."""
import json, os, pickle, re, shutil, subprocess, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H); M20 = os.environ['M20']; os.environ['RZ'] = M20 + '/pack'
from wad2nes import loads, ram, rom, squares, tight
sys.path.insert(0, H + '/tools'); import rulesfor
MAPS = ['E1M%d' % k for k in range(1, 10)]; COLOURS = 0x7800; NESDMC = 0xDA00
NOOKS = [(b, 7, 255) for b in (36, 37, 38, 39, 40, 41, 51, 52)] + [(b, 7, 0xC0) for b in (32, 33, 34, 35, 63)] + [(42, 7, 0x3F), (53, 7, 0xF0), (54, 7, 0x0F), (63, 6, 0xC0)]      # tiles that no wall, map or figure ever uses, here 5,760 bytes of a picture lie that packs badly (nes/load.s, nook): 8 KB, which of every eight tiles, a bit for each 1 KB: its upper four rows
NOOK = [(b << 13) + (i << 7) + (c << 4) for b, c, m in NOOKS for i in range(64) if i & 4 and m >> (i >> 3) & 1]
def numbering(J):
    """the pictures have the same number in every map.  E1M8 has the barons: they take the first numbers, whose pictures this map does not use"""
    N = [p for p in J['E1M8']['pictures'] if p[:4] != 'BOSS']; assert len(N) <= 256; K = J['E1M8']; T = {t for t, _ in K['used']}; use = set(sum(K['effects'].values(), []))
    for t, m in K['monsters'].items(): use |= {v['picture'] for v in m.values()} if int(t) in T else set()
    for t, v in K['things'].items(): use |= set(v['pictures']) if int(t) in T | {2001, 2007} else set()
    free = [i for i, p in enumerate(N) if p not in use]; boss = [p for p in K['pictures'] if p[:4] == 'BOSS']; assert len(free) >= len(boss), (len(free), len(boss)); first = [N[i] for i in free[:len(boss)]]; rest = [p for p in N if p not in first]
    return first + rest, boss + rest
def chart(w):
    """step 10 of the loader: the map's picture, 248 x 200 dots at most, in the middle (nes/chart.s)"""
    X = [int(v[0]) - w['x0'] for v in w['verts']]; Y = [w['y0'] - int(v[1]) for v in w['verts']]; k = int(65536 * min(246 / (max(X) - min(X)), 198 / (max(Y) - min(Y)))); assert min(X + Y) >= 0 and k < 32768
    a, b = [[v * k >> 16 for v in q] for q in (X, Y)]; ox = (247 - max(a) + min(a)) // 2 - min(a); oy = (199 - max(b) + min(b)) // 2 - min(b); assert all(0 <= v + ox < 248 for v in a) and all(0 <= v + oy < 200 for v in b)
    return bytes((10, *(v >> s & 255 for v in (w['x0'], w['y0']) for s in (0, 8)), 0, 0, len(w['lines']) & 255, len(w['lines']) >> 8, k & 255, k >> 8, ox & 255, oy & 255))
def main():
    nine, audio, rules, wad, work, out = map(os.path.abspath, sys.argv[1:7]); D = work + '/parts'; shutil.rmtree(D, ignore_errors=True); os.makedirs(D + '/m21'); rd = lambda f: open(f, 'rb').read(); A = json.load(open(audio + '/parts.json')); P = []
    def part(name, kind, b, cls, owner='M21', **o):
        f = re.sub(r'[^A-Za-z0-9]+', '_', name) + '.bin'; open(D + '/' + f, 'wb').write(bytes(b)); P.append(dict(name=name, kind=kind, file=f, owner=owner, label='real', **{'class': cls}, **o))
    def audio_part(name): p = next(p for p in A['parts'] if p['name'] == name); shutil.copy(audio + '/' + p['file'], D); P.append(p)
    shutil.copytree(audio + '/audio', D + '/audio'); [audio_part(p['name']) for p in A['parts'] if p['owner'] == 'A5' and p['kind'] != 'stream']
    J = {m: json.load(open('%s/%s/level.json' % (nine, m))) for m in MAPS}; from wad2nes import wad as W; Z = W.Wad(wad)
    for m in MAPS: J[m]['used'] = [(t.type, 0) for t in Z.level(m).things if not t.flags & 16]
    for m in MAPS:                                                         # which rule presses which switch (nes/switch.s)
        q = rulesfor.numbers(rules, Z.level(m), [(k['special'], k['tag']) for k in J[m]['switches']]); assert len(q) <= 8; [k.update(zip(('rule', 'again'), q[k['special'], k['tag']])) for k in J[m]['switches']]
    N, E = numbering(J)
    for m in MAPS: J[m]['pictures'] = {k: J[m]['pictures'][k] for k in (E if m == 'E1M8' else N)}
    # ---- read in place
    b = rom.reach(rom.Bank(1)); rom.pictures(J['E1M1'], b, J['E1M8']); part('tables of distance and pictures', 'plain', b.b, 'rendering tables', at=0x8000); names = b.names; other = b.other; assert other == len(set(E) - set(N)), other
    inc = []; b = rom.start(dict(J['E1M1'], _size=(1, 1)), inc); at = b.names; size = dict(t_hud=128 + 64 * rom.HIGHBAR, t_hudat=16 + 16 * rom.HIGHBAR, t_face=132, t_weapon=16 * sum(map(len, J['E1M1']['weapons'].values()))); c = bytearray(); common = {}
    for n in ('t_hud', 't_hudat', 't_face', 't_weapon'):
        c += bytes(-len(c) % 16); common[n] = len(c); x = b.b[at[n] - 0x8000:][:size[n]]; assert len(x) == size[n]; c += x
        for m in MAPS: q = rom.start(dict(J[m], _size=(1, 1)), []); assert q.b[q.names[n] - 0x8000:][:size[n]] == x, (m, n)
    part('sky, palettes, status bar, faces, weapons', 'plain', c, 'interface graphics', align=256); at_, pool = ram.pool(list(J.values()), [(1, 0x8000), (2, 0x8000)]); [part('textures %d' % n, 'plain', b, 'textures') for n, b in pool.items()]
    # ---- each level
    R = rulesfor.files(rules, wad, J, D + '/m21', nine); [part(owner='M20.2', **p) for p in R['parts']]; lists = []
    def stream(name, b, bank, to, group, cls, owner='M21'): part(name, 'stream', b, cls, owner, maps=[group], ram=bank, at_ram=to); return [name, bytes((1, 0xA0 + bank, to & 255, to >> 8)).hex()]
    import chartmap; cm = []
    for m in MAPS:
        w = pickle.load(open('%s/%s/walls.pkl' % (nine, m), 'rb')); q = chart(w); k = q[9] | q[10] << 8; cm.append((int(re.search(r'^N_NODES = (\d+)', open('%s/%s/level.inc' % (nine, m)).read(), re.M)[1]), w, lambda x, y, w=w, q=q, k=k: (((int(x) - w['x0']) * k >> 16) + q[11] & 255, ((w['y0'] - int(y)) * k >> 16) + q[12] & 255)))
    cm, chart_of = chartmap.files(cm); os.makedirs(D + '/m21/inc', exist_ok=True); open(D + '/m21/inc/chartmap.inc', 'w').write(cm)
    chr8 = rd(nine + '/E1M8/chr.bin'); levels = {}; done = {}
    for m in MAPS:
        w = pickle.load(open('%s/%s/walls.pkl' % (nine, m), 'rb')); S, steps = loads.walls(w); L = []; i = 0
        for s in steps:
            if s[0] == 1: L.append(stream('%s walls %d' % (m, i + 1), S[i], s[1] & 15, s[2] | s[3] << 8, m, 'level geometry')); i += 1
            else: L.append([None, s.hex()])
            if s[0] == 3: L[-1:-1] = [[None, chart(w).hex()], [None, '0c']]; L.append([None, bytes((14, chart_of[MAPS.index(m)])).hex()])
        rest, par = R['lines'][m]; own = [s for s in R['streams'][m] if s[2] >= 5]                           # the rules' map, as long as the corners and lines of the walls are in work memory (wad2nes/squares.py)
        for n, b, bank, to in [('lines of the map', rest, 3, 0x7400)] + own: L.append(stream('%s %s' % (m, n), b, bank, to, m, 'collision and rules', 'M20.2')); assert bank < 7 or to + len(b) <= COLOURS, (m, n)
        L.append([None, squares.step(par).hex()])
        if m in ('E1M8', 'E1M9'):                                          # the red torch: only these two maps have it (wad2nes/tight.py)
            c = rd('%s/%s/chr.bin' % (nine, m)); T = tight.TORCH[0]; pl = lambda P: bytes(c[tight.address(P, r, k)] for k in (0, 2, 4, 6, 1, 3, 5, 7) for r in range(8)); n = max(P for P in T if any(pl(P))) + 1 - T.start
            L.append(stream(m + ' torch' if 'torch' not in done else done['torch'], b''.join(pl(T.start + i) for i in range(n)), 4, 0x6000, m, 'figures') if 'torch' not in done else [done['torch'], bytes((1, 0xA4, 0, 0x60)).hex()]); done['torch'] = L[-1][0]; L.append([None, bytes((8, 0xA4, n, T.start & 255, T.start >> 8, 1)).hex()])
        if m == 'E1M8':
            up = chr8[1 << 18:]; lines = [p for p in range(43, 76) if any(up[p << 11:p + 1 << 11])]
            for k in range(43, max(lines) + 1, 4):
                a = up[k << 11:min(k + 4, max(lines) + 1) << 11]; L.append(stream('barons %d' % ((k - 43) // 4 + 1), a, 4, 0x6000, m, 'figures'))
                for q in range(len(a) // 2048): p = k + q; L.append([None, bytes((7, 0xA4, 0x60 + 8 * q, 8, (p & 3) << 3, 0x80 | 32 + (p >> 2))).hex()])
        L.append([None, '0d'])
        q = os.environ['NESAUDIO'] + '/'; tail = 0x6000 + max(len(rd(audio + '/' + next(p['file'] for p in A['parts'] if p['name'] == m + ' music tables'))), len(rd(q + 'program.bin') + rd('%s%s.song.bin' % (q, m))) + 34); J[m]['tails'] = [[1, tail, 0x7E20]]      # behind the music of the level, whichever is on
        I, left, more = ram.image(J[m], at_); print(m, 'bank of the level: %d bytes left, behind the music %s of %d' % (left, [len(v) for v in more.values()], 0x7E20 - tail)); part(m + ' level bank', 'stream', I, 'rendering tables', maps=[m], ram=3, at_ram=0x6000); L.append([m + ' level bank', bytes((1, ram.LEVB, 0, 0x60)).hex()])
        [L.append(stream('%s %s' % (m, n), b, bank, to, m, 'collision and rules', 'M20.2')) for n, b, bank, to in R['streams'][m] if bank < 5]
        q = rom.start(dict(J[m], _size=(1, 1)), []); g = lambda n, k: q.b[q.names[n] - 0x8000:][:k]; L.append(stream(m + ' colours', g('t_shade', 1024) + g('t_colour', 512) + g('t_pair', 256) + g('t_skymat', 16) + g('t_pal', 32), 7, COLOURS, m, 'rendering tables'))
        audio_part(m + ' music tables'); L.append([None, '0b']); L.append([m + ' music tables', bytes((1, 0xA1, 0, 0x60)).hex()]); L += [stream(m + ' texture places', b, k, to, m, 'rendering tables') for (k, to), b in more.items()]; lists.append(L)
        v = {k: int(x, 0) for k, x in re.findall(r'^(\w+) = (-?\d+)', open('%s/%s/level.inc' % (nine, m)).read(), re.M)}; levels[m] = dict(v, other=other if m == 'E1M8' else 0, w=len(J[m]['light'][0]) // 2, h=len(J[m]['light']))
    menus = work + '/menus'; run = lambda *a: subprocess.run(a, check=True, cwd=H, stdout=subprocess.DEVNULL); run(sys.executable, '-m', 'wad2nes.shell', wad, menus)
    curves = [[round(31 * (l / 31) ** g) * 2 for l in range(32)] for g in (1, .75, 1.3)]; t = 'LOOKS = 3\nlk_at: .byte 0, 32, 64\nlk_curve:\n' + ''.join(' .byte ' + ', '.join(map(str, c)) + '\n' for c in curves)          # as they are, brighter, more contrast
    os.makedirs(D + '/m21/inc', exist_ok=True); open(D + '/m21/inc/looks.inc', 'w').write(t); shutil.copy(menus + '/shell.inc', D + '/m21/inc')
    from wad2nes import still; pic = still.both(Z, D + '/m21/inc'); extra = {}
    def picture(name, p, n, group):                                        # the tiles stay in $A3 and $A4, where the program takes them for its lettering; the sprites go into the upper tables
        o = [[None, '0fa3'], stream('%s, upper half' % name, p['tiles'][16 * len(NOOK):8192], 3, 0x6000 + 16 * len(NOOK), group, 'interface graphics')] if group == 'page' else [stream('%s, upper half' % name, p['tiles'][:8192], 3, 0x6000, group, 'interface graphics')]; o += [stream('%s, lower half' % name, p['tiles'][8192:], 4, 0x6000, group, 'interface graphics')]
        o += [[None, bytes((7, 0xA3 + (k >> 1), 0x60 + 16 * (k & 1), 16, 0, 0x80 | 32 + k)).hex()] for k in range(4)]; return o + [stream('%s, lettering and sprites' % name, p['bank'], 5, 0x6000, group, 'interface graphics')] + [[None, bytes((7, 0xA5, 0x60, n, 0x10, 0x80 | 32 + k)).hex()] for k in range(4)]
    S, steps = loads.title(rd(menus + '/shell.chr')); L = [stream('title tiles', S[0], 3, 0x6000, 'title', 'interface graphics'), [None, steps[1].hex()]] + picture('title picture', pic[0], still.PAGES['title'], 'title'); audio_part('title music tables'); L.append([None, '0b']); L.append(['title music tables', bytes((1, 0xA1, 0, 0x60)).hex()]); lists.append(L)
    extra['intermission'] = extra['ending'] = picture('map of the episode', pic[1], still.PAGES['episode'], 'page')      # the same picture, stored once, with the last piece of music
    for n in ('intermission', 'ending'): audio_part(n + ' music tables'); lists.append(extra[n] + [[None, '0b'], [n + ' music tables', bytes((1, 0xA1, 0, 0x60)).hex()]])      # lists 10 and 11
    # ---- the console's own voices (doom/audio-nes/set-2, folder NESAUDIO): a program that is part of every piece, lists N_LEVELS + 3 on; the last list brings the cartridge's piece of the title back
    Q = os.environ['NESAUDIO']; AD = json.load(open(Q + '/addresses.json')); ab = rd(Q + '/addresses.bin'); prog = rd(Q + '/program.bin'); ends = []; pl = AD['places']; nes = stream('own voices, program', prog, 1, 0x6000, 'nes', 'music'); assert len(pl) == 34
    for n in [*MAPS, 'INTRO', 'INTER', 'VICTOR']: v = rd('%s/%s.song.bin' % (Q, n)); k = AD['order'].index(n); ends.append(0x6000 + len(prog) + len(v)); assert ends[-1] + 34 <= 0x7E20; lists.append([stream('own voices, ' + n, v + ab[34 * k:34 * k + 34], 1, 0x6000 + len(prog), 'nes', 'music'), nes])
    lists.append([['title music tables', bytes((1, 0xA1, 0, 0x60)).hex()]]); part('own voices, effects', 'plain', rd(Q + '/effects.bin'), 'effects', at=0x8000); part('own voices, samples', 'fixed', rd(Q + '/samples.bin'), 'effects', at=NESDMC)
    open(D + '/m21/inc/nes.inc', 'w').write('NESDMC = %d\n' % ((NESDMC - 0xC000) // 64) + ''.join('%s: .byte %s\n' % (n, ', '.join(str(v >> k & 255) for v in q)) for n, q, k in (('nes_lo', ends, 0), ('nes_hi', ends, 8), ('nes_plo', pl, 0), ('nes_phi', pl, 8))))
    # ---- programs: linked once at any place for their sizes, then by fit.py for the right ones
    shutil.copytree(H + '/nes', D + '/m21/nes'); json.dump(dict(m0=R['m0'], names=names, common=common, inc=inc, lists=lists, levels=levels, pool=[[k.hex(), *v] for k, v in at_.items()], J={m: {k: J[m][k] for k in ('sectors', 'heights', 'textures', 'light', 'sky', 'switches', 'rows', 'boxes', 'tails', *(('height_sets', 'area_set', 'start_area') if 'height_sets' in J[m] else ()))} for m in MAPS}), open(D + '/m21/link.json', 'w'))
    import flag_link; places = {p['name']: [1, 0x8000, 0] for p in P if p['kind'] == 'plain'}; F = flag_link.link(D, places, work + '/first', None)
    for n, (kind, cls, o) in flag_link.PROGRAMS.items(): part(n, kind, F[n], cls, **o)
    part('squares', 'fixed', b''.join(bytes((n * n // 4) >> 8 * k & 255 for n in range(512)) for k in (0, 1)), 'rendering tables', at=0xFA00)
    C = bytearray(rd(nine + '/E1M1/chr.bin')); C[1 << 18:] = b''.join(bytes(80) + C[a + 80:a + 128] for a in range(1 << 18, 1 << 19, 128)); sh = rd(menus + '/shell.chr'); o = 56 << 13
    for i in range(5, 512, 8): a = o + i * 16; assert not any(C[a:a + 16]); C[a:a + 16] = sh[i * 16:i * 16 + 16]
    for k, a in enumerate(NOOK): assert not any(C[a:a + 16]), hex(a); C[a:a + 16] = bytes(pic[1]['tiles'][16 * k:16 * k + 16])
    open(D + '/chr.bin', 'wb').write(C); X = dict(A, parts=P, ribbon_order=['title', *MAPS, 'page', 'ending', 'nes'], link_with=[H + '/tools/audio_link.py', H + '/tools/flag_link.py'], mapper=int(os.environ.get('MAPPER', 751)), walls={m: levels[m]['N_NODES'] for m in MAPS}); json.dump(X, open(D + '/parts.json', 'w'), indent=1)
    for k in (1, 2):
        r = subprocess.run([sys.executable, M20 + '/tools/fit.py', D, work + '/fit'], capture_output=True, text=True); print(r.stdout[-1500:], r.stderr[-3000:])
        if r.returncode: sys.exit('does not fit or does not link')
        shutil.copy(work + '/fit/report.json', D + '/m21/places-of-streams.json')
    h = bytearray(rd(work + '/fit/layout.nes')); h[6] |= 2; h[10] = 0x79; open(out, 'wb').write(h)          # 8 KB of the battery memory are kept (phase4/saves/SAVE-DESIGN.md)
    q = open(out[:-3] + 'lab', 'w'); q.write(open(work + '/fit/linked1/kernel.lab').read()); q.close(); shutil.copy(work + '/fit/REPORT.md', out[:-4] + '-layout.md'); print(out)
if __name__ == '__main__': main()
