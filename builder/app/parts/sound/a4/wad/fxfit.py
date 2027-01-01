# SPDX-License-Identifier: GPL-2.0-or-later
"""Rebuilds short recorded sounds with two voices of the engine: one plays a waveform, the other noise.
fit(sounds, K=..) -> per sound [(wave index, [(volume, pitch)...]), (None, [...])], the waveforms, and how far the result is from the recording.

Every picture (1/60 s) the recording's spectrum in 30 bands is compared with what the engine can play: noise at 40 speeds, and every waveform of a small codebook at 60 pitches; the two loudnesses follow from least squares.
A path through the pictures (Viterbi) keeps the pitch of the waveform steady unless the recording really moves."""
import numpy as np
SR = 11025; FPS = 60.0988; NF = 1024; SEMI = 2 ** (1 / 12); CLK = 50e6 / 256; UNIT = CLK / 2 ** 22              # Hz for one step of the pitch register
def bands(n=30, lo=70, hi=5300):
    f = np.fft.rfftfreq(NF, 1 / SR); e = np.geomspace(lo, hi, n); w = np.zeros((n, len(f)))
    for i in range(n): a, b = e[max(0, i - 1)], e[min(n - 1, i + 1)]; a = min(a, e[i] - 25); b = max(b, e[i] + 25); w[i] = np.clip(np.minimum((f - a) / (e[i] - a), (b - f) / (b - e[i])), 0, 1)
    w[0] += (f < lo) * (f > 35); w[-1, f > e[-1]] = 1; return w, e, f
W, E, F = bands(); WIN = np.hanning(513)[:512]; HOP = SR / FPS
def spectra(x):
    n = max(1, int(np.ceil(len(x) / HOP))); y = np.concatenate([np.zeros(256), x, np.zeros(1024)]); k = [int(round((u + .5) * HOP)) for u in range(n)]; return np.stack([y[i:i + 512] for i in k])
def power(fr): return (np.abs(np.fft.rfft(fr * WIN, NF)) ** 2) @ W.T
def noise_atoms(incs):
    """Band power of the engine's noise (one bit, clocked at 32 steps a period) at full volume: a held random bit has the spectrum sinc^2."""
    r = []
    for i in incs: c = i * UNIT * 32; s = sum(np.sinc(np.abs(F + k * SR) / c) ** 2 / c for k in (-1, 0, 1)); r.append(W @ s)
    return np.array(r) * 127.5 ** 2 * (WIN ** 2).sum() * SR
def wave_atoms(waves, incs):
    """Band power of waveforms (32 steps, held) at full volume, for every pitch: [wave, pitch, band]"""
    A = np.zeros((len(waves), len(incs), len(E))); D = np.fft.fft(np.asarray(waves, float), axis=1) / 32; lob = np.abs(np.fft.rfft(WIN, 1 << 15)) ** 2                                # the window's own shape
    for j, i in enumerate(incs):
        f0 = i * UNIT; h = np.arange(1, min(96, int(6500 / f0)) + 1)
        P = 2 * np.abs(D[:, h % 32]) ** 2 * np.sinc(h / 32) ** 2 / 2; d = np.abs(F[None] - h[:, None] * f0); L = np.interp(d / SR * (1 << 15), np.arange(len(lob)), lob) * (d < 90); A[:, j] = P @ (L @ W.T)
    return A
NOISE = np.unique(np.round(np.geomspace(150, 6500, 44) / UNIT / 32 * 3).astype(int)); PITCH = np.round(np.geomspace(50, 1600, 61) / UNIT).astype(int)
def pitch_track(fr, w):
    """(f0, how periodic 0..1) for every picture"""
    r = []
    for x in fr:
        x = (x - x.mean()) * WIN; a = np.fft.irfft(np.abs(np.fft.rfft(x, 2048)) ** 2)[:512]; b = np.fft.irfft(np.abs(np.fft.rfft(WIN, 2048)) ** 2)[:512]; c = a / (a[0] + 1e-9) / (b / b[0] + .02); lo, hi = SR // 900, SR // 60; k = lo + int(np.argmax(c[lo:hi] - np.arange(lo, hi) * .0006)); r.append((SR / k, float(np.clip(c[k], 0, 1))))
    return r
def harmonic_shapes(sounds):
    """Harmonic amplitudes of every periodic picture, with weight"""
    S = []; H = []
    for x in sounds:
        fr = spectra(x); p = (fr ** 2).sum(1); m = p.max() + 1e-9
        for f, (f0, r), q in zip(fr, pitch_track(fr, W), p):
            if r < .45 or q < m * 3e-3: continue
            a = np.abs(np.fft.rfft(f * WIN, NF)); h = np.arange(1, 16); k = h * f0 / SR * NF; v = np.interp(k, np.arange(len(a)), a) * (h * f0 < 5400); S.append(v / (np.sqrt((v ** 2).sum()) + 1e-9)); H.append((q / m) ** .4 * r)
    return np.array(S), np.array(H)
def shape_to_wave(a, seed=1):
    """Harmonic amplitudes -> 32 steps with a low crest: the phases are searched"""
    r = np.random.default_rng(seed); t = np.arange(32) / 32; best = None; h = np.arange(1, 16)
    a = a[:15] / np.sinc(h / 32)
    for k in range(400):
        p = r.uniform(0, 2 * np.pi, 15) if k else np.pi * h * (h - 1) / 15; y = (a[:, None] * np.cos(2 * np.pi * h[:, None] * t + p[:, None])).sum(0); c = np.abs(y).max() / y.std()
        if best is None or c < best[0]: best = (c, y)
    y = best[1]; return np.clip(np.round(y / np.abs(y).max() * 127), -127, 127).astype(int)
def codebook(S, w, K, it=40):
    """K shapes that stand for all (weighted k-means on compressed amplitudes)"""
    r = np.random.default_rng(3); X = S ** .6; C = [X[np.argmax(w)]]
    for _ in range(K - 1): d = np.min([((X - c) ** 2).sum(1) for c in C], 0); C.append(X[np.argmax(d * w)])
    C = np.array(C)
    for _ in range(it): l = np.argmin(((X[:, None] - C[None]) ** 2).sum(2), 1); C = np.array([(X[l == k] * w[l == k, None]).sum(0) / (w[l == k].sum() + 1e-9) if (l == k).any() else C[k] for k in range(K)])
    return C ** (1 / .6)
def loss(t, m): return ((np.maximum(t, 1e-9) ** .15 - np.maximum(m, 1e-9) ** .15) ** 2).sum(-1)
def fit(x, A, B, ref, switch=False, every=1):
    """One sound: A wave atoms, B noise atoms (both at volume 63).  switch: the waveform may change from picture to picture.  -> pictures of (wave, volume, pitch), (volume, pitch) and the error"""
    fr = spectra(x); T = power(fr); per = pitch_track(fr, W); K, Q, _ = A.shape; n = len(T); floor = ref * 1e-4; vol = np.arange(64) / 63.
    cand = []
    for u in range(n):
        t = T[u]; w = 1 / (t + t.max() * 3e-3 + floor) ** 1.7; a = A.reshape(-1, A.shape[2]); aa = (a * a) @ w; at = (a * t) @ w; bb = (B * B) @ w; bt = (B * t) @ w; ab = (a * w) @ B.T
        det = aa[:, None] * bb[None] - ab ** 2 + 1e-30; ga = np.clip((at[:, None] * bb[None] - bt[None] * ab) / det, 0, 1); gb = np.clip((bt[None] - ga * ab) / bb[None], 0, 1); ga = np.clip((at[:, None] - gb * ab) / aa[:, None], 0, 1)
        e = -2 * (ga * at[:, None] + gb * bt[None]) + ga ** 2 * aa[:, None] + gb ** 2 * bb[None] + 2 * ga * gb * ab + (t * t * w).sum()
        f0, r = per[u]; share = ga * a.sum(1)[:, None] / (ga * a.sum(1)[:, None] + gb * B.sum(1)[None] + 1e-9); want = np.clip((r - .25) / .6, 0, 1); off = np.abs(12 * np.log2(PITCH * UNIT / f0))
        e = e / len(t) + .35 * (share - want) ** 2 + .3 * want * np.minimum(np.tile(np.repeat(off, 1), K)[:, None], 6) / 6 * share
        j = e.argmin(1); i = np.arange(len(a)); cand.append((e[i, j].reshape(K, Q), j.reshape(K, Q), ga[i, j].reshape(K, Q), gb[i, j].reshape(K, Q)))
    best = None; step = np.minimum(np.abs(np.arange(Q)[:, None] - np.arange(Q)[None]), 8) * .02
    for ks in ([range(K)] if switch else [[k] for k in range(K)]):
        C = np.stack([np.concatenate([c[0][k] for k in ks]) for c in cand]); m = len(ks); loud = np.array([(t.sum() / (T.sum(1).max() + 1e-9)) ** .3 for t in T]); C = C * loud[:, None]; tr = np.tile(step, (m, m)) + .03 * np.repeat(np.repeat(1 - np.eye(m), Q, 0), Q, 1); D = C[0]; back = []
        for u in range(1, n): g = D[None] + tr; b = g.argmin(1); back.append(b); D = g[np.arange(m * Q), b] + C[u]
        s = int(D.argmin()); tot = D[s]; path = [s]
        for b in back[::-1]: s = int(b[s]); path.append(s)
        path = path[::-1]
        if best is None or tot < best[0]: best = (tot, [(ks[p // Q], p % Q) for p in path])
    wv, nz = [], []; M = np.zeros_like(T)
    for u, (k, q) in enumerate(best[1]):
        _, j, ga, gb = cand[u]; v = int(round(63 * np.sqrt(ga[k, q]))); z = int(round(63 * np.sqrt(gb[k, q]))); jn = int(j[k, q])
        if T[u].sum() < T.sum(1).max() * 1e-4: v = z = 0
        wv.append((k, v, int(PITCH[q]))); nz.append((z, int(NOISE[jn]))); M[u] = A[k, q] * (v / 63) ** 2 + B[jn] * (z / 63) ** 2
    t = 10 * np.log10(T + ref * 1e-4); m = 10 * np.log10(M + ref * 1e-4); ww = (T.sum(1) / T.sum(1).max()) ** .3; return wv, nz, float((np.abs(t - m).mean(1) * ww).sum() / ww.sum())
def play(wv, nz, waves):
    """The rebuilt sound through the project's exact model of the engine, 48 kHz"""
    import sys, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "renderer")]; import cores as c, post
    r = np.zeros((len(wv) + 6, 2, c.NF), np.int64)
    for u, ((k, v, p), (z, q)) in enumerate(zip(wv, nz)): r[u, 0, :4] = p, v << 2, k, k; r[u, 1, :4] = q, z << 2, 15, 15
    n = int(len(r) / c.FPS * c.GRID) + 8; w = [list(map(int, x)) for x in waves] + [[0] * 32] * max(0, 16 - len(waves)); g, _, _ = c.synth(r, 1 / c.FPS, 256, 1, np.array(w, np.int64), 5, False, 4, n, -1, 0); return post.console(post.to48(g * 16 / 32768))
