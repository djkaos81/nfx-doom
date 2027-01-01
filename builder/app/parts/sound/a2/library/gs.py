# SPDX-License-Identifier: GPL-2.0-or-later
"""The complete General MIDI set, made by one method from one source: the GeneralUser GS soundfont, whose author balanced it after the Roland Sound Canvas (SC-55 and SC-8820).
Every program gets the best of three constructions, chosen by measured distance from the source: one waveform per part of the keyboard, separate voices for the partials of a bell, or (piano and harp) waveforms that follow the sound.
Sound effects 119-127 are written by hand, because they have no pitch.  Needs FluidSynth.
usage: gs.py instruments SOUNDFONT [BANK:PROGRAM ...]   writes gs-instruments.json (all 128 programs, or only these)
       gs.py percussion SOUNDFONT                       the keys of the drum channel that the console's noise channel and samples cannot play, as wavetable instruments gsp27..gsp87
       gs.py levels SOUNDFONT                           writes a2/importers/gs-levels.json: loudness of the source and of these instruments at every pitch
       gs.py names SOUNDFONT                            lists the presets"""
import sys, json, pathlib, subprocess, tempfile, struct; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / x) for x in ("a2/lib", "a2/importers", "a2/library")]
import numpy as np, scipy.io.wavfile as wf, mido, compile as C, layered as Y, analysis as A, gm, copy
from distance import distance; from player import play, HZ; from multiprocessing import Pool
FS = 48000; FPS = A.FPS; OUT = R / "a2/library/gs-instruments.json"; LEV = R / "a2/importers/gs-levels.json"
SRC = "Taken from single notes of GeneralUser GS 2.0.3 by S. Christian Collins, free for any use including software projects."
FAM = ["keys"] * 8 + ["bell"] * 8 + ["organ"] * 8 + ["plucked"] * 8 + ["bass"] * 8 + ["strings"] * 8 + ["strings"] * 4 + ["pad"] * 3 + ["brass"] * 9 + ["wind"] * 16 + ["lead"] * 8 + ["pad"] * 16 + ["plucked"] * 5 + ["wind", "strings", "wind"] + ["percussion"] * 16
#        first program: range of keys that music really uses
RANGE = {0: (28, 100), 8: (60, 101), 11: (48, 93), 12: (45, 96), 14: (55, 84), 15: (48, 88), 16: (36, 93), 24: (40, 86), 32: (28, 60), 40: (55, 100), 41: (48, 86), 42: (36, 78), 43: (28, 55), 44: (36, 96), 46: (28, 98), 47: (36, 60), 48: (36, 96), 52: (43, 86), 55: (43, 76), 56: (52, 89), 57: (36, 74), 58: (28, 58), 59: (52, 86), 60: (36, 80), 61: (38, 89), 64: (54, 91), 65: (48, 84), 66: (42, 79), 67: (36, 72), 68: (58, 93), 69: (52, 84), 70: (34, 74), 71: (48, 93), 72: (74, 103), 73: (58, 98), 78: (67, 100), 79: (58, 91), 80: (40, 98), 87: (28, 84), 88: (36, 96), 104: (43, 84), 108: (48, 91), 109: (48, 84), 112: (55, 96), 116: (36, 72)}
ENSEMBLE = {3: (11, .7), 48: (9, .75), 49: (9, .75), 50: (9, .75), 51: (9, .75), 52: (9, .7), 53: (8, .6), 54: (8, .6), 62: (8, .7), 63: (8, .7), 81: (7, .5), 89: (8, .75), 90: (8, .75), 91: (9, .7), 92: (8, .6), 94: (8, .7), 95: (9, .7)}       # sounds of many players or oscillators: a second voice a little apart
BELLS = {8, 9, 10, 11, 12, 13, 14, 15, 47, 98, 108, 112, 113, 114, 115, 116, 117, 118}; FOLLOW = {0, 1, 2, 46}
def presets(path):
    """{(bank, program): name} of a soundfont."""
    b = open(path, "rb").read(); i = b.index(b"phdr"); n = struct.unpack("<I", b[i + 4:i + 8])[0]; return {(q[2], q[1]): q[0].split(b"\0")[0].decode("latin1").strip() for q in struct.iter_unpack("<20sHHHIII", b[i + 8:i + 8 + n - 38])}
def sound(sf, notes, tail=.5, gain=.5):
    """notes: (start s, length s, (bank, program), key, velocity).  Dry, mono."""
    T = 960; m = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); m.tracks.append(tr); ev = []; last = None
    for a, d, (bk, pr), k, v in notes:
        if (bk, pr) != last: ev += [(int(a * T), 0, mido.Message("control_change", control=0, value=bk)), (int(a * T), 1, mido.Message("program_change", program=pr))]; last = (bk, pr)
        ev += [(int(a * T) + 2, 2, mido.Message("note_on", note=k, velocity=v)), (int((a + d) * T), 0, mido.Message("note_off", note=k))]
    t = 0
    for a, _, x in sorted(ev, key=lambda e: e[:2]): tr.append(x.copy(time=a - t)); t = a
    tr.append(mido.MetaMessage("end_of_track", time=int(tail * T)))
    with tempfile.TemporaryDirectory() as d: m.save(d + "/a.mid"); subprocess.run(["fluidsynth", "-ni", "-r", str(FS), "-g", str(gain), "-R", "0", "-C", "0", "-F", d + "/a.wav", sf, d + "/a.mid"], check=True, capture_output=True); return wf.read(d + "/a.wav")[1].astype(float).mean(1) / 32768
def zones(pr):
    a, b = next(RANGE[k] for k in sorted(RANGE, reverse=True) if k <= pr); n = max(3, min(7, int(round((b - a) / 9)))); return [int(round(a + (b - a) * (i + .5) / n)) for i in range(n)]
def partial_bell(name, x, key, sec, rel, force=False):
    """One voice for each strong partial with its own decay.  The first voice has the note's own pitch or an octave of it, because only further voices can have other ratios."""
    f0 = HZ(key); on = int(np.argmax(np.abs(x) > .06 * np.abs(x).max())); s = x[on + 240:on + 240 + 24000]; F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 131072)); f = np.fft.rfftfreq(131072, 1 / FS); F *= C.lw(np.maximum(f, 20)) * (f > 60)
    pk = sorted((i for i in range(2, len(F) - 2) if F[i] == F[i - 2:i + 3].max() and F[i] > .03 * F.max() and f[i] < 14000), key=lambda i: -F[i]); sel = []
    for i in pk:
        if all(abs(f[i] - f[j]) > .12 * f0 for j in sel): sel.append(i)
    r = [f[i] / f0 for i in sel[:6]]; main = next((q for q in r for n in (1, 2, 4) if abs(q / n - 1) < .03), None)
    if main is None:
        if not force: return None
        main = 1.; r = [1.] + r
    c0 = min((1, 2, 4), key=lambda n: abs(main / n - 1)); T = int(sec * FPS); o = [main] + [q for q in r if q != main][:3]; P = Y.partials(x, f0, o, T); top = P.max(0); big = max(top[0], *(top[1:] / 1.5)) if len(top) > 1 else top[0]; W = {}                       # a partial can be far louder than the note itself (Tinker Bell: 20 dB)
    I = dict(format="n8wave-instrument", version=1, waves=[], zones=[], vibrato=dict(delay=.35, depth=0, rate=5.5, ramp=.3), release=rel, layers=[], noise=0.)
    def wave(n):
        if n not in W: W[n] = Y.add_wave(I, C.quantise(np.sin(2 * np.pi * n * (np.arange(32) + .5) / 32)).tolist())
        return W[n]
    I["zones"] = [dict(root=key, key=key, lo=0, hi=127, error=0, wave=[[0, wave(c0)]], level=[1.], volume=C.simplify((P[:, 0] / big).tolist()), trim=1.)]
    for i, q in enumerate(o[1:], 1):
        if top[i] < .06 * top[0] and i > 1: continue
        n = next(n for n in (1, 2, 4, 8) if q / n < 1.5 or n == 8); I["layers"].append(dict(ratio=round(q / n, 5), cycles=n, wave=[[0, wave(n)]], gain=round(float(top[i] / big), 3), volume=C.simplify((P[:, i] / top[i]).tolist())))
    return C.calm(I)
def ring(I):
    """Notes that still sound when the analysis ends go on falling at the same pace instead of stopping."""
    for z in I["zones"]:
        v = [x for x in z["volume"]]
        while v and v[-1] == 0: v.pop()
        if z.get("loop") is not None or len(v) < 100 or v[-1] < .03: continue
        d = 20 * np.log10(v[-1]); s = min(-.02, (d - 20 * np.log10(v[-60])) / 60); hold = max(1, int(round(1.5 / -s)))
        while d > -36 and len(v) < 900: d -= 1.5; v += [round(float(10 ** (d / 20)), 4)] * hold
        z["volume"] = v + [0.]
    return I
HIGH = {8, 9, 10, 13, 72, 74, 78, 112}
def up(I):
    """The same sound with every waveform holding two waves, played an octave lower: reaches notes up to 6,100 Hz, for instruments that live up there.  Only seven harmonics are left, all that can be heard at that height."""
    if I.get("transpose"): return I
    def two(w): F = np.fft.rfft(w); F[8:] = 0; y = np.fft.irfft(F, 32); return C.quantise(np.r_[y[::2], y[::2]]).tolist()
    J = copy.deepcopy(I); own_ = {w for L in I["layers"] for _, w in L.get("wave", [])}; J["transpose"] = -12; n0 = len(J["waves"])
    for z in J["zones"]: z["wave"] = [[a, w + n0] for a, w in z["wave"]]; z["lo"] = z["lo"] and z["lo"] - 12; z["hi"] = z["hi"] if z["hi"] == 127 else z["hi"] - 12
    J["waves"] += [two(w) for w in I["waves"]]
    for L in J["layers"]:
        if "cycles" not in L: continue
        if L["cycles"] < 8: L["cycles"] *= 2; L["wave"] = [[0, L["wave"][0][1] + n0]]
        else: L["ratio"] = round(2 * L["ratio"], 5)
    used = sorted({w for z in J["zones"] for _, w in z["wave"]} | {w for L in J["layers"] for _, w in L.get("wave", [])}); m = {w: i for i, w in enumerate(used)}; J["waves"] = [J["waves"][w] for w in used]
    for q in J["zones"] + [L for L in J["layers"] if L.get("wave")]: q["wave"] = [[a, m[w]] for a, w in q["wave"]]
    return J
def steady(an): g = np.asarray(an["gain"]); return 20 * np.log10(np.median(g[100:160]) / g.max() + 1e-6) > -10 if len(g) > 110 else False
def spectral(an, fam, stages, rel, pr):
    K = sorted(an); mid = an[K[len(K) // 2]]; held = np.median([steady(a) for a in an.values()]) > .5; I = C.build("", an, 1 if held else stages, "lead" if held else "x", seconds=1. if held else 2.6 if pr in FOLLOW else 1.8, release=rel); I["layers"] = []; I = ring(Y.fold(C.calm(I)))
    if held:                                                                                        # one loudness curve for all keys, with the start of the source
        g = np.median([np.asarray(a["gain"])[:100] for a in an.values()], 0); e = float(np.median(g[30:90])); n = int(np.argmax(g[:60] >= .7 * e)); n = min(n, dict(lead=1, organ=1, keys=1, wind=4, brass=4, strings=12, pad=24).get(fam, 4)); pk = min(1.6, max(1., float(g[n:n + 14].max()) / e))
        v = [round(10 ** (-18 * (1 - (i + .5) / n) / 20), 3) for i in range(n)] + [round((1 + (pk - 1) * .5 ** (i / 5)) / pk, 3) for i in range(24)]; v = C.simplify([min(1., q) for q in v])
        for z in I["zones"]: z["volume"] = v; z["loop"] = len(v) - 1
    I["vibrato"] = dict(delay=.35, depth=min(14, I["vibrato"]["depth"]) if held and fam in ("wind", "strings", "brass", "pad", "lead") else 0, rate=I["vibrato"]["rate"] or 5.5, ramp=.3); return I
def far(I, src, keys, T):
    """Distance from the source at three keys, both at the same loudness."""
    d = []
    for k, x in zip(keys, src):
        y = play(I, [(6, T - 40, k + I.get('transpose', 0), 1.)], T); n = min(len(x), len(y)); a, b = x[:n], y[:n]; d.append(distance(a / (np.sqrt((gm.kweight(a) ** 2).mean()) + 1e-9), b / (np.sqrt((gm.kweight(b) ** 2).mean()) + 1e-9)))
    return float(np.mean(d))
def make(a):
    sf, bk, pr, name = a; fam = FAM[pr]; key = f"gs{pr:03d}" + (f"v{bk}" if bk else "")
    if pr >= 119: I = EFFECTS[pr]()
    else:
        ks = zones(pr); x = sound(sf, [(.2 + 4.2 * i, 3.4, (bk, pr), k, 100) for i, k in enumerate(ks)]); cut = lambda i, a=.15, b=3.4: x[int((a + 4.2 * i) * FS):int((.2 + b + 4.2 * i) * FS)]; rel = dict(strings=.1, pad=.15, bell=.2, keys=.06, plucked=.06, wind=.05, brass=.05).get(fam, .04)
        an = {k: A.analyse(cut(i), HZ(k), seconds=3., kmax=80, fast=True) for i, k in enumerate(ks) if np.abs(cut(i)).max() > 1e-4}; c = {}
        c["waves"] = spectral(an, fam, "adaptive" if pr in FOLLOW and not bk else 1, rel, pr); j = [len(ks) // 4, len(ks) // 2, 3 * len(ks) // 4]
        if pr in BELLS: b = partial_bell(name, cut(len(ks) // 2), ks[len(ks) // 2], 2.4 if pr in (9, 10, 14, 98, 112) else 1.4, rel); c.update(partials=b) if b else None
        if fam in ("organ", "lead", "pad", "brass", "bass", "strings"): c["octave below"] = dict(spectral({k: A.analyse(cut(i), HZ(k) / 2, seconds=3., kmax=80, fast=True) for i, k in enumerate(ks)}, fam, 1, rel, pr), transpose=-12)       # drawbars, fifths and sub-oscillators have partials between the harmonics
        T = 110; src = [cut(i, .1)[:int(T / FPS * FS)] for i in j]; d = {q: far(I, src, [ks[i] for i in j], T) for q, I in c.items()}; how = min(d, key=lambda q: d[q] + (.8 if q == 'octave below' else 0)); I = c[how]; I["construction"] = how; I["distance_db"] = round(d[how], 2); I["others"] = {q: round(z, 2) for q, z in d.items()}
        if pr in ENSEMBLE and how != "partials": I["layers"] = [dict(cents=ENSEMBLE[pr][0], gain=ENSEMBLE[pr][1], delay=1)]
        if pr in HIGH: I = up(I)
        if pr in FOLLOW and not bk: I["layers"] = [dict(cents=3, gain=.4)]
    I.update(key=key, name=name, category="keys" if fam == "organ" else fam, program=pr, bank=bk, provenance=SRC if pr < 119 else "Written by hand for this project.", about="General MIDI " + str(pr + 1) + (f", variation {bk}" if bk else "")); return I
def hand(vol, noise=None, loop=False, pitch=None, trem=None, wave=None, rel=.1, arp=None):
    I = dict(format="n8wave-instrument", version=1, waves=[wave or Y.SINE], zones=[dict(root=60, key=60, lo=0, hi=127, wave=[[0, 0]], volume=C.simplify(vol), trim=1., level=[1.])], vibrato=dict(delay=9, depth=0, rate=5, ramp=1), release=rel, layers=[], construction="hand")
    if loop: I["zones"][0]["loop"] = len(vol) - 1
    for k, v in (("noise_voice", noise), ("pitch", pitch), ("tremolo", trem), ("arp", arp)):
        if v: I[k] = v
    return I
rise = lambda n, db=36: [10 ** (-db * (1 - (i + 1) / n) / 20) for i in range(n)]
EFFECTS = {119: lambda: hand(rise(50) + [1, .5, .2, .05, 0], 10), 120: lambda: hand([.3, .8, 1, .8, .5, .25, .1, 0], 5), 121: lambda: hand([.2, .5, .9, 1, .9, .7, .5, .35, .2, .1, .05, 0], 6), 122: lambda: hand(rise(50, 18), 5, True, None, dict(depth=12, rate=.18), rel=.5),
    123: lambda: hand([.6, 1, 1, .8, .5, 0, 0, .6, 1, 1, .7, .3, 0, 0, .8, 1, .6, 0], None, False, [[0, 3600], [4, 4300], [7, 3500], [11, 4200], [14, 4400], [17, 3700]]), 124: lambda: hand([1., 1.], None, True, None, None, None, .03, dict(notes=[24, 28], speed=2)), 125: lambda: hand([.8, 1.], 1.5, True, None, dict(depth=16, rate=11)), 126: lambda: hand(rise(30, 12), 8, True, None, dict(depth=3, rate=9), rel=.4), 127: lambda: hand([1, 1, .8, .6] + [.5 * .5 ** (i / 9) for i in range(50)] + [0], 3)}
#     keys of the drum channel; noise = clock as a multiple of middle C, tone = longest second of sound
PERC_NOISE = {54: 12, 58: 4, 69: 12, 70: 12, 73: 5, 74: 5, 82: 12, 29: 6, 30: 5}; PERC_TONE = {27: .3, 31: .15, 32: .1, 33: .1, 34: .5, 56: .4, 60: .3, 61: .4, 62: .2, 63: .4, 64: .5, 65: .4, 66: .5, 67: .5, 68: .5, 71: .2, 72: .8, 75: .15, 76: .2, 77: .2, 78: .3, 79: .4, 80: .3, 81: 1.6, 83: .8, 84: 1.5, 85: .1, 86: .4, 87: .8}
PERC_NAME = {27: "High Q", 29: "Scratch push", 30: "Scratch pull", 31: "Sticks", 32: "Square click", 33: "Metronome click", 34: "Metronome bell", 54: "Tambourine", 56: "Cowbell", 58: "Vibraslap", 60: "High bongo", 61: "Low bongo", 62: "Mute high conga", 63: "Open high conga", 64: "Low conga", 65: "High timbale", 66: "Low timbale", 67: "High agogo", 68: "Low agogo", 69: "Cabasa", 70: "Maracas", 71: "Short whistle", 72: "Long whistle", 73: "Short guiro", 74: "Long guiro", 75: "Claves", 76: "High wood block", 77: "Low wood block", 78: "Mute cuica", 79: "Open cuica", 80: "Mute triangle", 81: "Open triangle", 82: "Shaker", 83: "Jingle bell", 84: "Bell tree", 85: "Castanets", 86: "Mute surdo", 87: "Open surdo"}
def drum_sound(sf, k):
    m = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); m.tracks.append(tr); tr += [mido.Message("note_on", channel=9, note=k, velocity=100, time=96), mido.Message("note_off", channel=9, note=k, time=600), mido.MetaMessage("end_of_track", time=1500)]
    with tempfile.TemporaryDirectory() as d: m.save(d + "/a.mid"); subprocess.run(["fluidsynth", "-ni", "-r", str(FS), "-g", ".5", "-R", "0", "-C", "0", "-F", d + "/a.wav", sf, d + "/a.mid"], check=True, capture_output=True); return wf.read(d + "/a.wav")[1].astype(float).mean(1) / 32768
def percussion(a):
    sf, k = a; x = drum_sound(sf, k); on = int(np.argmax(np.abs(x) > .06 * np.abs(x).max())); p = 60.
    if k in PERC_NOISE:
        e = np.array([np.sqrt((x[on + int(i / FPS * FS):on + int((i + 1) / FPS * FS)] ** 2).mean()) for i in range(60)]); e /= e.max(); n = int(np.argmax(e < .05)) if (e < .05).any() else 60; I = hand(e[:max(2, n)].tolist() + [0.], PERC_NOISE[k])
    else:
        s = x[on:on + 9600]; F = np.abs(np.fft.rfft(s * np.hanning(len(s)), 131072)); f = np.fft.rfftfreq(131072, 1 / FS); skin = k in (60, 61, 62, 63, 64, 65, 66, 78, 79, 86, 87); F *= (1 if skin else C.lw(np.maximum(f, 20))) * (f > 50) * (f < (1200 if skin else 6000)); p = 69 + 12 * np.log2(f[int(np.argmax(F))] / 440)
        while p > 98: p -= 12
        I = partial_bell("", np.r_[np.zeros(2400), x[on:]], p, max(.12, PERC_TONE[k]), .03, True); I["construction"] = "partials"
        if p > 78: I = up(I)                                                                          # whistles, bells: reach an octave higher
    I.update(key=f"gsp{k}", name=PERC_NAME[k], category="percussion", drum=k, pitch_key=round(float(p), 2), provenance=SRC, about=f"Drum channel, key {k}"); return I
def own(I): 
    if "drum" not in I: return gm.level_own(I, I.get("transpose", 0))
    y = gm.kweight(np.r_[play(I, [(6, 60, I["pitch_key"] + I.get("transpose", 0), 1.)], 110, level=.05), np.zeros(FS)]); return I["key"], gm.loudest(y, .1, 1.7, int(.1 * FS))
def src_level(a): sf, bk, pr, v = a; y = gm.kweight(sound(sf, [(.1 + 1.6 * i, .9, (bk, pr), k, v) for i, k in enumerate(gm.K)])); return (bk, pr, v), [gm.loudest(y, .1 + 1.6 * i, 1.3 + 1.6 * i) for i in range(len(gm.K))]
def attack(a):
    sf, bk, pr = a; y = sound(sf, [(.1 + 1.2 * i, .9, (bk, pr), k, 100) for i, k in enumerate((48, 60, 72))]); o = []
    for i in range(3): e = np.sqrt(np.convolve(y[int((.1 + 1.2 * i) * FS):int((1. + 1.2 * i) * FS)] ** 2, np.ones(480) / 480, "valid")[::80]); o.append(int(np.argmax(e >= .7 * np.median(np.sort(e)[-60:])) / 10))
    return (bk, pr), int(np.median(o))
if __name__ == "__main__":
    sf = sys.argv[2]; N = presets(sf)
    if sys.argv[1] == "names": [print(*k, n) for k, n in sorted(N.items())]; sys.exit()
    have = {I["key"]: I for I in json.load(open(OUT))} if OUT.exists() else {}
    with Pool(4) as p:
        if sys.argv[1] == "ring": json.dump([(up if have[k].get('program') in HIGH else dict)(ring(have[k]) if have[k]["construction"] in ("waves", "octave below") else have[k]) for k in sorted(have)], open(OUT, "w"), separators=(",", ":"))
        elif sys.argv[1] == "instruments":
            J = [tuple(map(int, x.split(":"))) for x in sys.argv[3:]] or [(0, q) for q in range(128)]
            for I in p.imap_unordered(make, [(sf, b, q, N[b, q]) for b, q in J], 1): have[I["key"]] = I; print(I["key"], I["name"], I["construction"], I.get("others"), len(I["waves"]), len(I["zones"]), "held" if I["zones"][0].get("loop") is not None else "", flush=True)
            json.dump([have[k] for k in sorted(have)], open(OUT, "w"), separators=(",", ":"))
        elif sys.argv[1] == "percussion":
            for I in p.imap_unordered(percussion, [(sf, k) for k in (*PERC_NOISE, *PERC_TONE)], 1): have[I["key"]] = I; print(I["key"], I["name"], I["pitch_key"], len(I["layers"]))
            json.dump([have[k] for k in sorted(have)], open(OUT, "w"), separators=(",", ":"))
        else:
            P = sorted({(I["bank"], I["program"]) for I in have.values() if "program" in I}); J = [(sf, b, q, v) for b, q in P for v in (100, 50)]; g = p.map_async(src_level, J, 4); w = p.map_async(own, have.values(), 1); at = p.map_async(attack, [(sf, b, q) for b, q in P], 4); g = dict(g.get()); mid = lambda L: float(np.median([x for x in L[3:11] if x > -60] or [-60])); k = lambda b, q: f"gs{q:03d}" + (f"v{b}" if b else ""); gm.SF = sf
            json.dump(dict(about="K-weighted loudness (dB) of the loudest 0.2 s of a note: programs of GeneralUser GS 2.0.3 at velocity 100 (FluidSynth gain .5), how strongly velocity acts (2 = squared), and our instruments made from them at track gain .05 and full velocity.", keys=gm.K, gm={k(b, q): g[b, q, 100] for b, q in P}, velocity={k(b, q): round(min(2.2, max(1.2, (mid(g[b, q, 100]) - mid(g[b, q, 50])) / 6.02)), 2) for b, q in P}, attack={k(*a): v for a, v in at.get()}, own=dict(w.get()), drums_gm=gm.drum_gm(), names={k(b, q): N[b, q] for b, q in P}), open(LEV, "w"), separators=(",", ":")); print("levels", len(P))
