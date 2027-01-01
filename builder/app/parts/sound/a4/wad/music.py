# SPDX-License-Identifier: GPL-2.0-or-later
"""One piece that simply repeats, as a banked build with the interface of the games (music_play, music_tick, music_fx, music_ahead).
build(FILE.mid, title, gamefx, once=False, **BANKED) -> n8c.Bank"""
import sys, pathlib, json; from collections import Counter; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / p) for p in ("a3/adaptive", "a3/player")]
import adaptive, playlist as P, sounds
def levels(c, n):
    """{value: count} -> {value: one of at most n values}: neighbours are joined where that changes the fewest notes the least"""
    import math; g = [[(v, k)] for v, k in sorted(c.items())]; mid = lambda q: sum(v * k for v, k in q) / sum(k for _, k in q); err = lambda q: sum(k * (20 * math.log10(max(v, .02) / max(mid(q), .02))) ** 2 for v, k in q)
    while len(g) > n: i = min(range(len(g) - 1), key=lambda i: err(g[i] + g[i + 1]) - err(g[i]) - err(g[i + 1])); g[i:i + 2] = [g[i] + g[i + 1]]
    return {v: round(mid(q), 4) for q in g for v, _ in q}
def theme(pieces, gamefx=None, drum_levels=3, level=0, quiet=True):
    """pieces: [(name, MIDI file, repeats)]; level: decibels by which the music is softer than in the tests, to leave room for the sounds of the game"""
    P.BANK = sounds.bank(); A = {}; C = {}; says = {}
    for k, f, again in pieces:
        f = pathlib.Path(f); S, r = P.convert((dict(file=f.name, title=k, loop=True), str(f.parent))); bar = S["bars"][1] - S["bars"][0]; n = max(1, round(S["frames"] / bar)); S["frames"] = n * bar; S["bars"] = [bar * i for i in range(n)]
        for t in S["tracks"]: t["notes"] = [q for q in t["notes"] if q["t"] < S["frames"]]
        S["drums"] = [q for q in S["drums"] if q[0] < S["frames"]]; 
        g = 10 ** (level / 20); S["drums"] = [(t, d, v * g) for t, d, v in S["drums"]]; S["tracks"] = [dict(t, gain=t["gain"] * g) for t in S["tracks"]]
        for d in {d for _, d, _ in S["drums"]}: m = levels(Counter(v for _, e, v in S["drums"] if e == d), drum_levels); S["drums"] = [(t, e, m[v] if e == d else v) for t, e, v in S["drums"]]
        for t in S["tracks"]:
            m = levels(Counter(n["v"] for n in t["notes"]), drum_levels if S["instruments"][t["instrument"]].get("category") == "percussion" else 8); t["notes"] = [dict(n, v=m[n["v"]]) for n in t["notes"]]
        S["entries"] = [0]; S["loop"] = 0
        A[k] = (S, dict(beat=bar // 4, prio=1, **({} if again else dict(next="QUIET" if quiet else pieces[0][0])))); C[k] = ["C"] * n; says[k] = r
    if quiet and any(not a for *_, a in pieces):                                                                  # after a piece that ends: silence, which a game can also ask for
        S = next(iter(A.values()))[0]; t = next(t for t in S["tracks"] if S["instruments"][t["instrument"]].get("category") != "percussion"); n = 4 * 120
        A["QUIET"] = (dict(S, title="QUIET", frames=n, loop=0, entries=[0], bars=[120 * i for i in range(4)], drums=[], sections=[], native=[], tracks=[dict(t, gain=1e-4, notes=[dict(t=0, d=6, p=48, v=1.)])], instruments={t["instrument"]: S["instruments"][t["instrument"]]}), dict(beat=30, prio=1)); C["QUIET"] = ["C"] * 4
    return dict(arrangements=A, chords=C, bars=2, stingers={}, transitions={}, default=("bar", None, False), curves=dict(off=[96] * 8), gamefx=gamefx), says
def build(pieces, gamefx=None, tag="wad", level=0, quiet=True, forecast=None, **kw):
    """forecast: of an earlier build of the same pieces; without it the pieces are compiled and played once more to find the dear pictures"""
    if forecast is None: T, _ = theme(pieces, gamefx, level=level, quiet=quiet); b = adaptive.compile_theme(T, tag=tag, **kw); forecast = adaptive.forecast(b, T["arrangements"])
    T, says = theme(pieces, gamefx, level=level, quiet=quiet); T["forecast"] = forecast; c = adaptive.compile_theme(T, tag=tag, **kw); c.says = says; c.forecast = forecast; return c
if __name__ == "__main__":
    b = build([("E1M1", "E1M1.mid", True)], BANKED=dict(reg=0x5F19, copy=0, music=8, voices=9)); print(b.seg, b.slots, len(b.waves), [len(p) for p in b.pages], b.theme_bytes)
    q = adaptive.Player(b, "E1M1"); [q.tick() for _ in range(9000)]; import numpy as np; c = np.array(q.cy) / 297.805; print(c.mean(), np.percentile(c, 99), c.max(), b.info[0]["rep"])
