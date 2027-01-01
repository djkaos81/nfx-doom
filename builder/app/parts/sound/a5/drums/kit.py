# SPDX-License-Identifier: GPL-2.0-or-later
"""The new kit: kit.py OUT.json.  Every drum takes two voices of the chip; kick, snare, toms and crash the console's noise as well.
Tonal drums: a few pictures of the recording itself (two tables of 32 values of 8 bits a picture, half a step apart), then two sine voices that follow the skin; cymbals: two voices with one table of upper harmonics taken from the recording."""
import sys, json; from multiprocessing import Pool; from fit import *
LEN = {36: 5, 38: 7, 40: 7, 37: 4, 45: 5, 47: 5, 50: 5}; CYM = {42: ("metal",), 44: ("metal",), 46: ("metal",), 51: ("metal",), 53: ("metal",), 49: ("metal", "apu")}
def fine(d):
    """loudness of a soft voice in finer steps: a lower table, a higher volume"""
    (T, f), v = d["metal"]; q = max(1., 60 / max(1, v.max())); d["metal"] = (np.round(np.asarray(T) / q).astype(int), f), np.round(v * q); return d
def make(k):
    x = source.load(k); F = json_free()["drums"][json_free()["kits"]["standard"][str(TODAY[k])]]; now = kits.ours("n%d" % k, F, 110); L0 = kits.ld(now)
    for _ in range(4):
        x = x * 10 ** ((L0 - kits.ld(post.console(x))) / 20)
        if k in LEN: x = source.tame(x, 1.9 * FULL)
    c_ = post.console(x)
    if k in LEN: PLAN[k] = (LEN[k],) + PLAN[k][1:]; d = new(k, x, ("apu",))
    else: d = metal(x, CYM[k])
    for _ in range(4):                                                          # as loud as the recording
        g = 10 ** (np.clip(kits.ld(c_) - kits.ld(play(d)), -6, 6) / 20)
        if abs(g - 1) < .03: break
        if k in LEN:
            if d["apu"][:, 1].max() * g > 15.4 or np.abs(x).max() * g > 2.1 * FULL: break
            d["sv"] = np.minimum(63, np.round(d["sv"] * g)).astype(int); d["apu"][:, 1] = np.minimum(15, np.round(d["apu"][:, 1] * g))
            if "tail" in d: d["tail"][:, 1] = np.minimum(63, np.round(d["tail"][:, 1] * g))
        else: d["metal"] = d["metal"][0], np.minimum(63, d["metal"][1] * g)
    if k not in LEN: d = fine(d); d["metal"] = (d["metal"][0], np.append(np.convolve(np.append(d["metal"][1], d["metal"][1][-1]), [.5, .5], "valid")[1:] if 0 else d["metal"][1], 0)[:d["n"]].round().astype(int))
    y = play(d); return k, d, x, now, y, dist(c_, now), dist(c_, y), round(kits.ld(y) - kits.ld(c_), 1)
def plain(d):
    o = dict(n=int(d["n"]))
    if d.get("s") is not None: o["s"] = d["s"].tolist(); o["sv"] = d["sv"].tolist()
    if d.get("tail") is not None: o["tail"] = d["tail"].tolist(); o["phase"] = d["phase"]
    if d.get("metal") is not None: (T, f), v = d["metal"]; o["metal"] = [[np.asarray(T).tolist(), float(f)], np.asarray(v).tolist()]; o["ratio"] = d["ratio"]
    a = d["apu"]; o["apu"] = a[:int(np.nonzero(a[:, 1])[0].max()) + 1].tolist() if a[:, 1].any() else []; return o
def back(o):
    d = dict(o); [d.__setitem__(a, np.array(o[a])) for a in ("s", "sv", "tail") if a in o]; d["apu"] = np.array(o["apu"], int).reshape(-1, 2)
    if "metal" in o: d["metal"] = (o["metal"][0][0], o["metal"][0][1]), np.array(o["metal"][1])
    return d
def bytes_(o): return len(o.get("s", ())) * 66 + len(o.get("tail", ())) * 3 + (32 + 6 + len(o["metal"][1]) if "metal" in o else 0) + len(o["apu"]) + 8
if __name__ == "__main__":
    M.templates(); J = {}; X = {}
    with Pool(4) as p:
        for k, d, x, now, y, a, b, l in p.imap_unordered(make, [int(v) for v in sys.argv[2:]] or list(PLAN), 1): J[k] = dict(plain(d), name=source.DRUM[k][0]); X[k] = x, now, y; print(k, source.DRUM[k][0].ljust(16), "today", a, "new", b, "level", l, "bytes", bytes_(J[k]), "pictures", J[k]["n"], flush=True)
    json.dump(dict(about="Drums fitted to Big Rusty Drums by Karoryfer Samples (CC0 1.0) by a5/drums/kit.py", drums={str(k): J[k] for k in sorted(J)}), open(sys.argv[1], "w"), separators=(",", ":")); import pickle; pickle.dump(X, open("drums/single.pkl", "wb")); print("whole kit", sum(map(bytes_, J.values())), "bytes")
