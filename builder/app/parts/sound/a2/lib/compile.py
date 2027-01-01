# SPDX-License-Identifier: GPL-2.0-or-later
"""Turns an analysis into a hardware instrument: 32-step 8-bit waveforms, when to switch them, a loudness curve and pitch movement.
The model of the chip is used throughout: a step wave repeats harmonic k at 32m-k and 32m+k, weakened by sin(x)/x; that is computed, not assumed away."""
import numpy as np
N = 32; KM = 15; INTERP = False
def setup(n=32, interp=False, stack=1):
    """Other wave lengths and smoothing, for comparisons with hardware we do not have.  stack = voices locked half a step apart, which is possible on the frozen chip."""
    global N, KM, INTERP; N, KM, INTERP = n, n // 2 - 1, interp
def aw(f):
    """A weighting as a plain factor."""
    f2 = np.asarray(f, float) ** 2; return 1.2589 * 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
def lw(f):
    """Loudness weight: half of the A curve in dB.  The full curve would trade away the fundamental of bass notes for the weak copies far above it."""
    return np.sqrt(aw(f))
def images(K):
    """For every harmonic n = 1..K of the output: which stored harmonic makes it (0 = none) and how strongly."""
    n = np.arange(1, K + 1); r = n % N; k = np.where(r > N // 2, N - r, r); return np.where((k >= 1) & (k <= KM), k, 0), np.abs(np.sinc(n / N)) ** (2 if INTERP else 1)
def fit(A, f0, aware=True):
    """Best stored harmonics (1..15) for a target spectrum A[n]; aware = the copies above harmonic 16 are part of the result (least squares, weighted for loudness)."""
    K = len(A); k, s = images(K); h = np.zeros(KM); w = lw(np.arange(1, K + 1) * f0) ** 2
    for i in range(1, KM + 1):
        if i * f0 > 14500: continue
        t = A[i-1] if i <= K else 0.
        if not aware: h[i-1] = t; continue
        m = k == i
        if m.any(): u = t / abs(np.sinc(i / N)) ** (2 if INTERP else 1); h[i-1] = np.clip((w[m] * s[m] * A[m]).sum() / (w[m] * s[m] ** 2).sum(), .7 * u, 1.3 * u + .02 * A.max())
    return h
def cycle(h, ph):
    x = np.arange(N) / N; return sum(h[k-1] * np.sin(2 * np.pi * k * x + ph[k-1]) for k in range(1, KM + 1))
def phases(Hs, seed=1, n=400):
    """One set of phases for all stages of an instrument (no jump of phase when they change), chosen so that the waves have low peaks and use the 8 bits well."""
    r = np.random.default_rng(seed); k = np.arange(1, KM + 1); best = None; x = 2 * np.pi * np.outer(k, np.arange(N) / N)
    for i in range(n):
        p = np.zeros(KM) if i == 0 else np.pi * k * (k - 1) / KM if i == 1 else r.uniform(0, 2 * np.pi, KM); y = np.asarray(Hs) @ np.sin(x + p[:, None]); c = float(np.mean(np.abs(y).max(1) / (y.std(1) + 1e-12)))
        if best is None or c < best[0]: best = c, p
    return best[1]
def quantise(y): return np.round(y / np.abs(y).max() * 127).astype(int)
def loud(H, f0): n = np.arange(1, H.shape[-1] + 1); return np.sqrt(((H * lw(n * f0)) ** 2).sum(-1))
def segments(H, f0, w, n, uniform=False, cap=None):
    """Cuts T pictures in n stages so that the spectra inside a stage differ least (dynamic programming); returns the first picture of each and the error."""
    T = len(H); f = np.arange(1, H.shape[1] + 1) * f0; L = 20 * np.log10(H * aw(f) / (loud(H, f0)[:, None] + 1e-12) + 10 ** (-45 / 20)); q = np.minimum(H.shape[1], 40); L = L[:, :q]; ww = w / w.sum()
    c0 = np.r_[0, np.cumsum(ww)]; c1 = np.vstack([np.zeros(q), np.cumsum(L * ww[:, None], 0)]); c2 = np.r_[0, np.cumsum((L ** 2).sum(1) * ww)]
    def cost(a, b): m = c0[b] - c0[a] + 1e-15; return c2[b] - c2[a] - ((c1[b] - c1[a]) ** 2).sum(-1) / m
    if uniform: cut = [int(round(i * T / n)) for i in range(n)]; return cut, float(sum(cost(a, b) for a, b in zip(cut, cut[1:] + [T])) / q) ** .5
    D = np.array([cost(0, b) for b in range(1, T + 1)]); back = []
    M = np.array([[cost(a, b) if b > a else 1e18 for b in range(1, T + 1)] for a in range(T)])
    for _ in range(n - 1):
        E = np.full(T, 1e18); P = np.zeros(T, int)
        for b in range(1, T): v = D[:b] + M[1:b+1, b]; P[b] = int(np.argmin(v)) + 1; E[b] = v[P[b] - 1]
        D = E; back.append(P)
    cut = []; b = T - 1
    for P in reversed(back): a = P[b]; cut.append(int(a)); b = a - 1
    return [0] + cut[::-1], float(max(D[-1], 0) / q) ** .5
def stage_plan(an, stages, T, uniform=False, gain=.12):
    """Pictures at which the waveform changes.  'adaptive' adds stages while each one removes at least `gain` of the remaining error, up to 8."""
    H = an["H"][:T]; w = np.maximum(loud(H, an["f0"]), 1e-6) ** .6; w[:4] *= 1.5
    if an["vibrato"]["depth"] > 5 and T > 40:                                  # vibrato makes every harmonic flicker; the stages should follow the slow change, not the flicker
        q = max(3, int(round(60 / max(3.5, an["vibrato"]["rate"])))); G = np.sqrt(np.apply_along_axis(lambda x: np.convolve(np.pad(x, (q // 2, q - 1 - q // 2), "edge"), np.ones(q) / q, "valid"), 0, H ** 2)); m = np.clip((np.arange(T) - 6) / 8, 0, 1)[:, None]; H = H * (1 - m) + G * m
    if stages != "adaptive": return segments(H, an["f0"], w, min(stages, T), uniform)
    best = None
    for n in range(1, min(9, T)):
        c, r = segments(H, an["f0"], w, n)
        if best and r > (1 - gain) * best[1]: break
        best = c, r
    return best
def simplify(v, tol=1.0):
    """The loudness curve as the driver stores it: half-decibel values, and a new one only when it has moved by tol dB."""
    out = []; cur = None
    for i, x in enumerate(v):
        d = -99. if x < .004 else round(40 * np.log10(x)) / 2
        if cur is None or abs(d - cur) >= tol or i == len(v) - 1: cur = d
        out.append(0. if cur == -99. else round(float(10 ** (cur / 20)), 4))
    return out
def size(I):
    """Bytes in the ROM: 32 per waveform; 5 per step of the driver's macro table (length, loudness, waveform, vibrato, next); 4 per key zone and layer."""
    n = 0; m = 0
    for L in [None] + I.get("layers", []):
        for z in I["zones"]:
            v = (L or {}).get("volume") or z["volume"]; w = [(0, 0)] if (L or {}).get("noise") else (L or {}).get("wave") or z["wave"]; ch = {0} | {i for i in range(1, len(v)) if v[i] != v[i-1]} | {a for a, _ in w if a < len(v)}
            if L is None or L.get("volume") and z is I["zones"][0]: m += len(ch); n += 4
    return dict(waves=len(I["waves"]), wave_bytes=32 * len(I["waves"]), steps=m, bytes=32 * len(I["waves"]) + 5 * m + n, voices=1 + len(I.get("layers", [])))
SUSTAINED = ("strings", "brass", "wind", "pad", "organ", "lead")
def build(name, ans, stages="adaptive", family="", aware=True, uniform=False, seconds=1.6, release=.1, one_zone=False, **kw):
    """ans: {midi pitch: analysis}.  Each analysed note is a key zone with its own waves; phases are common to all."""
    sus = family in SUSTAINED; keys = sorted(ans); zones = []; Hs = []; info = []
    if one_zone: keys = [keys[len(keys) // 2]]
    for i, k in enumerate(keys):
        an = ans[k]; T = min(len(an["H"]), int((1.0 if sus else seconds * (1 if k > 48 else 1.4)) * 60.1)); cut, err = stage_plan(an, stages, T, uniform); L = loud(an["H"], an["f0"]) ; hs = []
        for a, b in zip(cut, cut[1:] + [T]):
            w = L[a:b] + 1e-9; A = np.sqrt((an["H"][a:b] ** 2 * w[:, None]).sum(0) / w.sum()); hs.append(fit(A / A.max(), an["f0"], aware))
        T2 = min(len(an["H"]), 178); g = L[:T2] / L[:T2].max(); r = np.asarray(an["gain"][:T2]); g[:3] = np.minimum(g[:3], r[:3] / r[:max(4, int(np.argmax(r)) + 1)].max() * g[:max(4, int(np.argmax(r)) + 1)].max() if sus else 9)   # the analysis window smears a soft start
        if not sus: p = int(np.argmax(g[:8])); g[:p] = np.minimum(g[:p] * 1.0, g[p]) if p > 1 else g[p]
        zones.append(dict(root=round(float(69 + 12 * np.log2(an["f0"] / 440)), 3), key=k, lo=0 if i == 0 else (keys[i-1] + k) // 2 + 1, hi=127 if i == len(keys) - 1 else (k + keys[i+1]) // 2, cut=cut, error=round(err, 2), gain=g, n=len(hs))); Hs += hs
    ph = phases(Hs) if len(Hs) else None; waves = []; j = 0; n = np.arange(1, 200)
    for z, k in zip(zones, keys):
        f0 = ans[k]["f0"]; q = []; w0 = len(waves)
        for h in Hs[j:j + z["n"]]:
            y = quantise(cycle(h, ph)); waves.append(y.tolist()); c = np.abs(np.fft.rfft(y / 128)) * 2 / N; m = np.arange(1, int(15000 / f0) + 1); a, s = images(len(m)); q.append(float(np.sqrt(((np.r_[0, c[1:KM + 1]][a] * s * lw(m * f0)) ** 2).sum())))
        j += z.pop("n"); z["wave"] = [[int(c_), w0 + i] for i, c_ in enumerate(z["cut"])]; z["level"] = q; g = z.pop("gain"); T = len(g); s_ = np.searchsorted(z["cut"], np.arange(T), "right") - 1
        z["volume"] = [round(float(g[u] / q[s_[u]] * max(q)), 4) for u in range(T)]; del z["cut"]
        if sus: t = min(T - 1, 55); e = float(np.median(z["volume"][max(0, t - 12):t])); z["volume"] = z["volume"][:t] + [round(e, 4)]; z["loop"] = t
        m_ = max(z["volume"]); z["volume"] = [round(v / m_, 4) for v in z["volume"]]
    for z in zones: z["volume"] = simplify(z["volume"])
    lv = float(np.median([max(z["level"]) for z in zones]))
    for z in zones: z["trim"] = round(min(1.6, lv / max(z["level"])), 3)                                       # equally loud over the keyboard for the same setting
    k = keys[len(keys) // 2]; v = ans[k]["vibrato"]; dep = v["depth"] if sus and v["depth"] > 5 else 0
    return dict(format="n8wave-instrument", version=1, name=name, category=family, waves=waves, zones=zones, vibrato=dict(delay=.3, depth=round(dep, 1), rate=round(v["rate"], 2), ramp=.25), release=release, noise=round(ans[k]["noise"], 3), layers=[], **kw)
def calm(I, step=.5, sustain_from=12):
    """Loudness curves without flutter.  Every change of the volume register is a tiny jump in the sound; curves copied from recordings wobble and made dozens of needless ones (heard as crackle).
    Decays only ever fall, along a smooth line; held notes glide to one level and stay there."""
    def curve(v, held):
        d = np.array([-60. if x < .001 else max(-60., 20 * np.log10(x)) for x in v]); n = len(d); p = int(np.argmax(d[:min(n, 30)] >= d[:min(n, 30)].max() - (1.5 if held else .01)))
        if held:
            e = float(np.median(d[max(p, n - sustain_from):])); m = min(n, p + 24); o = d.copy(); o[p:] = e; pk = d[p:m].max() if m > p else e; t = np.arange(n - p); o[p:] = e + (pk - e) * .5 ** (t / 6.) if pk - e > 1 else e; o[:p] = np.minimum(d[:p], o[p])
        else:
            o = d.copy(); end = int(np.argmax(d <= -48)) if (d <= -48).any() else n; end = max(end, p + 1); y = d[p:end]; k = len(y)
            if k > 6:
                s = np.minimum.accumulate(y); q = np.arange(k); kn = np.unique(np.r_[0, np.round(np.geomspace(1, k - 1, min(7, k // 3 + 1))).astype(int)]); z = np.array([s[max(0, a - a // 5):a + a // 5 + 1].mean() for a in kn]); z = np.minimum.accumulate(z); s = np.interp(q, kn, z); o[p:end] = s
        r = []; cur = None
        for i, x in enumerate(o):
            if cur is None or abs(x - cur) >= step or i == n - 1 and not held: cur = round(x / step) * step
            r.append(0. if cur <= -48 else round(float(10 ** (cur / 20)), 4))
        return r
    import copy; J = copy.deepcopy(I)
    for z in J["zones"]: z["volume"] = curve(z["volume"], z.get("loop") is not None)
    for L in J["layers"]:
        if L.get("volume") and not L.get("noise") and len(L["volume"]) > 8: L["volume"] = curve(L["volume"], False)
    return J
