# SPDX-License-Identifier: GPL-2.0-or-later
"""Second attempt at the drums (verdict: half of the first new ones were no better than the old).  Not the same fit once more but ways that differ in kind, all from the same CC0 recording:
 whole   the recording itself through four voices, 128 values of 8 bits a picture (7,692 a second), the console's noise for what lies above
 sample  the console's own sample channel (one bit, 33,144 steps a second), which no kit of ours has used so far; no voice of the cartridge; the console's noise for the top
 layers  sample channel for stroke and middle, two sine voices for the body, console noise for the top
 cymbals: shimmer (four voices with tables of upper overtones as strong as the recording there, one table renewed in every picture), layers (sample channel for the stroke, then shimmer)
python3 a5/drums/ways.py OUT.pkl [KEYS]"""
import sys, pickle; from fit import *; from numba import njit; import drums as DK
CLK = 1789773 / 54                                                       # steps of the sample channel in a second (rate 15)
@njit(cache=True)
def _beam(y, a1, a2, b1, b2, W, start):
    """1 bit a step so that the weighted error stays small: a beam of W paths.  y in steps of the channel's own level (0..127); error filter (1 + b1 z + b2 z2) / (1 + a1 z + a2 z2)"""
    n = len(y); L = np.full(W, start); C = np.full(W, 1e30); C[0] = 0; e1 = np.zeros(W); e2 = np.zeros(W); f1 = np.zeros(W); f2 = np.zeros(W); bk = np.zeros((n, W), np.int32)
    for i in range(n):
        c = np.empty(2 * W); lv = np.empty(2 * W); E = np.empty(2 * W); G = np.empty(2 * W)
        for w in range(W):
            for b in (0, 1):
                l = L[w] + (2 if b else -2)
                if l < 0 or l > 127: l = L[w]
                e = y[i] - l; g = e + b1 * e1[w] + b2 * e2[w] - a1 * f1[w] - a2 * f2[w]; k = 2 * w + b; c[k] = C[w] + g * g; lv[k] = l; E[k] = e; G[k] = g
        o = np.argsort(c)[:W]; nL = lv[o]; ne2 = e1[o // 2]; ne1 = E[o]; nf2 = f1[o // 2]; nf1 = G[o]; L = nL; e1 = ne1; e2 = ne2; f1 = nf1; f2 = nf2; C = c[o] - c[o[0]]; bk[i] = o
    r = np.zeros(n, np.uint8); w = 0
    for i in range(n - 1, -1, -1): r[i] = bk[i, w] & 1; w = bk[i, w] >> 1
    return r
PER = 0.00429                                                                      # one unit of the channel's level in the mixer's unit, near the middle of its range
def dmc(x, sec, lowcut=0, W=48):
    """the first `sec` seconds of x as bytes of the sample channel (whole blocks of 16 and one)"""
    n = int(sec * 48000); y = np.r_[x, np.zeros(48000)][:n].copy(); f = min(n, 960); y[-f:] *= np.linspace(1, 0, f)
    if lowcut: y = ss.sosfilt(ss.butter(2, lowcut, "hp", fs=48000, output="sos"), y)
    q = ss.resample_poly(y, 16572, 24000) / PER; m = ((len(q) + 127) // 128) * 128 + 8; q = np.r_[q, np.zeros(m)][:m]
    b, a = ss.butter(1, 6500, fs=CLK); best = None                                 # the error may lie above 6.5 kHz
    g = min(1., 60 / max(1, np.abs(q).max())); return _beam(64 + q * g, a[1], 0., b[1] / b[0], 0., W, 64.), g
def con(bits, ap, n):
    """console: sample channel from the first picture, noise as in ap"""
    r = np.zeros((n, 15), np.int64); r[:, 8] = 100; r[:, 13] = -1; r[:len(ap), 10] = ap[:, 0]; r[:len(ap), 12] = ap[:, 1]; S_ = np.asarray(bits, np.uint8) if bits is not None else np.zeros(8, np.uint8)
    if bits is not None: r[0, 13:15] = 0, 15
    lead = np.tile([1, 0], 24).astype(np.uint8); S1 = np.r_[np.ones(12, np.uint8), S_]                         # the channel's level begins at 40 in this model; the driver sets 64 at the start ($4011)
    y = post.to48(c.apu(r, S1 if bits is not None else S_, np.array([0, len(S1) if bits is not None else 0]), int(n / c.FPS * c.GRID) + 8, 0))[:int(n * H)]
    if bits is not None: y[:18] = y[18]
    return y - y[-1]
def join(P, T, bits, ap, n): x = chip(P, T) if P is not None else np.zeros(int(n * H)); y = con(bits, ap, n); m = min(len(x), len(y)); return x[:m] + y[:m]
def length(x, q=.008): e = np.array([np.sqrt((x[int(i * H):int((i + 1) * H)] ** 2).mean()) for i in range(int(len(x) / H))]); return int(np.nonzero(e > q * e.max())[0].max()) + 2
def fine4(x, n, K=4):
    T, V = begin(x, n, K); P = np.zeros((n, K, 4), np.int64); Q_ = [SINE]
    for u in range(n):
        for k in range(K): P[u, k] = S.ONCE, V[u, k], len(Q_), k * (1 << 17) // K; Q_.append(T[u, k])
    return P, Q_
F0 = (613., 752., 911., 1097.)
def shimmer(x, n, F=F0, lo=1500, seed=5, every=None):
    """no noise generator and no loop: overtones at places without a common measure, as strong as the recording is there at that moment, one table new in every picture"""
    g = np.random.default_rng(seed); J = len(F); D_ = 1 / sum(1 / f for f in F); P = np.zeros((n, J, 4), np.int64); T = [SINE]; z = np.r_[x, np.zeros(9600)]; f = np.fft.rfftfreq(4096, 1 / 48000); win = np.hanning(1600); un = (win ** 2).sum() * 48000 / 2; H_ = 2 * np.pi * np.outer(np.arange(1, 16), np.arange(32) + .5) / 32; cur = [None] * J
    e = np.array([np.sqrt((ss.sosfilt(ss.butter(2, lo, "hp", fs=48000, output="sos"), z)[int(u * H):int((u + 1) * H)] ** 2).mean()) for u in range(n)]); amp0 = np.zeros((J, 1)); A = np.zeros((n, J))
    for u in range(n):
        for j in range(J):
            if u == 0 or u % J == j:
                a = int(max(0, u * H - 100)); s = z[a:a + 1600]; p = np.convolve(np.abs(np.fft.rfft(s * win if u else s * np.hanning(3200)[1600:], 4096)) ** 2 / un, np.ones(9) / 9, "same"); h = np.arange(1, 16); nu = h * F[j]; q = np.sqrt(2 * np.interp(nu, f, p) * D_) * (nu > lo) / np.sinc(h / 32)
                w = min((q @ np.sin(H_ + g.uniform(0, 6.283, (15, 1))) for _ in range(60)), key=lambda w: np.abs(w).max()); r = np.abs(w).max() + 1e-12; T.append(np.round(w / r * 127).astype(int)); cur[j] = len(T) - 1, r / max(e[u], 1e-9)
            P[u, j] = round(F[j] * (1 + .004 * g.uniform(-1, 1)) / UNIT), min(63, round(cur[j][1] * e[u] / FULL * 64)), cur[j][0], -1
    return P, T
CY = (42, 44, 46, 49, 51, 53)
def loud(d, c_): return kits.ld(d) - kits.ld(c_)
def job2(k):
    """every way fitted again to a louder or softer recording until it is as loud as the original"""
    c_ = post.console(pickle.load(open("drums/single.pkl", "rb"))[k][0]); O = {}; I = {}; g = {}; A = [a for a in (("whole", "sample", "layers") if k not in CY else ("shimmer", "layers"))]
    for a in A:
        v = 1.
        for _ in range(4):
            _, o, i, _ = fit_one(k, v, a); d = loud(o[a], c_)
            if a not in O or abs(d) < abs(g[a]): O[a] = o[a]; I[a] = i[a]; g[a] = d
            if abs(d) < .4: break
            v *= 10 ** (-np.clip(d, -6, 6) / 20)
    o = dict(x=o["x"], now=o["now"], last=o["last"], **O); r = {a: (dist(c_, y), round(float(loud(y, c_)), 1), round(float(np.abs(y).max() / FULL), 1)) for a, y in o.items() if a != "x"}; return k, o, I, r
def fit_one(k, gain, way):
    X = pickle.load(open("drums/single.pkl", "rb")); x, now, last = X[k]; x = x * gain; n = length(x, .006); c_ = post.console(x); o = dict(x=c_, now=now, last=last); info = {}
    if k not in CY:
        if way == "whole": m = n; P, T = fine4(x, m); y = join(P, T, None, np.zeros((1, 2), int), n); _, ap = hiss(x, y, n, 3600, ("apu",)); o["whole"] = post.console(join(P, T, None, ap, n)); info["whole"] = dict(bytes=int(m * 132 + 2 * n), voices=4, pictures=m)
        L = {36: .26, 38: .24, 40: .24, 37: .10, 45: .42, 47: .38, 50: .34}[k]
        if way == "sample": b, g = dmc(x, L); y = join(None, None, b, np.zeros((1, 2), int), n); _, ap = hiss(x, y, n, 4500, ("apu",)); o["sample"] = post.console(join(None, None, b, ap, n)); info["sample"] = dict(bytes=len(b) // 8 + 2 * n, voices=0, gain=round(g, 2))
        if way == "layers":
            band = {36: (35, 160), 45: (45, 140), 47: (60, 180), 50: (70, 240), 38: (120, 260), 40: (120, 260), 37: (300, 700)}[k]; tl, ph = tail(x, 0, n, *band); tl[-1, 1] = 0; P, T = voices(dict(n=n, tail=tl, phase=ph)); P = P[:, :2]; body = chip(P, T); rest = np.r_[x, np.zeros(int(n * H))][:len(body)] - body; b, g = dmc(rest, L * .6, 60); y = join(P, T, b, np.zeros((1, 2), int), n); _, ap = hiss(x, y, n, 4500, ("apu",)); o["layers"] = post.console(join(P, T, b, ap, n)); info["layers"] = dict(bytes=len(b) // 8 + 2 * n + 3 * n, voices=2, gain=round(g, 2))
    else:
        if way == "shimmer": P, T = shimmer(x, n); o["shimmer"] = post.console(join(P, T, None, np.zeros((1, 2), int), n)); info["shimmer"] = dict(bytes=33 * n + 4 * n, voices=4)
        else: b, g = dmc(x * 1.0, .06 if k in (42, 44) else .12, 500); y = join(None, None, b, np.zeros((1, 2), int), n); Q_, T = shimmer(x, n); q = np.ones(n); q[:3] = .5; Q_[:, :, 1] = np.round(Q_[:, :, 1] * q[:, None]); o["layers"] = post.console(join(Q_, T, b, np.zeros((1, 2), int), n)); info["layers"] = dict(bytes=len(b) // 8 + 37 * n, voices=4)
    return k, o, info, 0
if __name__ == "__main__":
    M.templates(); A = {}
    with Pool(4) as p:
        for k, o, i, r in p.imap_unordered(job2, [int(v) for v in sys.argv[2:]] or list(PLAN), 1): A[k] = o, i, r; print(k, source.DRUM[k][0]); [print("   ", a.ljust(9), v, i.get(a, "")) for a, v in r.items()]; sys.stdout.flush()
    pickle.dump(A, open(sys.argv[1], "wb"))
