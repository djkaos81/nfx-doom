# SPDX-License-Identifier: GPL-2.0-or-later
"""Room, hall and echo played by the engine itself; nothing is added to a recording.
echo(song, taps)  -> (song, report): one voice for every tap (delay in pictures, dB, cents) repeats the leading part of every bar later and more quietly.  The voice reads the same patterns as the part itself (`late` in n8c.add), so it costs almost no ROM.
add(song, kind)   -> (song, report): the first attempt, echoes as notes on whatever voice is free in a bar.  Fills gaps better, but nearly doubles the song data."""
import bisect, copy, collections, numpy as np, allocate as A
# (delay in pictures or "e" eighths of the bar, dB, cents, how many parts may use it)
KINDS = {"room": dict(taps=[(5, -13, 0), (9, -17, 4)], who=("melody", "counter", "ring")), "hall": dict(taps=[(9, -13, 4), (17, -17, -4), (28, -21, 5)], who=("melody", "ring", "counter")),
         "echo": dict(taps=[(2., -10, 0), (4., -17, 0)], who=("melody", "ring")), "ensemble": dict(taps=[(2, -5, 9)], who=("held",)), "outdoors": dict(taps=[(14, -17, 0)], who=("melody",))}
def lean(song, keep=("piano", "harp")):
    """Second layers only where they were judged worth their voices; what they took is free for the room."""
    return dict(song, instruments={k: I if any(q in I["name"].lower() for q in keep) else dict(I, layers=[L for L in I["layers"] if L.get("phase")]) for k, I in song["instruments"].items()})
def add(song, kind, voices=16, wet=0.):
    K = KINDS[kind]; C = A.cuts_of(song); N = len(C) - 1; T = song["tracks"]; role = A.roles(song); I = song["instruments"]; use = np.zeros((len(T), N), int); beat = float(np.median(np.diff(C))) / 8; layer = lambda i: 1 + len([L for L in I[T[i]["instrument"]]["layers"]])
    for i, t in enumerate(T):
        tail = min(60, int(3.5 * I[t["instrument"]]["release"] * 60)) if I[t["instrument"]].get("category") in ("keys", "plucked", "bell") else 0
        for b in range(N):
            w = [n for n in t["notes"] if n["t"] < C[b + 1] and n["t"] + n["d"] > C[b]]; m = max((sum(q["t"] <= x < q["t"] + q["d"] for q in w) for x in {max(C[b], n["t"]) for n in w}), default=0); use[i, b] = (m + (1 if tail > 9 and w else 0)) * layer(i)
        use[i] = np.maximum(use[i], 0)
    free = voices - use.sum(0); most = collections.Counter(); S = dict(song, tracks=[dict(t) for t in T], instruments=dict(I)); given = 0; want = 0
    def fits(i, who):
        cat = I[T[i]["instrument"]].get("category"); main = collections.Counter(role[i].values()).most_common(1)[0][0] if role[i] else "inner"
        return who == main or who == "ring" and cat in ("plucked", "bell", "keys") and main != "bass" or who == "held" and cat in ("strings", "pad", "voice", "choir") and main != "bass"
    done = set()
    for db0, (delay, db, cents) in enumerate(K["taps"]):
        for who in K["who"]:
            for i, t in enumerate(T):
                if not fits(i, who) or (i, db0) in done or not t["notes"]: continue
                done.add((i, db0)); d = int(round(delay * beat)) if isinstance(delay, float) else delay; key = t["instrument"] + ("_dry" if any(not L.get("phase") for L in I[t["instrument"]]["layers"]) else "")
                if key not in S["instruments"]: S["instruments"][key] = dict(copy.deepcopy(I[t["instrument"]]), layers=[L for L in I[t["instrument"]]["layers"] if L.get("phase")], key=key)
                out = []; ns = sorted(t["notes"], key=lambda n: (n["t"], -n["p"])); lane = {}
                for n in ns:                                                                                     # one voice for every tap: of a chord the highest note
                    if n["t"] in lane or n["t"] + d >= song["frames"]: continue
                    lane[n["t"]] = 1; want += 1; a, e = n["t"] + d, min(song["frames"], n["t"] + d + n["d"]); bs = [b for b in range(N) if C[b] < e and C[b + 1] > a]
                    while bs and free[bs[-1]] < 1: bs.pop(); e = C[bs[-1] + 1] if bs else a                     # it ends where a bar needs every voice
                    if not bs or any(free[b] < 1 for b in bs) or e - a < 2: continue
                    if out and out[-1]["t"] + out[-1]["d"] > a: out[-1]["d"] = a - out[-1]["t"]
                    m = dict(n, t=a, d=e - a, p=n["p"] + cents / 100); out.append(m)
                out = [n for n in out if n["d"] > 1]
                if not out: continue
                for b in range(N):
                    if any(n["t"] < C[b + 1] and n["t"] + n["d"] > C[b] for n in out): free[b] -= 1
                given += len(out); S["tracks"].append(dict(name=f"{kind} of {t['name']}", instrument=key, gain=t["gain"] * 10 ** ((db + wet) / 20), notes=out, priority=-1, lanes=1))
    return S, dict(kind=kind, echoes=given, wished=want, parts=len(S["tracks"]) - len(T), full_bars=int((free < 1).sum()), bars=N)

SPACES = {"room": [(5, -11, 0)], "hall": [(9, -11, 0), (19, -16, 0)], "cave": [("2", -9, 0), ("4", -15, 0)], "outdoors": [(15, -15, 0)]}      # delay in pictures, or "2" = two eighths of the bar; dB; cents (0 keeps the patterns shared: 5 cents cost 0.9 KB in a song of 3.9)
def echo(song, space, voices=16):
    C = A.cuts_of(song); N = len(C) - 1; T = song["tracks"]; I = song["instruments"]; role = A.roles(song); beat = float(np.median(np.diff(C))) / 8; taps = SPACES[space]; S = dict(song, tracks=list(T), instruments=dict(I), echo_voices=[voices - 1 - k for k in range(len(taps))]); rep = dict(space=space, voices=len(taps), bars=N, bars_with_echo=0, parts=set())
    cat = lambda i: I[T[i]["instrument"]].get("category"); active = [[any(n["t"] < z and n["t"] + n["d"] > a for n in t["notes"]) for a, z in zip(C, C[1:])] for t in T]; pick = []
    for b in range(N):
        order = [i for i in range(len(T)) if active[i][b] and role[i].get(b) not in ("bass", "percussion")]; order.sort(key=lambda i: ({"melody": 0, "counter": 2}.get(role[i].get(b), 3) - (1.5 if cat(i) in ("plucked", "bell") and role[i].get(b) != "melody" else 0), -sum(n["v"] for n in T[i]["notes"] if C[b] <= n["t"] < C[b + 1]) * T[i]["gain"])); pick.append(order[0] if order else None)
    rep["bars_with_echo"] = sum(p is not None for p in pick)
    for k, (d, db, cents) in enumerate(taps):
        d = max(3, round(float(d) * beat)) if isinstance(d, str) else d
        for i in sorted({p for p in pick if p is not None}):
            t = T[i]; key = t["instrument"]
            if any(not L.get("phase") for L in I[key]["layers"]): key += "_dry"; S["instruments"][key] = dict(copy.deepcopy(I[t["instrument"]]), layers=[L for L in I[t["instrument"]]["layers"] if L.get("phase")], key=key)
            ns = []; last = {}
            for n in sorted(t["notes"], key=lambda n: (n["t"], -n["p"])):
                b = bisect.bisect_right(C, n["t"]) - 1
                if n["t"] in last or b >= N or pick[b] != i: continue
                last[n["t"]] = 1; e = n["t"] + n["d"]; q = b
                while q + 1 < N and C[q + 1] < e and pick[q + 1] == i: q += 1
                e = min(e, C[q + 1])
                if ns and ns[-1]["t"] + ns[-1]["d"] > n["t"]: ns[-1]["d"] = n["t"] - ns[-1]["t"]
                ns.append(dict(n, d=e - n["t"], p=n["p"] + cents / 100 if cents else n["p"]))
            if ns: rep["parts"].add(t["name"]); S["tracks"].append(dict(name=f"{space} of {t['name']}", instrument=key, gain=t["gain"] * 10 ** (db / 20), notes=ns, lanes=1, voices=[voices - 1 - k], late=d, priority=9, fit=t["gain"]))
    rep["parts"] = sorted(rep["parts"]); return S, rep
