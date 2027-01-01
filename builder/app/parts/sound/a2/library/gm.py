# SPDX-License-Identifier: GPL-2.0-or-later
"""Instruments for General MIDI programs that the hand-made library covers badly, taken from single notes of the FluidR3 GM soundfont (MIT licence), and the loudness of every
General MIDI program at every pitch, which the MIDI importer uses to balance the parts.  Needs FluidSynth and the soundfont (Debian: fluidsynth, fluid-soundfont-gm).
usage: gm.py instruments LIBRARY.json    writes a2/library/gm-instruments.json
       gm.py levels LIBRARY.json         writes a2/importers/gm-levels.json"""
import sys, json, pathlib, subprocess, tempfile; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "a2/lib"), str(R / "a2/importers")]
import numpy as np, scipy.io.wavfile as wf, scipy.signal as ss, mido, compile as C, layered as Y, analysis as A
from multiprocessing import Pool
SF = "/usr/share/sounds/sf2/FluidR3_GM.sf2"; FS = 48000; MIT = "Taken from single notes of the FluidR3 GM soundfont, Copyright (c) 2000-2002, 2008 Frank Wen, MIT licence: free to use and pass on with this notice."
#     key          name                    program category   notes used as key zones      s     release  about
NEW = dict(
 trombone  = ("Trombone",                  57, "brass",   (41, 48, 55, 62, 69),       0,   .05, "Full and dark, lower than the trumpet."),
 tuba      = ("Tuba",                      58, "brass",   (29, 36, 43, 50, 58),       0,   .05, "Round bass of the brass."),
 brass     = ("Brass section",             61, "brass",   (43, 50, 58, 66, 74, 82),   0,   .06, "Trumpets and trombones together. Accents and fanfares."),
 sax       = ("Alto saxophone",            65, "wind",    (50, 57, 64, 71, 79),       0,   .05, "Reedy solo voice."),
 bassoon   = ("Bassoon",                   70, "wind",    (36, 43, 50, 57, 65),       0,   .05, "Dry and dark, low woodwind."),
 enghorn   = ("English horn",              69, "wind",    (53, 60, 67, 74),           0,   .05, "A lower, softer oboe."),
 piccolo   = ("Piccolo",                   72, "wind",    (74, 81, 88, 95),           0,   .05, "High and piercing."),
 panflute  = ("Pan flute",                 75, "wind",    (60, 67, 74, 81, 89),       0,   .06, "Soft and hollow."),
 accordion = ("Accordion",                 21, "keys",    (48, 57, 66, 75, 84),       0,   .04, "Bright reeds, held notes."),
 harmonica = ("Harmonica",                 22, "wind",    (60, 67, 74, 82),           0,   .04, "Thin reed solo."),
 nylon     = ("Nylon guitar, recorded",    24, "plucked", (40, 48, 56, 64, 72, 80),   1.8, .08, "Soft classical guitar."),
 steel     = ("Steel guitar",              25, "plucked", (40, 48, 56, 64, 72, 80),   1.8, .08, "Folk guitar, brighter."),
 clean     = ("Clean electric guitar",     27, "plucked", (40, 48, 56, 64, 72, 80),   1.8, .05, "Electric guitar without distortion."),
 drive     = ("Overdriven guitar",         29, "lead",    (40, 47, 54, 61, 68, 76),   0,   .04, "Rock rhythm guitar."),
 heavy     = ("Heavy guitar",              30, "lead",    (40, 47, 54, 61, 68, 76),   0,   .04, "More distortion, for riffs and solos."),
 banjo     = ("Banjo",                    105, "plucked", (48, 55, 62, 69, 77),       1.0, .04, "Short, bright pluck."),
 finger    = ("Fingered bass",             33, "bass",    (28, 34, 40, 46, 53),       1.6, .04, "Electric bass, round."),
 picked    = ("Picked bass",               34, "bass",    (28, 34, 40, 46, 53),       1.6, .04, "Electric bass with a clear attack."),
 fretless  = ("Fretless bass",             35, "bass",    (28, 34, 40, 46, 53),       1.6, .05, "Singing electric bass."),
 thumb     = ("Slap bass, recorded",       36, "bass",    (28, 34, 40, 46, 53),       1.2, .04, "Funk bass."),
 bowbass   = ("Bowed double bass",         43, "strings", (28, 35, 42, 50),           0,   .08, "Low strings, long notes."),
 slowstr   = ("Slow strings",              49, "strings", (43, 52, 61, 70, 79, 88),   0,   .15, "Strings that swell in. Backgrounds."),
 aahs      = ("Choir, recorded",           52, "pad",     (48, 55, 62, 69, 77),       0,   .15, "Voices, 'ah'."),
 oohs      = ("Synth voice",               54, "pad",     (48, 57, 66, 75, 84),       0,   .15, "Soft voice."),
 hit       = ("Orchestra hit",             55, "brass",   (43, 52, 61, 70),           .8,  .06, "The whole orchestra in one stroke."),
 cembalo   = ("Harpsichord, recorded",      6, "keys",    (43, 52, 61, 70, 79, 88),   1.6, .04, "Real harpsichord strings."),
 musicbox  = ("Music box",                 10, "bell",    (60, 69, 78, 87, 96),       1.6, .2,  "Tiny and clear."),
 sitar     = ("Sitar",                    104, "plucked", (48, 55, 62, 70),           1.6, .08, "Buzzing strings."))
def fluid(notes, tail=.5, gain=.5):
    """notes: (start s, length s, program, key, velocity).  Dry, mono, 48 kHz."""
    T = 960; m = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); m.tracks.append(tr); ev = []
    for a, d, pr, k, v in notes: ev += [(int(a * T), 1, mido.Message("program_change", program=pr)), (int(a * T) + 2, 2, mido.Message("note_on", note=k, velocity=v)), (int((a + d) * T), 0, mido.Message("note_off", note=k))]
    t = 0
    for a, _, x in sorted(ev, key=lambda e: e[:2]): tr.append(x.copy(time=a - t)); t = a
    tr.append(mido.MetaMessage("end_of_track", time=int(tail * T)))
    with tempfile.TemporaryDirectory() as d: m.save(d + "/a.mid"); subprocess.run(["fluidsynth", "-ni", "-r", str(FS), "-g", str(gain), "-R", "0", "-C", "0", "-F", d + "/a.wav", SF, d + "/a.mid"], check=True, capture_output=True); return wf.read(d + "/a.wav")[1].astype(float).mean(1) / 32768
def make(key):
    name, pr, cat, keys, sec, rel, about = NEW[key]; x = fluid([(.2 + 4.2 * i, 3.4, pr, k, 100) for i, k in enumerate(keys)]); an = {k: A.analyse(x[int((.15 + 4.2 * i) * FS):int((.2 + 4.2 * i + 3.3) * FS)], 440 * 2 ** ((k - 69) / 12), seconds=sec + .2 if sec else 1.2, kmax=80) for i, k in enumerate(keys)}
    I = C.build(name, an, 1, "lead" if not sec else "x", seconds=sec or 1.6, release=rel); I["category"] = cat; I["layers"] = []
    I = Y.fold(C.calm(I))
    if not sec:                                                                # held notes: one loudness curve for all keys, with the attack time of the recording
        g = np.asarray(an[keys[len(keys) // 2]]["gain"]); e = float(np.median(g[20:56])); n = int(np.argmax(g[:40] >= .7 * e)); n = min(n, 1 if cat == "lead" else 2 if key in ("harmonica", "accordion", "brass") else 4 if cat in ("wind", "brass") else 12); pk = min(1.4, max(1., float(g[n:n + 12].max()) / e))
        v = [round(10 ** (-18 * (1 - (i + .5) / n) / 20) / 1, 3) for i in range(n)] + [round((1 + (pk - 1) * .5 ** (i / 5)) / pk, 3) for i in range(0, 24)]; v = C.simplify([min(1., x) for x in v])
        for z in I["zones"]: z["volume"] = v; z["loop"] = len(v) - 1
    I.update(key=key, about=about, provenance=MIT, program=pr); I["vibrato"] = dict(delay=.35, depth=min(14, I["vibrato"]["depth"]), rate=I["vibrato"]["rate"] or 5.5, ramp=.3); return I
K = list(range(24, 109, 6))
def kweight(x):
    y = ss.lfilter([1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, .73248077421585], x); return ss.lfilter([1., -2., 1.], [1, -1.99004745483398, .99007225036621], y)
def loudest(y, a, b, n=int(.2 * FS)): c = np.cumsum(np.r_[0, y[int(a * FS):int(b * FS)] ** 2]); return round(float(10 * np.log10((c[n::480] - c[:-n:480]).max() / n + 1e-10)), 1)
def level_gm(pr): y = kweight(fluid([(.1 + 1.6 * i, .9, pr, k, 100) for i, k in enumerate(K)])); return pr, [loudest(y, .1 + 1.6 * i, 1.3 + 1.6 * i) for i in range(len(K))]
def attack_gm(pr):
    """Pictures until a note of middle pitch has come within 3 dB of its loudness, median of three keys."""
    y = fluid([(.1 + 1.2 * i, .9, pr, k, 100) for i, k in enumerate((48, 60, 72))]); o = []
    for i in range(3): e = np.sqrt(np.convolve(y[int((.1 + 1.2 * i) * FS):int((1. + 1.2 * i) * FS)] ** 2, np.ones(480) / 480, "valid")[::80]); o.append(int(np.argmax(e >= .7 * np.median(np.sort(e)[-60:])) / 10))
    return pr, int(np.median(o))
def level_own(I, shift=0):
    """Loudness of an instrument of ours at track gain .05 and full velocity, through the exact engine."""
    from song import render; S = dict(frames=int(1.6 * len(K) * 60.0988) + 30, loop=None, instruments={"x": I}, tracks=[dict(instrument="x", gain=.05, notes=[dict(t=int((.1 + 1.6 * i) * 60.0988), d=54, p=k + shift, v=1.) for i, k in enumerate(K)])], drums=[], bars=[0]); y, _ = render(S); y = kweight(np.r_[y, np.zeros(FS)]); return I["key"], [loudest(y, .1 + 1.6 * i, 1.3 + 1.6 * i) for i in range(len(K))]
DR = "kick snare hat open tom1 tom2 tom3 crash tick metal drip gong".split()
def drum_gm():
    n = list(range(35, 82)); T = 480; m = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); m.tracks.append(tr); t = 0
    for i, k in enumerate(n): a = int((.1 + 1.2 * i) * 960); tr.append(mido.Message("note_on", channel=9, note=k, velocity=100, time=a - t)); tr.append(mido.Message("note_off", channel=9, note=k, time=240)); t = a + 240
    tr.append(mido.MetaMessage("end_of_track", time=960))
    with tempfile.TemporaryDirectory() as d: m.save(d + "/a.mid"); subprocess.run(["fluidsynth", "-ni", "-r", str(FS), "-g", ".5", "-R", "0", "-C", "0", "-F", d + "/a.wav", SF, d + "/a.mid"], check=True, capture_output=True); y = kweight(wf.read(d + "/a.wav")[1].astype(float).mean(1) / 32768)
    return {k: loudest(np.r_[y, np.zeros(FS)], .1 + 1.2 * i, 1.0 + 1.2 * i, int(.1 * FS)) for i, k in enumerate(n)}
def drum_own(kinds):
    from song import render; o = {}
    for v in (1., .5): y, _ = render(dict(frames=80 * len(kinds) + 90, loop=None, instruments={}, tracks=[], drums=[(6 + 80 * i, k, v) for i, k in enumerate(kinds)], bars=[0])); y = kweight(np.r_[y, np.zeros(FS)]); o[str(v)] = {k: loudest(y, (6 + 80 * i) / 60.0988, (80 + 80 * i) / 60.0988, int(.1 * FS)) for i, k in enumerate(kinds)}
    return o
if __name__ == "__main__":
    lib = {I["key"]: I for I in json.load(open(sys.argv[2]))["instruments"]}; new = R / "a2/library/gm-instruments.json"; new.exists() and lib.update({I["key"]: I for I in json.load(open(new))}); lib = list(lib.values())
    with Pool(4) as p:
        if sys.argv[1] == "instruments": 
            o = {I["key"]: I for I in json.load(open(new))} if new.exists() else {}
            for I in p.imap_unordered(make, sys.argv[3:] or NEW, 1): o[I["key"]] = I                # names given: only these are made again
            json.dump([o[k] for k in NEW if k in o], open(new, "w"), separators=(",", ":")); print(len(o))
        else:
            import midi; kinds = sorted(set(midi.DRUM.values()) | {"brush"}); g = p.map_async(level_gm, range(120), 4); w = p.map_async(level_own, lib, 1); at = p.map_async(attack_gm, range(120), 4); json.dump(dict(about="K-weighted loudness (dB) of the loudest 0.2 s of a note: General MIDI programs at velocity 100 (FluidR3, FluidSynth gain .5), our instruments at track gain .05 and full velocity.", keys=K, gm=dict(g.get()), attack=dict(at.get()), own=dict(w.get()), drums_gm=drum_gm(), drums_own=drum_own(kinds)), open(R / "a2/importers/gm-levels.json", "w"), separators=(",", ":")); print("levels")
