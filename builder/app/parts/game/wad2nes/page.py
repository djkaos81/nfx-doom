# SPDX-License-Identifier: GPL-2.0-or-later
"""The page between two levels, from the pictures the WAD has for it: "level finished", what was counted, "entering", the next level.  All on one page; the original shows two.
256 x 240 dots in four parts of 256 tiles, one 8 KB block of picture memory each; each block holds the digits as sprites as well."""
import json, os, sys, numpy as np
from . import wad as W, colour as C, hud
PAR = [30, 75, 120, 90, 165, 180, 180, 30, 165]                                # the original's par times of the first episode, seconds
def canvas(w, items):
    box = np.zeros((200, 320), int)
    for l, x, y in items:
        p = w.picture(l); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); x -= p.left; y -= p.top
        for j in range(max(0, -y), min(p.h, 200 - y)):
            for i in range(max(0, -x), min(p.w, 320 - x)):
                if D[j, i] >= 0: box[y + j, x + i] = D[j, i]
    return C.linear(np.array(w.palette()))[box]
def scale(a, h, w):
    def m(n, o):
        M = np.zeros((n, o))
        for i in range(n):
            u, v = i * o / n, (i + 1) * o / n
            for k in range(int(u), min(o, int(np.ceil(v)))): M[i, k] = min(v, k + 1) - max(u, k)
        return M / M.sum(1, keepdims=True)
    return np.einsum('ib,jbc->jic', m(w, a.shape[1]), np.einsum('ja,abc->jbc', m(h, a.shape[0]), a))
def palettes(lab, n=4, rounds=6):
    """n times three colours beside black, for squares of 16 x 16 dots"""
    h, w = lab.shape[:2]; X = lab[:h // 16 * 16].reshape(h // 16, 16, w // 16, 16, 3).swapaxes(1, 2).reshape(-1, 256, 3); K = [i for i in range(64) if i & 15 < 13 and i not in (0x20,)]; d = X[:, :, None] - C.NLAB[K + [C.BLACK]]; E = d[..., 0] ** 2 + 2 * (d[..., 1:] ** 2).sum(-1); B = E[:, :, -1]; best = None
    for seed in range(3):
        rnd = np.random.default_rng(seed); at = rnd.integers(0, n, len(X)); P = [[0, 0, 0] for _ in range(n)]
        for _ in range(rounds):
            for k in range(n):
                q = np.where(at == k)[0]
                if not len(q): q = rnd.integers(0, len(X), 20)
                e, b = E[q], B[q]; now = b; got = []
                for _ in range(3): v = np.minimum(now[..., None], e).sum((0, 1)); i = int(v.argmin()); got.append(i); now = np.minimum(now, e[..., i])
                for i in range(3): now = np.minimum(b, e[..., [got[j] for j in range(3) if j != i]].min(-1)); got[i] = int(np.minimum(now[..., None], e).sum((0, 1)).argmin())
                P[k] = got
            c = np.stack([np.minimum(B, E[:, :, p].min(-1)).sum(1) for p in P]); at = c.argmin(0)
        if best is None or c.min(0).sum() < best[0]: best = c.min(0).sum(), [[K[i] for i in p] for p in P]
    return best[1]
def make(w, a, b):
    """from map a to map b (numbers from 1) -> four blocks of 8 KB, 64 bytes of attributes, 32 colours, places of the digits"""
    mid = lambda l, y: (l, (320 - w.picture(l).w) // 2 + w.picture(l).left, y); one, two = 'WILV0%d' % (a - 1), 'WILV0%d' % (b - 1); y2 = 2 + 5 * w.picture(one).h // 4; lh = 3 * w.picture('WINUM0').h // 2
    T = [('WIMAP0', 0, 0), mid(one, 2), mid('WIF', y2), ('WIOSTK', 50, 50), ('WIOSTI', 50, 50 + lh), ('WISCRT2', 50, 50 + 2 * lh)] + [('WIPCNT', 270, 50 + i * lh) for i in range(3)] + [mid('WIENTER', 118), mid(two, 118 + 5 * w.picture('WIENTER').h // 4), ('WITIME', 16, 168), ('WICOLON', 112, 168), ('WIPAR', 176, 168)]
    x = 304; m, s = divmod(PAR[a - 1], 60); nw = w.picture('WINUM0').w                                                                    # the par time never changes: part of the picture
    for l in ('WINUM%d' % (s % 10), 'WINUM%d' % (s // 10), 'WICOLON', 'WINUM%d' % (m % 10), 'WINUM%d' % (m // 10)): x -= w.picture(l).w if l == 'WICOLON' else nw; T.append((l, x + w.picture(l).left, 168))
    back, front = canvas(w, T[:1]), canvas(w, T); same = (back == front).all(-1, keepdims=True)                        # the map darker than it is, so that four colours a square still leave the lettering readable
    lab = C.lab(scale(np.where(same, front * .3, front), 240, 256)); P = palettes(lab); at, o = hud.fit(lab, P); o[56:64, 240:] = np.where(o[56:64, 240:] == 0, 1, o[56:64, 240:])              # the first sprite needs a dot that is not black
    A = np.vstack([at, np.zeros((1, 16), int)]); att = bytes(int(A[j, i] | A[j, i + 1] << 2 | A[j + 1, i] << 4 | A[j + 1, i + 1] << 6) for j in range(0, 16, 2) for i in range(0, 16, 2))
    spr = bytearray(4096)
    for n in range(10):
        p = w.picture('WINUM%d' % n); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); L = C.lab(scale(C.linear(np.array(w.palette()))[np.maximum(D, 0)] * (D >= 0)[..., None], 14, 9)[:, :8]); V = scale((D >= 0).astype(float)[..., None], 14, 9)[:, :8, 0]; q = C.NLAB[hud.RED]; k = ((L[..., None, :] - q) ** 2).sum(-1).argmin(-1) + 1; k[V < .5] = 0
        t = np.zeros((16, 8), int); t[1:15] = k; spr[n * 32:n * 32 + 32] = hud.tile(t[:8]) + hud.tile(t[8:])
    t = np.zeros((8, 8), int); t[0, 2] = 1; spr[640:656] = hud.tile(t); o = np.vstack([o, np.zeros((16, 256), np.uint8)]); C4 = b''
    for r in range(4): C4 += b''.join(hud.tile(o[(r * 8 + j) * 8:(r * 8 + j) * 8 + 8, i * 8:i * 8 + 8]) for j in range(8) for i in range(32)) + bytes(spr)
    pal = sum(([0x0F] + p for p in P), []) + ([0x0F] + hud.RED) * 4; X = [189, 198, 207] * 3 + [70, 79, 97, 106]; Y = [int(1.2 * (50 + i * lh)) - 2 for i in range(3) for _ in range(3)] + [int(1.2 * 168) - 2] * 4
    return C4, att, bytes(pal), X, Y
# ---- one file with all maps: one picture for all pages; the names of the maps and "entering" are strips of tiles that the console puts into it
DIM = .16; NAME1, ENTER, NAME2 = 2, 18, 20                                                 # rows of 8 dots, two each
def common(w):
    """-> 16 KB of tiles (four blocks, lower tables), up to 8 KB for work memory (digits, attributes, colours, strips), text for the assembler"""
    lh = 3 * w.picture('WINUM0').h // 2; T = [('WIMAP0', 0, 0), ('WIF', (320 - w.picture('WIF').w) // 2 + w.picture('WIF').left, 28), ('WIOSTK', 50, 50), ('WIOSTI', 50, 50 + lh), ('WISCRT2', 50, 50 + 2 * lh)] + [('WIPCNT', 270, 50 + i * lh) for i in range(3)] + [('WITIME', 16, 168), ('WICOLON', 112, 168), ('WIPAR', 176, 168), ('WICOLON', 268, 168)]
    back, front = canvas(w, T[:1]), canvas(w, T); same = (back == front).all(-1, keepdims=True); lab = C.lab(scale(np.where(same, front * DIM, front), 240, 256)); rgb = C.linear(np.array(w.palette())); S = []
    for l in ['WILV0%d' % i for i in range(9)] + ['WIENTER']:
        p = w.picture(l); D = np.array([-1 if v is None else v for v in p.dots]).reshape(p.h, p.w); W = min(256, round(p.w * .8)); a = scale(rgb[np.maximum(D, 0)] * (D >= 0)[..., None], min(16, round(p.h * 1.2)), W); c = (256 - W) // 2; f = c // 16 * 2; n = -(-(c + W) // 16) * 2 - f; o = np.zeros((16, n * 8, 3)); o[(16 - len(a)) // 2:][:len(a), c - f * 8:c - f * 8 + W] = a; S.append((f, n, C.lab(o)))
    q = np.concatenate([s[2] for s in S], 1); q = np.concatenate([q, np.repeat(C.lab(np.zeros((16, 16, 3))), -(-q.shape[1] // 16) - q.shape[1] // 16 or 1, 1)], 1); q = q[:, :q.shape[1] // 16 * 16]; red = palettes(np.concatenate([q[:, i:i + 256] for i in range(0, q.shape[1] - 255, 256)]), 1)[0]; P = palettes(lab, 3) + [red]
    at, o = hud.fit(lab, P); at, o = np.array(at), np.array(o)
    o[56:64, 240:] = np.where(o[56:64, 240:] == 0, 1, o[56:64, 240:]); A = np.vstack([at, np.zeros((1, 16), int)]); att = bytes(int(A[j, i] | A[j, i + 1] << 2 | A[j + 1, i] << 4 | A[j + 1, i + 1] << 6) for j in range(0, 16, 2) for i in range(0, 16, 2)); o = np.vstack([o, np.zeros((16, 256), np.uint8)])
    tiles = b''.join(hud.tile(o[j * 8:j * 8 + 8, i * 8:i * 8 + 8]) for j in range(32) for i in range(32)); spr = make(w, 1, 2)[0][4096:4096 + 768]; D = bytearray(spr + att + bytes(sum(([0x0F] + p for p in P), []) + ([0x0F] + hud.RED) * 4)); D += bytes(1024 - len(D)); at_ = []
    for f, n, l in S:
        _, x = hud.fit(l, [red]); at_.append((f, n, len(D))); D += b''.join(hud.tile(np.array(x)[j * 8:j * 8 + 8, i * 8:i * 8 + 8]) for j in (0, 1) for i in range(n))
    assert len(D) <= 0x1F00
    b = lambda n, v: '%s: .byte %s\n' % (n, ', '.join(map(str, v))); y = lambda v: int(1.2 * v) - 2; X = [189, 198, 207] * 3 + [70, 79, 97, 106] + [196, 205, 222, 231]; Y = [y(50 + i * lh) for i in range(3) for _ in range(3)] + [y(168)] * 8
    return tiles, bytes(D), 'ROWS8 = 152\nP_NAME1 = %d\nP_ENTER = %d\nP_NAME2 = %d\n' % (NAME1, ENTER, NAME2) + '.define NUM_X %s\n.define NUM_Y %s\n' % (', '.join(map(str, X)), ', '.join(map(str, Y))), b('st_col', [f for f, _, _ in at_]) + b('st_n', [n for _, n, _ in at_]) + b('st_lo', [a & 255 for *_, a in at_]) + b('st_hi', [0x60 + (a >> 8) for *_, a in at_]) + b('parlo', [v & 255 for v in PAR]) + b('parhi', [v >> 8 for v in PAR])
