# SPDX-License-Identifier: GPL-2.0-or-later
"""Songs of the games with today's drums and with the kit that was chosen: skins = sample channel and two sine voices, hi-hats = two voices, cymbals = four voices (clean.py).
At most six voices; one waveform place of its own (sine), the table of the cymbals shares a place with the second of two effects that play together for all drums; the sample channel plays one sample at a time and knows no loudness.   (Simulated)
N8SOUNDS=free|unset python3 a5/drums/mix.py CLEAN.pkl SONGS.pkl OUT.pkl KEY ..."""
import sys, pickle, collections; from multiprocessing import Pool; import swap; from swap import *; import clean as C, kits; from ways import FULL
SKIN = (36, 37, 38, 40, 45, 47, 50); SAMPLE = {40: 38, 45: 47, 50: 47}; HATS = (42, 44, 46); IMP = {38: 0, 40: 0, 36: 1, 45: 2, 47: 2, 50: 2, 37: 3}
SRC = None; CLEAN = sys.argv[1] if len(sys.argv) > 1 and sys.argv[0].endswith('mix.py') else 'drums/clean2.pkl'
def stroke_of(q, g, bits=None):
    """drum q of the kit at loudness g (1 = as in the comparison of single drums): what voices, sample channel and noise do"""
    global SRC
    if SRC is None: SRC = pickle.load(open(CLEAN, "rb")), pickle.load(open("drums/single.pkl", "rb"))
    A, X = SRC; c0 = post.console(X[q][0]); x = C.trim(C.tidy(q, X[q][0])); x *= 10 ** ((kits.ld(c0) - kits.ld(post.console(x))) / 20)
    if q in SKIN:
        i = A[q][1]["layers"]; x = C.sharp(x, i["sharp"]) * i["v"] * g; return C.one2(q, x, "layers")[0] if bits is None else C.one2(q, x, "shared", bits=bits)[0]
    return C.one2(q, x * A[q][1]["shimmer"]["v"] * g, "shimmer", **C.HAT.get(q, {}))[0]
def play(H_, K, n):
    """H_: strokes (picture, key, strength); K: key -> (parts, strongest strength in the song).  Returns voices, tables, noise, samples, use of the six lanes, report"""
    P = np.zeros((n, 6, 4), np.int64); P[:, :, 3] = -1; T = []; at = {}; ap = np.zeros((n, 2), int); who = [None] * 3; end = [0] * 3; dm = []; rank = np.full(n, 99); rep = collections.Counter()
    def stop(z, t): P[t:end[z], 2 * z:2 * z + 2, 1] = 0; end[z] = t; who[z] = None
    for t, k, v in sorted(H_, key=lambda h: (h[0], IMP.get(TO[h[1]], 5))):
        q = TO[k]; (Pq, Tq, bits, a, m), top = K[k]; r = v / top; m = min(m, n - t); rep["strokes"] += 1
        if k not in at: at[k] = len(T); T += Tq
        host = None                                                                                              # one table for all cymbals: a hi-hat under a ringing cymbal sounds with the cymbal's table
        if q in HATS: host = next((z for z in range(3) if end[z] > t and who[z] in (49, 51, 53)), None)
        for z in range(3):
            if end[z] <= t: who[z] = None
            elif who[z] == q or (q in HATS and who[z] in HATS) or (q in (49, 51, 53) and who[z] in (51, 53) + HATS): stop(z, t)
        need = Pq.shape[1] // 2; free = [z for z in range(3) if who[z] is None]
        if not free:                                                                                             # a ringing cymbal gives up half of its voices, then a skin its tail
            c_ = collections.Counter(w for w in who if w in (49, 51, 53)); z = next((z for z in (2, 1, 0) if c_[who[z]] == 2), None)
            if z is None: z = min((z for z in range(3)), key=lambda z: (who[z] in SKIN and P[t, 2 * z, 1] > 8, end[z]))
            rep["cut: " + str(who[z])] += 1; stop(z, t); free = [z]
        if len(free) < need: rep["cymbal with half its voices"] += 1
        for j, z in enumerate(free[:need]):
            w = Pq[:m, 2 * j:2 * j + 2].copy(); w[:, :, 1] = np.minimum(63, np.round(w[:, :, 1] * r)); w[:, :, 2] += at[k]
            if host is not None and end[host] > t:
                h = P[t:t + m, 2 * host]; on = h[:, 1] > 0; pk = np.array([np.sqrt(np.mean(np.square(np.asarray(x, float)))) for x in T]) + 1e-9; w[on, :, 1] = np.minimum(63, np.round(w[on, :, 1] * (pk[w[on, 0, 2]] / pk[h[on, 2]])[:, None])); w[on, :, 2] = h[on, 2][:, None]
            P[t:t + m, 2 * z:2 * z + 2] = w; who[z] = q; end[z] = t + m
        if bits is not None:
            if r < .55: rep["soft, without sample"] += 1
            elif dm and dm[-1][0] == t: rep["two samples at once, one left out"] += 1
            else: dm.append((t, SAMPLE.get(q, q)))
        w = min(len(a), n - t); u = IMP.get(q, 5)
        if q in SKIN and u <= rank[t]: ap[t:t + w, 0] = a[:w, 0]; ap[t:t + w, 1] = np.minimum(15, np.round(a[:w, 1] * r)); ap[t + w:t + w + 1, 1] = 0; rank[t:t + w] = u
    return P, T or [SINE], ap, dm, rep
def cons(ap, dm, bits, n):
    names = sorted(bits); S_ = [np.ones(12, np.uint8)]; O = [0, 12]; r = np.zeros((n, 15), np.int64); r[:, 8] = 100; r[:, 13] = -1; r[:, 10] = ap[:, 0]; r[:, 12] = ap[:, 1]
    for q in names: S_.append(np.asarray(bits[q], np.uint8)); O.append(O[-1] + len(bits[q]))
    if dm: q = names.index(dm[0][1]); S_.append(np.r_[S_[0], S_[1 + q]]); O.append(O[-1] + len(S_[-1]))                     # the channel's level starts at 40 in this model, the driver sets 64 at the start
    for i, (t, q) in enumerate(dm): r[t, 13:15] = 1 + names.index(q) if i else len(names) + 1, 15
    return post.to48(c.apu(r, np.concatenate(S_), np.array(O), int(n / c.FPS * c.GRID) + 8, 0))[:int(n * H)]
def kit_of(S, H_):
    """every drum as loud in this song as today's; the loudness is baked into the samples"""
    K = {}; bits = {}; keys = sorted({h[1] for h in H_}, key=lambda k: (TO[k] in (45, 50), -sum(h[1] == k for h in H_))); info = {}            # the snare that is played most gives the sample for both, the middle tom that of all toms
    for k in keys:
        q = TO[k]; one = [h for h in H_ if h[1] == k]; top = max(h[2] for h in one); o = render(only(S, k))[0]; w = top; b = bits.get(SAMPLE.get(q, q)); best = 99
        for _ in range(7):
            p = stroke_of(q, w, b); Z = play(one, {k: (p, top)}, S["frames"]); y = chip(Z[0], Z[1]); z = cons(Z[2], Z[3], {SAMPLE.get(q, q): p[2]} if p[2] is not None else {}, S["frames"]); m = min(len(y), len(z)); d = post.lufs(post.console(y[:m] + z[:m])) - post.lufs(o)
            if abs(d) < abs(best): best = d; K[k] = p, top; keep = w
            if abs(d) < .3: break
            w = min(4., w * 10 ** (-np.clip(d, -8, 8) / 20))
        info[k] = round(float(keep), 2), round(float(best), 1)
        if K[k][0][2] is not None and SAMPLE.get(q, q) not in bits: bits[SAMPLE.get(q, q)] = K[k][0][2]
    return K, bits, info
def new(S, places=9, kitplaces=int(__import__('os').environ.get('KITPLACES', 1))):
    n = S["frames"]; H_ = hits(S); K, bits, info = kit_of(S, H_); P, T, ap, dm, rep = play(H_, K, n); W = {a: b for a, b in without(S).items() if a != "layer_voices"}; W = prepare(W); alone = arrange(W, slots=places).report; mark = np.round(100 * np.sin(2 * np.pi * 15 * np.arange(32) / 32 + .4)).astype(int).tolist(); lane = [[] for _ in range(6)]
    for j in range(6):
        on = P[:, j, 1] > 0; e = np.diff(np.r_[0, on.astype(int), 0]); lane[j] = [dict(t=int(a), d=int(b - a), p=60, v=1.) for a, b in zip(np.nonzero(e == 1)[0], np.nonzero(e == -1)[0])]
    c0 = arrange(W, slots=places); ev = sorted(((x["t"], -tr.get("priority", 1), i, x) for i, tr in enumerate(W["tracks"]) for x in tr["notes"] if x["t"] < n), key=lambda x: x[:3]); last = {}
    for u, v in np.argwhere(c0.r[:, :, 1] > 0): last[c0.owner[u, v]] = u
    short = {id(x): dict(x, d=int(min(x["d"], max(1, last.get(i, x["t"]) + 1 - x["t"])))) for i, (*_, x) in enumerate(ev)}
    W2 = dict(W, tracks=[dict(t, notes=[short.get(id(x), x) for x in t["notes"]]) for t in W["tracks"]] + [dict(name=f"lane{j}", instrument="lane", gain=.05, priority=9, notes=lane[j]) for j in range(6)], instruments=dict(W["instruments"], lane=dict(gs_hand(mark), key="lane")), drums=[])
    ch = arrange(W2, slots=places - kitplaces + 1); r = ch.r; i = [i for i, w in enumerate(ch.waves) if list(map(int, w)) == mark]; fake = np.isin(r[:, :, 2], i) & (r[:, :, 1] > 0); want = (P[:, :, 1] > 0).sum(1); miss = int((want > fake.sum(1)).sum()); r[fake, 1] = 0; music = ch.render(False); a = ch.report
    y = chip(P, T); z = cons(ap, dm, bits, n); m = min(len(y), len(z), len(music)); rep = dict(rep); rep.update({"notes cut": a["notes_cut"] - alone["notes_cut"], "ringing cut": a["tails_cut"] - alone["tails_cut"], "layers out": a["layers_dropped"] + a["layers_cut"] - alone["layers_dropped"] - alone["layers_cut"], "note pictures with another waveform": (a["substituted"], alone["substituted"]), "pictures without a drum voice": miss, "loudness, error dB": info, "sample bytes": {q: len(b) // 8 for q, b in bits.items()}})
    return music[:m] + post.console(y[:m] + z[:m]), rep, (K, bits)
def job(a): k, S = a; o = render(S)[0]; y, rep, z = new(S); return k, o, y, rep, z
if __name__ == "__main__":
    M.templates(); L = pickle.load(open(sys.argv[2], "rb")); R_ = {}
    with Pool(4) as p:
        for k, o, y, rep, z in p.imap_unordered(job, [(k, L[k]) for k in sys.argv[4:] or L]): R_[k] = o, y, rep; print(k, "LUFS", round(post.lufs(o), 1), round(post.lufs(y), 1), "peak", round(float(np.abs(o).max()), 3), round(float(np.abs(y).max()), 3), rep, flush=True)
    pickle.dump(R_, open(sys.argv[3], "wb"))
