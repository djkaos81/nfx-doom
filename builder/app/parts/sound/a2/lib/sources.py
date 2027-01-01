# SPDX-License-Identifier: GPL-2.0-or-later
"""Source sounds.  Recordings: VS Chamber Orchestra Community Edition, CC0 1.0 (github.com/sgossner/VSCO-2-CE).  Synthesized: calculated here, original, no hardware limits."""
import numpy as np, scipy.signal as ss, glob, os, pathlib
from analysis import load, pitch, note_name, FS
CC0 = pathlib.Path(os.environ.get("CC0", "src/cc0")); R = lambda s: np.random.default_rng(s)
def recorded(folder, want, pick="*"):
    """{midi: samples} for the recordings nearest to the wanted notes."""
    d = {}
    for p in sorted(glob.glob(str(CC0 / folder / (pick + ".wav")))):
        x = load(p); f = pitch(x, pc=note_name(os.path.basename(p))); d[69 + 12 * np.log2(f / 440)] = x
    return {int(round(m)): d[m] for m in {min(d, key=lambda k: abs(k - w)) for w in want}}
def osc(f, n, k, ph=0): return np.sin(2 * np.pi * k * f * np.arange(n) / FS + ph)
def saw(f, n, ph=0): return sum(osc(f, n, k, ph * k) / k for k in range(1, max(2, int(16000 / f))))
def ladder(x, fc, q):
    """Time-varying resonant low-pass (state variable filter), fc per sample."""
    y = np.zeros(len(x)); lo = bp = 0.; g = np.tan(np.pi * np.minimum(fc, 20000) / FS)
    for i in range(len(x)): v = (x[i] - lo - q * bp - g[i] * bp) / (1 + g[i] * (g[i] + q)); b = bp + g[i] * v; l = lo + g[i] * b; bp = b + g[i] * v; lo = l + g[i] * b; y[i] = l
    return y
try:
    from numba import njit; ladder = njit(cache=True)(ladder)
except ImportError: pass
def epiano(m, t=4.):
    f = 440 * 2 ** ((m - 69) / 12); n = int(t * FS); x = np.arange(n) / FS; a = np.minimum(1, x / .002)
    tine = .9 * np.exp(-x / .10) * np.sin(2 * np.pi * 14 * f * x) * (14 * f < 15000); body = np.sin(2 * np.pi * f * x + (1.3 * np.exp(-x / .5) + .25) * np.sin(2 * np.pi * f * x) + .22 * tine)
    return a * (body * np.exp(-x / 1.1) + .10 * tine)
def synbass(m, t=2.5):
    f = 440 * 2 ** ((m - 69) / 12); n = int(t * FS); x = np.arange(n) / FS; s = saw(f, n) + .6 * saw(f * 1.004, n, .3); return ladder(s, 4 * f + 3800 * np.exp(-x / .07) + 200, .35) * np.minimum(1, x / .002) * np.exp(-x / 1.4)
def pad(m, t=5.):
    f = 440 * 2 ** ((m - 69) / 12); n = int(t * FS); x = np.arange(n) / FS; s = sum(saw(f * 2 ** (c / 1200), n, i * 1.7) for i, c in enumerate((-9, -4, 0, 5, 10))); return ladder(s, 500 + f + 2600 * (.5 - .5 * np.cos(2 * np.pi * np.minimum(x, 1.6) / 3.2)), .7) * np.minimum(1, x / .25)
def lead(m, t=4.):
    f = 440 * 2 ** ((m - 69) / 12); n = int(t * FS); x = np.arange(n) / FS; v = 2 ** (18 * np.clip((x - .3) / .3, 0, 1) * np.sin(2 * np.pi * 5.6 * x) / 1200); p = 2 * np.pi * np.cumsum(f * v) / FS; w = .32 + .13 * np.sin(2 * np.pi * .8 * x)
    s = sum(np.sin(np.pi * k * w) / k * np.sin(k * p) for k in range(1, max(2, int(16000 / f)))); return ladder(s, 1500 + 3 * f + 6000 * np.exp(-x / .12), .5) * np.minimum(1, x / .004) * (.7 + .3 * np.exp(-x / .2))
def synthesized(fn, notes): return {m: fn(m) for m in notes}
SOURCES = {  # name: (family, what it is, notes used as key zones, loader, how long a decaying note is followed, release half life)
 "piano": ("keys", "Upright piano, recording", (36, 48, 60, 72, 84), lambda w: recorded("piano", w), 2.6, .07),
 "pianosoft": ("keys", "Upright piano, soft, recording", (48, 60, 72), lambda w: recorded("pianosoft", w), 2.6, .07),
 "epiano": ("keys", "Electric piano, synthesized", (36, 48, 60, 72, 84), lambda w: synthesized(epiano, w), 2.4, .06),
 "harp": ("plucked", "Concert harp, recording", (38, 50, 62, 74, 86), lambda w: recorded("harp", w), 2.0, .16),
 "violin": ("strings", "Solo violin, recording", (57, 67, 76, 88), lambda w: recorded("violin", w), 0, .07),
 "strings": ("strings", "Violin section, recording", (57, 67, 76, 88), lambda w: recorded("strings", w), 0, .12),
 "cello": ("strings", "Cello section, recording", (36, 47, 57, 65), lambda w: recorded("cello", w), 0, .1),
 "trumpet": ("brass", "Trumpet, recording", (53, 63, 74, 84), lambda w: recorded("trumpet", w), 0, .05),
 "horn": ("brass", "French horn, recording", (43, 50, 60), lambda w: recorded("horn", w), 0, .06),
 "flute": ("wind", "Flute, recording", (60, 69, 76, 88), lambda w: recorded("flute", w), 0, .06),
 "clarinet": ("wind", "Clarinet, recording", (50, 62, 74, 86), lambda w: recorded("clarinet", w), 0, .05),
 "oboe": ("wind", "Oboe, recording", (58, 65, 74, 82), lambda w: recorded("oboe", w), 0, .05),
 "glock": ("bell", "Glockenspiel, recording", (79, 84, 91, 96), lambda w: recorded("glock", w), 2.5, .3),
 "contrabass": ("plucked", "Plucked double bass, recording", (28, 33, 40, 47), lambda w: recorded("contrabass", w), 1.6, .05),
 "synbass": ("bass", "Synthesized bass", (28, 36, 45, 55), lambda w: synthesized(synbass, w), 1.4, .03),
 "pad": ("pad", "Evolving pad, synthesized", (48, 57, 66, 76), lambda w: synthesized(pad, w), 0, .25),
 "lead": ("lead", "Electronic lead, synthesized", (55, 64, 73, 82), lambda w: synthesized(lead, w), 0, .05)}
CACHE = pathlib.Path(os.environ.get("A2CACHE", "cache"))
def get(name):
    """(source samples by note, analyses by note) of a named source, kept on disk."""
    import pickle, analysis as A; p = CACHE / (name + ".pkl")
    if p.exists(): return pickle.load(open(p, "rb"))
    fam, _, want, ld, sec, rel = SOURCES[name]; src = ld(want); syn = name in ("epiano", "synbass", "pad", "lead")
    if name == "glock":                                                       # a bar has no harmonic series: its note is the lowest strong partial
        def low(x): x = x[2000:2000 + 32768]; F = np.abs(np.fft.rfft(x * np.hanning(len(x)), 131072)) * (np.fft.rfftfreq(131072, 1 / FS) > 300); return float(np.argmax(F[:7000]) * FS / 131072)
        src = {int(round(69 + 12 * np.log2(low(x) / 440))): x for x in src.values()}; an = {k: A.analyse(x, low(x), seconds=3.0) for k, x in src.items()}
    else: an = {k: A.analyse(x, 440 * 2 ** ((k - 69) / 12) if syn else pitch(x, pc=k % 12), seconds=3.0, kmax=80, inharmonic=name in ("piano", "harp")) for k, x in src.items()}
    CACHE.mkdir(exist_ok=True); pickle.dump((src, an), open(p, "wb")); return src, an
def tuning(name): return {k: 69 + 12 * np.log2(a["f0"] / 440) for k, a in get(name)[1].items()}
