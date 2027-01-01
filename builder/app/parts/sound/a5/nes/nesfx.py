# SPDX-License-Identifier: GPL-2.0-or-later
"""Doom's sound effects for pulse 2 and the noise.  Reads the recordings of the user's own WAD; nothing of them is kept here.
Picture by picture the recording's spectrum in 30 bands is compared with what the two channels can play, measured from the sound model itself: three widths of the pulse at every pitch the effect
format knows, the noise at 16 speeds in its long and its short form.  A path through the pictures (a4/wad/fxfit.py) keeps the pitch steady unless the recording moves.  GPL-2.0-or-later
nesfx.py WAD OUT.json"""
import sys, json, pathlib, numpy as np
from concurrent.futures import ProcessPoolExecutor
sys.path[:0] = [str(pathlib.Path(__file__).resolve().parents[2] / "a4/wad")]
from nes import *; import wad, doom, fxfit as X; from scipy.signal import resample_poly
ORDER, PRIO = doom.ORDER, doom.PRIO
CODES = [(e << 5 | m, (32 + m) << e) for e in range(6) for m in range(32)]; CODES = [(c, p) for c, p in CODES if 60 <= p <= 2016 and (p < 512 or c % 2 == 0)]      # code, period
FREQ = np.array([C.CPU / 16 / (p + 1) for _, p in CODES])
def steady(kind, a, b, n=40):
    """the sound of one setting at full loudness, n pictures, 11,025 Hz"""
    r = np.zeros((n, 16), np.int64); r[:, 13] = -1; r[:, 15] = -1; r[0, 15] = DLEVEL; r[:, 8] = 100; r[:, 10] = 15
    if kind == "p": r[:, 4], r[:, 5], r[:, 6] = b, a, 15
    else: r[:, 10], r[:, 11], r[:, 12] = b, a, 15
    k = int(n / FPS * C.GRID) + 8; y = post.console(post.to48(apu(r, np.zeros(65536, np.uint8), k, 4))); y = resample_poly(y, 147, 640); return y[len(y) // 5:]
def atom(a):
    y = steady(*a); y = y[:len(y) - len(y) % 128]; k = range(0, len(y) - 512, 128); return X.power(np.stack([y[i:i + 512] for i in k])).mean(0)
def high(a):
    """how much of a setting's weighted power lies above 5 kHz, where the recordings have nothing"""
    n = 24; r = np.zeros((n, 16), np.int64); r[:, 13] = -1; r[:, 15] = -1; r[0, 15] = DLEVEL; r[:, 8] = 100; r[:, 10] = 15
    if a[0] == "p": r[:, 4], r[:, 5], r[:, 6] = a[2], a[1], 15
    else: r[:, 10], r[:, 11], r[:, 12] = a[2], a[1], 15
    y = kw(post.console(post.to48(apu(r, np.zeros(65536, np.uint8), int(n / FPS * C.GRID) + 8, 4))))[4800:]; q = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; f = np.fft.rfftfreq(len(y), 1 / 48000); return float(q[f > 5000].sum() / q.sum())
def atoms():
    J = [("p", d, p) for d in (0, 1, 2) for _, p in CODES] + [("n", m, s) for m in (0, 1) for s in range(16)]
    with ProcessPoolExecutor(4) as ex: R = np.array(list(ex.map(atom, J, chunksize=8)))
    H_ = np.array(list(map(high, J))); k = 3 * len(CODES); return R[:k].reshape(3, len(CODES), -1), R[k:], H_[:k], H_[k:]
def setup(A, B): X.PITCH = FREQ / X.UNIT; X.NOISE = np.arange(32); return A, B
def heard(P, N):
    """the two lists as the console plays them, 48 kHz"""
    n = len(P) + 8; r = np.zeros((n, 16), np.int64); r[:, 13] = -1; r[:, 15] = -1; r[0, 15] = DLEVEL; r[:, 8] = 100; r[:, 4] = 500; r[:, 10] = 15
    for u, ((d, v, c), (z, k)) in enumerate(zip(P, N)): r[u, 4:7] = CODES[c][1], d, v; r[u, 10:13] = k & 15, k >> 4, z
    return post.console(post.to48(apu(r, np.zeros(65536, np.uint8), int(n / FPS * C.GRID) + 8, 4)))
def loud(y, w=.15):
    """K-weighted loudness of the loudest 150 ms, dB"""
    y = np.concatenate([y, np.zeros(9600)]); k = post.kweight(y) if hasattr(post, "kweight") else kw(y); m = int(w * 48000); c = np.cumsum(np.concatenate([[0], k * k])); return -.691 + 10 * np.log10((c[m:] - c[:-m]).max() / m + 1e-12)
def kw(y):
    from scipy.signal import lfilter
    y = lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], y); return lfilter([1, -2, 1], [1, -1.99004745483398, .99007225036621], y)
def track(fr):
    """pitch of the voice in every picture (a path through the autocorrelation), and how clearly it is there, 0 to 1"""
    g = np.geomspace(60, 1000, 200); W_ = X.WIN; w0 = np.fft.irfft(np.abs(np.fft.rfft(W_, 2048)) ** 2)[:512]; S = []
    for x in fr: x = (x - x.mean()) * W_; a = np.fft.irfft(np.abs(np.fft.rfft(x, 2048)) ** 2)[:512]; c = a / (a[0] + 1e-9) / (w0 / w0[0] + .02); S.append(np.interp(X.SR / g, np.arange(512), c))
    S = np.array(S); e = (fr ** 2).sum(1); lo = (e / e.max()) ** .3; C_ = (1 - S + .06 * np.log2(1000 / g)) * lo[:, None]; st = np.minimum(abs(np.arange(200)[:, None] - np.arange(200)[None]) * .02, .5); D = C_[0]; back = []
    for u in range(1, len(S)): G = D[None] + st; b = G.argmin(1); back.append(b); D = G[np.arange(200), b] + C_[u]
    p = [int(D.argmin())]
    for b in back[::-1]: p.append(int(b[p[-1]]))
    p = p[::-1]; return g[p], np.clip((S[np.arange(len(S)), p] - .35) / .45, 0, 1)
def fit(x, A, B, ref):
    """like fxfit.fit, but where the recording has a voice the pulse keeps to its pitch (or the octave above) and the noise stays back"""
    fr = X.spectra(x); T = X.power(fr); f0, want = track(fr); K, Q, _ = A.shape; n = len(T); floor = ref * 1e-4; a = A.reshape(-1, A.shape[2]); cand = []; near = np.array([np.minimum(abs(12 * np.log2(FREQ / f)), 1.0 + abs(12 * np.log2(FREQ / f / 2))) for f in f0])
    for u in range(n):
        t = T[u]; w = 1 / (t + t.max() * 3e-3 + floor) ** 1.7; aa = (a * a) @ w; at = (a * t) @ w; bb = (B * B) @ w; bt = (B * t) @ w; ab = (a * w) @ B.T
        det = aa[:, None] * bb[None] - ab ** 2 + 1e-30; ga = np.clip((at[:, None] * bb[None] - bt[None] * ab) / det, 0, 1); gb = np.clip((bt[None] - ga * ab) / bb[None], 0, 1); ga = np.clip((at[:, None] - gb * ab) / aa[:, None], 0, 1)
        gb = gb * (1 - .75 * want[u]); ga = np.clip((at[:, None] - gb * ab) / aa[:, None], 0, 1); e = (-2 * (ga * at[:, None] + gb * bt[None]) + ga ** 2 * aa[:, None] + gb ** 2 * bb[None] + 2 * ga * gb * ab + (t * t * w).sum()) / len(t)
        share = ga * a.sum(1)[:, None] / (ga * a.sum(1)[:, None] + gb * B.sum(1)[None] + 1e-9); e = e + .35 * (share - want[u]) ** 2 + want[u] * np.minimum(np.tile(near[u], K), 6)[:, None] / 3
        j = e.argmin(1); i = np.arange(len(a)); cand.append((e[i, j], j, ga[i, j], gb[i, j]))
    loud_ = np.array([(t.sum() / (T.sum(1).max() + 1e-9)) ** .3 for t in T]); m = K * Q; lf = 12 * np.log2(FREQ); step = np.minimum(abs(lf[:, None] - lf[None]), 8) * .02; tr = np.tile(step, (K, K)) + .05 * np.repeat(np.repeat(1 - np.eye(K), Q, 0), Q, 1); D = cand[0][0] * loud_[0]; back = []
    for u in range(1, n): g = D[None] + tr; b = g.argmin(1); back.append(b); D = g[np.arange(m), b] + cand[u][0] * loud_[u]
    p = [int(D.argmin())]
    for b in back[::-1]: p.append(int(b[p[-1]]))
    P = []; N = []; M = np.zeros_like(T)
    for u, s in enumerate(p[::-1]):
        _, j, ga, gb = cand[u]; v = round(15 * np.sqrt(ga[s])); z = round(15 * np.sqrt(gb[s]))
        if T[u].sum() < T.sum(1).max() * 1e-4: v = z = 0
        P.append((s // Q, int(v), s % Q)); N.append((int(z), int(j[s]))); M[u] = a[s] * (v / 15) ** 2 + B[j[s]] * (z / 15) ** 2
    t = 10 * np.log10(T + ref * 1e-4); m_ = 10 * np.log10(M + ref * 1e-4); ww = (T.sum(1) / T.sum(1).max()) ** .3; return P, N, float((np.abs(t - m_).mean(1) * ww).sum() / ww.sum())
CALM = "DSPLPAIN DSDOROPN DSDORCLS DSBGDTH1 DSBGDTH2 DSBGSIT1 DSCLAW DSBAREXP DSPSTART DSWPNUP DSPLDETH DSPODTH3 DSPOSIT3 DSBGSIT2 DSSLOP DSPOSACT DSBGACT DSSWTCHX".split()       # these squealed or hissed before
TOP = 420.                                                                                              # no pulse above this pitch in them
def calm(x, A, B, HA, HB, ref, voice=1.):
    """without squealing: no ringing noise at all, the pulse never above TOP (a higher voice goes down by octaves), what a setting puts above 5 kHz costs, and pitch and width change seldom.  voice: how much the pitch track counts"""
    """like fxfit.fit, but where the recording has a voice the pulse keeps to its pitch (or the octave above) and the noise stays back"""
    fr = X.spectra(x); T = X.power(fr); f0, want = track(fr); want = want * voice; f0 = np.array([f / 2 ** max(0, int(np.ceil(np.log2(f / TOP)))) for f in f0]); B = B[:16]; HB = HB[:16]; deep = (FREQ <= TOP); lowq = np.tile(deep, 3)[:, None];  K, Q, _ = A.shape; n = len(T); floor = ref * 1e-4; a = A.reshape(-1, A.shape[2]); cand = []; near = np.array([abs(12 * np.log2(FREQ / f)) for f in f0])
    for u in range(n):
        t = T[u]; w = 1 / (t + t.max() * 3e-3 + floor) ** 1.7; aa = (a * a) @ w; at = (a * t) @ w; bb = (B * B) @ w; bt = (B * t) @ w; ab = (a * w) @ B.T
        det = aa[:, None] * bb[None] - ab ** 2 + 1e-30; ga = np.clip((at[:, None] * bb[None] - bt[None] * ab) / det, 0, 1); gb = np.clip((bt[None] - ga * ab) / bb[None], 0, 1); ga = np.clip((at[:, None] - gb * ab) / aa[:, None], 0, 1)
        gb = gb * (1 - .75 * want[u]); ga = np.clip((at[:, None] - gb * ab) / aa[:, None], 0, 1); e = (-2 * (ga * at[:, None] + gb * bt[None]) + ga ** 2 * aa[:, None] + gb ** 2 * bb[None] + 2 * ga * gb * ab + (t * t * w).sum()) / len(t)
        share = ga * a.sum(1)[:, None] / (ga * a.sum(1)[:, None] + gb * B.sum(1)[None] + 1e-9); e = e + .35 * (share - want[u]) ** 2 + want[u] * np.minimum(np.tile(near[u], K), 6)[:, None] / 3
        pa = ga * a.sum(1)[:, None]; pb = gb * B.sum(1)[None]; e = e + 3. * (pa * HA[:, None] + pb * HB[None]) / (pa + pb + 1e-9) + np.where(lowq, 0, 1e3)
        e = e + .5 * (1 - want[u]) * share * np.tile(np.maximum(0, np.log2(FREQ / 130)), K)[:, None]    # without a voice in the recording the pulse is only the thump below
        j = e.argmin(1); i = np.arange(len(a)); cand.append((e[i, j], j, ga[i, j], gb[i, j]))
    loud_ = np.array([(t.sum() / (T.sum(1).max() + 1e-9)) ** .3 for t in T]); m = K * Q; lf = 12 * np.log2(FREQ); step = np.minimum(abs(lf[:, None] - lf[None]), 8) * .05; tr = np.tile(step, (K, K)) + .15 * np.repeat(np.repeat(1 - np.eye(K), Q, 0), Q, 1); D = cand[0][0] * loud_[0]; back = []
    for u in range(1, n): g = D[None] + tr; b = g.argmin(1); back.append(b); D = g[np.arange(m), b] + cand[u][0] * loud_[u]
    p = [int(D.argmin())]
    for b in back[::-1]: p.append(int(b[p[-1]]))
    P = []; N = []; M = np.zeros_like(T)
    for u, s in enumerate(p[::-1]):
        _, j, ga, gb = cand[u]; v = round(15 * np.sqrt(ga[s])); z = round(15 * np.sqrt(gb[s]))
        if T[u].sum() < T.sum(1).max() * 1e-4: v = z = 0
        P.append((s // Q, int(v), s % Q)); N.append((int(z), int(j[s]))); M[u] = a[s] * (v / 15) ** 2 + B[j[s]] * (z / 15) ** 2
    t = 10 * np.log10(T + ref * 1e-4); m_ = 10 * np.log10(M + ref * 1e-4); ww = (T.sum(1) / T.sum(1).max()) ** .3; return P, N, float((np.abs(t - m_).mean(1) * ww).sum() / ww.sum())
AIM = {9: -21, 8: -21, 7: -22, 6: -23, 5: -23, 4: -26, 3: -26, 2: -27}                                     # without the gain of the listening set (+6.8 dB)
def job(a):
    """the recording is driven harder until the sound is as loud as its importance asks: the loudest pictures then stay at full loudness, the soft ones come up"""
    name, x, A, B, HA, HB = a; setup(A, B); ref = float((B.sum(1)).max()); T = X.power(X.spectra(x)); s = np.sort(T.sum(1))[-3:].mean(); top = max(float(np.median(A[1].sum(1))), 1e-9); x = x * np.sqrt(top * 1.15 / s); best = None
    def far(P, N, y):
        z = resample_poly(y, 147, 640); M = X.power(X.spectra(z[:len(x) + 400])); T0 = T[:len(M)]; M = M[:len(T0)] * T0.sum() / (M[:len(T0)].sum() + 1e-9); q = T0.sum(1).max() * 3e-4; w = (T0.sum(1) / T0.sum(1).max()) ** .3
        return float((np.abs(10 * np.log10((T0 + q) / (M + q))).mean(1) * w).sum() / w.sum())
    def old(y):
        wv, nz, _ = X.fit(y, A, B, ref, switch=True); return [(k, round(v * 15 / 63), int(np.argmin(abs(X.PITCH.astype(int) - q)))) for k, v, q in wv], [(round(v * 15 / 63), z) for v, z in nz], 0
    O = []
    def v1(y): return calm(y, A, B, HA, HB, ref)
    def v2(y): return calm(y, A, B, HA, HB, ref, .4)
    ways = (v1, v2) if name in CALM else (fit, old)
    for m in ways:                                                                               # both ways, each as loud as it has to be; then the one that comes out nearer to the recording
        best = None
        for g in (1, 1.4, 2, 2.8, 4, 5.6):
            P, N, _ = m(x * g, A, B, ref) if m is fit else m(x * g); y = heard(P, N); l = loud(y); best = (name, P, N, far(P, N, y), l, f"{m.__name__} {g}") if best is None or l > best[4] + .3 else best
            if l >= AIM[PRIO[name]]: break
        O.append(best)
    return min(O, key=lambda b: b[3] + .5 * max(0, AIM[PRIO[name]] - b[4]) - (.4 if b is O[0] else 0))
def write(P, N):
    """-> bytes of the two lists"""
    def runs(l, m, quiet):
        while l and l[-1][quiet] == 0: l = l[:-1]
        o = []; last = None
        for q in l:
            q = tuple(q)
            if q[quiet] == 0 and last: q = tuple(0 if i == quiet else y for i, y in enumerate(last))
            if o and o[-1][0] == q and o[-1][1] < m: o[-1][1] += 1
            else: o.append([q, 1])
            last = q
        return o
    a = [b for (d, v, c), n in runs(P, 4, 1) for b in (d << 6 | (n - 1) << 4 | v, CODES[c][0])]; b = [b for (v, z), n in runs(N, 15, 0) for b in (n << 4 | v, (z >> 4) << 7 | z & 15)]; return a and a + [0x30], b and b + [0]
def tables_fx(J):
    """names -> the lists; for nes.build"""
    seg = ""; t = {k: [] for k in ("fx_pl", "fx_ph", "fx_nl", "fx_nh", "fx_im")}; n = 0
    for i, k in enumerate(ORDER):
        for c, l in zip("pn", J[k]["lists"]):
            if l: seg += f"f{c}{i}: .byte " + ",".join(map(str, l)) + "\n"; n += len(l)
            t[f"fx_{c}l"].append(f"<f{c}{i}" if l else "0"); t[f"fx_{c}h"].append(f">f{c}{i}" if l else "0")
        t["fx_im"].append(str(PRIO.get(k, 5)))
    return "".join(f"{k}: .byte {','.join(v)}\n" for k, v in t.items()), seg
if __name__ == "__main__":
    L = wad.lumps(sys.argv[1]); f = pathlib.Path("/tmp/nes/atoms.npz"); f.parent.mkdir(exist_ok=True)
    if not f.exists(): A, B_, HA, HB = atoms(); np.savez(f, A=A, B=B_, HA=HA, HB=HB)
    z = np.load(f); A, B_, HA, HB = z["A"], z["B"], z["HA"], z["HB"]; W_ = []
    for k in ORDER: r, x = wad.sound(L[k]); assert r == 11025; W_.append((k, x, A, B_, HA, HB))
    J = json.load(open(sys.argv[3])) if len(sys.argv) > 3 else {}; W_ = [w for w in W_ if w[0] not in J or w[0] in CALM]                    # effects that are approved already stay as they are
    with ProcessPoolExecutor(4) as ex:
        for k, P, N, e, h, g in ex.map(job, W_): l = write(P, N); J[k] = dict(lists=l, error=e); print(f"{k:9s} {len(P):3d} pictures {len(l[0]):4d} + {len(l[1]):3d} bytes, {e:.1f} dB from the recording, loudness {h:.1f}, drive {g}")
    json.dump(J, open(sys.argv[2], "w")); print("bytes", sum(len(b) for v in J.values() for b in v["lists"]))
