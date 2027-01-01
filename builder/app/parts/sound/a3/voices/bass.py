# SPDX-License-Identifier: GPL-2.0-or-later
"""Low notes without the buzz of the 32 steps: a second voice plays the same waveform read half a step later (locked pair of the driver), so the first copies of the harmonics, around 32 times the note, cancel.  No change to the chip; one more voice for the part and two waveforms for one.
bass.py SOUNDFONT -> a3/voices/bass.json (distance from the recording, one voice against two)"""
import sys, json, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / x) for x in ("a3/voices", "a2/lib", "a2/library", "a2/importers", "renderer", "instruments")]
import numpy as np
def pair(I):
    """An instrument of one voice as a locked pair."""
    W = [np.asarray(w, float) for w in I["waves"]]; A = []; B = []
    for w in W:
        F = np.fft.rfft(w); F[-1] = 0; y = np.fft.irfft(np.r_[F, np.zeros(16)], 64) * 2; m = max(1., np.abs(y).max() / 127); A.append(np.round(y[0::2] / m).astype(int).tolist()); B.append(np.round(y[1::2] / m).astype(int).tolist())
    return dict(I, waves=A + B, layers=[dict(gain=1., wave_shift=len(W), phase=3)], gain=.5 * I.get("gain", 1.))
def deep(song, top=52, room=16):
    """Every part that stays low (median below `top`, one note at a time, no other layers) becomes a pair, as long as voices are left.  -> (song, names)"""
    import allocate as A; I = dict(song["instruments"]); T = []; made = []; free = room - A.voices(A.requests(song))
    for t in song["tracks"]:
        J = I[t["instrument"]]; p = sorted(n["p"] for n in t["notes"]); N = sorted(t["notes"], key=lambda n: n["t"]); N = [dict(n, d=max(1, min(n["d"], m["t"] - n["t"]))) for n, m in zip(N, N[1:])] + N[-1:]; poly = 1 if len({n["t"] for n in N}) == len(N) and sum(n["d"] for n in N) > .8 * sum(n["d"] for n in t["notes"]) else 2          # notes that only ring into the next one are cut
        if free > 0 and p[len(p) // 2] < top and poly == 1 and not J["layers"] and not J.get("noise_voice") and J.get("category") != "percussion": k = t["instrument"] + "-pair"; I[k] = dict(pair(J), name=J["name"]); T.append(dict(t, instrument=k, notes=N)); made.append(t["name"].strip()); free -= 1
        else: T.append(t)
    return dict(song, tracks=T, instruments={t["instrument"]: I[t["instrument"]] for t in T}), made
if __name__ == "__main__":
    from touch import tone, gs; from distance import distance; B = {I["key"]: I for I in json.load(open(R / "a2/library/gs-instruments.json"))}; ld = lambda x: gs.gm.loudest(gs.gm.kweight(x), 0, 1.); J = []
    for p in (32, 33, 34, 35, 36, 37, 38, 39, 43, 47, 57, 58, 70):
        I = B[f"gs{p:03d}"]; o = []
        for k in (33, 40, 47, 54):
            s = gs.sound(sys.argv[1], [(0., 1., (0, p), k, 100)]); r = []
            for X in (dict(I, layers=[]), pair(I)): y = tone(X, k, 1.)[int(6 / 60.0988 * 48000):]; n = min(len(s), len(y)); r.append(round(distance(s[:n], 10 ** ((ld(s) - ld(y)) / 20) * y[:n]), 1)); r.append(ld(y))
            o.append(r)
        J.append(dict(program=p, name=I["name"], one=[q[0] for q in o], two=[q[2] for q in o], louder=[round(q[3] - q[1], 1) for q in o])); print(J[-1], flush=True)
    json.dump(J, open(pathlib.Path(__file__).with_suffix(".json"), "w"), indent=1)
