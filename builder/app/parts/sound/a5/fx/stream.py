# SPDX-License-Identifier: GPL-2.0-or-later
"""Recorded sounds through the wavetable voices, picture by picture (frozen chip, nothing new in it).

A voice that runs through its 32 steps once a picture is a sample player with 1,923 values a second, if the program writes the next 32 values once a picture.
K voices, each a K-th of a step later than the one before, add up to K x 1,923 values a second: their edges fall between each other.  What lies above that comes from one voice of noise with its own loudness and speed.
fit(x, K) -> tables (picture, voice, 32), loudness of every table, noise; play() is the chip's arithmetic at its 195,312.5 samples a second."""
import sys, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "a4/wad"), str(R / "renderer"), str(R / "a2/lib")]
import numpy as np, scipy.signal as ss
from numba import njit
CHIP = 50e6 / 256; FPS = 39375000 / 655171; UNIT = CHIP / 2 ** 22; STEPS = 31.5; ONCE = round(STEPS / 32 * FPS / UNIT); G = 126                       # G: places of a picture at which the fit compares
FIT = FPS * G
def to(x, a, b):
    """change of rate with a clean low-pass"""
    from fractions import Fraction; f = Fraction(b / a).limit_denominator(2000); return ss.resample_poly(x, f.numerator, f.denominator, window=("kaiser", 9))
def matrix(K):
    """what one picture sounds like, at G places, for each of the K x 32 values.  The program puts the voices back to the beginning in every picture (the second of two half a step further), and they are a little slow, so that a picture that comes late finds no end of the table"""
    M = np.zeros((G, K * 32)); f = 16
    for g in range(G * f):
        for k in range(K): M[g // f, k * 32 + min(31, int(g / (G * f) * STEPS + k / 2))] += 1 / f
    return M
@njit(cache=True)
def _chip(T, vol, nz, first, S, ONCE_, same):
    """T (picture, K, 32), vol (picture), nz (picture, m, 2: loudness, pitch)"""
    n, K, _ = T.shape; m = nz.shape[1]; out = np.zeros(S); ph = np.zeros(K + m, np.int64); lf = 1
    for k in range(K): ph[k] = 0 if same else k << 16
    u = 0; nxt = first
    for i in range(S):
        while u + 1 < n and i >= nxt:
            u += 1; nxt += first
            for k in range(K): ph[k] = 0 if same else k << 16
        s = 0
        for k in range(K):
            q = (ph[k] + ONCE_) & 0x3FFFFF; s += T[u, k, q >> 17] * vol[u, k]; ph[k] = q
        for j in range(m):
            p = ph[K + j]; q = (p + nz[u, j, 1]) & 0x3FFFFF
            if ((p ^ q) >> 17) & 1: lf = lf >> 1 | (((lf ^ lf >> 1) & 1) << 14)
            s += (127 if lf & 1 else -128) * nz[u, j, 0]; ph[K + j] = q
        out[i] = s / (128. * 63)
    return out
def play(T, vol, nz=None, same=0):
    n = len(T); vol = np.repeat(vol[:, None], T.shape[1], 1) if vol.ndim == 1 else vol; nz = np.zeros((n, 1, 2), int) if nz is None else nz; d = CHIP / FPS; y = _chip(np.asarray(T, np.int64), np.asarray(vol, np.int64), np.asarray(nz, np.int64), d, int(n * d), ONCE, same); return to(y, CHIP, 48000)

def bands(fr_rate=48000, n=22, lo=700, hi=5400, win=1200):
    f = np.fft.rfftfreq(2048, 1 / fr_rate); e = np.geomspace(lo, hi, n + 2); return np.array([np.clip(np.minimum((f - a) / (b - a), (c - f) / (c - b)), 0, 1) for a, b, c in zip(e, e[1:], e[2:])]), e[1:-1], np.hanning(win)
NOISE = np.unique(np.round(np.geomspace(1500, 12000, 16) / UNIT / 32).astype(int))
def hiss(o, y, n, above, low=0):
    """one voice of noise for what is still missing in y above a frequency: loudness and speed for every picture"""
    W, e, win = bands(); w = len(win); hop = 48000 / FPS; at = lambda z, u: (lambda i: np.r_[np.zeros(w), z, np.zeros(2 * w)][i:i + w])(int((u + .5) * hop) + w - w // 2); P = lambda z: np.array([W @ np.abs(np.fft.rfft(at(z, u) * win, 2048)) ** 2 if (u * hop) < len(z) else np.zeros(len(W)) for u in range(n)])
    g = 63.; A = []
    for q in NOISE:
        m = 60; z = np.zeros((m, 1, 2), int); z[:, 0] = 63, q; A.append(P2(z, W, win))
    A = np.array(A); T, M = P(o), P(y); r = np.zeros((n, 1, 2), int); r[:, 0, 1] = NOISE[8]; on = np.clip((e / above - .85) / .3, 0, 1); last = None; top = T.sum(1).max()
    for u in range(n):
        if T[u].sum() < top * 1e-5: continue
        d = np.maximum(T[u] - M[u], 0); wt = on / (T[u] + top * 1e-6) ** 1.6; b = (A * d * wt).sum(1) / (A * A * wt).sum(1); er = ((d - b[:, None] * A) ** 2 * wt).sum(1) / ((d ** 2 * wt).sum() + 1e-30); er += .04 * np.abs(np.arange(len(NOISE)) - (last if last is not None else 8)) / 8; er[:low] = np.inf; j = int(er.argmin()); last = j; r[u, 0] = min(63, round(63 * np.sqrt(max(0, b[j])))), NOISE[j]
    return r
def P2(z, W, win):
    y = play(np.zeros((len(z), 1, 32), int), np.zeros(len(z), int), z); k = [i for i in range(2000, len(y) - 4000, 700)]; return np.mean([W @ np.abs(np.fft.rfft(y[i:i + len(win)] * win, 2048)) ** 2 for i in k], 0)
@njit(cache=True)
def _lists(P, W, S, step):
    n, m, _ = P.shape; out = np.zeros(S); ph = np.zeros(m, np.int64); lf = 1
    for i in range(S):
        u = min(n - 1, int(i / step)); s = 0
        for j in range(m):
            p = ph[j]; q = (p + P[u, j, 1]) & 0x3FFFFF; w = P[u, j, 2]; ph[j] = q
            if w == 15:
                if ((p ^ q) >> 17) & 1: lf = lf >> 1 | (((lf ^ lf >> 1) & 1) << 14)
                x = 127 if lf & 1 else -128
            else: x = W[w, q >> 17]
            s += x * P[u, j, 0]
        out[i] = s / (128. * 63)
    return out
def lists(L, W):
    """the effects as they are today: lists of (loudness, pitch) with one waveform each"""
    n = max(len(l) for _, l in L) + 2; P = np.zeros((n, len(L), 3), np.int64)
    for j, (w, l) in enumerate(L): P[:, j, 2] = w; P[:len(l), j, :2] = l
    d = CHIP / FPS; return to(_lists(P, np.asarray(W, np.int64), int(n * d), d), CHIP, 48000)
def delta(x, sr, rate=33143.9):
    """the console's own sample channel: one bit a value, steps of 2 of 127"""
    y = to(x, sr, rate); lv = 64; o = np.zeros(len(y)); g = 63
    for i, v in enumerate(y):
        t = 64 + v * g; lv = min(126, lv + 2) if t > lv else max(1, lv - 2); o[i] = lv
    z = np.repeat(o - 64, 4) / g; return to(z, rate * 4, 48000)
LEVELS = {4: (np.arange(-8, 8) + .5) / 8, 3: np.array([-.86, -.5, -.25, -.075, .075, .25, .5, .86]), 2: np.array([-.6, -.17, .17, .6])}      # of a picture's largest value; small values are the frequent ones
def quant(q, bits):
    """one stream: q (32 values) -> loudness, numbers of the levels, table"""
    l = LEVELS[bits]; best = None; m = np.abs(q).max()
    if m < 1 / 200: return 0, np.zeros(32, int), np.zeros(32, int)
    for f in (1.12, 1, .9, .8, .7, .6):
        v = int(min(63, max(1, np.ceil(m * f * 63)))); s = np.round(l * 127) / 128 * v / 63; j = np.abs(q[:, None] - s).argmin(1); e = ((s[j] - q) ** 2).sum()
        if best is None or e < best[0]: best = e, v, j
    return best[1], best[2], np.round(l * 127).astype(int)[best[2]]
def layered(x, sr, K, bits, lam=.002, alone=.35):
    """streams of which the first is a whole sound by itself (if a second one is not free) and the others refine it.  Every stream has its own loudness.  alone: weight of the first by itself"""
    n = int(np.ceil(len(x) / sr * FPS)) + 1; y0 = to(np.r_[x, np.zeros(int(sr * .1))], sr, FIT); lp = lambda f: np.r_[ss.sosfiltfilt(ss.butter(6, f, fs=FIT, output="sos"), y0), np.zeros(n * G)][:n * G].reshape(n, G)
    M = matrix(K); Y = lp(min(K * 32 * FPS / 2 * .86, FIT * .49)); I = lam * G / 32 * np.eye(K * 32); A = M.copy(); A[:, 32:] = 0; w = alone if K > 1 else 0; Y1 = lp(32 * FPS / 2 * .86)
    q = np.linalg.solve(M.T @ M + w * A.T @ A + I, M.T @ Y.T + w * A.T @ (Y1.T / 2)).T.reshape(n, K, 32); T = np.zeros((n, K, 32), int); V = np.zeros((n, K), int); J = np.zeros((n, K, 32), int)
    for u in range(n):
        r = Y[u].copy()
        for k in range(K):                                                     # what the rounding of one stream left over goes to the next ones
            m = M[:, 32 * k:]; z = q[u, k] if k == 0 else np.linalg.solve(m.T @ m + lam * G / 32 * np.eye(m.shape[1]), m.T @ r)[:32]
            V[u, k], J[u, k], T[u, k] = quant(z, bits); r -= M[:, 32 * k:32 * k + 32] @ (T[u, k] / 128 * V[u, k] / 63)
    return T, V, J
