# SPDX-License-Identifier: GPL-2.0-or-later
"""The arrangements by hand: what each of the five channels plays, bar by bar (bars counted from 0).  No notes here: they come from the approved arrangement, in the end from the WAD."""
from nes import *
B = {}
def piece(f): B[f.__name__] = f; return f
def kit(kick=1, sn=11, hat=6, crash=12, ride=6):
    """keys of the drum channel -> strokes.  The sample channel: kick, snare, toms; the noise: the snare's rattle, hats, cymbals.  The last number says what goes first where two fall together"""
    K = [(DM, 0, None, 15, 2, 4), (NO, 11, "thump", 9, 2, 2)]; S = [(DM, 1, None, 15, 2, 6), (NO, 5, "snare", sn, 5, 7)]; T = lambda n: [(DM, n, None, 15, 3, 5)]; H_ = lambda i, n, v, d, r=3: [(NO, n, i, v, d, r)]
    return {35: K, 36: K, 38: S, 40: S, 50: T(2), 48: T(2), 47: T(3), 45: T(4), 43: T(4), 41: T(5), 42: H_("hat", 1, hat, 3), 44: H_("hat", 2, hat, 3), 46: H_("open", 1, hat, 11), 51: H_("ride", 0, ride, 11), 53: H_("ride", 2, ride + 2, 11), 59: H_("ride", 1, ride, 11), 49: H_("crash", 2, crash, 40, 8), 57: H_("crash", 3, crash, 40, 8), 52: H_("crash", 4, crash, 40, 8), 55: H_("crash", 1, crash - 3, 30, 8)}
G = dict(short=(3, "chug", "riff"), legato=6); G2 = dict(short=(3, "chug2", "riff2"), legato=6)
@piece
def E1M1(double=0):
    """The opening stays thin (one guitar).  Then both guitars, the second a little out of tune beside the first; in the runs its own second voice"""
    s = Arr("E1M1"); double and s.part(P2, 1, "riff2", double, bars=(0, 4), steps=3, **G2); s.part(P1, 1, "riff", 14, steps=3, high_i=(55, "solo"), **G); s.part(P2, 0, "riff2", 11, steps=3, high_i=(55, "solo2"), **G2); s.part(TR, 2, "tri", 15, legato=3); s.drums(kit()); return s
@piece
def E1M2():
    """Drone over two octaves alone; bass from bar 8; from 40 the synthesizer riff on pulse 1; from 64 its third above on pulse 2"""
    s = Arr("E1M2"); s.part(TR, 2, "tri", 15, up=12, legato=2); s.part(P1, 3, "saw", 13, up=24, legato=3); s.part(P1, 0, "drone", 10, up=24, steps=1)
    s.part(P2, 4, "harpsi", 12, up=12, legato=3); s.part(P2, 1, "drone2", 10, up=12, steps=1); s.drums({**kit(hat=5), 1075: [(NO, 20, "wood", 9, 3, 6)]}); return s
@piece
def E1M3():
    """The slow melody on pulse 1, its second note on pulse 2; under it the running bass on the triangle, doubled by pulse 2, whose tone opens and closes every eight bars"""
    s = Arr("E1M3"); s.part(P1, 1, "pad", 13, pick="top", steps=1); s.part(P2, 1, "pad", 9, pick="low", steps=1, keep=lambda t, d, n: any(abs(x["t"] - n["t"]) < 2 and x["p"] > n["p"] for x in s.S["tracks"][1]["notes"]))
    for b in range(0, s.bars, 8): s.part(P2, 0, ("acid1", "acid2", "acid3", "acid2")[b // 8 % 4], 7, bars=(b, b + 8), up=12, legato=3)
    s.part(TR, 0, "trist", 15, up=12, legato=3); s.drums(kit(hat=5, ride=6)); return s
@piece
def E1M4():
    """Riff with its fifth on both pulses; from bar 40 pulse 1 runs through root and fifth itself and pulse 2 has the brass on top"""
    s = Arr("E1M4"); s.part(P1, 1, "power", 13, bars=(0, 8), steps=1, legato=4); s.part(P2, 2, "fifth", 11, bars=(0, 8), steps=1, legato=4)
    s.part(P1, 3, "riff", 14, bars=(8, 32), **G); s.part(P2, 4, "fifth", 12, bars=(8, 32), legato=4)
    s.part(P1, 1, "power", 13, bars=(32, 40), steps=1, legato=4); s.part(P1, 3, "power", 13, bars=(40, 64), legato=4); s.part(P2, 5, "brass", 13, legato=3); s.part(TR, 0, "tri", 15, up=12, legato=2); s.drums(kit()); return s
@piece
def E1M5():
    """The string figure never stops (pulse 2); pulse 1 has the off-beat chords, first one voice, then two, then three, run through quickly"""
    s = Arr("E1M5"); s.part(P2, 0, "tick", 14, steps=2, legato=8); s.chord(P1, [2], "strings", 11, bars=(24, 44)); s.chord(P1, [2, 3], "strings", 12, bars=(44, 64)); s.chord(P1, [2, 3, 4], "strings", 13, bars=(64, 82))
    s.part(TR, 1, "tri", 15, up=12, steps=1); s.part(NO, 6, "rev", 9, steps=1, at=6); s.part(NO, 5, "rev", 6, steps=1, at=8); s.drums({41: [(DM, 6, None, 15, 6, 5), (NO, 12, "thump", 8, 2, 2)]}); return s
@piece
def E1M6():
    """The chords of brass and saw run through on pulse 1, the high reed figure on pulse 2, bass on the triangle"""
    s = Arr("E1M6"); s.chord(P1, [0], "swell", 11, hold=3); s.chord(P1, [3, 4], "brass", 13, bars=(8, 31)); s.chord(P1, [3, 4, 7], "brass", 14, bars=(31, 56)); s.part(P2, 2, "pluck", 11, steps=1); s.part(P2, 6, "echo", 9, steps=2, legato=4, up=-12)
    s.part(TR, 1, "timp", 15); s.part(TR, 5, "tri", 15, up=12, legato=2); s.drums({**kit(ride=5), 41: [(DM, 5, None, 15, 3, 5)]}); return s
@piece
def E1M7():
    """Slow melody an octave higher on pulse 1; the marching low strings with their fifth on pulse 2, the glittering runs only in its pauses; the triangle has the strings' root and the kettledrum"""
    s = Arr("E1M7"); s.part(P1, 0, "strings", 11, steps=1); s.part(P1, 2, "lead", 14, up=12, steps=1); s.chord(P2, [3, 4, 5], "pluck", 12, hold=2); s.chord(P2, [1], "strings", 12, up=12, hold=2); s.part(P2, 8, "glint", 4, up=-12, steps=1); s.part(P2, 11, "glint", 4, up=-12, steps=1)
    s.part(TR, 6, "timp", 15); s.part(TR, 1, "trimid", 15, up=12, pick="low"); s.drums(kit(sn=12)); return s
@piece
def E1M8():
    """The guitar on pulse 1 with its bends; the choir's chord run through on pulse 2, swelling; low C on the triangle"""
    s = Arr("E1M8"); s.part(P1, 6, "solo", 14, steps=1); s.part(P1, 5, "solo", 14, steps=2); s.chord(P2, [1, 2, 3], "swell", 9, hold=2); s.part(TR, 7, "tri", 15, steps=1)
    s.put(DM, [(t, 4, 6, None, 15, None) for t, d, n in s.notes(0)] ); s.put(DM, [(t, 4, 4, None, 15, None) for t, d, n in s.notes(4)]); s.drums({**kit(hat=6), 1081: [(NO, 0, "bell", 9, 20, 1)], 1080: [(NO, 0, "bell", 5, 4, 1)]}); return s
@piece
def E1M9():
    """Three voices as in the original: melody, a fourth below it, bass; strings instead of guitars from bar 48"""
    s = Arr("E1M9"); s.part(P1, 0, "solo", 14, bars=(0, 48), legato=2); s.part(P2, 3, "fifth", 12, bars=(0, 48), up=12, legato=2); s.part(TR, 2, "tri", 15, up=12, legato=1)
    s.part(P1, 0, "solo", 14, bars=(48, 88), legato=2); s.part(P2, 7, "strings", 11, bars=(48, 88), legato=2); s.part(TR, 6, "tri", 15, up=12, legato=1); s.drums(kit()); return s
@piece
def INTER():
    """Riff with its fifth; from bar 64 pulse 1 runs through both and pulse 2 has the synthesizer, from 98 with its second voice"""
    s = Arr("INTER"); s.q = 6; s.part(P1, 0, "riff", 14, bars=(0, 64), short=(4, "chug", "riff"), legato=4); s.part(P2, 1, "fifth", 12, bars=(0, 64), steps=1, legato=4); s.part(P1, 0, "power", 13, bars=(64, 129), steps=1, legato=9); s.part(P2, 3, "saw", 12, bars=(64, 98), up=12, legato=4); s.chord(P2, [3, 4], "saw", 13, bars=(98, 129), up=12, hold=1)
    s.part(P2, 1, "fifth", 12, bars=(64, 129), steps=1, legato=4); s.part(TR, 2, "tri", 15, up=12, legato=4); s.drums(kit()); return s
@piece
def INTRO():
    """The blows die away as in the approved title: eight with kick and kettledrum, then only noise, softer and softer.  Under them the dark chord as held notes that swell and fade: B and F on the pulses, low D on the triangle.  No falling guitar (it lies below hearing in the original and squealed when raised)"""
    s = Arr("INTRO"); s.loop = None; E = 4 * TPB; blow = [(t, n["v"]) for t, d, n in s.notes(1)]
    s.put(P1, [(0, E, 47, "omen", 15, None)]); s.put(P2, [(0, E, 53, "omen2", 15, None)])
    s.put(TR, [(t, 6, 44, "timp", 15, None) for t, v in blow if t < TPB]); s.put(TR, [(TPB, 252, 38, "tri", 15, None)])
    s.put(DM, [(t, 6, 0, None, 15, None) for t, v in blow if t < TPB]); s.put(NO, [(t, 12, 12 if t < TPB else 11, "snare" if v > .6 else "thump", max(1, round(11 * v ** .8)), None) for t, v in blow]); return s
@piece
def VICTOR():
    """Melody on pulse 1; pulse 2 has the harpsichord's broken chords and, in their pauses, the strings' off-beats"""
    s = Arr("VICTOR"); s.part(P1, 0, "lead", 13, legato=2, steps=2); s.part(P2, 1, "harpsi", 15, up=12, gate=24, legato=3); s.chord(P2, [3, 4], "stab", 9, hold=1); s.part(TR, 2, "tri", 15, up=12, legato=2)
    s.drums({**kit(hat=5), 1075: [(NO, 20, "wood", 10, 3, 6)], 1081: [(NO, 0, "bell", 9, 20, 1)], 1080: [(NO, 0, "bell", 6, 4, 1)]}); return s
def render(a):
    k, d, n = a; r = Run(d); [r.tick() for _ in range(n)]; c = np.array(r.cy) / 297.805; X = [sound(r.per, mute=m) for m in (0, 30, 29, 27, 23, 15)]; post.write(f"/tmp/nes/{k}.wav", np.clip(X[0] * 2.2, -1, 1)); return k, (c.mean(), np.percentile(c, 99), c.max(), c[1:].max()), [post.lufs(x * 2.2) if abs(x).max() > 1e-5 else -99 for x in X], abs(X[0]).max() * 2.2
if __name__ == "__main__":
    import sys; from concurrent.futures import ProcessPoolExecutor; pathlib.Path("/tmp/nes").mkdir(exist_ok=True); K = sys.argv[1:] or list(B); S = {k: B[k]() for k in K}; d = build(S); print("program and tables", next(iter(S.values())).info["program"], "| songs", sum(s.info["song"] for s in S.values()))
    with ProcessPoolExecutor(4) as ex:
        for k, c, l, p in ex.map(render, [(k, d[k], S[k].bars * S[k].F) for k in K]): i = S[k].info; print(f"{k:7s} {i['song']:5d} bytes page {i['page']} pattern {i['ticks']:3d} x{i['patterns']:3d} | processor {c[0]:.1f} {c[1]:.1f} {c[2]:.1f} % | loudness {l[0]:.1f}, pulse 1 {l[1]:.1f}, 2 {l[2]:.1f}, triangle {l[3]:.1f}, noise {l[4]:.1f}, samples {l[5]:.1f}, peak {p:.2f}")
