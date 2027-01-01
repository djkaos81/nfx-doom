# SPDX-License-Identifier: GPL-2.0-or-later
"""WAD -> everything the NES program needs for one map.   python3 -m wad2nes.convert DOOM1.WAD E1M1 OUTDIR
Writes level.json (the intermediate representation, described in docs/FORMAT.md), chr.bin (picture memory), tables.bin and level.inc.  The output holds data of the WAD: keep it to yourself."""
import hashlib, inspect, json, math, os, pickle, sys, numpy as np
from . import tight, wad as W, build, sim, slots, deal, figs, hud, level, doors, switches, colour as C
VERSION = 1
PALS = [[0x02, 0x19, 0x2D], [0x00, 0x16, 0x37], [0x09, 0x27, 0x2D], [0x08, 0x2D, 0x3D]]              # one set for the nine maps, found with the colours of a real television (colour.py): blood stays red, slime green, floors brown
BROWN = [[0x02, 0x19, 0x2D], [0x00, 0x16, 0x37], [0x07, 0x08, 0x27], [0x30, 0x2D, 0x10]]             # maps with brown ground and hardly any slime.  Palettes 1 (faces) and 3 (plate) work with the same tiles of the status bar
MAPPALS = dict(E1M4=BROWN, E1M5=BROWN, E1M8=BROWN)
LIFT = dict(E1M2=dict(FLAT14=[2, 3, 4, 6]), E1M7=dict(FLAT14=[2, 3, 4, 6]))                # dark blue carpet that was black in weak light
SMALLWALL = 'OWNSTEP OWNLITE OWNPOST STEP1 STEP2 STEP3 STEP4 STEP5 STEP6 LITE2 LITE3 LITE4 LITE5 COMPSPAN EXITSIGN DOORSTOP DOORTRAK NUKE24 SUPPORT2'.split()
NODES_AT = 1 << 18
WIDE = int(os.environ.get('WIDE', 0))                                          # for the trial chip 180.RBF: 1,536 walls in place of 1,024, see hdl/mapper_m17.v
if WIDE: level.PLACES = 1535
TIGHT = int(os.environ.get('TIGHT', 0)); ADD = 0 if TIGHT else 128                                       # figures as in tight.py, for all maps together
def tile_of(i, k):
    """room of 2 KB and tile in it for word k of wall i"""
    rt = k >> 1; return (i >> 3, (i & 7) << 3 | rt) if i < 1024 else (i - 1024 >> 2, (rt > 2) << 5 | (i & 3) << 3 | (5, 6, 7, 5, 6)[rt])
def make(path, m, note=print, pals=None, others=(), figures=None):
    """others: maps whose figures have to be in the picture memory too; figures: those of another map made with this one among its others"""
    pals = pals or MAPPALS.get(m, PALS); w = W.Wad(path); B = build.convert(w, m); sim.NH = 64 if B.hsets is None else 128; u = B.u = sim.Unit(); a = B.words = build.node_words(B, u); u.heights(B.H.v, B.H.mover); u.light = B.light
    build.textures(B, 1.0, 1.1, 1.2, 1.0); u.set(FOG0=1, FSH=1, FGATE=15, JIT=0)
    small = {i for k, i in B.fnum.items() if i != 255} | {B.names.index(x) for x in SMALLWALL if x in B.names}; B.small = small
    for i in small: B.tex[i] = np.tile(B.tex[i][:16, :16], (2, 2)); u.tex.reshape(256, 4096)[i, :1024] = B.tex[i].ravel()        # a small place holds 64 x 64 units
    here = os.path.dirname(os.path.abspath(__file__)); h = hashlib.md5((B.wad.md5 + m).encode())           # the walk over the whole level takes most of the time: kept until the sources change
    for f in ('build.py', 'slots.py', 'level.py', 'wad.py', '../engine/unit.c'): h.update(open(os.path.join(here, f), 'rb').read())
    h.update((inspect.getsource(deal.look) + str(level.PLACES)).encode())
    exact = os.path.join(os.environ.get('SIGHT', '/'), m + '.json'); exact = os.path.exists(exact) and {int(k): v for k, v in json.load(open(exact)).items()}; h.update(repr(exact).encode() if exact else b'')      # areas in sight, calculated (SIGHT: folder of M20.2's `level.py sight`)
    f = os.path.join(os.environ.get('W2N_TMP', '/tmp'), 'w2n_%s.pickle' % h.hexdigest())
    if os.path.exists(f): seen, V, n, worst, B.sight = pickle.load(open(f, 'rb'))
    else: seen, V, n, worst = deal.look(B, a, u); exact and print(m, 'textures that no eye saw:', slots.complete(B, V, a, exact)); pickle.dump((seen, V, n, worst, B.sight), open(f, 'wb'))
    D = deal.Deal(B, seen); f = f.replace('.pickle', '-%s.pickle' % hashlib.md5((repr((deal.ITS, deal.HEAT, deal.RULE, deal.NOTBLACK.get(m))) + ''.join(map(inspect.getsource, (deal.unlike, deal.alike, deal.Deal.__init__, deal.Deal.find)))).encode() + open(os.path.join(here, '../engine/deal.c'), 'rb').read()).hexdigest()[:8])
    if not os.path.exists(f): t = D.find(); pickle.dump((t, D.small, D.cost), open(f, 'wb'))
    t, D.small, D.cost = pickle.load(open(f, 'rb')); B.rows, B.boxes, B.first, show = D.rules(t); B.wallplace, B.flatplace = deal.places(B, V, D, t); B.far = D.wrong(t, show); print(m, 'views with a wrong picture', B.far, 'cost', round(D.cost, 1), 'boxes', sum(map(len, {id(x): x for x in B.boxes.values()}.values())), 'lists', len({id(x) for x in B.boxes.values()}), flush=True)
    lt = lambda i, k: getattr(B.nodes[i], 'ut' if k else 'lt'); S = B.map.sectors; B.uses = {(lt(*q), p) for q, p in B.wallplace.items()} | {(B.fnum[S[i].ctex if k == 1 else S[i].ftex], p) for (i, k), p in B.flatplace.items()}; of = {}
    for i in range(1, len(B.names)):                                         # numbers for the program: a texture that lies in small and in large places has two
        if any(t_ == i and p < deal.SMALL for t_, p in B.uses) and i not in small: small.add(i); B.tex[i] = np.tile(B.tex[i][:16, :16], (2, 2)); u.tex.reshape(256, 4096)[i, :1024] = B.tex[i].ravel()       # it repeats itself after 64 units
        of[i] = sorted({p >= deal.SMALL for t_, p in B.uses if t_ == i}, reverse=True) or [i not in small]
    B.slots = [None] + [(i, of[i][0]) for i in range(1, len(B.names))] + [(i, False) for i in of if len(of[i]) > 1]; B.number = {q: i for i, q in enumerate(B.slots) if q}; B.place = np.array([0] + [min([p for t_, p in B.uses if t_ == i and (p >= deal.SMALL) == b], default=8 * b) for i, b in B.slots[1:]])
    for s_, r in B.rows.items():                                             # what no eye of the walk saw, though it is in sight: where nothing else is wanted
        for i, w_ in enumerate(B.nodes):
            if exact and s_ in exact and (w_.F in exact[s_] or w_.B in exact[s_]):
                for k in (0, 1):
                    if (i, k) in B.wallplace and not r[B.wallplace[i, k]]: r[B.wallplace[i, k]] = lt(i, k)
        for q in exact[s_] if exact and s_ in exact else ():
            for k in (1, 2):
                if (q, k) in B.flatplace and not r[B.flatplace[q, k]]: r[B.flatplace[q, k]] = B.fnum[S[q].ctex if k == 1 else S[q].ftex]
    no = lambda t, p: -1 if t < 0 else B.number[t, p >= deal.SMALL] if t else 0
    B.rows = {s_: [no(t, p) for p, t in enumerate(r)] for s_, r in B.rows.items()}; B.boxes = {s_: [*B.first[s_], [[p, no(t, p), y0, y1, x0, x1, d & 15, k] for p, t, y0, y1, x0, x1, d, k in l]] for s_, l in B.boxes.items()}
    if B.hsets is not None:
        t = level.regions(B.map, B.ff, B.fc, {s: B.sight.get(s) or {q for q, v in B.sight.items() if s in v} for s in range(len(B.map.sectors))}, B.H)
        if not t: raise SystemExit('more heights are in sight at once than the chip has numbers')
        B.no, B.area_set, B.hsets = t; B.no[63] = 63; B.report.update(height_sets=len(B.hsets), numbers=1 + max(n for h, n in B.no.items() if h != 63))
    r = build.ramps(B, u, build.places(B, 40), pals=pals); B.R = r; B.seen = V
    B.things = B.map.things + [t for o in others for t in w.level(o).things]
    if figures: F = B.figs = figs.recolour(figures, B.chroma)
    elif TIGHT:                                                              # every picture of every map: tight.py
        F = figs.level_figures(B, B.chroma, kind=tight.Tight); figs.weapons(F, figs.ALL if others else ('pistol', 'shotgun', 'fist')); B.hud = hud.make(w, pals); F.image = F.settled(B.hud.room, tight.GAPS, tight.LATE); F.data = bytes(64 * len(F.image)); B.log.append('places left: lower half %d, gaps %d' % F.left + '; distant pictures shared: %s' % F.shared)
    else:
        F = figs.level_figures(B, B.chroma); figs.weapons(F)
        if len(F.data) // 64 > figs.ROOM:
            full, more = F, 0
            while len(F.data) // 64 > figs.ROOM: less = figs.saving(B, full, more); F = figs.level_figures(B, B.chroma, drop=less); figs.weapons(F); more += max(1, len(F.data) // 64 - figs.ROOM)
            B.log.append('pictures left out for room, walking steps B D and attack F: ' + ', '.join('%s %s' % (t, ' '.join(sorted(f))) for t, f in less.items()))
    B.hud = hud.make(w, pals); B.pals = pals; B.worst = worst; B.views = n; B.wrong = B.far[0][1]; cols(B); B.R.learn(*scenes(B)); B.R.load(u); build.revised(B); switches.paint(doors.paint(B))
    for x, l in LIFT.get(m, {}).items(): i = B.names.index(x); u.mat[i * 4:i * 4 + 4] += np.array(l).astype(u.mat.dtype)
    for i in sorted({t for t, p in B.uses if p >= deal.SMALL + deal.BIG}):              # the black of the corners comes from these places: brightness 0 must be black there
        for v in u.mat[i * 4:i * 4 + 4]: q = int(B.R.shade[(int(v) >> 8) * 32]); assert int(v) >> 8 < 12 and q < 64 and not np.array(B.R.pair)[q][:, 1].any(), (m, B.names[i])
    return B
def scenes(B, n=60, seed=1):
    """strips of eight dots as they are met in the game: views of the level with a weapon and up to three figures in each (figures are pasted on the ground at a random distance)"""
    F, u, r = B.figs, B.u, np.random.default_rng(seed); names = [k for k, p in F.pics.items() if p['set'] in F.groups and k[:4] not in ('BLUD',)]; types = {figs.MONSTERS[t.type][0] if t.type in figs.MONSTERS else figs.THINGS[t.type][0] for t in B.map.things if t.type in figs.MONSTERS or t.type in figs.THINGS}; own = [k for k in names if k[:4] in types or F.pics[k]['set'] in ('fire', 'gore')] or names; H = []
    pal = C.lab(C.linear(np.array(F.pal))); near = {}
    def dots(l, g):
        """picture of the WAD -> numbers 1 to 15 of the group's colours, 0 where nothing is"""
        if (l, g) not in near:
            p = F.wad.picture(l); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); L = pal.copy(); q = np.hypot(L[:, 1], L[:, 2]) / np.maximum(L[:, 0], .12); L[:, 0] = np.where(L[:, 0] > .02, .10 * np.clip(1.4 - 2 * q, 0, 1) + 1.08 * L[:, 0], .03); e = L[:, None] - F.groups[g].lab
            near[l, g] = np.where(D < 0, 0, (e[..., 0] ** 2 + 2 * (e[..., 1:] ** 2).sum(-1)).argmin(1)[np.maximum(D, 0)] + 1), p.left, p.top
        return near[l, g]
    def paste(S, l, g, x, y, k, light):
        """foot at column x, row y; k dots for a unit"""
        q, a, b = dots(l, g); h, w = q.shape; X = np.arange(max(0, int(x - a * k)), min(256, int(x + (w - a) * k))); Y = np.arange(max(0, int(y - b * k)), min(208, int(y + (h - b) * k)))
        if len(X) and len(Y): c = q[np.clip(((Y + .5 - y) / k + b).astype(int), 0, h - 1)[:, None], np.clip(((X + .5 - x) / k + a).astype(int), 0, w - 1)[None]]; T = B.cols[setof(B, g, light) * 16 + c]; P = S[Y[0]:Y[-1] + 1, X[0]:X[-1] + 1]; P[c > 0] = T[c > 0]
    for v in build.places(B, n, seed=seed):
        u.camera(*v); u.frame(); S = u.shade[:208 * 256].reshape(208, 256).copy(); light = int(r.choice([21, 13]))
        for z in sorted(r.uniform(70, 500, r.integers(0, 4)))[::-1]: k = 128 / z; f = own[r.integers(len(own))]; paste(S, F.pics[f]['lump'], F.pics[f]['set'], r.uniform(20, 236), 104 + (41 - (30 if F.pics[f]['set'] == 'fire' else 0)) * k, k, light)
        g = list(F.weapons)[r.integers(len(F.weapons))]; f = figs.WEAPONS[g][1]; f = f[r.integers(len(f))]; spr = figs.WEAPONS[g][0]
        for l in [spr + f[0] + '0'] + ([f[2:] + '0'] if '+' in f else []): l in F.names and paste(S, l, F.wset[g], 1 - 32, 16 + 40, 1, 21)
        H.append(S)
    B.scenes = H; q, m = np.unique(np.sort(np.vstack([h.reshape(-1, 8) for h in H]), 1).astype(np.int64), axis=0, return_counts=True)
    if len(q) > 30000: k = np.random.default_rng(0).choice(len(q), 30000, replace=False, p=m / m.sum()); q, m = q[k], np.ones(30000)
    return q, m.astype(float)
def shades(g, light):
    """colours of a figure in a sector of this light level (1 to 21): darker by the same steps as the walls"""
    return [(s & ~31) | max(1, (s & 31) - round((21 - light) * .8)) for s in g.shades]
def cols(B):
    """16 sets of 15: every group in up to three brightnesses (light 21, 15, 10), weapons in one"""
    B.sets = []; F = B.figs; names = [g for g in F.groups]; wp = set(F.wset.values())
    one = {'fire', *wp}
    for g in ('gore', 'items'):                                                # more kinds of monsters than colour sets: these lose the dark one
        if sum(1 if n in one else 2 for n in names) > 16: one.add(g)
    for g in names:
        for l in ((21,) if g in one and g not in ('gore', 'items') else (17,) if g in one else (21, 13)): B.sets.append((g, l))
    if len(B.sets) > 16: raise SystemExit('too many colour sets: %d' % len(B.sets))
    t = np.zeros(256, np.uint16)
    for i, (g, l) in enumerate(B.sets): t[i * 16 + 1:i * 16 + 16] = shades(F.groups[g], l)
    if TIGHT:
        for i, (g, l) in enumerate(B.sets): t[i * 16 + 1] = int(t[i * 16 + 1]) & ~31 if g in tight.OUTLINE or g in ('items', 'gore') else t[i * 16 + 1]           # the outline: black
    B.cols = t; B.u.cols[:] = t
def setof(B, g, light):
    v = [(abs(l - light), i) for i, (n, l) in enumerate(B.sets) if n == g]; return min(v)[1]
def words(B, i):
    """ten 16-bit words of a node; textures by place.  Layout of milestone M11 (mapper_m11.v, tests/chip_vectors.js) with bit 'moves' used as 'other end' for the texture row"""
    q = [int(v) for v in B.words[i]]; w = B.nodes[i]; G = w.F if w.solid else w.B; at = [(w.F, 2), (w.F, 1), (G, 2), (G, 1)]; h, t = [B.no[v] for v in q[4:10]] if B.hsets else q[4:10], [31 if v == 255 else B.flatplace[k] for v, k in zip(q[10:14], at)] + [31 if v == 255 else B.wallplace[i, k] if v else 0 for k, v in enumerate(q[14:16])]; solid, mid, f, n, sec, vert, off, oc = q[16:]; hb = 1 if n - 1 - f > 0 else 0; ln = (sec - 256) // 2; o = off & 31; peg = mid >> 1; mid &= 1
    assert 0 <= q[3] < 32768 and f < 2048; return [q[0] & 65535, q[1] & 65535, q[2] & 65535, q[3] | f >> 10 << 15, (f & 1023) << 6 | hb << 5 | oc << 2 | vert << 1 | solid, h[0] << 10 | h[3] << 4 | o & 15, h[1] << 10 | h[4] << 4 | (o >> 4) << 3 | mid << 2 | ln >> 4, h[2] << 10 | h[5] << 4 | ln & 15, t[0] << 11 | t[1] << 6 | t[4] << 1 | peg, t[2] << 11 | t[3] << 6 | t[5] << 1 | peg]
def picture_memory(B):
    rom = bytearray(1 << 19); rom[:8192] = B.hud.chr
    for i in range(len(B.nodes)):
        for k, v in enumerate(words(B, i)):
            for b in range(2):
                for l in range(8): rom[NODES_AT | tile_of(i, k)[0] << 11 | b << 10 | tile_of(i, k)[1] << 4 | (k & 1) << 3 | l] = v >> 8 * b & 255
    if TIGHT:
        for P, x in B.figs.image.items():
            if P in tight.UPPER[0] and B.map.name != 'E1M8' or P in tight.TORCH[0] and B.map.name not in ('E1M8', 'E1M9'): continue
            for r in range(8):
                for k in range(8): a = tight.address(P, r, k); assert not rom[a]; rom[a] = x[r * 8 + k]
        return bytes(rom)
    d = B.figs.data; np_ = len(d) // 64
    if np_ + 128 > 4096: raise SystemExit('figures do not fit')
    for p in range(np_):
        P = p + 128
        for r in range(8):
            for k in range(8): rom[P >> 5 << 11 | (k & 1) << 10 | (P & 31) << 5 | k >> 1 << 3 | r] = d[p * 64 + r * 8 + k]
    return bytes(rom)
class dict_:
    def __init__(s, **k): s.__dict__.update(k)
def slot_texture(B, t, sl):
    """texels of texture t as the chip's table 5 takes them: 64 bytes for 16 x 16, 256 for 32 x 32"""
    v = B.tex[t]; n = 16 if sl < 8 else 32; v = v[:n, :n].reshape(-1, 4); return bytes(int(a | b << 2 | c << 4 | d << 6) for a, b, c, d in v)
def material(B, t): return [int((m >> 8) << 5 | (m - 128 & 31)) for m in map(int, B.u.mat[t * 4:t * 4 + 4])]
def ir(B):
    F, S, H = B.figs, B.map.sectors, B.H; pic = {}
    for k, p in F.pics.items(): pic[k] = dict(width=p['w'], top=p['top'], height=p['h'], set=p['set'], copies=[dict(rows=c['rows'], place=[q + ADD for q in c['place']]) for c in p['copies']])
    return dict(format='n8-sector-level', version=VERSION, map=B.map.name, wad_md5=B.wad.md5, scale=64, origin=[B.x0, B.y0], cells=[B.w, B.h],
        report=dict(B.report, visible_most=B.worst['VISN'], reads_most=B.worst['FETCH'], slowest_line=B.worst['LINE'], late_lines=B.worst['LATE'], views=B.views, standin_texture_share=round(B.wrong, 4), figure_bytes=len(F.data), notes=B.log),
        heights=[dict(value=v, mover=None if m is None else dict(sector=m[0], what=m[1])) for v, m in zip(H.v, H.mover)], **(dict(height_sets=[[s.get(n, 63) for n in range(64)] for s in B.hsets], area_set=B.area_set, start_area=next(build.sector_at(B, t.x + .1, t.y + .1) for t in B.map.things if t.type == 1), height_number=[B.no.get(h, 63) for h in range(len(H.v))]) if B.hsets else {}), sectors=[dict(floor=B.ff[i], ceil=B.fc[i], light=s.light, level=round(float(build.level_light(s.light)), 2)) for i, s in enumerate(S)],
        light=[bytes(r).hex() for r in B.light], light_sector=[[B.cell.get((j, i), -1) for i in range(B.w)] for j in range(B.h)],
        textures=[None] + [dict(name=B.names[i], place=int(p), texels=slot_texture(B, i, int(p)).hex(), material=material(B, i)) for (i, _), p in zip(B.slots[1:], B.place[1:])], rows={str(s): r for s, r in B.rows.items()}, boxes={str(s): x for s, x in B.boxes.items() if x[2]},
        sight={str(s): sorted(B.sight.get(s) or {s} | {q for q, v in B.sight.items() if s in v}) for s in range(len(S))},     # nobody can stand there: who sees it stands for what it sees
        switches=[dict(texture=i, special=q[0], tag=q[1], lines=q[2], pressed=dict(texels=slot_texture(dict_(tex={i: v}), i, int(B.place[i])).hex(), material=[(k >> 8) << 5 | (k - 128 & 31) for k in m])) for i, q, (v, m) in B.switches],
        sky=dict(texels=[slot_texture_sky(B, h).hex() for h in (0, 1)], material=[material(B, 253), material(B, 254)]),
        palettes=B.pals, sprite_palettes=hud.SPR, shades=[int(v) for v in B.R.shade], pairs=B.R.pair.tolist(), colour_sets=[dict(group=g, light=l) for g, l in B.sets], colours=[int(v) for v in B.cols],
        pictures=pic, monsters={str(t): {k: dict(picture=v[0], mirrored=v[1]) for k, v in m.items()} for t, m in F.mon.items()}, things={str(t): dict(pictures=v, tics=figs.THINGS[t][2]) for t, v in F.deco.items()}, effects=F.extra,
        weapons={w: [dict(y=p['y'], rows=p['rows'], step=float(p['step']), pieces=[dict(x=c['x'], place=c['place'] + ADD) for c in p['pieces']]) for p in v] for w, v in F.weapons.items()}, weapon_set={w: setof(B, F.wset[w], 21) for w in F.weapons}, **(dict(melt=F.melt) if TIGHT else {}),
        status=dict(map=B.hud.map.tolist(), attributes=B.hud.att.tolist(), big=B.hud.big, small=B.hud.small, arms=B.hud.arms, blank=B.hud.blank, faces=[dict(name=n, attributes=a.tolist(), map=m.tolist()) for n, (a, m) in zip(hud.FACES, B.hud.faces)], sprites=B.hud.sprites))
def slot_texture_sky(B, h): v = B.u.tex[(253 + h) * 4096:(253 + h) * 4096 + 1024].reshape(-1, 4); return bytes(int(a | b << 2 | c << 4 | d << 6) for a, b, c, d in v)
def inc(B, J):
    """names and numbers for the assembler"""
    o = ['; written by wad2nes.convert from %s; holds numbers of the user\'s WAD' % B.map.name, 'LEVEL_X0 = %d' % B.x0, 'LEVEL_Y0 = %d' % B.y0, 'N_NODES = %d' % len(B.nodes), 'N_HEIGHTS = %d' % len(B.H.v), 'N_MOVERS = %d' % J['report']['moving'], 'N_MOVING = %d ; as the rules count, those that share a number too' % (J['report']['moving'] + B.map.shared), 'N_SECTORS = %d' % len(B.map.sectors)]
    o += ['; movers: number, sector, what'] + ['MOVER_%d_SECTOR = %d ; %s' % (i, m[0], m[1]) for i, m in enumerate(B.H.mover) if m]; return '\n'.join(o) + '\n'
def write(B, out):
    os.makedirs(out, exist_ok=True); J = ir(B); json.dump(J, open(os.path.join(out, 'level.json'), 'w'), default=lambda o: o.item()); open(os.path.join(out, 'chr.bin'), 'wb').write(picture_memory(B)); open(os.path.join(out, 'level.inc'), 'w').write(inc(B, J)); print(json.dumps(J['report'], indent=1))
def main():
    path, m, out = sys.argv[1:4]; write(make(path, m.upper()), out)
if __name__ == '__main__': main()
