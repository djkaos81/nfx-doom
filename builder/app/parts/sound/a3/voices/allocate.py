# SPDX-License-Identifier: GPL-2.0-or-later
"""Voice allocation for songs that ask for more voices than there are.

roles(song)            which part is melody, counter melody, bass, inner voice in every bar, from the notes alone (never from the channel number)
TECHNIQUES[name](R,nv) nine ways to choose what sounds; each returns for every note the picture in which it ends early (its start = left out)
reduce(song, nv)       the hybrid for the compiler: whole song looked at, voices given to parts bar by bar, every change reported
"""
import bisect, copy, numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
from scipy.sparse import coo_matrix
FACTOR = dict(melody=6., counter=2.5, bass=4., inner=1., percussion=.8)

def cuts_of(song):
    F = song["frames"]; b = [x for x in song.get("bars") or [] if x < F] or list(range(0, F, 96)); return sorted(set(b) | {0, song.get("loop") or 0}) + [F]

def roles(song):
    """[{bar: role}] for every part.  Looks at loudness, height, how much of the time the part is the highest or lowest, how varied its line is, and whether it plays one note at a time."""
    C = cuts_of(song); N = len(C) - 1; T = song["tracks"]; hold = song.get("roles") or {}; X = []
    span = max(1, round(480 / np.median(np.diff(C))))                                                           # about eight seconds around the bar decide
    P = [[n for n in t["notes"] if n["d"] > 0] for t in T]; out = [{} for _ in T]
    for b in range(N):
        a, z = C[max(0, b - span // 2)], C[min(N, b + span // 2 + 1)]; grid = np.arange(a, z, 6); L = {}
        for i, ns in enumerate(P):
            w = [n for n in ns if n["t"] < z and n["t"] + n["d"] > a]
            if not w or not any(n["t"] < C[b + 1] and n["t"] + n["d"] > C[b] for n in w): continue
            top = np.full(len(grid), -1.); low = np.full(len(grid), 999.); cnt = np.zeros(len(grid))
            for n in w:
                u, v = np.searchsorted(grid, [n["t"], n["t"] + n["d"]]); top[u:v] = np.maximum(top[u:v], n["p"]); low[u:v] = np.minimum(low[u:v], n["p"]); cnt[u:v] += 1
            L[i] = (w, top, low, cnt)
        if not L: continue
        hi = np.max([q[1] for q in L.values()], 0); lo = np.min([q[2] for q in L.values()], 0); amp = {i: T[i]["gain"] * float(np.mean([n["v"] for n in L[i][0]])) for i in L}; loud = max(amp.values()); score = {}; bass = {}
        for i, (w, top, low, cnt) in L.items():
            cat = song["instruments"][T[i]["instrument"]].get("category"); on = cnt > 0; ps = [round(n["p"]) for n in sorted(w, key=lambda n: (n["t"], -n["p"]))]; line = [p for k, p in enumerate(ps) if not k or p != ps[k - 1]]
            if cat == "percussion": out[i][b] = "percussion"; continue
            steps = np.abs(np.diff(line)) if len(line) > 1 else np.array([12.]); d = np.array([n["d"] for n in w]); one = float((cnt[on] <= 1).mean()) if on.any() else 0.
            rate = len(w) / max(1e-6, (z - a) / 60); regular = float(np.mean(d == np.median(d))) if len(d) > 5 else .5; mean = float(np.mean(ps)); cover = float(on.mean())
            score[i] = 1.2 * np.log2(max(.05, amp[i] / loud)) + 1.6 * one + 1.2 * float((top[on] >= hi[on] - .5).mean() if on.any() else 0) + .8 * float((steps <= 4).mean()) + .5 * min(1, len(set(ps)) / 5) - 1.2 * (rate > 5.5) - .8 * regular * (rate > 2.5) - 1.0 * (mean < 55) - .8 * (cover < .25) + .5 * bool(T[i].get("melody")) - .7 * (cat in ("bell",))
            bass[i] = 2. * float((low[on] <= lo[on] + .5).mean() if on.any() else 0) + 1. * (mean < 50) - 1.5 * (mean > 57) + .5 * one + .5 * (cat == "bass")
        bs = max(bass, key=bass.get, default=None); bs = bs if bs is not None and bass[bs] >= 1.8 else None
        for i in bass:
            if i != bs and bs is not None and bass[i] >= 2.6 and np.mean([n["p"] for n in L[i][0]]) < 50: out[i][b] = "bass"
        order = sorted((i for i in score if i != bs and i not in [k for k in out and range(len(out)) if out[k].get(b) == "bass"]), key=lambda i: -score[i])
        for k, i in enumerate(order): out[i][b] = "melody" if k == 0 or k == 1 and score[i] > score[order[0]] - .35 else "counter" if k <= 2 and score[i] > score[order[0]] - 1.6 else "inner"
        if bs is not None: out[bs][b] = "bass"
        for i in L:
            if str(i) in hold or T[i]["name"] in hold: out[i][b] = hold.get(str(i)) or hold[T[i]["name"]]                 # the person's own choice wins
    return out

def requests(song):
    """Every note as a request for one voice, with what it is worth."""
    C = cuts_of(song); R = []; role = roles(song); F = song["frames"]
    for i, t in enumerate(song["tracks"]):
        ring = song["instruments"][t["instrument"]].get("category") in ("keys", "plucked", "bell", "percussion")
        for k, n in enumerate(t["notes"]):
            if n["t"] >= F or n["d"] <= 0: continue
            b = bisect.bisect_right(C, n["t"]) - 1; R.append(dict(part=i, k=k, t=n["t"], e=min(F, n["t"] + n["d"]), p=n["p"], amp=t["gain"] * n["v"], role=role[i].get(b, "inner"), ring=ring, twin=None, bar=b))
    R.sort(key=lambda r: (r["t"], -r["p"])); on = {}
    for r in R: on.setdefault(r["t"], []).append(r)
    for r in R:                                                                                                    # the same note in a louder part hides this one
        for x in range(r["t"] - 2, r["t"] + 3):
            for q in on.get(x, ()):
                if q is r or (q["amp"], -q["part"], -q["k"]) <= (r["amp"], -r["part"], -r["k"]) or q["e"] < r["e"] - (r["e"] - r["t"]) * .4: continue
                d = abs(q["p"] - r["p"])
                if d < .3: r["twin"] = "same note"
                elif abs(d - 12) < .3 and not r["twin"]: r["twin"] = "octave"
    for l in on.values():
        by = {}
        for r in l: by.setdefault(r["part"], []).append(r)
        for q in by.values():
            for k, r in enumerate(q): r["inside"] = 0 < k < len(q) - 1
    for r in R:
        f = FACTOR[r["role"]]; f *= {"same note": .25, "octave": .6}.get(r["twin"], 1.); f *= .75 if r["inside"] else 1.; f *= {-2: .25, -1: .5, 1: 2., 2: 6.}.get(song["tracks"][r["part"]].get("keep", 0), 1.)
        d = (r["e"] - r["t"]) / 60; r["loud"] = r["amp"] ** .6; r["w"] = r["loud"] * f; r["len"] = (.12 + min(d, .5) + .4 * max(0, d - .5)) if not r["ring"] else .2 + .35 * min(d, 1)
    return R

# ---------------------------------------------------------------- in the order in which the notes come, as a player would do it while the music runs
def online(choose):
    def run(R, nv, song=None):
        end = [r["e"] for r in R]; act = []; st = dict(nv=nv, R=R)
        for i, r in enumerate(R):
            act = [j for j in act if end[j] > r["t"]]
            while len(act) >= nv or choose is own and own_full(R, act, i, st):
                j = choose(R, act, i, st)
                if j is None: end[i] = r["t"]; break
                end[j] = r["t"]; act.remove(j)
            if end[i] > r["t"]: act.append(i)
        return end
    return run
def now(r, t): return r["amp"] * (10 ** (-(t - r["t"]) / 60 * .6) if r["ring"] else 1.)
def nothing(R, act, i, st): return None
def priority(R, act, i, st):                                                                                        # the usual fixed order: the part's place in the file
    j = max(act, key=lambda j: (R[j]["part"], -R[j]["t"])); return j if R[j]["part"] > R[i]["part"] else None
def quietest(R, act, i, st): j = min(act, key=lambda j: now(R[j], R[i]["t"])); return j if now(R[j], R[i]["t"]) < R[i]["amp"] else None
def oldest(R, act, i, st): return min(act, key=lambda j: R[j]["t"])
def limits(R, nv):
    m = {}; act = []
    for r in R: act = [q for q in act if q["e"] > r["t"]] + [r]; c = {}; [c.__setitem__(q["part"], c.get(q["part"], 0) + 1) for q in act]; [m.__setitem__(k, max(m.get(k, 0), v)) for k, v in c.items()]
    while sum(m.values()) > nv and max(m.values()) > 1: k = max(m, key=lambda k: (m[k], k)); m[k] -= 1
    return m
def own_full(R, act, i, st): st.setdefault("lim", limits(R, st["nv"])); return sum(R[j]["part"] == R[i]["part"] for j in act) >= st["lim"][R[i]["part"]]
def own(R, act, i, st): l = [j for j in act if R[j]["part"] == R[i]["part"]]; return min(l, key=lambda j: R[j]["t"]) if l else None
def role(R, act, i, st):
    j = min(act, key=lambda j: R[j]["w"] / R[j]["amp"] ** .6 * now(R[j], R[i]["t"]) ** .6 * (.5 if R[j]["ring"] and R[i]["t"] - R[j]["t"] > 20 else 1)); return j if R[j]["w"] / R[j]["amp"] ** .6 * now(R[j], R[i]["t"]) ** .6 < R[i]["w"] else None

# ---------------------------------------------------------------- with the whole song in view
def solve(c, rows, ub, integ):
    d, (i, j) = zip(*[(v, q) for q, v in rows.items()]), zip(*rows)
    A = coo_matrix((list(rows.values()), (list(i), list(j)))).tocsr(); r = milp(c, constraints=LinearConstraint(A, -np.inf, ub), bounds=Bounds(0, integ[1]), integrality=integ[0], options=dict(mip_rel_gap=2e-3, time_limit=60)); assert r.x is not None, r.message; return r.x
def ahead(R, nv, song=None, value=lambda r: r["w"] * r["len"]):
    """The best set of whole notes: more are never held at once than there are voices."""
    rows = {}; ub = []; act = []; ts = sorted({r["t"] for r in R}); k = 0
    for t in ts:
        act = [j for j in act if R[j]["e"] > t]
        while k < len(R) and R[k]["t"] == t: act.append(k); k += 1
        if len(act) > nv:
            for j in act: rows[len(ub), j] = 1.
            ub.append(nv)
    if not ub: return [r["e"] for r in R]
    rows[len(ub), len(R) - 1] = 0.; ub.append(1); x = solve(np.array([-value(r) for r in R]), rows, np.array(ub, float), (np.ones(len(R)), np.ones(len(R)))); return [r["e"] if x[i] > .5 else r["t"] for i, r in enumerate(R)]
def passage(plain):
    """Voices are given to parts for whole bars, which is what the song format stores cheaply.  plain: by loudness only; else by musical role, doublings first, long notes may end at a bar line."""
    def run(R, nv, song, C=None):
        C = C or cuts_of(song); B = len(C) - 1; var = {}; cost = []; pieces = []; val = (lambda r: r["loud"]) if plain else (lambda r: r["w"])
        for i, r in enumerate(R):
            b = bisect.bisect_right(C, r["t"]) - 1; l = []
            while b < B and C[b] < r["e"]: l.append(b); b += 1
            for q, b in enumerate(l):
                part = (min(r["e"], C[b + 1]) - max(r["t"], C[b])) / (r["e"] - r["t"]); var[i, b] = len(cost); cost.append(-val(r) * r["len"] * ((.55 if q == 0 else 0) + .45 * part) * (1 if len(l) > 1 else 1 / (1 if q else .55 + .45 * part)))
            pieces.append(l)
        n = len(cost); K = {}; rows = {}; ub = []
        by = {}
        for i, l in enumerate(pieces):
            for b in l: by.setdefault((R[i]["part"], b), []).append(i)
        for q in by: K[q] = n + len(K); cost.append(1e-6)
        for (p, b), l in by.items():
            for t in {max(C[b], R[i]["t"]) for i in l}:
                for i in l:
                    if R[i]["t"] <= t < R[i]["e"]: rows[len(ub), var[i, b]] = 1.
                rows[len(ub), K[p, b]] = -1.; ub.append(0.)
        for b in range(B):
            for (p, x), k in K.items():
                if x == b: rows[len(ub), k] = 1.
            ub.append(nv)
        for i, l in enumerate(pieces):
            for b, c in zip(l, l[1:]): rows[len(ub), var[i, c]] = 1.; rows[len(ub), var[i, b]] = -1.; ub.append(0.)
        rows.setdefault((len(ub) - 1, len(cost) - 1), 0.); top = np.array([1.] * n + [32.] * len(K)); x = solve(np.array(cost), rows, np.array(ub), (np.ones(len(cost)), top)); out = []
        for i, l in enumerate(pieces):
            e = R[i]["t"]
            for b in l:
                if x[var[i, b]] < .5: break
                e = min(R[i]["e"], C[b + 1])
            out.append(e)
        return out
    return run
def finer(song, R, nv):
    """Bars that are too full are divided at their half or quarters, where parts that take turns inside the bar can share a voice."""
    C = cuts_of(song); base = passage(False)(R, nv, song, C); lost = {}; new = set(C); why = []
    def loss(E, a, z): return sum(r["w"] * r["len"] * (1 - (e - r["t"]) / (r["e"] - r["t"])) for r, e in zip(R, E) if a <= r["t"] < z)
    Q = sorted(set(C) | {round(a + (z - a) * k / 4) for a, z in zip(C, C[1:]) if z - a >= 48 for k in (1, 2, 3)}); fine = passage(False)(R, nv, song, Q)
    for a, z in zip(C, C[1:]):
        g = loss(base, a, z) - loss(fine, a, z); t = sum(r["w"] * r["len"] for r in R if a <= r["t"] < z)
        if g > .03 * t: new |= {q for q in Q if a < q < z}
    new = sorted(new); return new, passage(False)(R, nv, song, new)
def hybrid(R, nv, song): return finer(song, R, nv)[1]
TECHNIQUES = {"First free voice": online(nothing), "Fixed order of parts": online(priority), "Quietest gives way": online(quietest), "Oldest gives way": online(oldest), "Limit for each part": online(own), "Musical role": online(role),
              "Looks at the whole song": ahead, "Whole bars, by loudness": passage(True), "Hybrid": hybrid}

def measure(R, E):
    L = lambda f: sum(f(r) for r in R) or 1; gone = [r for r, e in zip(R, E) if e <= r["t"]]; short = [r for r, e in zip(R, E) if r["t"] < e < r["e"]]
    return dict(notes=len(R), omitted=len(gone), shortened=len(short), melody=sum(r["role"] == "melody" and r["twin"] != "same note" for r in gone), bass=sum(r["role"] == "bass" and r["twin"] != "same note" for r in gone), doubled=sum(r["twin"] is not None for r in gone),
                melody_cut=sum(r["role"] == "melody" for r in short), lost=round(100 * sum(r["loud"] * (r["e"] - max(e, r["t"])) for r, e in zip(R, E)) / L(lambda r: r["loud"] * (r["e"] - r["t"])), 1))
def voices(R, E=None): ev = sorted([(r["t"], 1) for i, r in enumerate(R) if (E[i] if E else r["e"]) > r["t"]] + [(E[i] if E else r["e"], -1) for i, r in enumerate(R) if (E[i] if E else r["e"]) > r["t"]]); return max(np.cumsum([q for _, q in ev]), default=0) if ev else 0
def apply(song, R, E, bars=None):
    s = dict(song, tracks=[dict(t, notes=list(t["notes"])) for t in song["tracks"]])
    for r, e in zip(R, E):
        if e < r["e"]: n = s["tracks"][r["part"]]["notes"]; n[r["k"]] = dict(n[r["k"]], d=e - r["t"])
    for t in s["tracks"]: t["notes"] = [n for n in t["notes"] if n["d"] > 0]
    s["tracks"] = [t for t in s["tracks"] if t["notes"]]
    if bars: s["bars"] = bars[:-1]
    return s
def why(r, nv):
    if r["twin"] == "same note": return "a louder part plays the same note"
    if r["twin"] == "octave": return "a louder part plays it an octave away"
    if r["inside"]: return "inside a chord whose outer notes stay"
    return {"inner": "accompaniment, less important than what sounds with it", "percussion": "percussion, less important than what sounds with it"}.get(r["role"], f"{nv} voices were already taken by {'equally important parts' if r['role'] != 'counter' else 'melody, bass and accompaniment'}")
def reduce(song, nv, technique=None):
    """(song that fits, report).  Parts may carry keep = -2 ... 2 (less or more important), the song roles = {part name: role}."""
    R = requests(song); bars = None
    if technique: E = TECHNIQUES[technique](R, nv, song)
    elif voices(R) <= 0: E = [r["e"] for r in R]
    else: bars, E = finer(song, R, nv)
    C = cuts_of(song); rep = dict(measure(R, E), voices=nv, asked=int(voices(R)), used=int(voices(R, E)), changes=[dict(bar=r["bar"] + 1, seconds=round(r["t"] / 60.0988, 2), part=song["tracks"][r["part"]]["name"], note=round(r["p"], 2), role=r["role"], change="left out" if e <= r["t"] else f"ends {round((r['e'] - e) / 60.0988, 2)} s early", why=why(r, nv)) for r, e in zip(R, E) if e < r["e"]])
    return apply(song, R, E, bars), rep
