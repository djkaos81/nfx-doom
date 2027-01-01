# SPDX-License-Identifier: GPL-2.0-or-later
"""Drum kits for the console and the wavetable engine, each drum fitted to one of GeneralUser GS: kits.py SOUNDFONT [KIT ...]  ->  instruments/kits.json
A drum is up to three cheap things at once: a pattern on the console's noise channel (period, loudness, colour for every picture), one of the three 1-bit samples that every song has anyway, and a body, a sine with its own pitch and loudness curve on one wavetable voice.
Tried are all combinations that make sense for the kind of drum; the nearest to the recording is kept.  A help for choosing, not a verdict: the ear decides."""
import sys, json, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / x) for x in ("a2/lib", "a2/importers", "a2/library", "renderer", "instruments")]
import numpy as np, scipy.signal as ss, mido, tempfile, subprocess, scipy.io.wavfile as wf; from multiprocessing import Pool
import gs, compile as C, cores as c, post, drums as D; from distance import distance; from song import render; from arrange import SMP, OFS; from player import FULL
FS = 48000; FPS = c.FPS; H = FS / FPS; OUT = R / "instruments/kits.json"; SF = None
KIT = dict(standard=0, room=8, power=16, electronic=24, tr808=25, jazz=32, brush=40, orchestra=48); KEYS = [35, 36, 37, 38, 39, 40, 41, 42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53, 55, 57, 59]; SHAKE = {54: "Tambourine", 69: "Cabasa", 70: "Maracas", 82: "Shaker"}       # the same in every kit, noise channel only, and every other drum wins over them
ROLE = {35: "kick", 36: "kick", 37: "tick", 38: "snare", 39: "snare", 40: "snare", 41: "tom3", 42: "hat", 43: "tom3", 44: "hat", 45: "tom2", 46: "open", 47: "tom2", 48: "tom1", 49: "crash", 50: "tom1", 51: "open", 52: "crash", 53: "open", 55: "crash", 57: "crash", 59: "open"}
NAME = {35: "Kick 2", 36: "Kick", 37: "Side stick", 38: "Snare", 39: "Clap", 40: "Snare 2", 41: "Low tom 2", 42: "Closed hi-hat", 43: "Low tom", 44: "Pedal hi-hat", 45: "Mid tom 2", 46: "Open hi-hat", 47: "Mid tom", 48: "High tom 2", 49: "Crash", 50: "High tom", 51: "Ride", 52: "China", 53: "Ride bell", 55: "Splash", 57: "Crash 2", 59: "Ride 2"}
NOW = {35: "kick", 36: "kick", 37: "tick", 38: "snare", 39: "snare", 40: "snare", 41: "tom3", 42: "hat", 43: "tom3", 44: "hat", 45: "tom2", 46: "open", 47: "tom2", 48: "tom1", 49: "crash", 50: "tom1", 51: "hat", 52: "crash", 53: "metal", 55: "crash", 57: "crash", 59: "hat"}          # what the converter played until now
ROLE.update({k: "shake" for k in SHAKE}); NAME.update(SHAKE); NOW.update({k: "hat" for k in SHAKE})
E = np.geomspace(150, 15000, 21)
def source(a):
    sf, pr, k, v = a; m = mido.MidiFile(ticks_per_beat=480); tr = mido.MidiTrack(); m.tracks.append(tr); tr += [mido.Message("program_change", channel=9, program=pr), mido.Message("note_on", channel=9, note=k, velocity=v, time=96), mido.Message("note_off", channel=9, note=k, time=1900), mido.MetaMessage("end_of_track", time=400)]
    with tempfile.TemporaryDirectory() as d: m.save(d + "/a.mid"); subprocess.run(["fluidsynth", "-ni", "-r", str(FS), "-g", ".5", "-R", "0", "-C", "0", "-F", d + "/a.wav", sf, d + "/a.mid"], check=True, capture_output=True); x = wf.read(d + "/a.wav")[1].astype(float).mean(1) / 32768
    on = int(np.argmax(np.abs(x) > .02 * np.abs(x).max())); return x[max(0, on - 48):][:int(2.1 * FS)]
def bands(x, n):
    """Energy in the bands for every picture."""
    x = np.r_[x, np.zeros(int((n + 2) * H) + 2048)]; w = np.hanning(1024); f = np.fft.rfftfreq(1024, 1 / FS); o = np.zeros((n, len(E) - 1))
    for u in range(n): s = int(u * H); F = np.abs(np.fft.rfft(x[max(0, s - 112):][:1024] * w)) ** 2 / (w ** 2).sum() / 512; o[u] = [F[(f >= a) & (f < b)].sum() for a, b in zip(E, E[1:])]
    return o
def templates():
    """What the noise channel makes at loudness 15: energy in the bands for every period and both colours."""
    o = {}
    for m in (0, 1):
        for p in range(16): a = np.zeros((40, 15), np.int64); a[:, 8] = 100; a[:, 13] = -1; a[:, 10:13] = p, m, 15; x = post.console(post.to48(c.apu(a, SMP, OFS, int(40 / FPS * c.GRID) + 8, 0))); o[p, m] = bands(x, 36)[6:].mean(0)
    return o
def body(x, role, n):
    """Pitch and loudness of the lowest strong tone, picture by picture."""
    lo, hi = dict(kick=(32, 260), snare=(110, 420), tick=(250, 2600), tom1=(60, 520), tom2=(50, 450), tom3=(40, 400)).get(role, (60, 400)); b, a = ss.butter(2, [lo * .8, min(hi * 1.3, 9000)], "bp", fs=FS); L = 4096; y = np.r_[np.zeros(L), ss.lfilter(b, a, x), np.zeros(int(n * H) + L)]; f = np.fft.rfftfreq(16384, 1 / FS); fr = []; am = []
    for u in range(n):
        w = 1600 if u < 3 or role == "tick" else 3200; s = int(L + (u + .5) * H); q = y[s - w // 2:s + w // 2] * np.hanning(w); F = np.abs(np.fft.rfft(q, 16384)); ok = (f > lo) & (f < hi); i = int(np.argmax(F * ok)); fr.append(f[i]); am.append(F[i] / (np.hanning(w).sum() / 2))
    fr, am = np.array(fr), np.array(am); g = am > .04 * am.max(); last = int(np.nonzero(g)[0].max()) + 1 if g.any() else 0; fr, am = fr[:last], am[:last]
    if last < 2: return None
    for u in range(1, last): fr[u] = np.clip(fr[u], fr[u - 1] * .6, fr[u - 1] * 1.02)                                   # skins fall, they do not jump up
    return fr, am
def noise(x, T, n, low, role):
    B = np.sqrt(bands(x, n)); mid = np.sqrt(E[1:] * E[:-1]); W = (mid > low) * np.sqrt(C.aw(mid) if hasattr(C, "aw") else 1); seg = [s for s in ((0, 1), (1, 3), (3, 8), (8, 20), (20, 90)) if s[0] < n]; out = []
    for a, b in seg:
        b = min(b, n); best = None
        for (p, m), t in T.items():
            if m and role not in ("tick", "open", "crash", "hat", "shake"): continue
            t = np.sqrt(t); v = np.clip((B[a:b] * t * W ** 2).sum(1) / (t * t * W ** 2).sum(), 0, 1); r = (((B[a:b] - v[:, None] * t) * W) ** 2).sum() * (1.15 if m else 1)
            if best is None or r < best[0]: best = (r, p, m, v)
        out += [(best[1], float(v), best[2]) for v in best[3]]
    v = np.array([q[1] for q in out]) * 15; k = int(np.argmax(v)); v[k:] = np.minimum.accumulate(np.convolve(np.r_[v[k:], v[-1], v[-1]], [.5, .3, .2], "valid") if len(v) - k > 6 else v[k:])[:len(v) - k]; v = np.round(v).astype(int).clip(0, 15); e = int(np.nonzero(v)[0].max()) + 1 if v.any() else 0
    return [[p, int(q), m] for (p, _, m), q in zip(out[:e], v[:e])]
def instrument(fr, am, key, name):
    p = 69 + 12 * np.log2(fr[-1] / 440); I = gs.hand((am / am.max()).tolist() + [0.], pitch=[[u, round(float(1200 * np.log2(f / fr[-1])), 0)] for u, f in enumerate(fr)] if fr.max() / fr[-1] > 1.01 else None, rel=.03); I.update(key="body-" + key, name=name, category="percussion", pitch_key=round(float(p), 2), provenance=gs.SRC); return I
def ours(name, d, T, v=1.):
    D.NOISE[name] = [tuple(q) for q in d["noise"]]; D.ROLE[name] = d["role"]; D.DMC.pop(name, None)
    if d.get("sample"): D.DMC[name] = tuple(d["sample"])
    b = d.get("body"); S = dict(frames=T, loop=None, bars=[0], instruments={"b": b["instrument"]} if b else {}, tracks=[dict(instrument="b", gain=b["gain"], notes=[dict(t=0, d=T, p=b["instrument"]["pitch_key"], v=v)])] if b else [], drums=[(0, name, v)]); return render(S)[0]
ld = lambda z: gs.gm.loudest(gs.gm.kweight(np.r_[np.zeros(4800), z, np.zeros(FS)]), 0, 1.5, int(.1 * FS))
def fit(a):
    kit, k, x, T = a; role = ROLE[k]; key = f"{kit}:{k}"; e = np.array([np.sqrt((x[int(i * H):int((i + 1) * H)] ** 2).mean()) for i in range(120)]); n = int(np.nonzero(e > .012 * e.max())[0].max()) + 1; n = min(n, 88 if role in ("crash", "open") else 60); L = min(len(x), int((n + 6) * H)); ref = x[:L]; Tn = int(L / H) + 2; c_ = []
    b = body(x, role, n) if role in ("kick", "snare", "tick", "tom1", "tom2", "tom3") else None; un = 1.
    if b:
        I = instrument(*b, key, f"{NAME[k]} body"); cal = render(dict(frames=20, loop=None, bars=[0], instruments={"b": dict(gs.hand([1., 1.], loop=True), pitch_key=60)}, tracks=[dict(instrument="b", gain=.05, notes=[dict(t=0, d=20, p=60, v=1.)])], drums=[]))[0]; un = .05 / np.abs(cal[4800:]).max()
    for smp in [None] + ([(0, r) for r in (15, 13)] if role == "kick" else [(1, 15), (1, 13)] if role == "snare" else [(2, 15), (2, 14), (2, 13), (2, 11)] if role.startswith("tom") else []):
        for wb in ((1, 0) if b else (0,)):
            if not wb and role in ("kick", "tom1", "tom2", "tom3") and not smp: continue
            if wb and smp and role != "snare": continue                                            # two low sounds of different origin beat against each other: every stroke would be differently loud (measured 4 dB)
            d = dict(role=role, noise=noise(x, T, n, 1.7 * b[0].max() if b and (wb or smp) else 0, role), sample=smp, name=NAME[k])
            if wb: want = float(b[1].max() * un); d["body"] = dict(instrument=I, gain=round(min(FULL, want), 4))
            y = ours(key, d, Tn); drive = 0; rate = lambda: c_.append((distance(ref, y[:L]) + .35 * wb + .1 * bool(smp) + 1. * abs(ld(ref) - ld(y)), d, y)); rate()
            for _ in range(5):                                                                         # as loud as the recording, as far as the channels allow
                g = 10 ** (float(np.clip(ld(ref) - ld(y), -6, 8)) / 20)
                if abs(g - 1) < .06: break
                d = dict(d, noise=[[p_, int(np.clip(round(v * g), 0, 15)) if v else 0, m] for p_, v, m in d["noise"]])
                if wb:
                    B, w = d["body"], d["body"]["gain"] * g
                    if w > 1.05 * FULL and drive < 3: drive += 1; B = dict(instrument=dict(I, waves=[C.quantise(np.tanh((1, 1.6, 3, 6)[drive] * np.sin(2 * np.pi * (np.arange(32) + .5) / 32))).tolist()]))        # louder than one voice can be: a fuller wave, as an overdriven sine (a second voice in step would drift apart while the pitch falls)
                    d["body"] = dict(B, gain=round(min(FULL, w), 4))
                y = ours(key, d, Tn); rate()
    q, d, y = min(c_, key=lambda z: z[0]); old = render(dict(frames=Tn, loop=None, bars=[0], instruments={}, tracks=[], drums=[(0, NOW[k], 1.)]))[0]; g = 10 ** ((ld(ref) - ld(old)) / 20)
    d["fit_db"] = round(distance(ref, y[:L]), 2); d["before_db"] = round(distance(ref, g * old[:L]), 2); d["loud"] = [ld(ref), ld(y)]; return key, d
if __name__ == "__main__":
    sf = sys.argv[1]; want = sys.argv[2:] or list(KIT); T = templates(); J = json.load(open(OUT)) if OUT.exists() else dict(about="", kits={}, drums={})
    with Pool(4) as p:
        jobs = [(k, q) for k in want for q in KEYS] + [("standard", q) for q in SHAKE if "standard" in want]; X = dict(zip(jobs, p.map(source, [(sf, KIT[k], q, 100) for k, q in jobs], 4))); same = {}; todo = []
        seen = {}
        for (k, q) in jobs:
            h = (ROLE[q], np.round(X[k, q][:20000] * 3000).astype(int).tobytes()); same[k, q] = seen.setdefault(h, (k, q))
        todo = [(k, q, X[k, q], T) for k, q in jobs if same[k, q] == (k, q)]; print(len(jobs), "drums,", len(todo), "different", flush=True)
        for key, d in p.imap_unordered(fit, todo, 1): J["drums"][key] = d; print(key, d["name"], "before", d["before_db"], "now", d["fit_db"], "sample" if d["sample"] else "", f"body {d['body']['gain']}" if d.get("body") else "", len(d["noise"]), d["loud"], flush=True)
    for k in want: J["kits"][k] = {str(q): "%s:%d" % same[k, q] for q in KEYS} | {str(q): f"standard:{q}" for q in SHAKE}
    J["about"] = "Drum kits fitted to GeneralUser GS 2.0.3 by S. Christian Collins (free for any use) by a2/library/kits.py. noise: [period, loudness, colour] for every picture at MIDI velocity 100."; json.dump(J, open(OUT, "w"), separators=(",", ":"))
