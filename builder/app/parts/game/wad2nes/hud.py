# SPDX-License-Identifier: GPL-2.0-or-later
"""Status bar: background tiles for the lowest 32 lines, faces, digits as sprites."""
import numpy as np
from . import colour as C, art as A
RED = [0x06, 0x16, 0x26]
def scaled(wad, items, w=256, h=32, back=None):
    """items: (lump, x, y) on the 320 x 32 bar -> w x h linear colour, cover"""
    pal = C.linear(np.array(wad.palette())); box = np.full((32, 320), -1)
    for l, x, y in items:
        p = wad.picture(l); x -= p.left; y -= p.top
        for j in range(p.h):
            for i in range(p.w):
                v = p.dots[j * p.w + i]
                if v is not None and 0 <= y + j < 32 and 0 <= x + i < 320: box[y + j, x + i] = v
    M = np.zeros((w, 320))
    for i in range(w):
        a, b = i * 320 / w, (i + 1) * 320 / w
        for k in range(int(a), min(320, int(np.ceil(b)))): M[i, k] = min(b, k + 1) - max(a, k)
    m = box >= 0; R = pal[np.maximum(box, 0)] * m[..., None]; cov = m @ M.T; return np.einsum('jab,ia->jib', R, M) / np.maximum(cov, 1e-9)[..., None], cov / M.sum(1)
def fit(lab, pals, only=None):
    """32 x (16n) dots -> palette of each 16 x 16 and the two-bit dots, with a light ordered dither"""
    h, w = lab.shape[:2]; at = np.zeros((h // 16, w // 16), int); out = np.zeros((h, w), np.uint8); bay = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - .47; D = np.tile(bay, (h // 4, w // 4)) * .10; L = C.steps(lab); L[..., 0] = np.maximum(0, L[..., 0] * 1.10 + .02) + D; L = C.steps(L)
    for j in range(h // 16):
        for i in range(w // 16):
            c = L[j * 16:j * 16 + 16, i * 16:i * 16 + 16]; best = None
            for k, p in enumerate(pals):
                if only is not None and k != only: continue
                q = C.steps(C.NLAB)[[C.BLACK] + p]; d = c[..., None, :] - q; e = d[..., 0] ** 2 + 2 * (d[..., 1:] ** 2).sum(-1); s = e.min(-1).sum()
                if best is None or s < best[0]: best = s, k, e.argmin(-1)
            at[j, i] = best[1]; out[j * 16:j * 16 + 16, i * 16:i * 16 + 16] = best[2]
    return at, out
def tile(b): return bytes(sum((int(v) & 1) << 7 - i for i, v in enumerate(r)) for r in b) + bytes(sum((int(v) >> 1) << 7 - i for i, v in enumerate(r)) for r in b)
# own lettering and plate: Doom's bar does not survive 256 dots and four colours.  Colours of palette 3: 0 black, 2 grey, 3 light grey
FONT = dict(zip('AMOHELTRKIS/0123456789', ('0110 1001 1111 1001 1001|10001 11011 10101 10001 10001|0110 1001 1001 1001 0110|1001 1001 1111 1001 1001|1111 1000 1110 1000 1111|1000 1000 1000 1000 1111|11111 00100 00100 00100 00100|1110 1001 1110 1010 1001|'
    '1001 1010 1100 1010 1001|111 010 010 010 111|0111 1000 0110 0001 1110|0001 0010 0010 0100 1000|0110 1001 1001 1001 0110|0010 0110 0010 0010 0111|1110 0001 0110 1000 1111|1110 0001 0110 0001 1110|0010 0110 1010 1111 0010|1111 1000 1110 0001 1110|0110 1000 1110 1001 0110|1111 0001 0010 0100 0100|0110 1001 0110 1001 0110|0110 1001 0111 0001 0110').split('|')))
FONT['Y'] = '10001 01010 00100 00100 00100'
def write(o, x, y, t):
    for ch in t:
        b = [[int(v) for v in r] for r in FONT[ch].split()]
        for c, d in ((0, 1), (3, 0)):                                   # shadow, then the letter
            for j, r in enumerate(b):
                for i, v in enumerate(r):
                    if v: o[y + j + d, x + i + d] = c
        x += len(b[0]) + 1
    return x
def width(t): return sum(len(FONT[ch].split()[0]) + 1 for ch in t) - 1
FACES = ['STFST00', 'STFST10', 'STFST20', 'STFST30', 'STFST40', 'STFST01', 'STFST02', 'STFKILL0', 'STFEVL0', 'STFOUCH0', 'STFDEAD0']
# --- the bar that was chosen: one gray ground (palette 1: black, gray, red, cream), numbers, weapons and the small counts as tiles, the whole face, keys as sprites in their colours
SKIN = [0x07, 0x17, 0x36]; KEYS = [[0x02, 0x12, 0x31], [0x08, 0x28, 0x38], [0x06, 0x16, 0x36]]; SPR = [SKIN] + KEYS             # blue, yellow, red: as the bits of the rules
BARS = 46, 90, 118, 144, 184, 213                                       # a black line and a light one
LABELS = ('AMMO', 0, 46), ('HEALTH', 48, 90), ('ARMS', 92, 118), ('ARMOR', 146, 184), ('KEYS', 186, 213)
COL = dict(ammo=2, health=7, armor=19, arms=12, face=15, small=28, icon=27); KEY_X = 187, 196, 205; KEY_Y = 7; FACE_H = 27; DOWN = 3      # DOWN: lines between the bar's upper edge and what stands in it
CARD = '.111111.|13333321|12222221|11111111|11111111|12222221|12122121|12222221|12222221|.111111.'.split('|')
def number_glyph(wad, l):
    """one of Doom's large red digits in 7 x 14 with a black shadow to the right and below: 8 x 24, the light line of the bar on top"""
    p = wad.picture(l); d = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); R = np.array(wad.palette())[np.maximum(d, 0)][..., 0]; z = np.zeros((24, 8), bool)
    for y in range(min(14, p.h)):
        for x in range(7):
            q = slice(x * 14 // 7, max(x * 14 // 7 + 1, (x + 1) * 14 // 7)); c = d[y, q] >= 0
            if len(c) and 2 * c.sum() >= len(c): z[y + 1 + DOWN, x] = 2 * (R[y, q][c] > 95).sum() >= c.sum()
    s = z.copy(); s[:, 1:] |= z[:, :-1]; s[1:] |= z[:-1]; s[1:, 1:] |= z[:-1, :-1]; o = np.where(z, 2, np.where(s, 0, 1)); o[0] = 3; return o
def small_glyph(ch, top, x):
    o = np.ones((8, 8), int); b = np.array([[int(v) for v in r] for r in FONT[ch].split()], bool); o[(1 if top else 0):][:5, x + 4 - b.shape[1]:x + 4][b] = 3; return o
def words_on(o, x, y, t):
    for ch in t:
        b = np.array([[int(v) for v in r] for r in FONT[ch].split()], bool)
        for c, d in ((0, 1), (3, 0)): q = o[y + d:y + d + 5, x + d:x + d + b.shape[1]]; q[b] = c
        x += b.shape[1] + 1
def ground():
    o = np.ones((40, 256), int); o[0] = 3                                # the last eight lines: twice below the bar, down to the end of the picture, so that no television shows black there
    for x in BARS: o[1:, x] = 0; o[1:, x + 1] = 3
    for t, a, b in LABELS: words_on(o, (a + b - width(t)) // 2 + 1, 24, t)
    for x in KEY_X:
        for j, r in enumerate(CARD):
            for i, v in enumerate(r):
                if v == '1': o[KEY_Y + j, x + i] = 0
    x = COL['icon'] * 8 + 1
    for r, p in enumerate((('.333.', '33333', '33333', '.333.'), ('22233',) * 4)):
        for j, q in enumerate(p):
            for i, v in enumerate(q):
                if v != '.': o[r * 8 + (9 if r == 0 else 8) + j, x + i] = int(v)
    return o
def arms_glyph(n, own):
    o = np.ones((8, 8), int); top = n < 5; b = np.array([[int(v) for v in r] for r in THIN[n - 2].split()], bool); o[(1 if top else 0):][:5, 2:5][b] = 3 if own else 0
    if n in (4, 7): o[:, 6] = 0; o[:, 7] = 3
    return o
THIN = '111 001 111 100 111|111 001 111 001 111|101 101 111 001 001|111 100 111 001 111|111 100 111 101 111|111 001 010 010 010'.split('|')
def face_dots(wad, name, pal):
    """27 of the lowest lines of a face, 24 wide: 0 to 3 of the bar's palette, 4 to 6 the sprite's"""
    p = wad.picture(name); d = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); d = d[max(0, p.h - FACE_H):]; R = np.zeros((32, 24, 3)); m = np.zeros((32, 24), bool); h, w = min(FACE_H, d.shape[0]), min(24, d.shape[1])
    m[1 + DOWN:1 + DOWN + h, :w] = d[:h, :w] >= 0; R[1 + DOWN:1 + DOWN + h, :w] = np.array(wad.palette())[np.maximum(d[:h, :w], 0)]
    L = C.steps(C.lab(C.linear(R))) * [1.12, 1.1, 1.1]; L[..., 0] += np.tile((np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16 - .47) * .05, (9, 6))[3:35]
    k = ((C.steps(L)[:, :, None] - C.steps(C.NLAB)[[C.BLACK] + pal + SKIN]) ** 2 @ [1, 3.5, 3.5]).argmin(2); k[~m] = 1; k[0] = 3; return k
def make(wad, pals):
    """8 KB: table 0 background (tile 0 empty), table 1 sprites 8 x 16"""
    if pals[1] != [0x00, 0x16, 0x37]: raise SystemExit('the status bar needs black, gray, red and cream in palette 1')
    T = [bytes(16)]; find = {bytes(16): 0}; H = type('H', (), {})()
    def put(t, new=False):
        t = tile(t)
        if new or t not in find: find.setdefault(t, len(T)); T.append(t); return len(T) - 1
        return find[t]
    def row(L): a = [put(t, True) for t in L]; return a[0]              # numbers in a row
    H.big = row(number_glyph(wad, 'STTNUM' + d)[k:k + 8] for k in (0, 8, 16) for d in '0123456789'); H.small = [[row(small_glyph(d, t, x) for d in ds) - int(ds[0]) for x, ds in ((4, '1234'), (2, '0123456789'), (0, '0123456789'))] for t in (1, 0)]; H.arms = row(arms_glyph(n, own) for own in (0, 1) for n in range(2, 8))
    o = ground(); q = number_glyph(wad, 'STTPRCNT')
    for c in (COL['health'] + 3, COL['armor'] + 3): o[:24, c * 8:c * 8 + 8] = q
    for i in range(6): r, c = divmod(i, 3); o[r * 8 + 8:r * 8 + 16, (COL['arms'] + c) * 8:][:, :8] = arms_glyph(i + 2, 0)
    H.map = np.array([[put(o[r * 8:r * 8 + 8, c * 8:c * 8 + 8]) for c in range(32)] for r in range(5)]); H.att = np.full((2, 16), 1); H.blank = [int(H.map[r, 1]) for r in (0, 1)]
    S = []; H.faces = []
    for f in FACES:
        k = face_dots(wad, f, pals[1]); H.faces.append((np.ones((2, 2), int), np.array([[put(np.where(k < 4, k, 1)[r * 8:r * 8 + 8, c * 8:c * 8 + 8]) for c in range(3)] for r in range(4)]))); s = np.maximum(k - 3, 0) * (k > 3)
        for r in (0, 1):
            for c in range(3): S.append(tile(s[r * 16:r * 16 + 8, c * 8:c * 8 + 8]) + tile(s[r * 16 + 8:r * 16 + 16, c * 8:c * 8 + 8]))
    # packed into whole places of 64 bytes (wad2nes/tight.py): a place holds two tiles of each half of a 2 KB page
    n = -(-max(0, len(T) - 128) // 4) * 2; to = lambda t: t if t < 128 + n else t - 128 - n + 192; H.faces = [(a, np.vectorize(to)(m)) for a, m in H.faces]; H.map = np.vectorize(to)(H.map); H.map[:4, COL['face']:COL['face'] + 3] = H.faces[0][1]
    if len(T) > 256 or max(H.big, H.arms) > 100 or len(S) != 66: raise SystemExit('status bar needs %d tiles, %d sprites' % (len(T), len(S)))
    G = [bytes(16)] * 256
    for i, t in enumerate(T): G[to(i)] = t
    H.used = len(T); H.sprites = {'key': 96, 'face': 0}; S = S + [bytes(32)] * 30 + [tile(q[:8]) + tile(q[8:]) for q in [np.array([[int(v) if v != '.' else 0 for v in r] for r in CARD + ['........'] * 6])]]
    H.chr = b''.join(G) + (b''.join(S) + bytes(4096))[:4096]; H.room = [range(32 + n // 2, 64), range(98, 4096)]; return H
def look(H, pals, face=0, ammo=50, health=100, armor=0, keys=0, owned=2, small=(50, 0)):
    """the bar as the program shows it, 32 x 256 numbers of NES colours"""
    m = H.map[:4].copy(); m[:, COL['face']:COL['face'] + 3] = H.faces[face][1]; b = lambda n, tab=0: (lambda t: np.array([[(t[y] >> 7 - x & 1) | (t[y + 8] >> 7 - x & 1) << 1 for x in range(8)] for y in range(8)]))(H.chr[tab * 4096 + n * 16:tab * 4096 + n * 16 + 16])
    def digits(v): t = str(v).rjust(3) if v is not None else '   '; return t
    for n, v in (('ammo', ammo), ('health', health), ('armor', armor)):
        for i, ch in enumerate(digits(v)): m[:3, COL[n] + i] = H.blank + H.blank[1:] if ch == ' ' else [H.big + int(ch) + k for k in (0, 10, 20)]
    for r, v in enumerate(small):
        for i, ch in enumerate(digits(v)): m[r + 1, COL['small'] + i] = H.blank[1] if ch == ' ' else H.small[r][i] + int(ch)
    for i in range(6): m[i // 3 + 1, COL['arms'] + i % 3] = H.arms + i + 6 * (owned >> i & 1)
    o = np.array([C.BLACK] + pals[1])[np.vstack([np.hstack([b(m[r, c]) for c in range(32)]) for r in range(4)])]
    L = [(COL['face'] * 8 + c * 8, r * 16, H.sprites['face'] + face * 6 + r * 3 + c, 0) for r in (0, 1) for c in range(3)] + [(KEY_X[i], KEY_Y, H.sprites['key'], 1 + i) for i in range(3) if keys >> i & 1]
    for x, y, n, p in L:
        for k in (0, 1):
            d = b(2 * n + k, 1); y0 = y + 8 * k
            for j in range(8):
                for i in range(8):
                    if d[j, i] and y0 + j < 32: o[y0 + j, x + i] = SPR[p][d[j, i] - 1]
    return o
