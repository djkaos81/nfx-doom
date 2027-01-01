# SPDX-License-Identifier: GPL-2.0-or-later
"""Standard MIDI file -> common music format, with a report.  Nothing is left out silently.
usage: midi.py SONG.mid SONG.json BANK.json [--map CHANNEL_OR_TRACK_NAME=INSTRUMENT ...] [--gain .05]
Understood: tempo and metre changes, velocity, sustain, sostenuto and soft pedal, pitch bend with its range (RPN 0), fine and coarse tuning (RPN 1, 2, master tuning), volume, expression, master volume, programs, sound banks of
GS, GM2 and XG, drums on any channel that the file makes a drum channel, GM/GS/XG reset messages, portamento, modulation wheel, pressure and GS vibrato depth as vibrato of the note, level of single drums (GS), markers loopStart/loopEnd.
Approximated: panning (the console is mono), vibrato in four depths, volume steps finer than half a decibel.  Reported and ignored: everything else.  The full table: a3/docs/MIDI-SUPPORT.md"""
import sys, json, math, pathlib, collections, bisect; import mido; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "instruments")); sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "a2/lib")); import drums as DK, sounds; FPS = 39375000 / 22 / 29780.5
FAMILY = "piano piano harpsi piano epiano epiano harpsi clav celesta glock celesta vibes wood wood tubular koto organ organ organ organ organ reed reed reed guitar guitar guitar guitar muted dist dist dist contrabass synbass synbass synbass slap slap synbass acid violin violin cello contrabass strings pizz harp timpani strings strings pad pad choir choir choir synbrass trumpet trumpet horn trumpet horn trumpet synbrass synbrass clarinet clarinet clarinet clarinet oboe oboe clarinet clarinet flute flute flute flute flute flute flute flute square super flute reed fifth choir fifth lead pad pad super choir glass ring pad glass glass pad celesta glass glass ring talk ring koto koto koto koto koto reed violin reed celesta clang tom wood timpani tom tom shaker shaker shaker shaker laser clang laser shaker shaker".split()
BETTER = {6: "cembalo", 7: "clav", 10: "musicbox", 21: "accordion", 22: "harmonica", 23: "accordion", 24: "nylon", 25: "steel", 26: "clean", 27: "clean", 29: "drive", 30: "heavy", 32: "contrabass", 33: "finger", 34: "picked", 35: "fretless", 36: "thumb", 37: "thumb", 43: "bowbass", 49: "slowstr", 52: "aahs", 53: "oohs", 54: "oohs", 55: "hit", 57: "trombone", 58: "tuba", 61: "brass", 64: "sax", 65: "sax", 66: "sax", 67: "sax", 69: "enghorn", 70: "bassoon", 72: "piccolo", 75: "panflute", 81: "lead", 104: "sitar", 105: "banjo"}          # used when the bank has them
LEVEL = dict(lead=.036, bass=.066, strings=.014, pad=.012, keys=.022, plucked=.028, brass=.030, wind=.034, bell=.020, percussion=.060); OWN_LEVEL = dict(violin=.036, cello=.026, horn=.026, dist=.020, muted=.026, organ=.018)     # what the parts of our own pieces were mixed at
DRUM = {35: "kick", 36: "kick", 37: "tick", 38: "snare", 39: "snare", 40: "snare", 41: "tom3", 42: "hat", 43: "tom3", 44: "hat", 45: "tom2", 46: "open", 47: "tom2", 48: "tom1", 49: "crash", 50: "tom1", 51: "hat", 52: "crash", 54: "hat", 69: "hat", 70: "hat", 82: "hat", 83: "metal", 53: "metal", 55: "crash", 56: "metal", 57: "crash", 59: "hat", 75: "drip", 76: "drip", 80: "metal", 81: "metal"}; NEAR = {54: "tambourine", 69: "cabasa", 70: "maracas", 82: "shaker", 83: "jingle bell", 39: "hand clap", 51: "ride cymbal", 53: "ride bell", 55: "splash cymbal", 59: "ride cymbal", 76: "wood block", 80: "triangle", 81: "triangle"}
MIX = 0.; MELODY = 4.; CHORDS = 1.5                                                                                # dB: our level against the synthesizer's at gain .05; how far melody lines are lifted, and thick chords lowered
try: GM = json.load(open(pathlib.Path(__file__).with_name("gm-levels.json")))
except OSError: GM = None
try: GS = sounds.levels()
except OSError: GS = None
def variation(bank, b, pr):
    """The instrument of the Roland GS set for a sound bank and program: the variation itself, else the main variation of its group, else the General MIDI sound, as on a Sound Canvas."""
    return next(k for k in ([f"gs{pr:03d}v{q}" for q in (b, b // 8 * 8) if q] + [f"gs{pr:03d}"]) if k in bank or k == f"gs{pr:03d}")
def smooth(L):
    """Loudness over the keyboard without the dips of beating voices; keys without sound take the value of the nearest one that has."""
    ok = [i for i, x in enumerate(L) if x > -60]
    if not ok: return None
    L = [L[min(ok, key=lambda j: abs(i - j))] for i in range(len(L))]; m = [sorted(L[max(0, i - 1):i + 2])[len(L[max(0, i - 1):i + 2]) // 2] for i in range(len(L))]; return [sum(m[max(0, i - 1):i + 2]) / len(m[max(0, i - 1):i + 2]) for i in range(len(m))]
def at(L, p):
    k = GM["keys"]; x = min(max((p - k[0]) / (k[1] - k[0]), 0), len(k) - 1.001); i = int(x); return L[i] + (L[i + 1] - L[i]) * (x - i)
def drum_level(p, d, v, gain, GM=GM):
    """Strength of a drum of the console, so that it is as loud against the parts as on a General MIDI synthesizer; what the console cannot do stays at the end of its range."""
    if not GM or str(p) not in GM["drums_gm"]: return round(v, 3)
    a, b = GM["drums_own"]["1.0"].get(d), GM["drums_own"]["0.5"].get(d); x = GM["drums_gm"][str(p)] + 40 * math.log10(max(v, .02) * 1.27) + MIX + 20 * math.log10(max(gain, 1e-4) / .05)
    return round(min(.55 if p in (54, 69, 70, 82) else 1., max(.12, 10 ** ((x - a) / 20))), 3)
def drum_amp(c, t): a = c["amp"]; return max(.05, a[bisect.bisect_right([q[0] for q in a], t) - 1][1])
WHEEL = (12, 24, 47)                                                                                               # cents: the vibrato depths that notes are made with; 47 is the Sound Canvas's depth with the wheel fully up
IGNORED = {5: "portamento time", 71: "resonance", 72: "release time", 73: "attack time", 74: "brightness", 75: "decay time", 76: "vibrato rate", 77: "vibrato depth", 78: "vibrato delay", 91: "reverb", 92: "tremolo depth", 93: "chorus", 94: "delay effect", 95: "phaser depth", 88: "high resolution velocity", 2: "breath controller", 4: "foot controller", 8: "balance", 32: "sound bank, second half"}
KITS = {0: "Standard", 1: "Standard 2", 8: "Room", 16: "Power", 24: "Electronic", 25: "TR-808", 26: "Dance", 32: "Jazz", 40: "Brush", 48: "Orchestra", 56: "Sound effects"}
NRPN = {(1, 8): "vibrato rate", (1, 9): "vibrato depth", (1, 10): "vibrato delay", (1, 32): "brightness", (1, 33): "resonance", (1, 99): "attack time", (1, 100): "decay time", (1, 102): "release time"}
KIT_OF = {0: "standard", 1: "standard", 8: "room", 16: "power", 24: "electronic", 25: "tr808", 26: "tr808", 32: "jazz", 40: "brush", 48: "orchestra"}      # sets made by a2/library/kits.py
def sysex(d):
    """What a system exclusive message asks for: (kind, values), or ('', name)."""
    d = tuple(d)
    if d[:1] == (0x7E,) and d[2:3] == (9,): return "reset", {1: "GM", 2: "GM", 3: "GM2"}.get(d[3], "GM")
    if d[:1] == (0x7F,) and d[2:4] == (4, 1) and len(d) > 5: return "volume", (d[4] | d[5] << 7) / 16383
    if d[:1] == (0x7F,) and d[2:4] == (4, 3) and len(d) > 5: return "tune", ((d[4] | d[5] << 7) - 8192) / 8192
    if d[:1] == (0x7F,) and d[2:4] == (4, 4) and len(d) > 5: return "tune", float(d[5] - 64)
    if d[:1] == (0x43,) and d[2:3] == (0x4C,) and d[3:6] == (0, 0, 0x7E): return "reset", "XG"
    if d[:1] == (0x41,) and d[2:4] == (0x42, 0x12) and len(d) >= 9:
        a = d[4:7]; v = d[7:-1]; ch = lambda x: 9 if x == 0 else x - 1 if x < 10 else x
        if a == (0x40, 0, 0x7F) or a == (0, 0, 0x7F): return "reset", "GS"
        if a == (0x40, 0, 4): return "volume", v[0] / 127
        if a == (0x40, 0, 0) and len(v) == 4: return "tune", ((v[0] << 12 | v[1] << 8 | v[2] << 4 | v[3]) - 1024) / 1000
        if a == (0x40, 0, 5): return "tune", float(v[0] - 64)
        if a[0] == 0x40 and a[1] & 0xF0 == 0x10 and a[2] == 0x15: return "drums", (ch(a[1] & 15), v[0])
        if a[0] == 0x40 and a[1] == 1 and a[2] >= 0x30: return "", "a setting of the reverb or chorus unit"
        if a[0] == 0x40 and a[1] & 0xF0 in (0x10, 0x20, 0x40): return "", "a setting of a single part (GS)"
        return "", "another GS setting"
    return "", "text on the display" if d[:1] == (0x41,) and d[2:3] == (0x45,) else "a message for other equipment"
def quick(I, n):
    """The instrument with a start of at most n pictures; for parts whose notes are over before a slow start is."""
    J = dict(I, zones=[dict(z) for z in I["zones"]])
    for z in J["zones"]:
        v = z["volume"]; full = .7 * max(v[:40]); a = next(i for i, x in enumerate(v) if x >= full)
        if a <= n: continue
        z["volume"] = [round(full * 10 ** (-18 * (1 - (i + .5) / n) / 20), 4) for i in range(n)] + v[a:]; d = a - n
        for k in ("loop",): z.get(k) is not None and z.update({k: z[k] - d})
        if z.get("vloop"): z["vloop"] = [max(0, q - d) for q in z["vloop"]]
        z["wave"] = [[max(0, q - d) if q else 0, w] for q, w in z["wave"]]
    return J
def strengthen(S, most=3, over=1.5):
    """A solo line that should be louder than one voice can be gets two voices locked half a step apart (6 dB more).  Not for parts with pitch bends: the two halves would drift apart.  The parts that need it most, `most` of them; returns their names."""
    from player import FULL; c = []
    for i, t in enumerate(S["tracks"]):
        I = S["instruments"][t["instrument"]]; ns = t["notes"]; e = I.get("velocity") or 1.; g = t["gain"] * I.get("gain", 1.) / FULL; cover = set().union(*(range(n["t"], n["t"] + n["d"]) for n in ns)); busy = sum(n["d"] for n in ns) / max(1, len(cover)); x = sum(max(0., 20 * math.log10(max(1e-6, g * n["v"] ** e)) - over) * n["d"] for n in ns)
        if x > 60 and busy < 1.15 and not any(q.get("phase") for q in I["layers"]) and not any("bend" in n for n in ns): c.append((x, i))
    T = list(S["tracks"]); ins = dict(S["instruments"]); o = []
    for _, i in sorted(c, reverse=True)[:most]:
        t = T[i]; k = t["instrument"] + "-double"; I = ins[t["instrument"]]; ins[k] = dict(I, layers=[dict(gain=1., wave_shift=0, phase=3)]); T[i] = dict(t, instrument=k, gain=t["gain"] / 2, lanes=1); o.append(k)
    return dict(S, tracks=T, instruments={t["instrument"]: ins[t["instrument"]] for t in T}), o
OWN = dict(zip((0, 4, 6, 7, 8, 9, 10, 11, 12, 14, 16, 21, 22, 24, 25, 26, 28, 29, 30, 32, 33, 34, 35, 36, 38, 40, 42, 43, 45, 46, 47, 48, 49, 52, 53, 55, 56, 57, 58, 60, 61, 62, 65, 68, 69, 70, 71, 72, 73, 75, 80, 81, 89, 104, 105, 107),
               "piano epiano cembalo clav celesta glock musicbox vibes wood tubular organ accordion harmonica nylon steel clean muted drive heavy contrabass finger picked fretless thumb synbass violin cello bowbass pizz harp timpani strings slowstr aahs oohs hit trumpet trombone tuba horn brass synbrass sax oboe enghorn bassoon clarinet piccolo flute panflute square super pad sitar banjo koto".split()))
def mixed(bank, own, prefer=OWN):
    """The General MIDI bank with instruments of our own library in the places where there is a true counterpart, and the loudness tables that go with it: (bank, levels) for load(..., levels=).
    Each note keeps the loudness of the General MIDI set, so only the sound of the instrument changes."""
    B, L = dict(bank), {k: dict(v) if isinstance(v, dict) else v for k, v in GS.items()}
    for pr, k in prefer.items():
        g = f"gs{pr:03d}"
        if g in B and k in own and k in GM["own"]: B[g] = own[k]; L["own"][g] = GM["own"][k]; L["attack"][g] = GM["attack"].get(str(pr), 99)
    return B, L
def load(path, bank, assign=None, gain=.05, title=None, melody=None, levels=None, kits=True):
    """bank: {key: instrument}.  Returns (song, report).  With gm-levels.json beside this file every note gets the loudness that a General MIDI synthesizer gives it; melody = dB by which single melody lines are lifted.
    A bank with the instruments gs000..gs127 plays every program and GS variation with its own instrument, balanced after the same set."""
    gs = "gs000" in bank and GS is not None; LV = dict(levels or GS, drums_own=GM["drums_own"]) if gs else GM
    m = mido.MidiFile(path); W = collections.Counter(); ev = []; tempo = [(0, 0., 500000)]; metre = [(0, 4)]
    for ti, tr in enumerate(m.tracks):
        t = 0
        for o, x in enumerate(tr): t += x.time; ev.append((t, ti, o, x))
    ev.sort(key=lambda e: (e[0], e[3].type not in ("set_tempo", "time_signature"), not (e[3].type == "note_off" or e[3].type == "note_on" and not e[3].velocity), e[3].type == "note_on", e[1], e[2])); tpb = m.ticks_per_beat; marks = {}
    for t, _, _, x in ev:
        if x.type == "set_tempo": a = tempo[-1]; tempo.append((t, a[1] + (t - a[0]) * a[2] / tpb / 1e6, x.tempo))
        elif x.type == "time_signature": metre.append((t, 4 * x.numerator / x.denominator))
        elif x.type == "marker": marks[x.text.lower()] = t
    ticks = [a[0] for a in tempo]
    def sec(t): a = tempo[bisect.bisect_right(ticks, t) - 1]; return a[1] + (t - a[0]) * a[2] / tpb / 1e6
    fr = lambda t: int(round(sec(t) * FPS)); end = max(t for t, _, _, x in ev); last = max([t for t, _, _, x in ev if x.type in ("note_off", "note_on")] + [1]); end = min(end, last + 4 * tpb); C = {}
    def ch(k, ti): return C.setdefault(k, dict(prog=0, bank=0, nextbank=0, lsb=0, wheel=0., rng=2., fine=0., coarse=0, vol=100, exp=127, mod=0, press=0, deep=0, ped=False, soft=False, porta=False, ptime=0, prev=None, sost=set(), rpn=[127, 127], nrpn=None, again=collections.Counter(), on={}, held=[], curve=[(0, 0.)], amp=[(0, 1.)], modc=[(0, 0)], notes=[], track=ti, drum=k == 9, kit=0, dlev={}))
    glob = dict(vol=1., tune=0., mode="")
    def bend(c, t): c["curve"].append((t, c["wheel"] * c["rng"] + c["fine"] + (0 if c["drum"] else c["coarse"] + glob["tune"])))
    def loud(c, t): c["amp"].append((t, (c["vol"] / 100 * c["exp"] / 127 * glob["vol"]) ** 2))
    def wobble(c, t): c["modc"].append((t, min(127, max(0, c["mod"] + c["press"] + c["deep"]))))
    def bank_of(c):
        """The variation number the way the Sound Canvas counts it."""
        if glob["mode"] == "XG": return 0
        return c["lsb"] if c["nextbank"] == 121 else c["nextbank"]
    names = {}; err = []
    def close(c, n, t): n["end"] = t; c["notes"].append(n)
    for t, ti, _, x in ev:
        if x.type == "track_name" and len({y.channel for y in m.tracks[ti] if hasattr(y, "channel")}) < 2: names[ti] = x.name
        if x.is_meta:
            if x.type not in ("track_name", "set_tempo", "time_signature", "marker", "end_of_track", "key_signature", "text", "copyright", "lyrics", "midi_port", "channel_prefix", "instrument_name", "cue_marker"): W[f"meta event {x.type} is ignored"] += 1
            continue
        if x.type == "sysex":
            q, v = sysex(x.data)
            if q == "reset":
                glob["mode"] = v
                for c in C.values(): c.update(bank=0, nextbank=0, lsb=0, prog=0, vol=100, exp=127, mod=0, press=0, deep=0, wheel=0., rng=2., fine=0., coarse=0, porta=False, soft=False, rpn=[127, 127]); bend(c, t); loud(c, t); wobble(c, t)
            elif q == "volume": glob["vol"] = v; [ch(k, ti) for k in range(16)]; [loud(c, t) for c in C.values()]
            elif q == "tune": glob["tune"] = v; [ch(k, ti) for k in range(16)]; [bend(c, t) for c in C.values()]
            elif q == "drums": ch(v[0], ti)["drum"] = v[1] > 0; W[f"channel {v[0] + 1} becomes a {'drum' if v[1] else 'melody'} channel"] += 1
            else: W[f"system exclusive: {v}, ignored"] += 1
            continue
        if not hasattr(x, "channel"): W[f"{x.type} is ignored"] += 1; continue
        c = ch(x.channel, ti); k = x.type
        if k == "note_on" and x.velocity:
            for n in [n for n in c["held"] if n["p"] == x.note]: c["held"].remove(n); close(c, n, t)
            if x.note in c["on"]: close(c, c["on"].pop(x.note), t); c["again"][x.note] += 1; W[f"channel {x.channel + 1}: the same key was struck twice without being released"] += 1
            n = c["on"][x.note] = dict(t=t, p=x.note, v=x.velocity * (.75 if c["soft"] else 1), prog=(c["bank"] if gs else 0, c["prog"]), track=ti, drum=c["drum"], kit=c["prog"])
            if c["porta"] and c["prev"] is not None and c["prev"] != x.note and not c["drum"]: n["slide"] = (c["prev"], c["ptime"])
            c["prev"] = x.note
        elif k in ("note_off", "note_on"):
            if c["again"][x.note]: c["again"][x.note] -= 1; continue                                    # belongs to the first of two strokes, which has ended already
            n = c["on"].pop(x.note, None)
            if n: (c["held"].append(n) if c["ped"] or x.note in c["sost"] else close(c, n, t))
        elif k == "program_change":
            c["prog"] = x.program; c["bank"] = bank_of(c)
            if glob["mode"] == "XG" and c["nextbank"] in (126, 127) or c["nextbank"] == 120: c["drum"] = True
            elif c["nextbank"] == 121: c["drum"] = False
            if glob["mode"] == "XG" and c["lsb"] and not c["drum"]: W[f"channel {x.channel + 1}: XG variation {c['lsb']}; the General MIDI program is used"] += 1
        elif k == "pitchwheel": c["wheel"] = x.pitch / (8191 if x.pitch > 0 else 8192); bend(c, t)
        elif k == "aftertouch": glob["mode"] == "GS" or (c.update(press=x.value * .4), wobble(c, t)); glob["mode"] == "GS" and W.update([f"channel {x.channel + 1}: channel pressure, without effect on a Sound Canvas too"])
        elif k == "control_change":
            v = x.value; q = x.control
            if q == 64:
                c["ped"] = v >= 64
                if not c["ped"]: [close(c, n, t) for n in c["held"] if n["p"] not in c["sost"]]; c["held"] = [n for n in c["held"] if n["p"] in c["sost"]]
            elif q == 66:
                if v >= 64: c["sost"] = c["sost"] or set(c["on"])
                else: s = c["sost"]; c["sost"] = set(); r = [n for n in c["held"] if n["p"] in s and not c["ped"]]; [(c["held"].remove(n), close(c, n, t)) for n in r]
            elif q in (7, 11): c["vol" if q == 7 else "exp"] = v; loud(c, t)
            elif q == 1: c["mod"] = v; wobble(c, t)
            elif q == 67: c["soft"] = v >= 64
            elif q == 65: c["porta"] = v >= 64
            elif q == 5: c["ptime"] = v
            elif q == 84: c["prev"] = v; c["once"] = True
            elif q == 99: c["nrpn"] = [v, (c["nrpn"] or [0, 127])[1]]; c["rpn"] = [127, 127]            # a manufacturer's own parameter: the data entry that follows is not a bend range
            elif q == 98: c["nrpn"] = [(c["nrpn"] or [127, 0])[0], v]; c["rpn"] = [127, 127]
            elif q == 101: c["rpn"][0] = v; c["nrpn"] = None
            elif q == 100: c["rpn"][1] = v; c["nrpn"] = None
            elif q in (6, 38, 96, 97):
                r = tuple(c["rpn"]) if c["nrpn"] is None else None; st = (q == 96) - (q == 97)
                if r == (0, 0): c["rng"] = min(24., float(v)) if q == 6 else int(c["rng"]) + v / 100 if q == 38 else min(24., max(0., c["rng"] + st)); bend(c, t)
                elif r == (0, 1): c["fine14"] = v << 7 if q == 6 else c.get("fine14", 8192) & ~127 | v if q == 38 else min(16383, max(0, c.get("fine14", 8192) + st)); c["fine"] = (c["fine14"] - 8192) / 8192; bend(c, t)
                elif r == (0, 2): c["coarse"] = v - 64 if q == 6 else c["coarse"] + st; bend(c, t)
                elif r == (0, 5): W[f"channel {x.channel + 1}: depth range of the modulation wheel, ignored"] += 1
                elif r: pass                                                                            # (127, 127): no parameter is chosen
                elif q == 6 and c["nrpn"] == [1, 9]: c["deep"] = max(0, (v - 64) * .6); wobble(c, t)
                elif q == 6 and c["nrpn"][0] == 26: c["dlev"][c["nrpn"][1]] = v
                elif q == 6 and tuple(c["nrpn"]) in NRPN: v != 64 and W.update([f"channel {x.channel + 1}: {NRPN[tuple(c['nrpn'])]} (GS), ignored"])
                elif q == 6: W[f"channel {x.channel + 1}: {'setting of a single drum' if 20 <= c['nrpn'][0] <= 31 else 'special parameter %d/%d' % tuple(c['nrpn'])}, ignored"] += 1
            elif q == 10: v != 64 and W.update([f"channel {x.channel + 1}: panning; the console is mono"])
            elif q == 123 or 124 <= q <= 127: [(c["held"].append(n) if c["ped"] else close(c, n, t)) for n in c["on"].values()]; c["on"].clear(); c["again"].clear()   # keys are let go; the pedal still holds them
            elif q == 120: [close(c, n, t) for n in list(c["on"].values()) + c["held"]]; c["on"].clear(); c["held"] = []; c["again"].clear()
            elif q == 121: c.update(ped=False, soft=False, porta=False, exp=127, wheel=0., mod=0, press=0, rpn=[127, 127], nrpn=None, sost=set()); [close(c, n, t) for n in c["held"]]; c["held"] = []; bend(c, t); loud(c, t); wobble(c, t)
            elif q == 0 and gs: c["nextbank"] = v
            elif q == 0: v and W.update([f"channel {x.channel + 1}: sound bank {v}; the General MIDI program is used"])
            elif q == 32: c["lsb"] = v; v and glob["mode"] not in ("XG", "GM2") and c["nextbank"] != 121 and W.update([f"channel {x.channel + 1}: second half of the bank number ({v}: a choice between Sound Canvas models), ignored"])
            else: q in (72, 73, 74, 75, 76, 77, 78, 71) and v == 64 or q in (91, 92, 93, 94, 95) and not v or W.update([f"channel {x.channel + 1}: {IGNORED.get(q, f'controller {q}')} is ignored"])
        else: W[f"channel {x.channel + 1}: {k} is ignored"] += 1
    for c in C.values(): [close(c, n, end) for n in list(c["on"].values()) + c["held"]]
    def values(L, a, b, f):
        """Controller curve between two ticks, in pictures from the start of the note."""
        ks = [q[0] for q in L]; i = bisect.bisect_right(ks, a) - 1; o = {0: f(L[i][1])}; f0 = fr(a)
        for q in L[i + 1:]:
            if q[0] >= b: break
            o[fr(q[0]) - f0] = f(q[1])
        return sorted(o.items())
    tracks = []; used = {}; drums = []; perc = collections.defaultdict(list); rep = collections.Counter()
    for k in sorted(C):
        c = C[k]; g = collections.defaultdict(list)
        if any(n["drum"] for n in c["notes"]):
            for q, m_ in sorted(collections.Counter(n["kit"] for n in c["notes"] if n["drum"]).items()): q and W.update([f"channel {k + 1}: drum kit {q + 1} ({KITS.get(q, 'unknown')}), {m_} hits; played with the {KIT_OF.get(q, 'standard') if kits and DK.KITS else 'standard'} kit"])
            for n in sorted((n for n in c["notes"] if n["drum"]), key=lambda n: n["t"]):
                if n["p"] in c["dlev"]: n["v"] = max(1., min(127., n["v"] * c["dlev"][n["p"]] / 100))          # level of this one drum
                d = DRUM.get(n["p"]); own = f"gsp{n['p']}"
                kd = DK.KITS.get(KIT_OF.get(n["kit"], "standard"), {}).get(str(n["p"])) if kits and gs else None
                if kd:                                                                                # a drum of the fitted kits: noise and sample on the console, the body on a voice of its own
                    a_ = (n["v"] / 100) ** 2 * drum_amp(c, n["t"]); drums.append((fr(n["t"]), kd, max(.05, a_ * gain / .05))); rep["drum hits"] += 1; err.append(abs(sec(n["t"]) * 1000 - fr(n["t"]) / FPS * 1000)); b_ = DK.BODY.get(kd)
                    if b_ and a_ > .08: I_ = b_["instrument"]; bank.setdefault(I_["key"], I_); perc[I_["key"]].append(dict(t=fr(n["t"]), d=max(2, len(I_["zones"][0]["volume"])), p=I_["pitch_key"], v=a_ * b_["gain"] / .05))
                    continue
                if gs and own in bank and own in LV["own"] and n["p"] not in (54, 69, 70, 82):                                          # percussion with an instrument of its own; shakers stay on the console's noise channel, because they play all the time and would take voices from the melodies
                    x = LV["drums_gm"].get(str(n["p"]), LV["drums_gm"]["56"]) - LV["own"][own] + 40 * math.log10(max(n["v"] / 100, .02)) + 20 * math.log10(max(drum_amp(c, n["t"]), 1e-3)); perc[own].append(dict(t=fr(n["t"]), d=max(2, len(bank[own]["zones"][0]["volume"])), p=bank[own]["pitch_key"] + bank[own].get("transpose", 0), v=10 ** (x / 20))); rep["drum hits"] += 1; continue
                if n["p"] in NEAR: W[f"drum: the {NEAR[n['p']]} is played as '{d}'"] += 1
                if not d: W[f"drum key {n['p']} has no counterpart and is left out"] += 1; continue
                v = drum_level(n["p"], d, n["v"] / 127, gain * drum_amp(c, n["t"]), LV)
                if d == "snare" and v < .4: d = "brush"; v = drum_level(n["p"], d, n["v"] / 127, gain * drum_amp(c, n["t"]), LV)
                drums.append((fr(n["t"]), d, v)); rep["drum hits"] += 1; err.append(abs(sec(n["t"]) * 1000 - fr(n["t"]) / FPS * 1000))
            for ns in perc.values():                                                                  # a new stroke ends the one before on the same drum
                ns.sort(key=lambda x: x["t"])
                for x, y in zip(ns, ns[1:]): x["d"] = max(1, min(x["d"], y["t"] - x["t"]))
            for ins, ns in sorted(perc.items()): m_ = max(n["v"] for n in ns); used[ins] = bank[ins]; tracks.append(dict(name=bank[ins]["name"], instrument=ins, gain=round(gain * m_, 5), melody=False, notes=[dict(n, v=round(max(.02, n["v"] / m_), 4)) for n in ns], channel=k + 1, program=0, polyphony=1, priority=0))
            perc.clear()
        for n in c["notes"]: n["drum"] or g[n["prog"], n["track"]].append(n)
        for ((bk, pr), ti), ns in sorted(g.items()):
            ins = variation(bank, bk, pr) if gs else (assign or {}).get(names.get(ti)) or (assign or {}).get(str(k + 1)) or (BETTER.get(pr) if BETTER.get(pr) in bank else FAMILY[pr])
            if ins not in bank: raise KeyError(f"channel {k + 1}: no instrument '{ins}' in the bank")
            key = ins; I = bank[ins]; wh = [q[0] for q in c["modc"]]
            used[key] = I; out = []
            for n in sorted(ns, key=lambda n: (n["t"], n["p"])):
                a, b = fr(n["t"]), fr(n["end"]); err.append(abs(sec(n["t"]) * 1000 - a / FPS * 1000)); be = values(c["curve"], n["t"], n["end"], lambda v: v); am = values(c["amp"], n["t"], n["end"], lambda v: v); x = dict(t=a, d=max(2, b - a), p=n["p"], v=round(n["v"] / 127, 3), am=am)
                w = WHEEL[-1] * c["modc"][bisect.bisect_right(wh, (n["t"] + n["end"]) / 2) - 1][1] / 127
                if w >= WHEEL[0] / 2 and I["category"] != "percussion": x["wob"] = w
                if any(abs(v) > .004 for _, v in be):
                    if len(be) == 1: x["p"] = round(n["p"] + be[0][1], 3)                              # the wheel does not move: simply another pitch
                    else: x["bend"] = [[0, round(be[0][1] * 100, 1)]] + [q for (f0, v0), (f1, v1) in zip(be, be[1:]) for q in ([[f1 - 1, round(v0 * 100, 1)]] if f1 - f0 > 1 else []) + [[f1, round(v1 * 100, 1)]]]
                    rep["notes with a bend"] += 1
                if "slide" in n:
                    e_ = (n["slide"][0] - n["p"]) * 100; g_ = max(2, int(round(abs(e_) / 1200 * .01 * 1.06 ** n["slide"][1] * FPS)))                # seconds an octave; the Sound Canvas's own table is not published
                    o_ = x.get("bend", [[0, 0.]]); ip = lambda f: next((v0 + (v1 - v0) * (f - f0) / max(1, f1 - f0) for (f0, v0), (f1, v1) in zip(o_, o_[1:]) if f0 <= f <= f1), o_[-1][1]); x["bend"] = [[f, round(ip(f) + e_ * max(0, 1 - f / g_), 1)] for f in sorted({0, min(g_, x["d"] - 1), *[q[0] for q in o_]})]; rep["notes with portamento"] += 1
                if x["p"] + (I.get("transpose") or 0) + max([v for _, v in x.get("bend", [[0, 0]])]) / 100 > 102.5: rep["too high"] += 1
                out.append(x); rep["notes"] += 1
            if I.get("noise_voice"):                                                                  # several keys of a noise at the same moment are one noise
                m_ = {}
                for x in out: m_[x["t"]] = max(m_.get(x["t"], x), x, key=lambda y: (y["v"], y["p"]))
                if len(m_) < len(out): W[f"channel {k + 1}: {len(out) - len(m_)} notes of '{I['name']}' struck together with another one are left out, because noise has no pitch"] += 1; out = list(m_.values())
            top = max([v for x in out for _, v in x["am"]]) or 1.                                    # volume and expression: the loudest value goes to the track, the rest to the notes
            dur = sorted(x["d"] for x in out)[len(out) // 2]; n = max(1, min(dur // 4, LV["attack"].get(ins if gs else str(pr), 99) if LV else 99)); q = quick(I, n) if I.get("construction") != "hand" else I
            if not I.get("noise_voice") and any(x.get("noise") for x in q["layers"]): q["layers"] = [x for x in q["layers"] if not x.get("noise")]       # breath noise on every note of a dense arrangement is only hiss
            if q["zones"] != I["zones"] or q["layers"] != I["layers"]: key += f"-quick{n}"; used.pop(ins, None) if not any(x["instrument"] == ins for x in tracks) else None; used[key] = q
            lift = 0.; level = gain / .05 * OWN_LEVEL.get(ins, LEVEL.get(I.get("category"), .03))
            if LV and smooth(LV["own"].get(ins, [-99])) and smooth(LV["gm"].get(ins if gs else str(pr), [-99])):
                # loudness of every note as on a General MIDI synthesizer: program and pitch as measured, velocity squared
                g_, o_ = smooth(LV["gm"][ins if gs else str(pr)]), smooth(LV["own"][ins]); ve = LV["velocity"][ins] if gs else 2; busy = sum(x["d"] for x in out) / max(1, len(set().union(*(range(x["t"], x["t"] + x["d"]) for x in out)))); mid = sorted(x["p"] for x in out)[len(out) // 2]
                cat = I.get("category"); solo = cat in ("lead", "brass", "wind") or pr in (6, 8, 9, 11, 40, 41, 42)
                if solo and busy < 1.5 and mid >= (48 if cat == "brass" and pr != 58 else 57): lift = MELODY if melody is None else melody
                elif busy >= 1.5 or pr in (48, 49, 50, 51): lift = -CHORDS
                a = [10 ** ((max(-14, min(14, at(g_, x["p"]) - at(o_, x["p"]))) + MIX + lift) / 20) * (x["v"] * 1.27) ** ve for x in out]; m = max(a); level = gain * m; e = 1 / (I.get("velocity") or 1.)
                for x, y in zip(out, a): x["v"] = round(max(.02, y / m) ** e, 4)
            if I.get("transpose"):
                for x in out: x["p"] += I["transpose"]
            for x in out:
                am = [(f, v / top) for f, v in x.pop("am")]; q = [am[0]]; [q.append(y) for y in am[1:] if y[1] <= 0 or q[-1][1] <= 0 or abs(20 * math.log10(y[1] / q[-1][1])) >= .5]
                if len(q) > 1 or q[0][1] < .98: x["amp"] = [[f, round(v, 4)] for f, v in q]; rep["notes with a loudness curve"] += len(q) > 1
            e = sorted([(x["t"], 1) for x in out] + [(x["t"] + x["d"], -1) for x in out]); q = mx = 0
            for _, s in sorted(e): q += s; mx = max(mx, q)
            T_ = dict(name=names.get(ti) or f"Channel {k + 1}", instrument=key, gain=round(level * top, 5), melody=lift > 0, notes=out, channel=k + 1, program=pr, polyphony=mx); wb = [x for x in out if "wob" in x]; ws = sorted(x["wob"] for x in wb for _ in range(1 + x["d"] // 30))
            if wb and (len(wb) >= 3 or sum(x["d"] for x in wb) >= .05 * sum(x["d"] for x in out)):               # one more instrument with a deeper vibrato for the notes played with the wheel; more than one depth a part would only cost memory
                w = min(WHEEL, key=lambda q: abs(q - ws[len(ws) // 2])); J = used[key]; k2 = f"{key}-wheel{w}"; J = used[k2] = dict(J, name=J["name"] + ", modulation wheel", vibrato=dict(J["vibrato"], depth=min(60, J["vibrato"]["depth"] + w), delay=.05)); still = [x for x in out if "wob" not in x]; rep["notes with the modulation wheel"] += len(wb)
                T_["notes"] = still; still and tracks.append(T_); T_ = dict(T_, instrument=k2, notes=wb); still or any(t["instrument"] == key for t in tracks) or used.pop(key, None)
            elif wb: W[f"channel {k + 1}: modulation wheel on {len(wb)} short notes only, left out"] += 1
            for x in out: x.pop("wob", None)
            tracks.append(T_)
    F = fr(end); bars = []; t = 0.
    for (a, b), nx in zip(metre, metre[1:] + [(end, 0)]):
        t = a
        while t < nx[0]: bars.append(fr(t)); t += b * tpb
    if rep["too high"]: W["notes above 3,051 Hz, the highest pitch of the engine; they are played at that pitch"] += rep.pop("too high")
    S = dict(format="n8wave-song", version=1, title=title or next((names[i] for i in sorted(names) if names[i]), pathlib.Path(path).stem), frames=F, loop=fr(marks["loopstart"]) if "loopstart" in marks else 0, instruments=used, tracks=tracks, drums=drums, sections=[[k, fr(v)] for k, v in sorted(marks.items(), key=lambda q: q[1])], bars=sorted(set(bars)))
    if "loopend" in marks: S["frames"] = fr(marks["loopend"])
    ev2 = sorted([(x["t"], 1) for tr in tracks for x in tr["notes"]] + [(x["t"] + x["d"], -1) for tr in tracks for x in tr["notes"]]); q = mx = 0
    for _, s in ev2: q += s; mx = max(mx, q)
    return S, dict(rep, tempo_changes=len(tempo) - 2 if len(tempo) > 1 else 0, seconds=round(F / FPS, 2), notes_at_once=mx, timing_error_ms=dict(mean=round(sum(err) / max(1, len(err)), 2), most=round(max(err, default=0), 2)), instruments={t["name"]: t["instrument"] for t in tracks}, warnings=[f"{k}" + (f" ({n} times)" if n > 1 else "") for k, n in W.items()])
if __name__ == "__main__":
    a = sys.argv[1:]; mp = {}; gain = .05
    while "--map" in a: i = a.index("--map"); k, v = a[i + 1].split("="); mp[k] = v; del a[i:i + 2]
    if "--gain" in a: i = a.index("--gain"); gain = float(a[i + 1]); del a[i:i + 2]
    S, r = load(a[0], {I.get("key", I["name"]): I for I in json.load(open(a[2]))["instruments"]}, mp, gain); json.dump(S, open(a[1], "w")); print(json.dumps(r, indent=1))
