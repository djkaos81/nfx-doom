# SPDX-License-Identifier: GPL-2.0-or-later
"""Switches in the look that was chosen: Doom's own pictures at their own size, reduced to texels of four units (light plate with a black edge, buttons, levers, lamps), and a second picture for the pressed switch.
A texture has only four values: black, the wall, the plate, and one more: the lamp, or a second shade of the wall where the switch has no lamp.  Lamps that shine do not depend on the light: ramp 15 red (as the strips of the red doors), ramp 12 green.
Whole numbers only, but for hues that are found elsewhere, so every processor gives the same bytes."""
import numpy as np
from . import colour as C, doors
RED, GREEN = (15, 0x16), (12, 0x19)
# The plate's picture is worked out from the player's own WAD: what stands out in a window of the patch (lamp: red or green; bar: dark; knob: brown) is cut out along its edges and put on so many texels.
# what, window x0 y0 x1 y1 (not pressed, pressed), column, row (None: where it lies in the patch), width, height, value not pressed and pressed: 0 black, 1 plate, 2 the fourth value
PLATES = {
    'SW1S': (('lamp', ((4, 2, 18, 15),) * 2, 1, 1, 2, 2, 2, 0), ('lamp', ((4, 16, 18, 28),) * 2, 1, 4, 2, 2, 0, 2), ('bar', ((18, 4, 28, 26),) * 2, 5, 1, 1, 6, 0, 0), ('knob', ((18, 4, 28, 26),) * 2, 4, None, 3, 1, 0, 0)),
    'SW2S': (('lamp', ((2, 2, 30, 12),) * 2, 1, 1, 6, 2, 0, 2), ('lamp', ((2, 13, 30, 28),) * 2, 3, 4, 2, 2, 2, 0)),
    'SW3S': (('bar', ((8, 8, 25, 30), (8, 4, 25, 20)), 1, (2, 1), 6, 5, 0, 0),),
    'SW4S': (('lamp', ((4, 4, 20, 20),) * 2, 2, 2, 2, 2, 0, 2),),
    'WARN': (('lamp', ((2, 2, 15, 21),) * 2, 1, 1, 2, 4, 2, 2),)}
def plate(w, k, z):
    """k: first letters of the patch, z: 0 not pressed, 1 pressed -> its values for texels of four units"""
    q = w.picture('WARNA0' if k == 'WARN' else k + '01'[z]); r = np.array([list(w.palette()[v or 0]) for v in q.dots]).reshape(q.h, q.w, 3); r = np.round(r * (255 if r.max() <= 1 else 1)).astype(int); o = np.ones(((q.h + 2) // 4, (q.w + 2) // 4), np.uint8)
    for what, win, c, y, W, H, *v in PLATES[k]:
        x0, y0, x1, y1 = win[z]; d = r[y0:y1, x0:x1]; m = (d[..., 0] - d[..., 1] > 25) | (d[..., 1] - d[..., 0] > 5) if what == 'lamp' else d[..., 0] - d[..., 2] > 18 if what == 'knob' else d.max(-1) < (85 if k == 'SW1S' else 94)
        a, b = np.flatnonzero(m.any(1)), np.flatnonzero(m.any(0)); m = m[a[0]:a[-1] + 1, b[0]:b[-1] + 1]; h, n = m.shape; m = m.repeat(H, 0).repeat(W, 1); y = (y0 + int(a[0])) // 4 if y is None else y[z] if isinstance(y, tuple) else y
        for i in range(H):
            for j in range(W):
                if 5 * int(m[i * h:i * h + h, j * n:j * n + n].sum()) >= 2 * h * n: o[y + i, c + j] = v[z]
    return o
JOINTS = 'COMP', 'STON1', 'STON2', 'STONE', 'SLAD', 'METAL'                       # walls whose dark lines may be as black as the edge of the plate; those of the others are left out
MANUAL = 1, 26, 27, 28, 31, 32, 33, 34                                          # doors with a switch on them: the original never changes their picture
def on(n): return bool(n) and n[:3] in ('SW1', 'SW2')
def names(L, line):
    l = L.lines[line]; return [(s, k) for s in (l.right, l.left) if s != 65535 for k in ('upper', 'lower', 'middle') if on(getattr(L.sides[s], k))]
def split(L):
    """switches that are pressed one by one need a picture each: all but the first with the same one get a name of their own, TEXTURE@LINE.  -> L; L.switches = {name: (special, tag, lines)}"""
    L.switches = {}; got = {}
    for i, l in enumerate(L.lines):
        for s, k in names(L, i):
            n = getattr(L.sides[s], k).split('@')[0]; key = n, 0 if l.special in MANUAL else l.special, 0 if l.special in MANUAL else l.tag
            if key not in got: got[key] = n if n not in L.switches else '%s@%d' % (n, i); L.switches[got[key]] = (l.special, l.tag, [])
            m = got[key]; i in L.switches[m][2] or L.switches[m][2].append(i)
            if m != n: L.sides[s] = L.sides[s]._replace(**{k: m}) if hasattr(L.sides[s], '_replace') else set_(L.sides[s], k, m)
    return L
def set_(s, k, v): setattr(s, k, v); return s
def patch(B, n):
    """the plate in the WAD's texture: patch, x, y, width, height"""
    w, h, P = B.wad.textures()[n.split('@')[0]]; x, y, p = next(q for q in P if q[2][:4] in PLATES); q = B.wad.picture(p); return p[:4], x, y, q.w, q.h, w, h
def grey(B): return int((np.array(B.chroma) ** 2).sum(1).argmin())
def reddest(B): c = np.array(B.chroma)[:12]; return int((c[:, 0] - .3 * abs(c[:, 1] - .14)).argmax())
def face(B, n, pressed):
    """-> 32 x 32 values, four materials"""
    u = B.u; i = B.names.index(n); t = np.array(B.tex[i]).reshape(32, 32); m = [int(v) for v in u.mat[i * 4:i * 4 + 4]]; lev = [(v & 255) - 128 for v in m]; K, x, y, pw, ph, w, h = patch(B, n); base = n.split('@')[0][3:]
    p = plate(B.wad, K, pressed); H, W = p.shape; r4 = lambda v: (v + 2) // 4
    y0 = r4(y) if h == 128 else r4(y - 2); bh, bw = r4(ph), r4(pw); top = max(1, min((2 * y0 + bh - H) // 2, 31 - H)); R = np.zeros((32, 32), bool)          # (64 x 72: its panel begins at row 4 of the texels)
    for k in range(0, 128, w): R[y0:y0 + bh, r4(x + k):r4(x + k) + bw] = 1
    c = [int(v) for v in np.bincount(t[~R], minlength=4)]; v = sorted((k for k in range(4) if c[k]), key=lambda k: lev[k]); hi = [k for k in v if base == 'COMP' and lev[k] > -4 and 25 * c[k] < 3 * sum(c) and lev[v[0]] < -6]; v = [k for k in v if k not in hi]
    def spread(g): n_ = sum(c[k] for k in g); s = sum(c[k] * lev[k] for k in g); return sum(c[k] * lev[k] ** 2 for k in g) * 64 - 64 * s * s // n_
    cut = min(range(1, len(v)), key=lambda s: (spread(v[:s]) + spread(v[s:]), s)) if len(v) > 1 else 0; A, B_ = v[:cut], v[cut:]; n_ = sum(c)
    if A and 20 * sum(c[k] for k in A) > 9 * n_: B_, A = A + B_, [k for k in A if lev[k] == lev[v[0]] and 20 * c[k] < 9 * n_]          # mostly dark: only its darkest lines
    most = lambda g: max(g, key=lambda k: c[k]); own = K == 'SW3S'; g = grey(B); o = np.where(np.isin(t, A), 3 if own else 0 if base in JOINTS else 1, 1).astype(np.uint8); o[np.isin(t, hi)] = 2; o[R] = 1
    for k in range(0, 128, w):
        a = (2 * (x + k) + pw - 4 * W) // 8; o[top - 1:top + H + 1, max(0, a - 1):a + W + 1] = 0; o[top:top + H, a:a + W] = np.array([0, 2, 3], np.uint8)[p]
    da = min((lev[k] for k in A), default=-13); black = (m[most(A)] >> 8 if A else g) << 8 | 128 + max(-16, min(-14, da)); lamp = lambda q: q[0] << 8 | 128
    last = {'SW1S': (lamp(RED), lamp(GREEN)), 'SW2S': (reddest(B) << 8 | 127, lamp(RED)), 'SW3S': (m[most(A)] if A else g << 8 | 137,) * 2, 'SW4S': (g << 8 | 137, lamp(GREEN)), 'WARN': (reddest(B) << 8 | 118, lamp(RED))}[K][pressed]
    return o, [black, m[most(B_)], g << 8 | 137, last]
def paint(B):
    """after doors.paint: the pictures and the two lamp colours.  B.switches: for the program, what a pressed one shows"""
    B.switches = []; S = B.map.switches
    if not S: return B
    u = B.u; s, pr = B.R.shade, B.R.pair; have = sorted({n[4:7] for n in B.names if n and n[:4] == 'DOOR' and n[4:7] in doors.GLOW}); more = [q for q in (RED, GREEN) if q != RED or 'RED' not in have]
    free = doors.seldom(B, len(more), {int(s[doors.GLOW[k][0] * 32]) & 63 for k in have}); doors.clear(s, free)
    for (ramp, c), q in zip(more, free): doors.shine(B, q, ramp, c)
    red = next(p for p, l in enumerate(B.pals) if 0x16 in l); P = list(B.pals[red]); g = grey(B)
    if 0x00 in P and 0x37 in P:                                                 # a light neutral shade in eight dots with a red lamp: darker gray, not cream
        for q in sorted({int(s[v]) & 63 for v in range(g * 32, g * 32 + 32)}):
            own = int(pr[q, :, 0].argmin()); X = [C.BLACK] + list(B.pals[own])
            if own != red and 0x3D in (X[pr[q, own, 1]], X[pr[q, own, 2]]): pr[q, red, 1:] = P.index(0x00) + 1
    B.R.load(u); new = {n: [face(B, n, k) for k in (0, 1)] for n in S}
    for n, ((v, m), down) in new.items():
        i = B.names.index(n); u.tex[i * 4096:i * 4096 + 1024] = v.ravel(); u.mat[i * 4:i * 4 + 4] = m; B.tex[i] = v
        if S[n][0] not in MANUAL: B.switches.append((i, S[n], down))
    return B
