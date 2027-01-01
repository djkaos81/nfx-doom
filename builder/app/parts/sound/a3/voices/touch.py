# SPDX-License-Identifier: GPL-2.0-or-later
"""Do soft notes need sounds of their own?  touch.py SOUNDFONT -> a3/voices/touch.json
For each program the recording is played at velocity 40 and 110.  Ours: the instrument as it is, then with duller waveforms (dB an octave above the first partial) and with a slower beginning, all at the recording's loudness."""
import sys, json, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / x) for x in ("a2/lib", "a2/library", "a2/importers", "renderer", "instruments")]
import numpy as np, gs, compile as C; from distance import distance; from song import render; from multiprocessing import Pool
PR = {0: "Grand piano", 4: "Electric piano", 11: "Vibraphone", 24: "Nylon guitar", 25: "Steel guitar", 27: "Clean guitar", 30: "Distortion guitar", 33: "Finger bass", 36: "Slap bass", 40: "Violin", 42: "Cello", 46: "Harp", 48: "Strings", 52: "Choir", 56: "Trumpet", 60: "French horn", 61: "Brass section", 65: "Alto sax", 71: "Clarinet", 73: "Flute"}
def dull(I, t):
    """Every waveform with t dB less for each octave above its lowest partial."""
    if not t: return I
    W = []
    for w in I["waves"]:
        F = np.fft.rfft(w); k = np.arange(len(F)); f = int(np.argmax(np.abs(F[1:]) > .05 * np.abs(F).max())) + 1; G = np.where(k > f, 10 ** (-t / 20 * np.log2(np.maximum(k, f) / f)), 1.); y = np.fft.irfft(F * G, 32); W.append(C.quantise(y / np.abs(y).max()).tolist())
    return dict(I, waves=W)
def slow(I, n):
    """The beginning rises over n more pictures."""
    if not n: return I
    f = lambda v: [round(v[0] * (i + 1) / (n + 1), 4) for i in range(n)] + list(v); return dict(I, zones=[dict(z, volume=f(z["volume"]), wave=[[a + n if a else 0, b] for a, b in z["wave"]], **({"loop": z["loop"] + n} if z.get("loop") is not None else {})) for z in I["zones"]])
WORTH = .8                                                                                              # dB nearer to the recording, otherwise a second sound is not worth its memory
def touch(song, table=None):
    """Soft notes (more than 9 dB under the loudest of their part) get a duller sound of their own where that was measured to help.  -> (song, report)"""
    table = table or {f"gs{o['program']:03d}": o for o in json.load(open(pathlib.Path(__file__).with_suffix(".json"))) if o["soft_as_now"] - o["soft_best"] >= WORTH and o["dull"]}; T = []; I = dict(song["instruments"]); rep = {}; made = []
    for t in song["tracks"]:
        o = table.get(t["instrument"].split("-")[0]); J = I[t["instrument"]]; e = J.get("velocity") or 1.; soft = [n for n in t["notes"] if n["v"] ** e < 10 ** (-9 / 20)] if o else []
        if not soft or sum(n["d"] for n in soft) < .05 * sum(n["d"] for n in t["notes"]): T.append(t); continue
        k = t["instrument"] + "-soft"; I[k] = dict(slow(dull(J, o["dull"]), o["slow"]), name=J["name"] + ", soft", layers=J["layers"]); ks = sorted(n["p"] for n in soft); ks = sorted({ks[len(ks) // 6], ks[len(ks) // 2], ks[-1 - len(ks) // 6]}); ld = lambda A: np.mean([gs.gm.loudest(gs.gm.kweight(tone(A, k_, .5)), 0, .7) for k_ in ks]); g = 10 ** ((ld(J) - ld(I[k])) / 20)       # duller, not quieter: the part keeps its balance
        ids = {id(n) for n in soft}; soft = [dict(n, v=round(min(1., n["v"] * g ** (1 / e)), 4)) for n in soft]; made.append((t["name"], round(20 * float(np.log10(g)), 1))); rest = [n for n in t["notes"] if id(n) not in ids]; rep[t["name"]] = len(soft)
        if rest: T.append(dict(t, notes=rest))
        T.append(dict(t, instrument=k, notes=soft))
    touch.levels = made; return dict(song, tracks=T, instruments={t["instrument"]: I[t["instrument"]] for t in T}), rep
def tone(I, k, T): return render(dict(frames=int(T * 60.1) + 20, loop=None, bars=[0], instruments={"i": I}, tracks=[dict(instrument="i", gain=.05, notes=[dict(t=6, d=int(T * 60.1), p=k, v=1.)])], drums=[]))[0]
def job(a):
    sf, pr = a; B = {I["key"]: I for I in json.load(open(R / "a2/library/gs-instruments.json"))}; I = B[f"gs{pr:03d}"]; ks = {33: (33, 40, 47), 36: (33, 40, 47), 42: (43, 50, 57)}.get(pr, (55, 64, 72)); T = 1.; o = dict(program=pr, name=PR[pr], waves=len(I["waves"]))
    def d(J, src): return float(np.mean([distance(s[:n], 10 ** ((gs.gm.loudest(gs.gm.kweight(s), 0, 1.) - gs.gm.loudest(gs.gm.kweight(y), 0, 1.)) / 20) * y[:n]) for k, s in zip(ks, src) for y in [tone(J, k, T)[int(6 / 60.0988 * 48000):]] for n in [min(len(y), len(s))]]))
    src = {v: [gs.sound(sf, [(0., T, (0, pr), k, v)]) for k in ks] for v in (40, 110)}; cen = lambda x: (lambda F, f: float((F * f).sum() / F.sum()))(np.abs(np.fft.rfft(x[:48000])) ** 2, np.fft.rfftfreq(len(x[:48000]), 1 / 48000)); o["brighter"] = round(float(np.mean([12 * np.log2(cen(b) / cen(a)) for a, b in zip(src[40], src[110])])), 1)
    o["soft_against_loud"] = round(float(np.mean([distance(a[:n], 10 ** ((gs.gm.loudest(gs.gm.kweight(a), 0, 1.) - gs.gm.loudest(gs.gm.kweight(b), 0, 1.)) / 20) * b[:n]) for a, b in zip(src[40], src[110]) for n in [min(len(a), len(b))]])), 2)
    o["loud"] = round(d(I, src[110]), 2); c = {(t, n): d(slow(dull(I, t), n), src[40]) for t in (0, 2, 4, 7, 10) for n in ((0, 1, 3) if t in (0, 4) else (0,))}; o["soft_as_now"] = round(c[0, 0], 2); b = min(c, key=c.get); o["soft_best"] = round(c[b], 2); o["dull"], o["slow"] = b; o["soft_slow_only"] = round(min(c[0, 1], c[0, 3]), 2); return o
if __name__ == "__main__":
    with Pool(4) as p: J = p.map(job, [(sys.argv[1], q) for q in PR], 1)
    json.dump(J, open(pathlib.Path(__file__).with_suffix(".json"), "w"), indent=1); print("program, brighter (semitones), recording soft against loud, ours loud, ours soft now, best soft, dB/octave, slower")
    for o in J: print(f"{o['name']:18}{o['brighter']:6}{o['soft_against_loud']:7}{o['loud']:7}{o['soft_as_now']:7}{o['soft_best']:7}{o['dull']:4}{o['slow']:3}  waves {o['waves']}")
