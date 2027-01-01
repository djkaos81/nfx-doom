# SPDX-License-Identifier: GPL-2.0-or-later
"""A song with today's drums and with the new ones: only the drums change.  Voices for the new drums are those that the music leaves free; what does not fit is counted.
today(S), new(S) -> sound, report"""
import json, copy, collections, model as M, kit as K, source; from model import *; from song import render, prepare, arrange, native_regs
import song as SONG
KIT_ = {int(k): K.back(v) for k, v in json.load(open(R / "a5/drums/kit.json"))["drums"].items()}
TO = {35: 36, 36: 36, 37: 37, 38: 38, 39: 40, 40: 40, 41: 45, 43: 45, 45: 47, 47: 47, 48: 50, 50: 50, 42: 42, 44: 44, 46: 46, 49: 49, 57: 49, 55: 49, 52: 49, 51: 51, 59: 51, 53: 53}
RANK = {38: 0, 40: 0, 49: 1, 36: 2, 45: 3, 47: 3, 50: 3, 53: 4, 51: 4, 46: 5, 37: 5, 42: 6, 44: 7}
import re; sys.path.insert(0, str(R / "instruments")); import drums as DK, sounds           # today's kits; N8SOUNDS chooses which
FIRST = dict(kick=36, snare=38, hat=42, open=46, crash=49, ride=51, tom1=50, tom2=47, tom3=45)                       # the drums of the first kit (The Keep, the Citadel)
def key(name):
    if name in FIRST: return FIRST[name]
    m = re.search(r":(\d+)$|-(\d+)(-double)?$|:(\d+)-", name)
    return int(next(g for g in m.groups() if g and g.isdigit())) if m else None
def ours(t): return re.match(r"(body|cym)-", t["instrument"])
def hits(S):
    """every stroke of the song: (picture, key, strength), from the drum list and, for cymbals that have a voice of their own, from their parts"""
    H_ = {}
    for t, k, v in S["drums"]:
        if key(k) in TO: H_[t, key(k)] = max(v, H_.get((t, key(k)), 0))
    for t in S["tracks"]:
        if t["instrument"].startswith("cym-"):
            for n in t["notes"]: H_.setdefault((n["t"], key(t["instrument"])), n["v"])
    return sorted((t, k, v) for (t, k), v in H_.items() if t < S["frames"])
def only(S, k): return dict(S, tracks=[t for t in S["tracks"] if ours(t) and key(t["instrument"]) == k], drums=[d for d in S["drums"] if key(d[1]) == k])
def without(S): return dict(S, tracks=[t for t in S["tracks"] if not ours(t)], drums=[d for d in S["drums"] if key(d[1]) not in TO])
def drums(S, H_, gain, room):
    """room: free voices in every picture"""
    n = S["frames"]; P = np.zeros((n, 16, 4), np.int64); P[:, :, 3] = -1; T = []; ap = np.zeros((n, 2), int); rank = np.full(n, 99); used = np.zeros((n, 16), int); rep = collections.Counter(); base = {}; busy = -1; streams = np.zeros(n, int); tone = np.zeros(n, int); ends = {}; spans = []
    for t, k, v in sorted(H_, key=lambda h: (h[0], RANK[TO[h[1]]])):
        q = TO[k]; d = KIT_[q]; g = gain[k] * v; m = min(d["n"], n - t); rep["strokes"] += 1
        if q == 49 or "metal" not in d: pass
        if q in ends:                                                                                      # the same drum again: it takes its own voices
            a, lanes = ends[q]
            if a > t: P[t:a, lanes, 1] = 0; used[t:a, lanes] = 0
        if q in (42, 44, 46):
            for z in (42, 44, 46):                                                                          # a hi-hat is one thing: closing it ends the open sound
                if z in ends and ends[z][0] > t: a, lanes = ends[z]; P[t:a, lanes, 1] = 0; used[t:a, lanes] = 0
        Pq, Tq = M.voices(d); Pq = Pq[:m, :2].copy(); fr = [l for l in range(16) if not used[t, l]]; free = room[t] - used[t].sum()
        if free < 2:
            old = [(a, z) for z, (a, l) in ends.items() if a > t and RANK[z] >= 4 and used[t, l].all()]     # a ringing cymbal gives its voices to the next stroke
            if old and free + 2 >= 2: a, z = min(old); l = ends[z][1]; P[t:a, l, 1] = 0; used[t:a, l] = 0; rep["a ringing cymbal ended early"] += 1; fr = [l for l in range(16) if not used[t, l]]; free = room[t] - used[t].sum()
        if free >= 2:
            l = fr[:2]; Pq[:, :, 1] = np.minimum(63, np.round(Pq[:, :, 1] * g))
            if d.get("s") is not None and tone[t]:                                                             # another recorded beginning runs: this drum sounds with its two sine voices only
                rep["second drum at once, tone only"] += 1
                if d.get("tail") is None: Pq[:, :, 1] = 0
                else: s_ = len(d["s"]); w = min(m, s_); f0 = d["tail"][0, 0]; Pq[:w, :, 0] = f0; Pq[:w, :, 1] = np.minimum(63, round(d["tail"][0, 1] * g * 1.1)); Pq[:w, :, 2] = 0; Pq[:, :, 3] = -1; Pq[0, :, 3] = 0, 1 << 16
            elif d.get("s") is not None: tone[t:t + len(d["s"])] = 1
            for u in range(1, m):
                if (used[t + u, l].any()) or room[t + u] - used[t + u].sum() < 2: Pq[u:, :, 1] = 0; m = u; rep["cut by the music"] += 1; break
            Pq = Pq[:m]; Pq[:, :, 2] += (Pq[:, :, 2] >= 0) * len(T); T += Tq; P[t:t + m, l] = Pq; used[t:t + m, l] = 1; ends[q] = t + m, l; spans.append([t, m, l])
        else: rep["no voices, noise only"] += 1
        a = d["apu"]; w = min(len(a), n - t); a = a[:w]
        if w and RANK[q] <= rank[t]: ap[t:t + w, 0] = a[:, 0]; ap[t:t + w, 1] = np.minimum(15, np.round(a[:, 1] * g)); ap[t + w:min(n, t + w + 1), 1] = 0; rank[t:t + w] = RANK[q]
    rep["most voices"] = int(used.sum(1).max()); rep["spans"] = spans; return P, T, ap, used, rep
def sound(P, T, ap, n):
    x = chip(P, T if T else [SINE]) if len(T) else np.zeros(int(n * H)); y = console(ap, n); m = min(len(x), len(y)); return post.console(x[:m] + y[:m])
LOST = {}
def gains(S, H_):
    """each new drum as loud in this song as today's"""
    g = {}
    for k in sorted({h[1] for h in H_}):
        o = render(only(S, k))[0]; one = [h for h in H_ if h[1] == k]; w = 1.
        for _ in range(5): P, T, ap, *_ = drums(S, one, {k: w}, np.full(S["frames"], 16)); w *= 10 ** (np.clip(post.lufs(o) - post.lufs(sound(P, T, ap, S["frames"])), -9, 9) / 20)
        d = KIT_[TO[k]]; top = max(int(np.max(d[a])) if a != "tail" else int(d[a][:, 1].max()) for a in ("sv", "tail") if a in d) if "metal" not in d else int(d["metal"][1].max()); lim = 1.12 * 63 / top / max(h[2] for h in one)
        g[k] = min(w, lim); LOST[k] = round(20 * np.log10(w / g[k]), 1)
    return g
VOICES = 6                                                                     # at most, for all drums together
def new(S, gain=None, slots=11):
    """the music is given its voices again, together with the drums: a drum takes a free voice, then one in which a note only rings on, and the report counts what is cut short"""
    H_ = hits(S); g = gain or gains(S, H_); W = {k: v for k, v in without(S).items() if k != "layer_voices"}; n = S["frames"]; P, T, ap, used, rep = drums(S, H_, g, np.full(n, VOICES)); spans = rep.pop("spans")
    lane = [[], []]
    for t, m, l in spans:
        m = int(next((u for u in range(m) if not P[t + u:t + m, l, 1].any()), m)); m and [lane[k].append(dict(t=int(t), d=m, p=60, v=1.)) for k in (0, 1)]
    W = prepare(W); c0 = arrange(W, slots=slots); alone = c0.report                                          # a note whose sound has died away before its end needs no voice any more
    ev = sorted(((x["t"], -tr.get("priority", 1), i, x) for i, tr in enumerate(W["tracks"]) for x in tr["notes"] if x["t"] < n), key=lambda x: x[:3]); last = {}
    for u, v in np.argwhere(c0.r[:, :, 1] > 0): last[c0.owner[u, v]] = u
    if ((c0.r[:, :, 1] > 0).sum(1) + used.sum(1)).max() <= 16:                                             # enough voices at all times: nothing has to be shared out
        x = c0.render(False); y = sound(P, T, ap, n); m = min(len(x), len(y)); return x[:m] + y[:m], dict(rep, fits=True, most=int(((c0.r[:, :, 1] > 0).sum(1) + used.sum(1)).max())), g, (P, T, ap)
    short = {id(x): dict(x, d=int(min(x["d"], max(1, last.get(i, x["t"]) + 1 - x["t"])))) for i, (*_, x) in enumerate(ev)}; W = dict(W, tracks=[dict(tr, notes=[short.get(id(x), x) for x in tr["notes"]]) for tr in W["tracks"]]); mark = [np.round(100 * np.sin(2 * np.pi * h * np.arange(32) / 32 + .4)).astype(int).tolist() for h in (15, 14)]; I = {f"lane{k}": dict(gs_hand(mark[k]), key=f"lane{k}") for k in (0, 1)}
    ch = arrange(dict(W, instruments=dict(W["instruments"], **I), tracks=W["tracks"] + [dict(name=f"lane{k}", instrument=f"lane{k}", gain=.05, priority=9, notes=lane[k]) for k in (0, 1)], drums=[]), slots=slots + 1); r = ch.r; ids = [i for i, w in enumerate(ch.waves) if list(map(int, w)) in mark]; fake = np.isin(r[:, :, 2], ids) & (r[:, :, 1] > 0); have = fake.sum(1); want = np.zeros(n, int)
    for q in lane:
        for z in q: want[z["t"]:z["t"] + z["d"]] += 1
    rep = dict(rep); r[fake, 1] = 0; x = ch.render(False); y = sound(P, T, ap, n); m = min(len(x), len(y)); a = ch.report; rep.update({"softer by dB, voices full": {k: v for k, v in LOST.items() if v}, "notes cut": a["notes_cut"] - alone["notes_cut"], "ringing cut short": a["tails_cut"] - alone["tails_cut"], "layers left out": a["layers_dropped"] + a["layers_cut"] - alone["layers_dropped"] - alone["layers_cut"], "drum pictures without a voice": int((want > have).sum()), "waveforms replaced": a["substituted"] - alone["substituted"], "music alone cuts": alone["tails_cut"]}); return x[:m] + y[:m], dict(rep), g, (P, T, ap)
def gs_hand(w): import gs; return gs.hand([1., 1.], loop=True) | dict(waves=[w], pitch_key=60, release=.001)
