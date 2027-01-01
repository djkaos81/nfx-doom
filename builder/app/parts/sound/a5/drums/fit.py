# SPDX-License-Identifier: GPL-2.0-or-later
"""Every drum of the CC0 kit fitted in the new way, beside the way of today on the same recording: fit.py OUT.pkl"""
import sys, pickle; from multiprocessing import Pool
import model as M, source, numpy as np, measure as Q, kits, song
from model import *
TODAY = {36: 36, 38: 38, 40: 40, 37: 37, 42: 42, 44: 44, 46: 46, 45: 45, 47: 47, 50: 50, 49: 49, 51: 51, 53: 53}
# drum: pictures of recorded beginning, band of the tone afterwards, lowest noise, ring
PLAN = {36: (3, (35, 160), 1700, 0), 38: (9, None, 1700, 0), 40: (9, None, 1700, 0), 37: (5, None, 1700, 0), 42: (0, None, 1000, 0), 44: (0, None, 1000, 0), 46: (0, None, 1000, 1), 45: (4, (45, 140), 1700, 0), 47: (4, (60, 180), 1700, 0), 50: (4, (70, 240), 1700, 0), 49: (0, None, 1000, 1), 51: (0, None, 1000, 1), 53: (0, None, 1000, 1)}
def dist(a, b): return [round(v, 2) for v in mel16(a, b)]
def mel16(a, b):
    n = max(len(a), len(b)); a = np.r_[a, np.zeros(n - len(a))]; b = np.r_[b, np.zeros(n - len(b))]; r = []
    for win, hop in ((1104, 480), (288, 144)):
        A, B = Q.mel(a, 48000, win, hop, hi=16000), Q.mel(b, 48000, win, hop, hi=16000); top = A.max(); fl = top * 10 ** -4.5; d = np.abs(10 * np.log10(A + fl) - 10 * np.log10(B + fl)); w = np.sqrt(A.sum(0) / A.sum(0).max()); r.append(float((d.mean(0) * w).sum() / w.sum()))
    return r
def metal(x, use=("metal", "apu"), low=1300):
    """hi-hats and cymbals: a pair of voices with one table, whose harmonics are as strong as the recording there, with the console's noise.  Tried are pitches and distances of the pair; the best few are compared as a whole"""
    e = np.array([np.sqrt((x[int(i * H):int((i + 1) * H)] ** 2).mean()) for i in range(int(len(x) / H))]); n = int(np.nonzero(e > .008 * e.max())[0].max()) + 2; y = np.zeros(int(n * H)); c_ = post.console(x); f = np.fft.rfftfreq(1 << 15, 1 / 48000); z = np.r_[x[:int(.4 * 48000)], np.zeros(1 << 15)][:1 << 15]; F = np.sqrt(ss.filtfilt(np.ones(41) / 41, 1, np.abs(np.fft.rfft(z)) ** 2).clip(1e-12)); o = []
    for ratio in (1.183, 1.3417, 1.521):
        for f0 in np.geomspace(300, 1500, 36):
            h = np.arange(1, 16); a = sum(np.interp(h * f0 * r, f, F) * (h * f0 * r < 15000) for r in (1, ratio)); a[h * f0 < low * .7] = 0; a[a < .1 * a.max()] = 0; T = M.shaped(a); d = dict(n=n, metal=((T, f0), None), ratio=ratio)
            P = M.power(M.chip(*M.voices(dict(d, n=20, metal=((T, f0), np.full(20, 63))))), 20)[3:16].mean(0) / 63 ** 2; M._m = P[None]; nz, ap = hiss(x, y, n, low, use); d["metal"] = (T, f0), nz[:, 0]; d["apu"] = ap; g = play(d); o.append((sum(dist(c_, g)) + abs(kits.ld(g) - kits.ld(c_)) * .5, d))
    M._m = None; return min(o, key=lambda q: q[0])[1]
def new(k, x, use=("chip", "apu"), K=2):
    a, band, low, rg = PLAN[k]; e = np.array([np.sqrt((x[int(i * H):int((i + 1) * H)] ** 2).mean()) for i in range(int(len(x) / H))]); n = int(np.nonzero(e > .008 * e.max())[0].max()) + 2; d = dict(n=n)
    if a: a = min(a, n); d["s"], d["sv"] = begin(x, a, K)
    if band: d["tail"], d["phase"] = tail(x, a, n, *band); d["tail"][-1, 1] = 0
    y = play(d, 1) if a else np.zeros(int(n * H))
    if rg:
        w, f, amp, f0 = ring(x, n); fq = np.fft.rfftfreq(4096, 1 / 48000); hs = (np.nonzero(amp > .3 * amp.max())[0] + 1) * f0; v = np.zeros(n)
        c1 = chip(*voices(dict(n=12, ring=(w, f, np.full(12, 63)))))
        G = lambda z, u: np.abs(np.fft.rfft((np.r_[z, np.zeros(6000)])[int(u * H):][:2400] * np.hanning(2400), 4096)) ** 2; idx = np.round(hs / fq[1]).astype(int); ref = G(c1, 4)[idx].sum()
        for u in range(n): v[u] = 63 * np.sqrt(G(x, max(0, u - 1))[idx].sum() / ref) * .6
        v = np.minimum.accumulate(np.round(np.minimum(v, 63))); d["ring"] = (w, f, v.astype(int)); y = y + 0 if a else play(d, 1)
    m = int(n * H); y = np.r_[y, np.zeros(m)][:m]; d["nz"], d["apu"] = hiss(x, y, n, low, use); return d
def job(k):
    x = source.load(k); F = json_free()["drums"][json_free()["kits"]["standard"][str(TODAY[k])]]; T = max(int(len(x) / H) + 2, 90 if k in (49, 46, 51, 53) else 40)
    now = kits.ours("t%d" % k, F, T); 
    for _ in range(4): x = x * 10 ** ((kits.ld(now) - kits.ld(post.console(x))) / 20); x = source.tame(x, 1.9 * FULL) if PLAN[k][0] else x
    r0 = 0; r = dict(name=source.DRUM[k][0], x=x, now=now, own=F["fit_db"]); c_ = post.console(x)
    _, old = kits.fit(("cc0", k, np.r_[c_, np.zeros(120000)], kits.templates())); r["old"] = kits.ours("o%d" % k, old, T); r["fits"] = {}
    for nm, use in (("both", ("chip", "apu")), ("apu", ("apu",)), ("chip", ("chip",))):
        d = new(k, x, use); y = play(d); r["fits"][nm] = d, y, dist(c_, y), kits.ld(y) - kits.ld(c_)
    if k in (42, 44, 46, 49, 51, 53):
        for nm, use in (("metal+apu", ("metal", "apu")), ("metal", ("metal",))): d = metal(x, use); y = play(d); r["fits"][nm] = d, y, dist(c_, y), kits.ld(y) - kits.ld(c_)
    r["dnow"] = dist(c_, r["now"]); r["dold"] = dist(c_, r["old"]); r["clip"] = np.abs(x).max() / FULL; return k, r
_j = None
def json_free():
    global _j
    if _j is None: import json; _j = json.load(open(R / "a4/library/free/kits.json"))
    return _j
if __name__ == "__main__":
    M.templates(); o = {}
    with Pool(4) as p:
        for k, r in p.imap_unordered(job, [int(v) for v in sys.argv[2:]] or sorted(PLAN), 1):
            o[k] = r; print(k, r["name"].ljust(16), "today", r["dnow"], "| today's way on this recording", r["dold"], "|", {a: (v[2], round(v[3], 1)) for a, v in r["fits"].items()}, [(round(v[0]["metal"][0][1]), v[0]["ratio"], v[0]["metal"][1][:6].tolist(), v[0]["apu"][:6].tolist()) for a, v in r["fits"].items() if "metal" in v[0]], "peak %.1f voices" % r["clip"], "pictures", r["fits"]["both"][0]["n"], flush=True)
    pickle.dump(o, open(sys.argv[1], "wb"))
