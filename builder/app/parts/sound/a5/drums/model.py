# SPDX-License-Identifier: GPL-2.0-or-later
"""A drum as the chip and the console play it, and its fit to a recording.  Everything is in the console mixer's unit, picture by picture (60.0988 a second).
drum = dict(n, s=(pictures, 2, 32) values of the recorded beginning, sv=(pictures, 2) loudness, tail=(pictures, 2): pitch in chip units and loudness of two sine voices half a step apart, phase,
            nz=(pictures, 2): loudness and speed of the chip's noise voice, apu=(pictures, 2): period and loudness of the console's noise, ring=(table, pitch, loudness per picture))"""
import sys, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / x) for x in ("a5/fx", "a5/drums", "a2/lib", "a2/importers", "a2/library", "renderer", "instruments")]
import numpy as np, scipy.signal as ss, stream as S, cores as c, post; from numba import njit; from player import FULL; from arrange import SMP, OFS
CHIP, FPS, UNIT = S.CHIP, S.FPS, S.UNIT; H = 48000 / FPS; SINE = np.round(127 * np.sin(2 * np.pi * (np.arange(32) + .5) / 32)).astype(np.int64); ONE = FULL * 127 / 128 / 64                    # one step of loudness of a full voice
@njit(cache=True)
def _run(P, T, n, S_, step):
    """P (picture, voice, 4): pitch, loudness, table (-1: noise), new phase or -1"""
    m = P.shape[1]; ph = np.zeros(m, np.int64); o = np.zeros(S_); lf = 1; u = -1
    for i in range(S_):
        w = min(n - 1, int(i / step))
        if w != u:
            u = w
            for j in range(m):
                if P[u, j, 3] >= 0: ph[j] = P[u, j, 3]
        s = 0
        for j in range(m):
            p = ph[j]; q = (p + P[u, j, 0]) & 0x3FFFFF; ph[j] = q
            if P[u, j, 1] == 0: continue
            if P[u, j, 2] < 0: x = 127 if lf & 1 else -128
            else: x = T[P[u, j, 2], q >> 17]
            if P[u, j, 2] < 0 and ((p ^ q) >> 17) & 1: lf = lf >> 1 | (((lf ^ lf >> 1) & 1) << 14)
            s += x * P[u, j, 1]
        o[i] = s
    return o
def chip(P, T):
    n = len(P); d = CHIP / FPS; return S.to(_run(np.asarray(P, np.int64), np.asarray(T, np.int64), n, int(n * d), d), CHIP, 48000) * FULL / 128 / 64
def shaped(amp, seed=1):
    """a table with these fifteen harmonics, phases for the smallest peak"""
    g = np.random.default_rng(seed); H_ = 2 * np.pi * np.outer(np.arange(1, 16), np.arange(32)) / 32; a = np.asarray(amp, float); c_ = [a @ np.sin(H_ + g.uniform(0, 6.283, (15, 1))) for _ in range(300)]; w = min(c_, key=lambda w: np.abs(w).max()); return np.round(w / np.abs(w).max() * 127).astype(int)
def metal_table(lo, seed=1):
    """only the upper harmonics lo..15 of one voice: a sound without anything below them, which no noise of the chip or the console can be.  Two such voices at pitches without a common measure are the hi-hat of the classical drum machines"""
    g = np.random.default_rng(seed); best = None
    for _ in range(400):                                                       # phases for the smallest peak: the loudest table of 8 bits
        w = sum(np.sin(2 * np.pi * h * np.arange(32) / 32 + g.uniform(0, 6.283)) for h in range(lo, 16)); q = np.abs(w).max()
        if best is None or q < best[0]: best = q, w
    return np.round(best[1] / best[0] * 127).astype(int)
RATIO = 1.3417; METAL = [(lo, f) for lo in (5, 8, 11) for f in (330, 420, 520, 640, 780, 940)]
def voices(d):
    """the drum as at most four voices: two for the beginning and the tone, one for noise, one for the ring of the metal"""
    n = d["n"]; P = np.zeros((n, 4, 4), np.int64); P[:, :, 3] = -1; T = [SINE]
    if d.get("s") is not None:
        for u in range(len(d["s"])):
            for k in range(d["s"].shape[1]): P[u, k] = S.ONCE, d["sv"][u, k], len(T), k << 16; T.append(d["s"][u, k])
    if d.get("tail") is not None:
        a = len(d["s"]) if d.get("s") is not None else 0; t = d["tail"]
        for k in (0, 1): P[a:a + len(t), k, 0] = t[:, 0]; P[a:a + len(t), k, 1] = t[:, 1]; P[a:a + len(t), k, 2] = 0; P[a, k, 3] = (d["phase"] + (k << 16)) & 0x3FFFFF
    if d.get("nz") is not None: q = d["nz"]; P[:len(q), 2, 0] = q[:, 1]; P[:len(q), 2, 1] = q[:, 0]; P[:len(q), 2, 2] = -1
    if d.get("metal") is not None:                                             # (table, pitch) of the voice pair and its loudness in every picture; it takes the places of the beginning and the tone
        (lo, f), v = d["metal"]; ratio = d.get("ratio", RATIO)
        for k in (0, 1): P[:len(v), k, 0] = round(f * (1, ratio)[k] / UNIT); P[:len(v), k, 1] = v; P[:len(v), k, 2] = len(T)
        P[0, :2, 3] = 0, 1 << 20; T.append(metal_table(lo) if np.ndim(lo) == 0 else np.asarray(lo))
    if d.get("ring") is not None: w, f, v = d["ring"]; P[:len(v), 3, 0] = f; P[:len(v), 3, 1] = v; P[:len(v), 3, 2] = len(T); P[0, 3, 3] = 0; T.append(np.asarray(w))
    return P, T
def console(a, n, mode=0):
    r = np.zeros((n, 15), np.int64); r[:, 8] = 100; r[:, 13] = -1; r[:len(a), 10] = a[:, 0]; r[:len(a), 11] = mode; r[:len(a), 12] = a[:, 1]; return post.to48(c.apu(r, SMP, OFS, int(n / c.FPS * c.GRID) + 8, 0))[:int(n * H)]
def play(d, raw=False):
    x = chip(*voices(d))
    if d.get("apu") is not None and len(d["apu"]): y = console(d["apu"], d["n"]); m = min(len(x), len(y)); x = x[:m] + y[:m]
    return x if raw else post.console(x)
# ---- fit
B = np.geomspace(1000, 18000, 25); W = 1200
def power(x, n):
    f = np.fft.rfftfreq(2048, 1 / 48000); w = np.hanning(W); z = np.r_[np.zeros(W), x, np.zeros(int(n * H) + 3 * W)]; o = np.zeros((n, len(B) - 1))
    for u in range(n): a = int(W + (u + .5) * H - W / 2); F = np.abs(np.fft.rfft(z[a:a + W] * w, 2048)) ** 2; o[u] = [F[(f >= p) & (f < q)].mean() for p, q in zip(B, B[1:])]
    return o
SPEED = np.unique(np.minimum(65535, np.round(np.geomspace(2500, 97000, 20) / UNIT / 32))).astype(int)
_t = None
def templates():
    """mean power of the chip's noise at loudness 1 and of the console's at loudness 15, for every speed"""
    global _t
    if _t is None:
        a = []
        for q in SPEED: P = np.zeros((40, 1, 4), int); P[:, 0] = q, 63, -1, -1; a.append(power(chip(P, [SINE]), 40)[4:34].mean(0) / 63 ** 2)
        b = [power(console(np.tile([[p, 15]], (40, 1)), 40), 40)[8:34].mean(0) / 15 ** 2 for p in range(16)]; _t = np.array(a), np.array(b)
    return _t
_m = None
def metals():
    global _m
    if _m is None: _m = np.array([power(chip(*voices(dict(n=40, metal=(m, np.full(40, 63))))), 40)[4:34].mean(0) / 63 ** 2 for m in METAL])
    return _m
def hiss(x, y, n, low, use=("chip", "apu"), seg=((0, 1), (1, 2), (2, 5), (5, 12), (12, 30), (30, 200))):
    """noise for what y does not have yet of x, above `low`: the best pair of a chip speed and a console period in each part of the drum, their loudness in every picture"""
    A, C_ = templates(); A = metals() if "metal" in use else A; first = "metal" in use or "chip" in use; T = power(x, n); M = power(y, n); mid = np.sqrt(B[1:] * B[:-1]); wb = np.clip((mid / low - .8) / .4, 0, 1); nz = np.zeros((n, 2), int); ap = np.zeros((n, 2), int); nz[:, 1] = SPEED[-1]; fl = T.max() * 1e-6
    for a, b in seg:
        b = min(b, n)
        if a >= b: continue
        D = np.maximum(T[a:b] - M[a:b], 0); sm = T[a:b].sum(1)[:, None] * T[a:b].sum(0)[None] / (T[a:b].sum() + 1e-30); w = wb / (sm + fl) ** 1.5; best = None
        for i in range(len(A)) if first else [None]:
            for j in range(16) if "apu" in use else [None]:
                t = np.array([z for z in (A[i] if i is not None else None, C_[j] if j is not None else None) if z is not None]); G = np.einsum("ub,pb,qb->upq", w, t, t); r = np.einsum("ub,pb,ub->up", w, t, D); g = np.zeros((b - a, len(t))); one = np.maximum(0, r / np.einsum("upp->up", G)); lim = np.array([63.] * (i is not None) + [15.] * (j is not None)) ** 2
                if len(t) == 2:
                    det = G[:, 0, 0] * G[:, 1, 1] - G[:, 0, 1] ** 2 + 1e-60; g[:, 0] = (r[:, 0] * G[:, 1, 1] - r[:, 1] * G[:, 0, 1]) / det; g[:, 1] = (r[:, 1] * G[:, 0, 0] - r[:, 0] * G[:, 0, 1]) / det; bad = (g < 0).any(1)
                    for u in np.nonzero(bad)[0]: e = [w[u] @ (D[u] - one[u, k] * t[k]) ** 2 for k in (0, 1)]; k = int(np.argmin(e)); g[u] = 0; g[u, k] = one[u, k]
                else: g = one
                k_ = (D * wb / (sm + fl) ** .5).sum(1) / ((g @ t * wb / (sm + fl) ** .5).sum(1) + 1e-30); g = np.minimum(g * np.clip(k_, .25, 4)[:, None], lim); q = np.sqrt(g); q = np.round(q); Y = (q ** 2) @ t + M[a:b]; er = np.abs(10 * np.log10((sm + T[a:b] + 2 * fl) / 2 / (Y + fl))); lv = np.sqrt(T[a:b].sum(1)); er = float((er * wb).sum(1) @ lv / lv.sum() / wb.sum())
                if best is None or er < best[0]: best = er, i, j, q
        _, i, j, q = best; k = 0
        if i is not None: nz[a:b, 0] = q[:, 0]; nz[a:b, 1] = i if "metal" in use else SPEED[i]; k = 1
        if j is not None: ap[a:b, 0] = j; ap[a:b, 1] = q[:, k]
    return nz, ap
def begin(x, n, K=2):
    """the first n pictures as values: 32 a voice and picture, 8 bits, the second voice half a step after the first"""
    y = S.to(np.r_[x[:int((n + 3) * H)], np.zeros(2000)], 48000, S.FIT); y = ss.sosfiltfilt(ss.butter(6, K * 32 * FPS / 2 * .88, fs=S.FIT, output="sos"), y)[:n * S.G].reshape(n, S.G); M = S.matrix(K); q = np.linalg.solve(M.T @ M + .02 * S.G / 32 * np.eye(K * 32), M.T @ y.T).T.reshape(n, K, 32) / FULL * 64 / 63 * 128 / 127; V = np.clip(np.ceil(np.abs(q).max(2) * 63), 1, 63).astype(int); T = np.clip(np.round(q * 127 * 63 / V[..., None]), -127, 127).astype(int); return T, V
def tail(x, a, n, lo, hi):
    """two sine voices that follow the tone of the drum from picture a on: pitch from the turning of its phase, loudness from its size"""
    y = ss.hilbert(ss.sosfiltfilt(ss.butter(2, (lo, hi), "bp", fs=48000, output="sos"), np.r_[x, np.zeros(9600)])); at = ((a + np.arange(n - a + 1)) * H).astype(int); ph = np.unwrap(np.angle(y)); f = np.diff(ph[at]) / 2 / np.pi / (np.diff(at) / 48000); f = np.clip(f, lo, hi); am = np.array([np.abs(y[p:q]).mean() for p, q in zip(at, at[1:])]); g = am / (2 * FULL) * 64
    for u in range(1, len(f)):
        if am[u] < am.max() * .03: f[u] = f[u - 1]
    q0 = (ph[at[0]] + np.pi / 2) / 2 / np.pi - .5 / 64; return np.stack([np.round(f / UNIT), np.clip(np.round(g), 0, 63)], 1).astype(int), int(round(q0 % 1 * 2 ** 22)) & 0x3FFFFF
def ring(x, n, lo=250, hi=900):
    """one voice for the ring of a cymbal: the waveform whose fifteen harmonics meet the most of its strongest partials"""
    a = int(3 * H); z = x[a:a + 24000]; z = z * np.hanning(len(z)); F = np.abs(np.fft.rfft(z, 1 << 17)); f = np.fft.rfftfreq(1 << 17, 1 / 48000); bg = ss.medfilt(F[::8], 201); bg = np.interp(np.arange(len(F)), np.arange(len(bg)) * 8, bg); pk = np.maximum(F - 3 * bg, 0); cw = ss.lfilter(np.ones(16) / 16, 1, pk); best = None
    for f0 in np.arange(lo, hi, 1.): h = np.arange(1, 16) * f0; h = h[h < 12000]; i = np.round(h / f[1]).astype(int) + 8; s = (cw[i] ** 2).sum()
    s = [(float((cw[np.round(np.arange(1, 16) * f0 / f[1]).astype(int) + 8] ** 2).sum()), f0) for f0 in np.arange(lo, hi, 1.)]; f0 = max(s)[1]; amp = cw[np.round(np.arange(1, 16) * f0 / f[1]).astype(int) + 8]; amp = np.where(amp > .12 * amp.max(), amp, 0); g = np.random.default_rng(3); w = sum(m * np.sin(2 * np.pi * (k + 1) * np.arange(32) / 32 + g.uniform(0, 6.28)) for k, m in enumerate(amp)); w = np.round(w / np.abs(w).max() * 127).astype(int); return w, int(round(f0 / UNIT)), amp, f0
