# SPDX-License-Identifier: GPL-2.0-or-later
"""The two still pictures from the user's WAD: the title picture (TITLEPIC) and the map of the episode (WIMAP0) for the pages between two levels, with the lettering the program lays over them (nes/still.s).
A picture: 1,024 tiles in four blocks, a palette for every 16 x 16 dots, light accents as sprites of 8 x 16 (title).  In every block one tile is made empty (nes/melt.s needs it); its place shows the tile most like it.
Colour 3 of every palette is the light one that letters take, colours 2 and 3 are the bright half: so a dark plate behind a menu is made from the picture itself.
python3 -m wad2nes.still WAD OUT.png : both as the program shows them."""
import sys, numpy as np
from . import wad as W, colour as C, page, hud
K = [0x0F, 0x00, 0x10, 0x30, 0x2D, 0x3D] + [h + v for v in (0, 16, 32, 48) for h in (1, 2, 6, 7, 8, 9)] + [0x11, 0x28, 0x38]; K = list(dict.fromkeys(K)); n = len(K); BAY = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) + .5) / 16; W3 = np.array([1, 7, 7], float); QLAB = C.steps(C.NLAB); lab = lambda a: C.steps(C.lab(a)); weight = lambda d, f: C.steps(.1 * d * 4 * f * (1 - f), 2 ** 32)
TITLE = [[0x01, 0x16, 0x39], [0x19, 0x08, 0x26], [0x2D, 0x06, 0x16], [0x27, 0x2D, 0x38]]; T_ORDER = [(0, 1, 2), (1, 0, 2), (0, 1, 2), (1, 0, 2)]; ACCENTS = [[0x29, 0x09, 0x38], [0x12, 0x00, 0x07], [0x18, 0x07, 0x26], [0x3D, 0x16, 0x37]]          # chosen by search; ORDER: which of them is colour 1, 2, 3
MAP = [[0x37, 0x00, 0x07], [0x37, 0x00, 0x2D], [0x37, 0x17, 0x00], [0x38, 0x00, 0x09]]; M_ORDER = [(2, 1, 0), (2, 1, 0), (2, 1, 0), (2, 1, 0)]
RECT = [(60, 5, 90, 65, (0, 1)), (128, 15, 143, 36, (2,)), (147, 35, 203, 65, (0, 1)), (85, 78, 147, 110, (0, 1)), (198, 80, 260, 122, (2,)), (56, 114, 84, 136, (3,)), (105, 132, 180, 155, (0, 3)), (140, 152, 218, 190, (0, 1))]       # which palettes a building may take, places of WIMAP0
NODE = [(185, 164), (148, 143), (69, 122), (209, 102), (116, 89), (166, 55), (71, 56), (135, 29), (71, 24)]                                   # the original's places of the nine levels on that map
SPLAT = [0x06, 0x16, 0x26]; DIGIT = [0x0F, 0x37, 0x30]; ARROW = [0x0F, 0x16, 0x26]; SKULL = [0x00, 0x10, 0x30]
def table(px, pals):
    """px (blocks, dots, 3) -> error of the best mixture of two colours a <= b, summed later"""
    A = np.full((n, n) + px.shape[:2], 9.); w = np.where((px[..., 1] < -.035) & (px[..., 0] > .12), 3., 1.)
    use = sorted({0, *sum(map(list, pals), [])})                          # only the pairs that are asked for
    for i in use:
        for j in use:
            if j < i: continue
            d = float(((C.NLAB[K[i]] - C.NLAB[K[j]]) ** 2 @ [1, 1.2, 1.2]))
            for f in ((.25, .5, .75) if i != j else (0,)): m = lab(C.NLIN[K[i]] * (1 - f) + C.NLIN[K[j]] * f); e = (((px - m) ** 2) @ W3 + weight(d, f)) * w; np.minimum(A[i, j], e, out=A[i, j])
            A[j, i] = A[i, j]
    return A
def err(A, cols):
    c = [0] + list(cols); v = A[0, 0]
    for a in range(len(c)):
        for b in range(a, len(c)): v = np.minimum(v, A[c[a], c[b]])
    return v
def paint(px, cols):
    """dots -> 0 or 1 + place in cols"""
    h, w = px.shape[:2]; best = np.full((h, w), 9.); o = np.zeros((h, w), int); T = np.tile(BAY, (h // 4, w // 4)); c = [0] + list(cols)
    for a in range(len(c)):
        for b in range(a, len(c)):
            i, j = K[c[a]], K[c[b]]; d = ((C.NLAB[i] - C.NLAB[j]) ** 2 @ [1, 1.2, 1.2])
            for f in (np.arange(1, 8) / 8 if a != b else [0]): e = ((px - lab(C.NLIN[i] * (1 - f) + C.NLIN[j] * f)) ** 2 @ W3) + weight(d, f); m = e < best; best = np.where(m, e, best); o = np.where(m, np.where(T < f, b, a), o)
    return o
def squares(l): return l.reshape(15, 16, 16, 16, 3).swapaxes(1, 2)
def ordered(o, at, order):
    """places in the palette as searched -> as the program has them"""
    t = np.array([[0] + [q.index(i) + 1 for i in range(3)] for q in order]); return t[at.repeat(16, 0).repeat(16, 1), o]
def empty(o, taken):
    """an empty tile for each block outside the places (rows, columns) in use by lettering -> tile, its stand-in"""
    B = []
    for b in range(4):
        free = [(r, c) for r in range(b * 8, min(30, b * 8 + 8)) for c in range(32) if not any(p[0] <= r < p[1] and p[2] <= c < p[3] for p in taken)]; t = lambda r, c: o[r * 8:r * 8 + 8, c * 8:c * 8 + 8]; q = min((int((t(r, c) > 0).sum()), r, c) for r, c in free); r, c = q[1:]
        if q[0]: s = min((int((t(r, c) != t(u, v)).sum()), u, v) for u in range(b * 8, min(30, b * 8 + 8)) for v in range(32) if (u, v) != (r, c)); o[r * 8:r * 8 + 8, c * 8:c * 8 + 8] = 0
        else: s = (0, r, c)
        B.append(((r & 7) * 32 + c, (s[1] & 7) * 32 + s[2]))
    return B
def tiles(o): o = np.vstack([o, np.zeros((16, 256), int)]); return b''.join(hud.tile(o[j * 8:j * 8 + 8, i * 8:i * 8 + 8]) for j in range(32) for i in range(32))
def attributes(at): A = np.vstack([at, np.zeros((1, 16), int)]); return bytes(int(A[j, i] | A[j, i + 1] << 2 | A[j + 1, i] << 4 | A[j + 1, i + 1] << 6) for j in range(0, 16, 2) for i in range(0, 16, 2))
def tall(d): return hud.tile(d[:8]) + hud.tile(d[8:])                      # a sprite of 8 x 16
def lump(w, l, thr=88):
    """a picture of letters -> where the letters are, without their dark edge"""
    p = w.picture(l); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); return (np.array(w.palette())[np.maximum(D, 0)].max(-1) > thr) & (D >= 0)
def columns(m): return b''.join(np.packbits(m[:, c:c + 8].astype(np.uint8), 1).tobytes() for c in range(0, m.shape[1], 8))      # 16 lines: column by column
def coloured(w, l, pal, sx=.8, sy=1.2):
    """a picture scaled as the page is, in three colours -> 0 to 3, place of its corner from its middle"""
    p = w.picture(l); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); h, k = round(p.h * sy), round(p.w * sx); a = page.scale(C.linear(np.array(w.palette()))[np.maximum(D, 0)] * (D >= 0)[..., None], h, k); c = C.steps(page.scale((D >= 0).astype(float)[..., None], h, k)[..., 0])
    L = lab(a / np.maximum(c, 1e-6)[..., None]); return np.where(c >= .5, ((L[:, :, None] - QLAB[pal]) ** 2).sum(-1).argmin(-1) + 1, 0), -round(p.left * sx), -round(p.top * sy)
def pieces(d):
    """-> sprites of 8 x 16: (x, y, 32 bytes)"""
    h, k = d.shape; q = np.zeros((-(-h // 16) * 16, -(-k // 8) * 8), int); q[:h, :k] = d; return [(x, y, tall(q[y:y + 16, x:x + 8])) for y in range(0, q.shape[0], 16) for x in range(0, q.shape[1], 8) if q[y:y + 16, x:x + 8].any()]
PAGES = dict(title=9, episode=4); rest = lambda k: 0x6060 + 256 * PAGES[k]                # bank $A5: pages with the patterns of the sprites, then 64 attributes, 32 colours, what each picture needs
HIT = np.zeros((16, 8), int); HIT[0, 2] = 1                               # sprite 0: one dot, behind the picture on line 62
def byte(n_, v): return '%s: .byte %s\n' % (n_, ', '.join(str(int(x)) for x in v))
def bank(k, S, at, pal, rest):
    d = b''.join(S); assert len(d) <= 256 * PAGES[k], len(d); d = d.ljust(256 * PAGES[k], b'\0') + attributes(at) + bytes(pal) + rest; assert len(d) < 0x1C00, len(d); return d
def hitdot(o): o[62 - 0, 242] = o[62, 242] or 2
# ---- the title
PLATE = dict(cont=(10, 24, 6, 26), main=(12, 24, 6, 26), other=(16, 24, 4, 26))                  # rows and columns of the dark plate behind a menu
def title(w):
    im = np.zeros((240, 256, 3)); im[:212] = page.scale(page.canvas(w, [('TITLEPIC', 0, 0)])[:190], 212, 256); l = lab(im); l[..., 0] = l[..., 0] * 1.12 + .01; l[..., 1:] *= 1.15; l = C.steps(l); X = squares(l); P = [[K.index(c) for c in p] for p in TITLE]; SP = [[K.index(c) for c in p] for p in ACCENTS]
    A = table(X[:, :, 1::4, 1::4].reshape(240, 16, 3), P); at = np.array([err(A, p).sum(1) for p in P]).argmin(0).reshape(15, 16); at[13, 5:11] = 3; at[14] = 3; o = np.zeros((240, 256), int)
    for r in range(15):
        for c in range(16): o[r * 16:r * 16 + 16, c * 16:c * 16 + 16] = paint(X[r, c], P[at[r, c]])
    o[212:] = 0; o = ordered(o, at, T_ORDER); B = l.reshape(15, 16, 32, 8, 3).swapaxes(1, 2)[:13]; A = table(B[:, :, 1::3, 1::2].reshape(416, -1, 3), P + SP); at8 = np.repeat(at[:13], 2, 1).ravel(); g = np.zeros((4, 416))
    for q in range(4):
        m = at8 == q; e = err(A, P[q]).sum(1)
        for s in range(4): g[s][m] = np.maximum(e - err(A, P[q] + SP[s]).sum(1), 0)[m]
    use = []; row = [0] * 13; row[3] = 1                                   # sprite 0 stands in the row of line 62
    for b in np.argsort(-g.max(0), kind='stable'):
        r, c = divmod(int(b), 32)
        if row[r] < 8 and len(use) < 60 and g[:, b].max() > 0: row[r] += 1; use.append((r, c, int(g[:, b].argmax())))
    S = [tall(HIT)]
    for r, c, q in use: d = paint(B[r, c], P[at8[r * 32 + c]] + SP[q]); S.append(tall(np.where(d > 3, d - 3, 0)))
    skull = [];
    for name in ('M_SKULL1', 'M_SKULL2'):
        from .shell import scaled; a, m = scaled(w, w.picture(name), 16, 16); d = np.where(C.steps(m) >= .5, np.clip(lab(a)[..., 0] * 4.4, 0, 3).astype(int), 0)
        for x in (0, 8): skull.append(len(S)); S.append(tall(d[:, x:x + 8]))
    G = b''
    for c in range(32, 96):
        m = np.zeros((8, 8), int)
        if w.has('STCFN%03d' % c): a = lump(w, 'STCFN%03d' % c, 120)[:8, :8]; h, k = a.shape; y = (8 - h) // 2 if c == 45 else 8 - h if chr(c) in ',.' else 0; m[y:y + h, (8 - k) // 2:][:, :k] = a
        G += np.packbits(m.astype(np.uint8), 1).tobytes()
    s = 'PRESS START'; x = (256 - 8 * len(s)) // 2; q = np.concatenate([np.unpackbits(np.frombuffer(G[(ord(c) - 32) * 8:][:8], np.uint8)[:, None], 1) for c in s], 1); o[216:224, x:x + q.shape[1]] = q * 2; hitdot(o)
    E = empty(o, [(10, 24, 4, 28)]); at2 = {k: at.copy() for k in ('cont', 'main', 'other', 'skill')}
    for k, p in dict(PLATE, skill=(16, 22, 4, 26)).items(): at2[k][p[0] // 2:p[1] // 2, p[2] // 2:p[3] // 2] = 0
    D = bytes(v for i, (r, c, q) in enumerate(use) for v in (r * 16 - 1 if r else 0, 2 * (i + 1) + 1, q, c * 8)); r = [attributes(at2['main']), attributes(at2['other']), attributes(at2['skill']), D, G, attributes(at2['cont'])]; a = rest('title'); inc = ''
    for name, b in zip(('TL_ATM', 'TL_ATO', 'TL_ATS', 'TL_OAM', 'TL_FONT', 'TL_ATC'), r): inc += '%s = $%04X\n' % (name, a); a += len(b)
    inc += 'TL_AT = $6900\nTL_PAL = $6940\n.define TL_LAST %s\nTL_N = %d\n' % (', '.join('$%02X' % v for v in ACCENTS[3]), len(use)) + ''.join('TL_%s = %d\n' % (k + '_' + q, v) for k, p in (('C', PLATE['cont']), ('M', PLATE['main']), ('O', PLATE['other'])) for q, v in zip(('R0', 'R1', 'C0', 'C1'), p)) + 'TL_PRESS = %d\nTL_PRESSN = %d\n' % (0x2000 + 27 * 32 + x // 8, len(s) + 1)
    asm = byte('tl_skull', [2 * v + 1 for v in skull]) + byte('tl_empty', [e for e, _ in E]) + byte('tl_like', [e for _, e in E])
    pal = lambda L: sum(([0x0F] + list(p) for p in L), []); return dict(tiles=tiles(o), bank=bank('title', S, at, pal([[p[i] for i in q] for p, q in zip(TITLE, T_ORDER)]) + pal(ACCENTS), b''.join(r)), inc=inc, asm=asm, o=o, at=at, use=use)
# ---- the map of the episode
NAME1, NAME2 = 2, 4; TALLY = (8, 11, 14); TIMES = 22; DARK = (7, 17, 4, 28), (22, 24, 1, 31)                       # rows of the lettering; the plates behind the numbers
def episode(w):
    l = lab(page.scale(page.canvas(w, [('WIMAP0', 0, 0)]), 240, 256)); L = l[..., 0]; k = np.ones(25); f = lambda a, x: np.apply_along_axis(lambda r: np.convolve(np.pad(r, 12, 'edge'), k, 'valid'), a, x); b = f(0, f(1, L)) / 625; l[..., 0] = np.clip(b * .95 + (L - b) * 1.9 + .02, 0, 1); l = C.steps(l)
    X = squares(l); P = [[K.index(c) for c in p] for p in MAP]; A = table(X[:, :, 1::4, 1::4].reshape(240, 16, 3), P); Q = np.array([err(A, p).sum(1) for p in P]); ok = np.zeros((4, 15, 16), bool); ok[0] = 1
    for x0, y0, x1, y1, q in RECT:
        for r in range(15):
            for c in range(16):
                if min(x1 * .8, c * 16 + 16) - max(x0 * .8, c * 16) > 5 and min(y1 * 1.2, r * 16 + 16) - max(y0 * 1.2, r * 16) > 5:
                    for i in q: ok[i, r, c] = 1
                    if 0 not in q: ok[0, r, c] = 0
    Q[0] *= 1.02; at = np.where(ok.reshape(4, 240), Q, 1e9).argmin(0).reshape(15, 16); o = np.zeros((240, 256), int)
    for r in range(15):
        for c in range(16): o[r * 16:r * 16 + 16, c * 16:c * 16 + 16] = paint(X[r, c], P[at[r, c]])
    o = ordered(o, at, M_ORDER); hitdot(o); strips = []; data = b''; a0 = rest('episode')
    def strip(items, y=2):
        """items: (dots, x) or (dots, None) for the middle -> number of the strip: 16 lines, from column on, columns"""
        nonlocal data; m = np.zeros((16, 256), bool)
        for a, x in items: x = (256 - a.shape[1]) // 2 if x is None else x; m[y:y + a.shape[0], x:x + a.shape[1]] |= a
        c = np.flatnonzero(m.any(0)); f = max(0, (c[0] - 1) // 8); e = min(32, (c[-1] + 1) // 8 + 1); strips.append((f, e - f, a0 + len(data))); data += columns(m[:, f * 8:e * 8]); return len(strips) - 1
    g = lambda s: lump(w, s); names = [strip([(g('WILV0%d' % i), None)]) for i in range(9)]; assert names == list(range(9)); fin = strip([(g('WIF'), None)]); ent = strip([(g('WIENTER'), None)]); tally = [strip([(g(s), 44), (g('WIPCNT'), 199)]) for s in ('WIOSTK', 'WIOSTI', 'WISCRT2')]
    colon = g('WICOLON'); times = strip([(g('WITIME'), 16), (colon, 90), (g('WIPAR'), 136), (colon, 210)]); pars = []; PX = [187, 198, 217, 228]
    for t in sorted(set(page.PAR)): d = '%2d%02d' % divmod(t, 60); pars.append(strip([(g('WINUM' + v), x + (11 - g('WINUM' + v).shape[1]) // 2) for v, x in zip(d, PX) if v != ' ']))
    S = [tall(HIT)]
    for i in range(10):
        a = g('WINUM%d' % i); d = np.zeros((16, 16), int); m = np.zeros((16, 16), bool); m[2:2 + a.shape[0], 2 + (11 - a.shape[1]) // 2:][:, :a.shape[1]] = a; e = np.zeros_like(m)
        for u in (-1, 0, 1):
            for v in (-1, 0, 1): e |= np.roll(np.roll(m, u, 0), v, 1)
        d[e] = 1; d[m] = 2; S += [tall(d[:, :8]), tall(d[:, 8:])]
    d, dx, dy = coloured(w, 'WISPLAT', SPLAT); sp = pieces(d); s0 = len(S); S += [q for *_, q in sp]; splat = [(x + dx, y + dy, s0 + i) for i, (x, y, _) in enumerate(sp)]; here = []; arrows = {}; words = {}
    for lump_ in ('WIURH0', 'WIURH1'):                                    # "you are here": the arrow is a sprite that blinks, the words are lettering
        p = w.picture(lump_); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); v = np.array(w.palette())[np.maximum(D, 0)].max(-1); left = lump_ == 'WIURH0'; q = np.where(D < 0, 0, np.where(v < 60, 1, np.where(v < 200, 2, 3))); q = q[:, :16] if left else q[:, -16:]; s = pieces(q); k = len(S); S += [z for *_, z in s]; t = lump(w, lump_, 60); t = t[:, 16:] if left else t[:, :-16]; arrows[lump_] = [(x, y, k + i) for i, (x, y, _) in enumerate(s)], t, p
    for i, (x, y) in enumerate(NODE):
        x, y = round(x * .8), round(y * 1.2); lump_ = 'WIURH0' if x + 62 < 252 else 'WIURH1'; s, t, p = arrows[lump_]; x0, y0 = x - p.left, y - p.top; r = min(27, max(6, round((y0 - 1) / 8))); left = lump_ == 'WIURH0'; c = round(((x0 + 16 if left else x0) - 1) / 8); x0 = c * 8 + 1 - (16 if left else 0)          # in steps of 8 dots: one strip for all on each side
        if lump_ not in words: words[lump_] = strip([(t, 1)], 1)
        here.append((r, words[lump_], x0 if left else x0 + p.w - 16, r * 8 + 1, [q for *_, q in s], c))
    E = empty(o, [(0, 7, 0, 32), *DARK, *[(r, r + 2, h, h + strips[k][1]) for r, k, _, _, _, h in here]]); inc = 'ROWS8 = 152\nWI_AT = $6400\nWI_TIMES = %d\nWI_FIN = %d\nWI_ENTER = %d\nWI_TALLY = %d\nWI_ROW1 = %d\nWI_ROW2 = %d\nWI_ROWT = %d\n' % (times, fin, ent, tally[0], NAME1, NAME2, TIMES)
    X = [199 - 2 - 11 * k for k in (3, 2, 1)] * 3 + [66 - 2, 77 - 2, 95 - 2, 106 - 2]; Y = [r * 8 - 1 for r in TALLY for _ in range(3)] + [TIMES * 8 - 1] * 4
    asm = '.define NUM_X %s\n.define NUM_Y %s\n' % (', '.join(map(str, X)), ', '.join(map(str, Y))) + byte('st_col', [s[0] for s in strips]) + byte('st_n', [s[1] for s in strips]) + byte('st_lo', [s[2] & 255 for s in strips]) + byte('st_hi', [s[2] >> 8 for s in strips]) + byte('wi_tally', TALLY) + byte('wi_empty', [e for e, _ in E]) + byte('wi_like', [e for _, e in E])
    asm += byte('parlo', [v & 255 for v in page.PAR]) + byte('parhi', [v >> 8 for v in page.PAR]) + byte('wi_par', [pars[sorted(set(page.PAR)).index(v)] for v in page.PAR]) + byte('hr_row', [h[0] for h in here]) + byte('hr_strip', [h[1] for h in here]) + byte('hr_col', [h[5] for h in here]) + byte('hr_x', [h[2] for h in here]) + byte('hr_y', [h[3] for h in here])
    N = max(len(h[4]) for h in here); assert all(len(h[4]) == N for h in here); asm += 'HR_N = %d\n' % N + byte('hr_t', [2 * h[4][0] + 1 for h in here]); inc += 'SPL_N = %d\n' % len(splat); nx = [(round(x * .8), round(y * 1.2)) for x, y in NODE]; asm += byte('nd_x', [x for x, _ in nx]) + byte('nd_y', [y for _, y in nx]) + byte('sp_x', [x & 255 for x, *_ in splat]) + byte('sp_y', [y - 1 & 255 for _, y, _ in splat]) + byte('sp_t', [2 * t + 1 for *_, t in splat])
    asm += ''.join('.define WI_DARK%d %s\n' % (i, ', '.join(map(str, d))) for i, d in enumerate(DARK)); pal = lambda L: sum(([0x0F] + list(p) for p in L), [])
    return dict(tiles=tiles(o), bank=bank('episode', S, at, pal([[p[i] for i in q] for p, q in zip(MAP, M_ORDER)]) + pal([DIGIT, SPLAT, ARROW, DIGIT]), data), inc=inc, asm=asm, o=o, at=at, arrows=[(s, p.w) for s, _, p in arrows.values()], here=here, X=X, splat=splat, nx=nx)
def both(w, folder):
    """-> title, episode; writes still.inc and stilld.inc.  Kept in the folder CACHE (environment), because the mixtures take a minute"""
    import hashlib, os, pickle; d = os.environ.get('CACHE'); k = hashlib.sha256(open(__file__, 'rb').read() + w.data).hexdigest()[:16] if d else ''; f = d and os.path.join(d, 'still-%s.pkl' % k)
    if f and os.path.exists(f): t, e = pickle.load(open(f, 'rb'))
    else: t, e = [{k: r[k] for k in ('tiles', 'bank', 'inc', 'asm')} for r in (title(w), episode(w))]; f and pickle.dump((t, e), open(f, 'wb'))
    open(os.path.join(folder, 'still.inc'), 'w').write('; written by wad2nes/still.py\n' + t['inc'] + e['inc']); two = lambda n: [l.split('.byte ')[1] for r in (t, e) for l in r['asm'].splitlines() if l.startswith(n)]; rest = [l for r in (t, e) for l in r['asm'].splitlines() if l[:8] not in ('tl_empty', 'wi_empty') and l[:7] not in ('tl_like', 'wi_like')]
    open(os.path.join(folder, 'stilld.inc'), 'w').write('; written by wad2nes/still.py\n' + 'tl_empty: .byte %s\ntl_like: .byte %s\n' % (', '.join(two('tl_empty') + two('wi_empty')), ', '.join(two('tl_like') + two('wi_like'))) + '\n'.join(rest) + '\n'); return t, e
if __name__ == '__main__':
    w = W.Wad(sys.argv[1]); from PIL import Image; I = []
    for f, P, q in ((title, TITLE, T_ORDER), (episode, MAP, M_ORDER)):
        r = f(w); pal = np.array([[0x0F] + [p[i] for i in o] for p, o in zip(P, q)]); I.append(C.NES[pal[r['at'].repeat(16, 0).repeat(16, 1), r['o']]]); print(r['inc'], len(r['bank'])); q = [q for q in r.get('here', ())]; q and print(q)
    Image.fromarray(np.hstack(I).astype(np.uint8)).resize((1536, 720), 0).save(sys.argv[2])
