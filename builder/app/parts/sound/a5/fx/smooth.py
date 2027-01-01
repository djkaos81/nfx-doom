# SPDX-License-Identifier: GPL-2.0-or-later
"""Recorded effects with less noise: packed.py's idea with sixteen levels in place of four, and one stream on two voices half a step apart.
picture:  noise (loudness * 16 + speed), then for each stream its loudness and 16 bytes of two values.   18 bytes for one stream, 35 for two.
The tables are found with everything that the voices make as the thing to be made small, images above the band too, one value after another (icm)."""
import sys, numpy as np, scipy.signal as ss, scipy.ndimage as nd, stream as S, packed as P, measure as Q
from numba import njit
G = 252; FIT = S.FPS * G; L = (np.arange(-8, 8) + .5) / 8; LI = np.round(L * 127).astype(int); HALF = ((0, 0), (0, .5)); TWO = ((0, 0), (1, .5)); LOW, HIGH = 826, 1300; STEPS = S.STEPS; GAIN = 1; HELP = False; EDGE = 0; LOWEST = 0
def with_helpers(edge=4., lowest=0, steps=31.):
    """fit to what the program does with FXSAFE and FXHELP: 31 steps a picture, every stream on twice as many voices, half as loud, a quarter of a step apart.  edge: weight of the changes from place to place, so that the steps that are left become smaller.  lowest: no hiss slower than this place in S.NOISE (10 = 6,000 values a second), and its loudness goes evenly from picture to picture: slow hiss that comes and goes is heard as a crackle"""
    global HALF, TWO, STEPS, GAIN, HELP, EDGE, LOWEST; LOWEST = lowest; HALF = tuple((0, k / 4) for k in range(4)); TWO = ((0, 0), (0, .25), (1, .5), (1, .75)); STEPS = steps; GAIN = .5; HELP = True; EDGE = edge
def matrix(K, V):
    M = np.zeros((G, K * 32)); f = 16
    for g in range(G * f):
        for k, o in V: M[g // f, k * 32 + min(31, int(g / (G * f) * STEPS + o))] += GAIN / f
    return M
@njit(cache=True)
def icm(A, b, l, x):
    z = l[x].copy(); r = b - np.dot(np.ascontiguousarray(A), z)
    for it in range(12):
        ch = False
        for i in range(len(b)):
            j = np.abs(l - (z[i] + r[i] / A[i, i])).argmin()
            if j != x[i]:
                d = l[j] - z[i]; z[i] += d; x[i] = j; r -= A[:, i] * d; ch = True
        if not ch: break
    return z, x
def fit(x, sr, K, alone=.35, lam=.002):
    n = int(np.ceil(len(x) / sr * S.FPS)) + 1; y0 = S.to(np.r_[x, np.zeros(int(sr * .1))], sr, FIT); low = lambda e: np.r_[ss.sosfiltfilt(ss.butter(6, e, fs=FIT, output="sos"), y0), np.zeros(n * G)][:n * G].reshape(n, G)
    M1 = matrix(1, HALF); M = M1 if K == 1 else matrix(2, TWO); Y = low(LOW if K == 1 else HIGH); A = M.T @ M; B = Y @ M
    if STEPS < 31:                                     # the last value is only heard when a picture's moment comes late: as the one before it
        i = np.arange(31, A.shape[0], 32); A[i, i] += .01; A[i, i - 1] -= .01; A[i - 1, i] -= .01; A[i - 1, i - 1] += .01
    if EDGE: d = lambda q: np.diff(q, axis=0); A = A + EDGE * d(M).T @ d(M); B = B + EDGE * np.diff(Y, axis=1) @ d(M)
    if K == 2: A[:32, :32] += alone * M1.T @ M1; B[:, :32] += alone * low(LOW) @ M1              # the first stream is a whole sound by itself, where the second is not played
    At = A + lam * G / 32 * np.eye(32 * K); T = np.zeros((n, K, 32), int); W = np.zeros((n, K), int); J = np.zeros((n, K, 32), int) + 8
    for u in range(n):
        cur = np.zeros(32 * K); z = np.linalg.solve(At, B[u])
        for ps in range(1 if K == 1 else 3):
            for k in range(K):
                s = slice(32 * k, 32 * k + 32); r = B[u] - A @ cur + A[:, s] @ cur[s]; w = np.linalg.solve(At[s, s], r[s]) if ps or k else z[s]; m = np.abs(w).max(); best = None
                if m < 1 / 200: cur[s] = 0; T[u, k] = 0; W[u, k] = 0; J[u, k] = 8; continue
                for f in (1.3, 1.12, 1, .9, .8, .7, .6):
                    v = int(min(63, max(1, round(m * f * 63)))); l = LI / 128 * v / 63; q, j = icm(A[s, s], r[s], l, np.abs(w[:, None] - l).argmin(1)); e = q @ A[s, s] @ q - 2 * q @ r[s]
                    if best is None or e < best[0]: best = e, v, j, q
                _, W[u, k], J[u, k], cur[s] = best; T[u, k] = LI[J[u, k]]
    return T, W, J
def voices(T, W, both=True):
    """what the voices play: one stream (or both = False: the first of two) twice, half a step apart"""
    return (T, W) if T.shape[1] == 2 and both else (np.repeat(T[:, :1], 2, 1), np.repeat(W[:, :1], 2, 1))
def dry(T, W, z=None):
    """the streams as the program plays them, with their noise"""
    if not HELP: return S.play(*voices(T, W), z)
    fs = 192000; N = int(len(T) / S.FPS * fs); t = np.arange(N) / fs * S.FPS; u = np.minimum(t.astype(int), len(T) - 1); f = (t - u) * STEPS; y = np.zeros(N)
    for k, o in (HALF if T.shape[1] == 1 else TWO): y += T[u, k, np.minimum(31, (f + o).astype(int))] * W[u, k] * GAIN / (128 * 63)
    y = ss.resample_poly(y, 1, 4); h = S.play(np.zeros((len(T), 1, 32), int), np.zeros(len(T), int), z) if z is not None else y * 0; n = min(len(y), len(h)); return y[:n] + h[:n]
def like_noise(o, n):
    """0..1 for every picture: is what lies above the streams noise (1), or tones (0), which hiss would only cover?"""
    f, t, X = ss.stft(o, 48000, nperseg=2048, noverlap=2048 - 512); p = np.abs(X[(f > 900) & (f < 4500)]) ** 2 + 1e-12; fl = np.exp(np.log(p).mean(0)) / p.mean(0); return np.interp((np.arange(n) + .5) / S.FPS, t, np.clip((fl - .05) / .25, 0, 1))
def trim(x):
    e = np.sqrt(ss.lfilter(np.ones(400) / 400, 1, x ** 2)); k = np.nonzero(e > e.max() * .012)[0]; x = x[:k[-1] + 1] if len(k) else x; return np.r_[x[:-110], x[-110:] * np.linspace(1, 0, 110)]
def even(h):
    v = h[:, 0, 0].astype(float) ** 2; p = np.r_[v[0], v, 0]; h = h.copy(); first = int(np.argmax(v > 0)); w = np.sqrt((p[:-2] + 2 * p[1:-1] + p[2:]) / 4); w[:first + 1] = np.sqrt(v[:first + 1]); h[:, 0, 0] = np.round(w); return h      # what begins at once still does
def left(y):
    """the clicks that are left in dry()'s sound after its first two pictures, together: bursts between 3 and 12 kHz three times over what is around them"""
    h = np.abs(ss.sosfiltfilt(ss.butter(4, [3000, 12000], "band", fs=48000, output="sos"), np.r_[np.zeros(3000), y * 2016, np.zeros(3000)])); e = nd.uniform_filter1d(h, 14); l = nd.percentile_filter(e[::7], 70, size=125).repeat(7)[:len(e)]; l = np.r_[l, np.full(len(e) - len(l), l[-1])]
    lab, n = nd.label((e > 3 * np.maximum(l, 3)) & (e > 15)); p = [q[0] for q in nd.maximum_position(e, lab, np.arange(1, n + 1))]; return float(np.sqrt(sum(e[q] ** 2 for q in p if q > 4600)))
def fewest(x, sr, K, edges=(1, 3, 6, 12, 25)):
    """the weight EDGE for this sound: fewest clicks among those whose noise is within .6 dB of the lowest"""
    global EDGE; o = S.to(trim(x), sr, 48000); R = []
    for EDGE in edges:
        T, W, _ = fit(trim(x), sr, K); y = dry(T, W); n = min(len(o), len(y)); f = ss.sosfiltfilt(ss.butter(6, LOW if K == 1 else HIGH, fs=48000, output="sos"), np.c_[o[:n], y[:n]], axis=0); R.append((10 * np.log10(((f[:, 0] - y[:n]) ** 2).mean() + 1e-12), left(y), EDGE))
    lo = min(q[0] for q in R); EDGE = min((q for q in R if q[0] < lo + .6), key=lambda q: q[1])[2]; return EDGE
def encode(x, sr, K):
    x = trim(x); T, W, J = fit(x, sr, K); o = S.to(x, sr, 48000); y = dry(T, W); h = S.hiss(o, y, len(T), 865 if K == 1 else HIGH, LOWEST); h = even(h) if LOWEST else h; c = np.sqrt(like_noise(o, len(T))); best = None
    for g in (0, .4, .6, .8, 1.):
        z = h.copy(); z[:, 0, 0] = np.round(z[:, 0, 0] * g * c); a = sum(Q.distance(o, dry(T, W, z)))
        if best is None or a < best[0]: best = a, z
    z = best[1]; B = bytearray()
    for u in range(len(T)):
        B.append(int(np.abs(P.HISS - z[u, 0, 0]).argmin()) << 4 | int(np.abs(S.NOISE - z[u, 0, 1]).argmin()))
        for k in range(K): B.append(int(W[u, k])); B += bytes(int(a) << 4 | int(b) for a, b in J[u, k].reshape(16, 2))
    return bytes(B)
def decode(B, K):
    p = np.frombuffer(B, np.uint8).reshape(-1, 1 + 17 * K); n = len(p); z = np.zeros((n, 1, 2), int); z[:, 0, 0] = P.HISS[p[:, 0] >> 4]; z[:, 0, 1] = S.NOISE[p[:, 0] & 15]; q = p[:, 1:].reshape(n, K, 17); return LI[np.stack([q[..., 1:] >> 4, q[..., 1:] & 15], 3).reshape(n, K, 32)], q[..., 0].astype(int), z
def heard(B, K, both=True, hiss=True): T, W, z = decode(B, K); return S.play(*voices(T, W, both), z if hiss else None)
def weight(f): return np.interp(f, [0, 100, 1000, 2000, 4000, 9000, 14000], [.3, .8, 1, 1.35, 1.55, 1.4, .4])
def noise(o, y, edge):
    """(share of y's streams that is not in the recording, share of the recording above edge that they leave out), both of the recording's weighted energy"""
    n = max(len(o), len(y)); o = np.r_[o, np.zeros(n - len(o))]; y = np.r_[y, np.zeros(n - len(y))]; k = np.arange(-n + 1, n); d = ss.correlate(y, o, "full", method="fft"); w = abs(k) < 200; y = np.roll(y, -k[w][d[w].argmax()]); f, _, A = ss.stft(o, 48000, nperseg=1024); _, _, B = ss.stft(y, 48000, nperseg=1024); g = weight(f)[:, None] ** 2; i = (f < edge)[:, None]; t = (np.abs(A) ** 2 * g).sum(); return float((np.abs(B - A * i) ** 2 * g).sum() / t), float((np.abs(A) ** 2 * ~i * g).sum() / t)
def choose(x, sr):
    """a second stream only where it brings more of the recording than noise (and does not leave the sound dull)"""
    o = S.to(trim(x), sr, 48000); D = {K: encode(x, sr, K) for K in (1, 2)}; c = {K: (lambda a: a[1] + 1.5 * a[0])(noise(o, heard(B, K, hiss=False), e)) + .1 * sum(Q.distance(o, heard(B, K))) for (K, B), e in zip(D.items(), (LOW, HIGH))}; K = 2 if c[1] - c[2] > .25 else 1; return K, D[K]
