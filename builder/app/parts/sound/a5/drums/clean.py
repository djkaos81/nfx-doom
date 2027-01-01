# SPDX-License-Identifier: GPL-2.0-or-later
"""The three ways that were kept (whole recording, sample channel, sample channel and voices), cleaned.  What was dirty in the first form of them (measured, see README there):
 sample channel   hiss above 4 kHz in the tails, up to 38 dB above the recording: a one-bit channel cannot be quiet.  Now it stops early and its error is pushed further up
 all              the first hundredth of a second between 1 and 4 kHz 5 to 16 dB too soft (dull); the console's noise changed its speed in the middle of a tail and jumped up and down
 recording        room, buzzing wires and hiss that go on long after the stroke; peaks that the voices had to cut off
 cymbals          every new table began with other phases and pitches moved at random: a flutter
python3 a5/drums/clean.py OUT.pkl [KEYS]"""
import sys, pickle; from ways import *; from ways import _beam
EDGE = [160, 420, 1000, 4000]                                              # five bands
T60 = {36: (.50, .26, .12, .09, .06), 38: (.32, .32, .26, .30, .28), 40: (.32, .32, .26, .30, .28), 37: (.12, .16, .12, .13, .10), 45: (.95, .75, .25, .13, .08), 47: (.85, .70, .22, .12, .08), 50: (.75, .65, .20, .12, .08), 42: (.1, .1, .15, .22, .22), 44: (.1, .1, .15, .22, .22), 46: (.1, .1, .5, 1.1, 1.1), 49: (.1, .1, 1.2, 2.2, 2.2), 51: (.1, .1, .8, 1.6, 1.6), 53: (.1, .1, 1.2, 1.6, 1.6)}
def split(x):
    L = [np.zeros(len(x))] + [ss.sosfiltfilt(ss.butter(2, e, fs=48000, output="sos"), x) for e in EDGE] + [x]; return [b - a for a, b in zip(L, L[1:])]
@njit(cache=True)
def _fall(e, d, p):
    t = e.copy()
    for i in range(p + 1, len(e)): t[i] = min(e[i], t[i - 1] * d)
    return t
def tidy(k, x):
    """every band only falls after its peak, and at least as fast as T60 says: what the stroke did not make goes away"""
    y = np.zeros(len(x))
    for b, T, tc in zip(split(x), T60[k], (25, 40, 70, 90, 90)):
        e = np.sqrt(ss.sosfiltfilt(ss.butter(1, tc, fs=48000, output="sos"), np.r_[b, np.zeros(4800)] ** 2)[:len(b)].clip(1e-14)); p = int(e[:4800].argmax()); y += b * _fall(e, 10 ** (-3 / T / 48000), p) / e
    return y
def limit(x, cap):
    a = np.abs(x); from scipy.ndimage import maximum_filter1d as mx; g = np.minimum(1, cap / np.maximum(mx(a, 97), 1e-9)); w = np.hanning(99)[1:-1]; g = np.convolve(np.r_[np.full(48, g[0]), g, np.full(48, 1.)], w / w.sum(), "valid"); return x * g
def trim(x): f = min(960, len(x)); x = x.copy(); x[-f:] *= .5 + .5 * np.cos(np.linspace(0, np.pi, f)); return x
def top(x, y, n, low, first=None, floor=1.):
    """the console's noise for what is missing above `low`: one speed for the first picture and one for all others, and it only falls after its peak"""
    _, C_ = templates(); T = power(x, n); M_ = power(y, n); mid = np.sqrt(B[1:] * B[:-1]); ap = np.zeros((n, 2), int); D = np.maximum(T - M_, 0)
    for a, b, lo in ((0, 1, first or low), (1, n, low)):
        w = np.clip((mid / lo - .8) / .4, 0, 1); s = D[a:b].sum(0) * w; best = None
        for j in range(12):
            c_ = C_[j] * w; g = (s * w).sum() / ((c_ * w).sum() + 1e-30); er = (np.abs(np.log10((s + s.max() * .01 + 1e-20) / (c_ * g + s.max() * .01 + 1e-20))) * w).sum()
            if best is None or er < best[0]: best = er, j
        j = best[1]; v = np.sqrt((D[a:b] * w).sum(1) / ((C_[j] * w).sum() + 1e-30)); ap[a:b, 0] = j; ap[a:b, 1] = np.clip(np.floor(v + .45), 0, 15)
    p = int(ap[:4, 1].argmax()); ap[p:, 1] = np.minimum.accumulate(ap[p:, 1]); ap[1:][ap[1:, 1] < floor, 1] = 0; return ap
WEIGHT = (2, 10000)                                                          # order and corner of what the error is judged by
def dmc2(x, sec, lowcut=0, W=64):
    n = int(sec * 48000); y = np.r_[x, np.zeros(48000)][:n].copy(); f = int(n * .55); y[-f:] *= .5 + .5 * np.cos(np.linspace(0, np.pi, f))
    if lowcut: y = ss.sosfilt(ss.butter(2, lowcut, "hp", fs=48000, output="sos"), y)
    q = ss.resample_poly(y, 16572, 24000) / PER; m = ((len(q) + 127) // 128) * 128 + 8; q = np.r_[q, np.zeros(m)][:m]; b, a = ss.butter(*WEIGHT, fs=CLK); b = np.r_[b, 0][:3]; a = np.r_[a, 0][:3]
    g = min(1., 58 / max(1, np.abs(q).max())); return _beam(64 + q * g, a[1], a[2], b[1] / b[0], b[2] / b[0], W, 64.), g
LONG = {36: (.17, .085), 38: (.17, .11), 40: (.17, .11), 37: (.07, .055), 45: (.30, .10), 47: (.27, .10), 50: (.24, .10)}      # seconds of the sample channel: alone, with voices
BAND = {36: (35, 160), 45: (45, 140), 47: (60, 180), 50: (70, 240), 38: (120, 260), 40: (120, 260), 37: (300, 700)}
def body2(x, n, k, a=0):
    """two voices: a pictures as recorded values (0: none, so that the drum needs one waveform place only), then two sine voices that follow the skin; loudness in half steps, the voices may differ by one"""
    P = np.zeros((n, 2, 4), np.int64); P[:, :, 3] = -1; T = [SINE]
    if a:
        s, sv = begin(x, a, 2)
        for u in range(a):
            for j in (0, 1): P[u, j] = S.ONCE, sv[u, j], len(T), j << 16; T.append(s[u, j])
    tl, ph = tail(x, a, n, *BAND[k]); y = np.abs(ss.hilbert(ss.sosfiltfilt(ss.butter(2, BAND[k], "bp", fs=48000, output="sos"), np.r_[x, np.zeros(9600)]))); q = np.array([y[int(u * H):int((u + 1) * H)].mean() for u in range(a, n)]) / FULL * 64; q = np.round(q); p = int(q[:4].argmax()); q[p:] = np.minimum.accumulate(q[p:]); q[-1] = 0
    P[a:, :, 0] = tl[:, :1]; P[a:, 0, 1] = np.minimum(63, (q + 1) // 2); P[a:, 1, 1] = np.minimum(63, q // 2); P[a, :, 3] = ph, (ph + (1 << 16)) & 0x3FFFFF; return P, T
def shimmer2(x, n, F=F0, lo=1500, seed=5, walk=.7, tables=2):
    """like shimmer, but the phases stay from table to table and the pitches stand still: tables change without a jump, loudness follows a line that only falls"""
    g = np.random.default_rng(seed); J = len(F); D_ = 1 / sum(1 / f for f in F); P = np.zeros((n, J, 4), np.int64); T = [SINE]; z = np.r_[x, np.zeros(9600)]; f = np.fft.rfftfreq(4096, 1 / 48000); win = np.hanning(2400); un = (win ** 2).sum() * 48000 / 2; h = np.arange(1, 16); X_ = 2 * np.pi * np.outer(h, np.arange(32) + .5) / 32; cur = [None] * tables
    hp = ss.sosfilt(ss.butter(2, lo, "hp", fs=48000, output="sos"), z); e = np.array([np.sqrt((hp[int(u * H):int((u + 1) * H)] ** 2).mean()) for u in range(n)]); p = int(e.argmax()); e[p:] = np.minimum.accumulate(e[p:]); e[p + 2:-1] = np.exp(np.convolve(np.log(np.maximum(e, 1e-9)), np.ones(3) / 3, "same"))[p + 2:-1]
    def amp(u, j): a = int(max(0, u * H - 100)); s = z[a:a + 2400]; q = np.convolve(np.abs(np.fft.rfft(s * win if u else s * np.hanning(4800)[2400:], 4096)) ** 2 / un, np.ones(13) / 13, "same"); nu = h * F[j]; return np.sqrt(2 * np.interp(nu, f, q) * D_) * (nu > lo) / np.sinc(h / 32)
    own = [j * tables // J for j in range(J)]; amp1 = lambda u, t: np.sqrt(np.mean([amp(u, j) ** 2 for j in range(J) if own[j] == t], 0)); PH = [min((g.uniform(0, 6.283, 15) for _ in range(400)), key=lambda q: np.abs(amp1(1, t) @ np.sin(X_ + q[:, None])).max()) for t in range(tables)]; step = 4 // tables
    for u in range(n):
        for t in range(tables):
            if u == 0 or u % 4 == t * step:                                    # the loudness is in the table, too: a cymbal needs only 1 to 5 of the 63 steps, and its tail went down in stairs of 2 to 6 dB and stopped dead
                PH[t] = PH[t] + g.uniform(-walk, walk, 15); w = amp1(u, t) @ np.sin(X_ + PH[t][:, None]); r = np.abs(w).max() + 1e-12; L = r / FULL * 64; V = int(np.clip(round(max(L, np.sqrt(L * 16))), 1, 63)); T.append(np.clip(np.round(w / r * 127 * min(1, L / V)), -127, 127).astype(int)); cur[t] = len(T) - 1, V, e[u]
        for j in range(J): i, V, e0 = cur[own[j]]; P[u, j] = round(F[j] / UNIT), min(63, round(V * e[u] / max(e0, 1e-9))), i, -1
    P[0, :, 3] = [(j * 0x9E377) & 0x3FFFFF for j in range(J)]
    return P, T
NF = lambda k: 1 if k in (38, 40) else 3
def sharp(x, g):
    """the stroke itself, 1 to 3.3 kHz in the first hundredth of a second, stronger by g: what the way loses there"""
    b = ss.sosfilt(ss.butter(2, (1000, 3300), "bp", fs=48000, output="sos"), x[:960]); w = np.r_[np.ones(480), .5 + .5 * np.cos(np.linspace(0, np.pi, 480))]; y = x.copy(); y[:960] += (g - 1) * (b * w)[:len(y)]; return y
def stroke(y): return 10 * np.log10((ss.sosfilt(ss.butter(3, (1000, 4000), "bp", fs=48000, output="sos"), y)[:480] ** 2).mean() + 1e-12)
def one2(k, x, way, **o):
    """one drum in one way from the cleaned recording x: sound, what it takes"""
    n = length(x, .004); z2 = np.zeros((1, 2), int)
    if way == "whole": x = limit(x, 3.4 * FULL); P, T = fine4(x, n); ap = top(x, join(P, T, None, z2, n), n, 3400, floor=NF(k)); return (P, T, None, ap, n), dict(bytes=int(n * 132 + n), voices=4, pictures=n)
    if way == "sample": b, g = dmc2(limit(x, 2.7 * FULL), LONG[k][0]); ap = top(x, join(None, None, b, z2, n), n, 5000, 2000, NF(k)); return (None, None, b, ap, n), dict(fixed=len(b) // 8, bytes=len(b) // 8 + n, voices=0, gain=round(g, 2))
    if way == "shared":                                                     # as layers, with the sample of another drum (the middle tom's for all toms, the snare's for the rim shot)
        x = limit(x, 3.4 * FULL); P, T = body2(x, n, k); b = o["bits"]; ap = top(x, join(P, T, b, z2, n), n, 5000, 2200, NF(k)); return (P, T, b, ap, n), dict(fixed=0, bytes=4 * n + 128 + n, voices=2)
    if way == "layers" and k not in CY: x = limit(x, 3.4 * FULL); P, T = body2(x, n, k); bd = chip(P, T); b, g = dmc2(np.r_[x, np.zeros(int(n * H))][:len(bd)] - bd, LONG[k][1], 60); ap = top(x, join(P, T, b, z2, n), n, 5000, 2200, NF(k)); return (P, T, b, ap, n), dict(fixed=len(b) // 8, bytes=len(b) // 8 + 4 * n + 128, voices=2, gain=round(g, 2), bits=b)
    if way == "layers": b, g = dmc2(limit(x, 2.7 * FULL), .06 if k in (42, 44) else .10, 200); P, T = shimmer2(x, n, **o); P[:3, :, 1] = np.round(P[:3, :, 1] * np.array([.4, .6, .85])[:, None]); return (P, T, b, z2, n), dict(fixed=len(b) // 8, bytes=len(b) // 8 + 32 * (n + 3) + 4 * n, voices=4)
    if way == "shimmer": P, T = shimmer2(x, n, **o); return (P, T, None, z2, n), dict(bytes=32 * (len(T) - 1) + n * len(P[0]), voices=len(P[0]))
def loud2(k, y, c0):
    """cymbals are compared above 1 kHz: the thud of the stick on the crash is no part of these ways and must not make the rest louder"""
    if k not in CY: return loud(y, c0)
    h = ss.butter(3, 1000, "hp", fs=48000, output="sos"); return loud(ss.sosfilt(h, y), ss.sosfilt(h, c0))
HAT = {k: dict(F=(837., 1153.), tables=1) for k in (42, 44, 46)}                    # a hi-hat takes two voices, a cymbal four; one table for all of them, because every waveform place is missing in the music
HAT.update({k: dict(tables=1) for k in (49, 51, 53)})
def job3(k):
    x0, now, last = pickle.load(open("drums/single.pkl", "rb"))[k]; c0 = post.console(x0); x = trim(tidy(k, x0)); x *= 10 ** ((kits.ld(c0) - kits.ld(post.console(x))) / 20); O = dict(x=c0, clean=post.console(x)); I = {}
    for a in (("whole", "sample", "layers") if k not in CY else ("shimmer", "layers")):
        v = g = 1.; bd = 99
        for _ in range(9):
            y, i = one2(k, sharp(x, g) * v if k not in CY else x * v, a, **HAT.get(k, {})); y = join(*y); y = post.console(y); d = loud2(k, y, c0); e = stroke(y) - stroke(O["clean"]) if k not in CY else 0; q = abs(d) + .3 * abs(e)
            if q < bd: O[a] = y; I[a] = dict(i, level=round(float(d), 1), stroke=round(float(e), 1), sharp=round(float(g), 2), v=float(v)); bd = q
            if abs(d) < .3 and abs(e) < 1: break
            v *= 10 ** (-np.clip(d, -5, 5) / 20); g = float(np.clip(g * 10 ** (-np.clip(e, -4, 4) / 20), 1, 3))
    return k, O, I
if __name__ == "__main__":
    M.templates(); A = {}
    with Pool(4) as p:
        for k, o, i in p.imap_unordered(job3, [int(v) for v in sys.argv[2:]] or list(PLAN), 1): A[k] = o, i; print(k, source.DRUM[k][0], {a: {c: d for c, d in v.items() if c != 'bits'} for a, v in i.items()}, {a: dist(o["clean"], y) for a, y in o.items() if a not in ("x", "clean")}, flush=True)
    X = pickle.load(open("drums/single.pkl", "rb"))
    for k, m in ((45, 47), (50, 47), (40, 38)):
        if k in A and m in A:
            c0 = A[k][0]["x"]; x = trim(tidy(k, X[k][0])); x *= 10 ** ((kits.ld(c0) - kits.ld(post.console(x))) / 20); v = 1.
            for _ in range(5): y, i = one2(k, x * v, "shared", bits=A[m][1]["layers"]["bits"]); y = join(*y); y = post.console(y); d = loud(y, c0); v *= 10 ** (-d / 20)
            A[k][0]["shared"] = y; A[k][1]["shared"] = i; print(source.DRUM[k][0], "with the sample of", source.DRUM[m][0], dist(A[k][0]["clean"], y), "level", round(float(d), 1), "own sample", dist(A[k][0]["clean"], A[k][0]["layers"]))
    pickle.dump(A, open(sys.argv[1], "wb"))
