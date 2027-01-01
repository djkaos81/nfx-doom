# SPDX-License-Identifier: GPL-2.0-or-later
"""python3 -m wad2nes.shell WAD OUT : letters, title and skull of the menus as tiles of block BLOCK of picture memory, with their numbers for nes/shell.s.
The block lies among the walls.  What the pause needs stands in the sixth of every eight tiles, which no wall and no figure uses (wad2nes/tight.py), so it is always there; the rest of the title takes the
places of walls (the first five of eight) and is written again whenever the title is shown.  Letters in the upper table, skull and digits as sprites of 8 x 8 in the lower one.
Makes OUT/shell.chr (the whole block, tiles 7 and 8 of eight empty) and OUT/shell.inc."""
import os, sys
import numpy as np
from . import wad as W, colour as C, hud
BLOCK = 56; PAUSE = ' 0123456789ABCEGHIKLMOPQRSTU'; PASS = 'DNV/'; SPR = 'FXY:'     # PASS: more letters for the pause of the file with nine maps; SPR: these as sprites, there was no more place (nes/slots.s)
RED = [0x06, 0x16, 0x27]; LOGO = [[0x07, 0x17, 0x27], [0x01, 0x11, 0x21], [0x00, 0x10, 0x30]]
def lin(w): return C.linear(np.array(w.palette()))
def scaled(w, p, W_, H_):
    """a picture as linear colour and cover, W_ x H_ dots"""
    D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); m = (D >= 0).astype(float); L = lin(w)[np.maximum(D, 0)] * m[..., None]
    def box(n, k):
        M = np.zeros((k, n))
        for i in range(k):
            a, b = i * n / k, (i + 1) * n / k
            for q in range(int(a), min(n, int(np.ceil(b - 1e-9)))): M[i, q] = min(b, q + 1) - max(a, q)
        return M / M.sum(1, keepdims=True)
    A, B = box(p.h, H_), box(p.w, W_); c = A @ m @ B.T; return np.einsum('ja,abk,ib->jik', A, L, B) / np.maximum(c, 1e-6)[..., None], c
def logoat(at):
    """attributes for a picture of 16 x 8 tiles that begins in row 2, column 8: 24 bytes, three rows of squares of 32 dots"""
    g = np.zeros((6, 16), int); g[1:5, 4:12] = np.asarray(at) + 1; return [int(g[2 * j, 2 * i] | g[2 * j, 2 * i + 1] << 2 | g[2 * j + 1, 2 * i] << 4 | g[2 * j + 1, 2 * i + 1] << 6) for j in range(3) for i in range(8)]
def make(w):
    T = [[None] * 256, [None] * 256]; find = {}
    def put(o, keep=False, side=1):
        t = hud.tile(o)
        if side and t in find: return find[t]
        n = next((i for i in range(256) if T[side][i] is None and (i % 8 == 5 if keep else i % 8 < 5)), None)
        if n is None: raise SystemExit('no tile left for the menus')
        T[side][n] = t
        if side: find[t] = n
        return n
    skull = []
    for n in ('M_SKULL1', 'M_SKULL2'):
        l, m = scaled(w, w.picture(n), 16, 16); a, o = hud.fit(C.lab(l * (m >= .5)[..., None]), LOGO, 2); o = np.where(m >= .5, np.maximum(o, 1), 0)
        skull += [put(o[j:j + 8, i:i + 8], True, 0) for j in (0, 8) for i in (0, 8)]
    glyph = {32: np.zeros((8, 8), int)}; red = C.NLAB[[0x0F] + RED]
    for c in range(33, 96):
        n = 'STCFN%03d' % c
        if not w.has(n): continue
        p = w.picture(n); g = min(8, p.w); l, m = scaled(w, p, g, min(8, p.h)); q = C.lab(l); k = 1 + np.clip(np.round((q[..., 0] - .25) / .13), 0, 2).astype(int); o = np.zeros((8, 8), int); y = min(8 - len(k), max(0, -p.top)) if p.h < 8 else 0
        o[y:y + len(k), (8 - g) // 2:(8 - g) // 2 + g] = np.where(m >= .5, k, 0); glyph[c] = o
    font = {ord(c): put(glyph[ord(c)], True) for c in PAUSE + PASS}; font.update({c: put(o) for c, o in glyph.items() if c not in font}); font = [font.get(c, font[32]) for c in range(32, 96)]; digits = [put(glyph[49 + i], True, 0) for i in range(9)]; spr = [put(glyph[ord(c)], True, 0) for c in SPR]
    bar = np.zeros((8, 8), int); bar[7] = 1; bar = put(bar, True, 0); hit = int(np.nonzero(glyph[ord('K')].any(1))[0].max())      # the map's screen: this sprite's last line on the last line of a K tells the program where the picture is
    b = lambda n, v: '%s: .byte ' % n + ','.join(str(int(x)) for x in v)
    inc = ['; written by wad2nes.shell', b('m_font', font), b('m_skull', skull), b('m_digit', digits), b('m_spr', spr), 'M_BLOCK = %d' % BLOCK, 'M_BAR = %d' % bar, 'M_HIT = %d' % hit, b('m_pal', [0x0F] + RED + sum(([0x0F] + p for p in LOGO), []) + [0x0F, 0x00, 0x10, 0x30] + [0x0F] + RED + [0x0F] * 8)]
    return b''.join(t or bytes(16) for s in T for t in s), '\n'.join(inc) + '\n', sum(t is not None for s in T for t in s)
def main():
    w = W.Wad(sys.argv[1]); c, i, n = make(w); os.makedirs(sys.argv[2], exist_ok=True); open(os.path.join(sys.argv[2], 'shell.chr'), 'wb').write(c); open(os.path.join(sys.argv[2], 'shell.inc'), 'w').write(i); print(n, 'tiles for the menus')
if __name__ == '__main__': main()
