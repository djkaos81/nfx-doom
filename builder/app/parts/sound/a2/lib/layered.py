# SPDX-License-Identifier: GPL-2.0-or-later
"""The best this method finds for each source: adaptive waveforms plus further voices of the same chip (detuned copies, noise, separate partials, soft-key waveforms)."""
import numpy as np, sources as S, compile as C, analysis as A
from player import HZ
SINE = C.quantise(np.sin(2 * np.pi * np.arange(32) / 32)).tolist()
def noise(gain, vol, f=1500, delay=0): return dict(noise=1, fixed=f, gain=gain, volume=C.simplify(vol), delay=delay, release=.03)
def dec(n, half): return [.5 ** (i / half) for i in range(n)] + [0.]
def add_wave(I, w): I["waves"].append(list(w)); return len(I["waves"]) - 1
def merge(a, b, split=.62):
    """b = the instrument played softly; used below the given loudness."""
    n = len(a["waves"]); a["waves"] += b["waves"]; [z.update(vlo=split) for z in a["zones"]]
    for z in b["zones"]: z["wave"] = [[t, w + n] for t, w in z["wave"]]; z["vhi"] = split; a["zones"].append(z)
def partials(x, f1, ratios, T=170):
    """Loudness curve of single partials of a bell or bar."""
    on = int(np.argmax(np.abs(x) > .06 * np.abs(x).max())); n = 2400; return np.array([A.partial(x, on + int((u + .5) * 800), n, np.array(ratios) * f1) for u in range(T)])
def bell(name="glock", keys=(79, 84, 91)):
    """One voice for each strong partial, each with its own decay."""
    src, _ = S.get(name); rows = []
    for k in keys:
        x = src[k]; on = int(np.argmax(np.abs(x) > .06 * np.abs(x).max())); s = x[on + 480:on + 480 + 32768]; F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 131072)); f = np.fft.rfftfreq(131072, 1 / 48000); q = (f > 200); F = F * q; f1 = f[int(np.argmax(F[:int(3000 / f[1])]))]
        pk = [i for i in range(1, len(F) - 1) if F[i] > F[i-1] and F[i] >= F[i+1] and F[i] > .02 * F.max() and f[i] < 14500]; pk = sorted(pk, key=lambda i: -F[i]); sel = []
        for i in pk:
            if all(abs(f[i] - f[j]) > 60 for j in sel): sel.append(i)
        rows.append((k, f1, sorted(f[i] / f1 for i in sel[:5])))
    return rows
def best(name, stages="adaptive"):
    fam, _, _, _, sec, rel = S.SOURCES[name]; src, an = S.get(name); I = C.build(name, an, stages, fam, seconds=sec or 1.6, release=rel); L = I["layers"]; nz = I["noise"]
    if name == "piano":
        _, soft = S.get("pianosoft"); merge(I, C.build("soft", soft, stages, fam, seconds=2.6, release=rel)); L += [dict(cents=3, gain=.45), noise(.16, dec(4, 1.2), 900)]
    if name == "epiano": L += [dict(ratio=14, gain=.09, wave=[[0, add_wave(I, SINE)]], volume=C.simplify(dec(26, 6)), limit=15000)]
    if name == "harp": L += [noise(.10, dec(3, 1), 1500), dict(cents=4, gain=.35)]
    if name == "violin": L += [noise(.035, [.4, .8, 1.] + [1.] * 57 + [1.], 2600)]; I["pitch"] = [[0, -35], [4, 0]]
    if name in ("strings", "cello"): L += [dict(cents=9, gain=.8, vibrato=dict(delay=.1, depth=9, rate=4.4, ramp=.4), delay=1), dict(cents=-8, gain=.8, vibrato=dict(delay=.2, depth=10, rate=5.3, ramp=.3), delay=2)]
    if name == "trumpet": I["pitch"] = [[0, -60], [3, 0]]; L += [noise(.05, [1, .7, .4, .2, 0], 2200)]
    if name == "horn": I["pitch"] = [[0, -45], [4, 0]]; L += [dict(cents=6, gain=.5, delay=1)]
    if name == "flute": L += [noise(.05, [1, 1, .8, .6] + [.45] * 57, 2400)]
    if name in ("clarinet", "oboe"): I["pitch"] = [[0, -25], [2, 0]]; L += [noise(.03, [1, .6, .3, 0], 2000)]
    if name == "contrabass": L += [noise(.12, dec(3, 1), 700), dict(gain=.55, wave=[[0, add_wave(I, SINE)]])]
    if name == "synbass": L += [dict(cents=7, gain=.6)]
    if name == "pad": L += [dict(cents=9, gain=.85), dict(cents=-8, gain=.85)]
    if name == "glock":
        q = 84; k, f1, rat = next(r for r in bell() if r[0] == q); P = partials(src[q], f1, rat); top = P.max(0); o = np.argsort(-top)[:4]; w = add_wave(I, SINE); base = 69 + 12 * np.log2(f1 / 440); shift = round(base - q, 3); i0 = 0; o = [0] + [i for i in o if i][:3]; full_ = max(top[i] for i in o)
        I["waves"] = [SINE]; I["zones"] = [dict(root=q, key=q, lo=0, hi=127, error=0, wave=[[0, 0]], level=[1.], volume=C.simplify((P[:, i0] / top[i0]).tolist()), trim=1.)]
        L += [dict(ratio=round(float(rat[i] / rat[i0]), 4), gain=round(float(min(1.5, top[i] / top[i0])), 3), volume=C.simplify((P[:, i] / top[i]).tolist()), wave=[[0, 0]]) for i in o[1:]]; I["partials"] = [round(float(x), 3) for x in rat]; I["tune"] = shift
    return I
def fold(I):
    """The engine's pitch register ends at 3,051 Hz.  A voice that adds one high partial therefore plays a waveform with 2, 4 or 8 waves in its 32 steps at a half, a quarter or an eighth of the pitch."""
    for L in I["layers"]:
        r = L.get("ratio", 1.)
        if L.get("noise") or r < 1.95: continue
        n = next(n for n in (2, 4, 8) if r / n < 1.5 or n == 8); w = C.quantise(np.sin(2 * np.pi * n * (np.arange(32) + .5) / 32)).tolist(); L.update(ratio=round(r / n, 5), cycles=n, wave=[[0, I["waves"].index(w) if w in I["waves"] else add_wave(I, w)]])
    return I
def clean(name):
    """What listening decided: one waveform for each part of the keyboard, calm loudness curves, no rough noise at the start of notes.  Second voices stay where they make the sound fuller."""
    I = best(name, 1); I["layers"] = [L for L in I["layers"] if not L.get("noise")]
    if name == "flute": I["layers"] = [noise(.018, [1.] * 3 + [.6] * 57, 9000)]
    if name == "piano": I = C.build(name, S.get(name)[1], 1, S.SOURCES[name][0], seconds=S.SOURCES[name][4] or 1.6, release=S.SOURCES[name][5]); I["layers"] = []
    if name == "harp": I["layers"] = []
    return fold(thrifty(C.calm(I)))
def thrifty(I):
    """Held instruments use one loudness curve for the whole keyboard and one vibrato for all their voices: few envelope steps, and the ear follows neither."""
    Z = I["zones"]
    if Z[0].get("loop") is not None:
        m = Z[len(Z) // 2]["volume"]; d = [-48. if x <= .004 else 20 * np.log10(x) for x in m]; p = int(np.argmax(np.array(d) >= max(d) - .3)); a = [round(-40 * (1 - (i + 1) / (p + 1)) ** 1.6 * 2) / 2 for i in range(p)] if p > 1 else d[:p]; v = [round(10 ** (max(x, y - 6) / 20), 4) for x, y in zip(a, d)] + m[p:]
        for z in Z: z["volume"] = v; z["loop"] = len(v) - 1
        for L in I["layers"]: L.pop("vibrato", None)
    return I
def rich(name, layers=True):
    """Adaptive waveforms with calm loudness curves; the layers of best() without its rough noise."""
    I = best(name); I["layers"] = [L for L in I["layers"] if not L.get("noise")] if layers else []
    if name == "flute" and layers: I["layers"] = [noise(.018, [1.] * 3 + [.6] * 57, 9000)]
    return fold(C.calm(I))
VERSIONS = [("static", "1 waveform", 1), ("two", "2 waveforms", 2), ("four", "4 waveforms", 4), ("adaptive", "Adaptive waveforms", "adaptive"), ("best", "Adaptive and layered", None)]
def versions(name):
    fam, _, _, _, sec, rel = S.SOURCES[name]; _, an = S.get(name); return {k: best(name) if n is None else C.build(name, an, n, fam, seconds=sec or 1.6, release=rel) for k, _, n in VERSIONS}
def stacked(name=None, build=None):
    """64 steps on the frozen chip: two voices play the odd and the even steps of a 64-step waveform, locked half a step apart.
    The first copies of the harmonics (around 32 times the note) cancel."""
    C.setup(64); I = build(); C.setup(32); W = []; n = len(I["waves"])
    for off in (0, 1): W += [w[off::2] for w in I["waves"]]
    I["waves"] = W; I["layers"] = [dict(gain=1., wave_shift=n, phase=3)]; I["gain"] = .5; return I

def even_bass():
    """The plucked double bass as one instrument.  The four recorded notes differ so much (the string's fundamental is 0 to 27 dB below the strongest harmonic) that a scale changed its colour at every key zone, and the free-running sine beside them
    added to the fundamental or took from it, differently at every note.  Here: the mean spectrum and the mean decay of the recordings for the whole keyboard, slightly darker upwards, played by two locked voices (64 steps)."""
    _, an = S.get("contrabass"); q = [an[k] for k in (28, 34, 40, 45)]; k = np.arange(1, 81); P = np.mean([[(h / np.sqrt((h ** 2).sum())) ** 2 for h in a["H"][3:26]] for a in q], (0, 1)); d = 10 * np.log10(P + 1e-9)
    d = np.convolve(np.pad(d, 2, "edge"), [.1, .2, .4, .2, .1], "valid"); d[:2] = [-2.5, -3.5]; g = [20 * np.log10(np.asarray(a["gain"]) / np.max(a["gain"]) + 1e-4) for a in q[:3]]; g = [x[int(np.argmax(x)):] for x in g]; g = np.mean([np.r_[x, np.full(200, x[-1])][:143] for x in g], 0); g = np.interp(np.arange(143) / 1.5, np.arange(143), np.minimum.accumulate(g))                    # a little longer than the mean, so that slow lines carry
    new = {}
    for key in (31, 38, 45):
        f0 = 440 * 2 ** ((key - 69) / 12); H = 10 ** (d / 20) / np.sqrt(1 + (k * f0 / 900) ** 2); H = H / np.sqrt((H ** 2).sum()); new[key] = dict(an[28], f0=f0, H=H[None] * 10 ** (g[:, None] / 20), gain=10 ** (g / 20), noise=0., vibrato=dict(depth=0, rate=5.))
    def build():
        I = C.calm(C.build("contrabass", new, 1, "plucked", seconds=1.6, release=.05)); v = I["zones"][1]["volume"]
        for z in I["zones"]: z["volume"] = v
        return I
    I = stacked(build=build); I["gain"] = .65; I["zones"][0]["trim"] = 1.5; return I
