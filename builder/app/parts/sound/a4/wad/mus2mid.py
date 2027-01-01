# SPDX-License-Identifier: GPL-2.0-or-later
"""MUS piece of a WAD -> standard MIDI file, with a beat and bar lines that fit the music (they let the compiler find what repeats).
mus2mid.py FILE.WAD PIECE OUT.mid [TICKS_PER_BEAT]"""
import sys, numpy as np, mido, wad
CTL = {1: 0, 2: 1, 3: 7, 4: 10, 5: 11, 6: 91, 7: 93, 8: 64, 9: 67}; SYS = {10: 120, 11: 123, 12: 126, 13: 127, 14: 121}
def beat(ev, lo=.3, hi=.75):
    """ticks of 1/140 s for a beat: the period at which note beginnings repeat best"""
    on = np.zeros(ev[-1][0] + 1); 
    for t, h, k, a, b in ev: on[t] += (k == "on") * (2 if h == 15 else 1)
    n = np.arange(len(on)); score = lambda T: sum(abs((on * np.exp(2j * np.pi * n * k / T)).sum()) for k in (1, 2, 4)); T = max(np.arange(lo * 140, hi * 140, .1), key=score)
    return float(max(np.arange(T - .2, T + .2, .01), key=score))
FPS = 60.0988
def convert(l, T=None, tidy=True):
    """tidy: a beat becomes a whole number of pictures (at most 1.5 % faster or slower), notes go to the nearest 24th of a beat, loudness to steps of about 1 dB, so that repeated bars are really equal and are stored once"""
    ev = wad.mus(l); T = T or beat(ev); PPQ = 480; m = mido.MidiFile(ticks_per_beat=PPQ); tr = mido.MidiTrack(); m.tracks.append(tr); tr.append(mido.MetaMessage("set_tempo", tempo=round((round(T / 140 * FPS) / FPS if tidy else T / 140) * 1e6))); last = 0; ch = {}; f = lambda t: round(t / T * 24) * 20 if tidy else round(t / T * PPQ)
    for t, h, k, a, b in ev:
        c = 9 if h == 15 else ch.setdefault(h, len(ch) + (len(ch) >= 9)); d = f(t) - last
        if k == "on": x = mido.Message("note_on", channel=c, note=a, velocity=min(127, max(1, round(b / 12) * 12 if tidy else b)), time=d)
        elif k == "off": x = mido.Message("note_off", channel=c, note=a, time=d)
        elif k == "bend": x = mido.Message("pitchwheel", channel=c, pitch=min(8191, (a - 128) * 64), time=d)
        elif k == "sys" and a in SYS: x = mido.Message("control_change", channel=c, control=SYS[a], value=0, time=d)
        elif k == "ctl" and a == 0: x = mido.Message("program_change", channel=c, program=b, time=d)
        elif k == "ctl" and a in CTL: x = mido.Message("control_change", channel=c, control=CTL[a], value=b, time=d)
        else: continue
        tr.append(x); last = f(t)
    tr.append(mido.MetaMessage("end_of_track", time=f(ev[-1][0]) - last)); return m, T
if __name__ == "__main__":
    m, T = convert(wad.lumps(sys.argv[1])[sys.argv[2]], float(sys.argv[4]) if len(sys.argv) > 4 else None); m.save(sys.argv[3]); print(sys.argv[2], f"beat {T} ticks = {60 * 140 / T:.1f} a minute, {m.length:.1f} s")
