# SPDX-License-Identifier: GPL-2.0-or-later
"""The kit that was chosen, as data for a2/driver/drum.s.
make(songs) -> kit: loudness of every drum for one game (one sample each, so one loudness for all its songs), samples, bank text;   put(song, kit) -> song whose drums are strokes of the kit (n8c.Bank.add knows them as song["kit"]).
A stroke = (lane 0 to 2, drum, attenuation 0 to 127, sample yes or no).  A lane is a pair of voices of its own (lane k: voices 2k and 2k+1); a cymbal takes two.  Only the strokes decide which lane: a drum that ends another one takes its lane.
Loudness is counted in steps of 6.02/16 decibels.   Drums: Big Rusty Drums by Karoryfer Samples, CC0 1.0."""
import sys, pathlib, pickle, collections, os; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "a5/drums")]
import numpy as np, mix, swap, clean as C, model as M; from swap import hits, only, TO; from mix import SKIN, SAMPLE, HATS, IMP; from build import by
CLEAN = "drums/clean2.pkl"; STEP = 6.0206 / 16; BIAS = 16; UP = 8; RING = (49, 51, 53)
ID = {36: 1, 38: 2, 40: 3, 37: 4, 45: 5, 47: 6, 50: 7, 42: 8, 44: 9, 46: 10, 49: 11, 51: 12, 53: 13}; SECOND = {49: 14, 51: 15, 53: 16}; THUD = 17
NAME = {36: "kick", 38: "snare", 40: "snare, rim", 37: "side stick", 45: "low tom", 47: "middle tom", 50: "high tom", 42: "closed hi-hat", 44: "pedal hi-hat", 46: "open hi-hat", 49: "crash", 51: "ride", 53: "bell"}
def lg(q, full=126.): return 255 if q <= 0 else int(np.clip(round(BIAS - 20 * np.log10(q / full) / STEP), 0, 254))       # loudness (both voices together, 0 to 126) -> number
def levels():
    """number -> loudness of the first and of the second voice (they may differ by one: half steps), number -> loudness of the console's noise"""
    q = [0 if i >= 250 else int(round(126 * 10 ** ((BIAS + UP - i) * STEP / 20))) for i in range(256)]; q = [min(126, x) for x in q]; f = [15.99 * 10 ** ((BIAS + UP - i) * STEP / 20) for i in range(256)]; return [(x + 1) // 2 for x in q], [x // 2 for x in q], [min(15, int(round(15 * 10 ** ((BIAS + UP - i) * STEP / 20)))) for i in range(256)]
def lgn(v): return 255 if v <= 0 else int(np.clip(round(BIAS - 20 * np.log10(v / 15) / STEP), 0, 254))
def loudness(S):
    """what every drum of a song needs to be as loud as the drum of the old kit there: {drum: (gain, strongest stroke)}, {drum: that of every key}"""
    H_ = hits(S); K, bits, info = mix.kit_of(S, H_); top = {k: max(h[2] for h in H_ if h[1] == k) for k in K}; return {k: (info[k][0], top[k]) for k in K}
def _loud(a):
    """(kept in /tmp/n8/loud: a long piece takes minutes)"""
    import hashlib, os, pickle, pathlib; k, S = a; f = pathlib.Path("/tmp/n8/loud") / (hashlib.sha256((os.environ.get("N8SOUNDS", "") + repr([S["frames"], sorted(hits(S)), S["instruments"], S["tracks"]])).encode()).hexdigest()[:24] + ".pkl")
    if f.exists(): return k, pickle.loads(f.read_bytes())
    M.templates(); r = loudness(S); f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(pickle.dumps(r)); print("loudness", k, flush=True); return k, r
def make(songs, over=None, known=None):
    """songs: {name: song with the old kit}.  One loudness for every drum: the median of the songs"""
    from multiprocessing import Pool; M.templates(); G = collections.defaultdict(list); per = {}
    if known: per = {k: {q: (known["per"][k][str(q)], max(h[2] for h in hits(S) if h[1] == q)) for q in {h[1] for h in hits(S)}} for k, S in songs.items()}; over = {int(q): g for q, g in known["gain"].items()}                    # measured before: the loudness of every drum of every piece (a4/wad/drums.json)
    else:
      with Pool(4) as p:
        for k, L in p.imap_unordered(_loud, songs.items()):
            per[k] = L
            for key, (g, top) in L.items(): G[TO[key]].append(g)
    g = {q: float(np.median(v)) for q, v in G.items()}; g.update(over or {}); D = {}; bits = {}
    for q in sorted(g, key=lambda q: (q in (45, 50), q == 40, q)):
        s = SAMPLE.get(q, q)
        if s in SKIN and s not in bits: bits[s] = mix.stroke_of(s, g.get(s, g[q]))[2]                    # the drum that lends its sample need not be played itself
        P, T, b, ap, n = mix.stroke_of(q, g[q], None if q == s else bits[s]); D[q] = dict(P=P, T=T, ap=ap, n=n)
        if q == s and q in SKIN: bits[q] = b
    return dict(gain=g, drums=D, bits=bits, per=per)
def data(kit):
    """-> (text for the bank of the kit, text for the samples between $C000 and $FFFF, bytes)"""
    ids = {}; t = ""; w = lambda n, v: f"{n}:\n{by(v)}"; D = kit["drums"]; n_ = 18; ty = [0] * n_; cnt = [0] * n_; nz = [0] * n_; rk = [9] * n_; sm = [0] * n_; lab = ["kd_none"] * n_; nl = ["kd_none"] * n_; smp = sorted(kit["bits"]); used = {}
    for q, d in D.items():
        P, T, ap, n = d["P"], d["T"], d["ap"], d["n"]; i = ID[q]; p3 = lambda x: [int(x) & 255, int(x) >> 8 & 255, int(x) >> 16 & 63]; head = lambda a: [p3(P[0, a[0], 3])[1]] + [p3(P[0, j, 3])[2] for j in a] + [y for j in a for y in (int(P[0, j, 0]) & 255, int(P[0, j, 0]) >> 8)]
        lab[i] = f"kd{i}"; m = int(np.nonzero(P[:, :, 1].any(1))[0].max()) + 1; cnt[i] = m + 1; rk[i] = IMP.get(q, 5)
        if q in SKIN:
            b = head((0, 1)); [b.extend((int(P[u, 0, 0]) & 255, int(P[u, 0, 0]) >> 8, lg(int(P[u, 0, 1] + P[u, 1, 1])))) for u in range(m)]; sm[i] = 1 + smp.index(SAMPLE.get(q, q))
            z = int(np.nonzero(ap[:, 1])[0].max()) + 1 if ap[:, 1].any() else 0
            if z: nz[i] = z + 1; nl[i] = f"kn{i}"; t += w(nl[i], [int(ap[0, 0]), int(ap[min(1, len(ap) - 1), 0])] + [lgn(int(v)) for v in ap[:z, 1]])
            t += w(lab[i], b)
        else:
            J = P.shape[1]; e = np.array([np.sqrt(np.mean(np.square(np.asarray(x, float)))) for x in T]) + 1e-9; ty[i] = 1 | (4 if q in RING else 0); body = []; ref = 180.
            for u in range(0, m, 4):
                k = int(P[u, 0, 2]); pk = int(np.clip(round(-20 * np.log10(e[k] / ref) / STEP), 0, 200)); x = [int(P[v, 0, 1]) if v < m else 0 for v in range(u, u + 4)]; body += [pk] + [min(255, lg(2 * y) + pk) if y else 255 for y in x] + [int(y) & 255 for y in T[k]]
            t += w(lab[i], head((0, 1)) + body)
            if J == 4: s = SECOND[q]; ty[s] = 2; cnt[s] = cnt[i]; lab[s] = f"kd{s}"; rk[s] = 9; t += w(lab[s], head((2, 3)))
    if 36 in kit["bits"]: sm[THUD] = 1 + smp.index(36); ty[THUD] = 8                                                    # the thud of the first kit: the kick's sample, slower, no voice
    a, b, c_ = levels()
    x = w("kx0", a) + w("kx1", b) + w("kxn", c_) + w("ksine", [int(v) & 255 for v in M.SINE]) + w("kd_type", ty) + w("kd_len", cnt) + w("kd_nlen", nz) + w("kd_rank", rk) + w("kd_smp", sm) + w("kd_rate", [13 if i == THUD else 15 for i in range(n_)])
    main = {s: ID[q] for q, s in SECOND.items()}; body = [f"kd{main.get(i, i)}+7" if y != "kd_none" else y for i, y in enumerate(lab)]                    # the second pair of a cymbal follows the first one
    for n, l in (("kd", lab), ("kd_n", nl), ("kd_b", body)): x += f"{n}_lo:\n" + "".join(f".byte <({y})\n" for y in l) + f"{n}_hi:\n" + "".join(f".byte >({y})\n" for y in l)
    B = {q: np.packbits(np.asarray(kit["bits"][q], np.uint8), bitorder="little").tobytes() for q in smp}; assert all(len(b) % 16 == 1 for b in B.values())
    x += "ksa: .byte 0\n" + "".join(f".byte <((kick{q} - $C000) / 64)\n" for q in smp) + w("ksl", [0] + [(len(B[q]) - 1) // 16 for q in smp]) + "kd_none: .byte 0\n" + t; s = "".join(".align 64\n" + w(f"kick{q}", B[q]) for q in smp); return x, s, dict(bank=sum(l.count(",") + 1 for l in x.splitlines() if ".byte" in l), samples={NAME[q]: len(B[q]) for q in smp}, names=[f"kick{q}" for q in smp])
OLD = {"thud"}                                                                       # drums of the first kit whose one-bit sample is the old kick
def tidy(at, busy, natural, lanes):
    """the pairs of voices are alike: every stroke may take any pair that is free then.  Of all choices the one that gives a combination used already (the most often used one).  -> the same music with fewer combinations"""
    import itertools; seen = collections.Counter(); out = {}; new = [[] for _ in busy]; life = {(z, a): b for z, l in enumerate(busy) for a, b in l}; now = {}        # now: old pair -> (new pair, end, end if nothing had cut it)
    for t in sorted(at):
        x = at[t]; fresh = {r[0]: r for r in x if r[0] < 3 and r[1]}; gone = [r for r in x if r[0] < 3 and r[1] and fresh[r[0]] != r]; fresh = list(fresh.values()); rest = [r for r in x if r[0] == 3] + [(3, r[1], 0, 1) for r in gone if r[3]]      # two strokes on one pair in one picture: the first keeps only its sample
        held = {z: n for z, (n, e, _) in now.items() if e > t}; cut = {n for n, e, f in now.values() if e == t and f > t}                                # pairs that go on; pairs that are cut short here
        free = [n for n in range(lanes) if n not in held.values()]; best = None
        for q in itertools.permutations(free, len(fresh)):
            m = dict(zip((r[0] for r in fresh), q)); c = tuple(sorted([(m[r[0]], *r[1:]) for r in fresh], key=lambda r: r[0]) + [(n, 0, 0, 0) for n in sorted(cut - set(q))] + rest); k = (seen[c], -len(c), [-n for n in q])
            if best is None or k > best[0]: best = k, c, m
        _, c, m = best; seen[c] += 1; out[t] = c
        now = {z: q for z, q in now.items() if q[1] > t}
        for r in fresh: b = life[r[0], t]; now[r[0]] = (m[r[0]], b, natural[r[0], t]); new[m[r[0]]].append((t, b))
    return out, [sorted(l) for l in new]
def fewer(at, report, most=96, rows=250):
    """a piece may hold 96 different combinations of strokes: the most alike (same voices, drums and samples, nearest loudness) become one until it does; no stroke ends further from its loudness than necessary"""
    n = collections.Counter(at.values()); shape = lambda c: tuple((z, i, s) for z, i, _, s in c); gap = lambda x, y: max(abs(p[2] - q[2]) for p, q in zip(x, y)); of = {c: [c] for c in n}; far = 0
    g = collections.defaultdict(list); [g[shape(c)].append(c) for c in n]
    while len(of) > most or sum(map(len, of)) > rows:
        c = [(max(gap(m, b) for m in of[a]), sum(n[m] for m in of[a]), a, b) for l in g.values() for a in l for b in l if a != b]
        if not c: raise OverflowError(f"{len(of)} combinations of strokes that cannot be joined")
        d, _, a, b = min(c); of[b] += of.pop(a); g[shape(a)].remove(a); far = max(far, d)
    if far: report["combinations joined"] = len(n) - len(of); report["by at most, tenths of a decibel"] = round(10 * STEP * far); report["strokes moved by more than 1.5 decibels"] = sum(n[m] for b, l in of.items() for m in l if gap(m, b) > 4)
    to = {m: b for b, l in of.items() for m in l}; return {t: to[x] for t, x in at.items()}
def put(S, kit, per=None, quiet=.55, lanes=3, thin=False, chip=False, lift=0, home=False):
    """home: every drum prefers voices of its own (kick, snare, the rest), which gives fewer different combinations; the strokes of a song: S["kit"] = dict(at={picture: ((lane, drum, attenuation, sample), ...)}, busy=[lane: [(from, to)]])"""
    L = per or loudness(S); natural = {}; H_ = [h for h in hits(S) if not (chip and TO[h[1]] in SECOND)]; g = kit["gain"]; D = kit["drums"]; n = S["frames"]; at = collections.defaultdict(list); busy = [[], [], []]; who = [None] * 3; end = [0] * 3; rep = collections.Counter(); smp = {}
    for t, k, v in sorted(H_, key=lambda h: (h[0], IMP.get(TO[h[1]], 5))):
        q = TO[k]; r = v / L[k][1] * L[k][0] / g[q] * 10 ** (lift / 20); m = min(int(D[q]["n"]), n - t); rep["strokes"] += 1; need = 2 if q in SECOND and not thin else 1; free = []; stopped = []
        for z in range(lanes):
            if end[z] <= t: who[z] = None
            elif who[z] == q or (q in HATS and who[z] in HATS) or (q in RING and who[z] in (51, 53) + HATS): stopped.append(z); who[z] = None; busy[z][-1][1] = t
        free = stopped + [z for z in range(lanes) if who[z] is None and z not in stopped]
        while len(free) < 1:                                                                             # a ringing cymbal gives up half of its voices, then a skin its tail
            c_ = collections.Counter(w for w in who if w in SECOND); z = next((z for z in reversed(range(lanes)) if c_[who[z]] == 2), None)
            if z is None: z = min(range(lanes), key=lambda z: (who[z] in SKIN and end[z] - t > .7 * D[who[z]]["n"], end[z]))
            rep["cut: " + str(who[z])] += 1; busy[z][-1][1] = t; who[z] = None; free = [z]
        if home: free = sorted(free, key=lambda z: (z != (0 if q == 36 else 1 if q in (38, 37) else 2), -z))
        if len(free) < need: rep["cymbal with half its voices"] += 1
        a = int(np.clip(round(UP - 20 * np.log10(max(r, 1e-3)) / STEP), 0, 127)); s = 0                            # 0 = 3 decibels louder than the kit's own stroke
        if thin and q in SECOND: a = max(0, a - 8)                                                       # one pair alone: 3 decibels louder
        a = int(round(a / 2)) * 2 if a > 12 else a
        if q in SKIN:
            if v / L[k][1] < quiet: rep["soft, without sample"] += 1
            elif t in smp: rep["two samples at once, one left out"] += 1
            else: s = 1; smp[t] = q
        for j, z in enumerate(free[:need]): at[t].append((z, ID[q] if j == 0 else SECOND[q], a, s)); who[z] = q; end[z] = t + m; natural[z, t] = t + m; busy[z].append([t, t + m])
        for z in stopped:
            if z not in free[:need]: at[t].append((z, 0, 0, 0))
    left = [d for d in S["drums"] if swap.key(d[1]) not in TO or chip and TO[swap.key(d[1])] in SECOND]
    if 36 in kit["bits"]:
        for t, k, v in left:
            if k in OLD and t not in smp: at[t].append((3, THUD, 0, 1))
    if home: at, busy = tidy(at, [[tuple(b) for b in l if b[1] > b[0]] for l in busy], natural, lanes)
    at = {t: tuple(x) for t, x in at.items()}; S2 = swap.without(S); S2 = dict(S2, drums=left, kit=dict(at=fewer(at, rep), busy=[[tuple(b) for b in l if b[1] > b[0]] for l in busy], report=dict(rep))); return S2
def for_themes(T, over=None, lanes=3, thin=(), chip=(), lift={}, known=None):
    """lanes: pairs of voices that the drums may take; thin: arrangements whose cymbals take one pair instead of two; chip: whose cymbals stay on the console's noise, because the music needs all voices; lift: decibels.  T: {name: theme as adaptive.compile_theme takes it}.  Every theme gets the kit: one kit for all of them.  -> the kit, what it takes"""
    L = {(k, a): S for k, x in T.items() for a, (S, _) in x["arrangements"].items() if hits(S)}; kit = make(L, over, known); x, s, info = data(kit)
    for k, y in T.items():
        for a, (S, o) in list(y["arrangements"].items()):
            if (k, a) in L or S["drums"]: y["arrangements"][a] = put(S, kit, kit["per"].get((k, a), {}), lanes=lanes, thin=a in thin, chip=a in chip, lift=lift.get(a, 0)), o
        y["drumkit"] = x, s
    return kit, info
def console(b, per, bits):
    """the console's part of a run: noise, pulses, triangle and the kit's samples as the driver started them; bits: kit["bits"]"""
    import re; L = {n: int(a, 16) for a, n in re.findall(r"al (\w+) \.(\w+)", (pathlib.Path(b.dir) / "o.lbl").read_text())}; names = sorted(bits); where = {(L[f"kick{q}"] - 0xC000) // 64: i for i, q in enumerate(names)}
    r = np.zeros((len(per), 15), np.int64); g = [0] * 24; first = True; r[:, 13] = -1
    for u, l in enumerate(per):
        re_ = [0, 0]; dm = -1
        for a, v in l.tolist():
            if 0x4000 <= a < 0x4018:
                g[a - 0x4000] = v
                if a in (0x4003, 0x4007): re_[(a - 0x4003) // 4] = 1
                if a == 0x4015 and v & 16: dm = where[g[0x12]]; assert (g[0x13] * 16 + 1) * 8 == len(bits[names[dm]])
        for h in (0, 1): r[u, 4*h:4*h+4] = g[2 + 4*h] | (g[3 + 4*h] & 7) << 8, g[4*h] >> 6, g[4*h] & 15, re_[h]
        r[u, 8:15] = g[10] | (g[11] & 7) << 8, g[8] == 255, g[14] & 15, g[14] >> 7, g[12] & 15, (len(names) + 1 if first else 1 + dm) if dm >= 0 else -1, g[16] & 15
        if dm >= 0 and first: lead = np.r_[np.ones(12, np.uint8), np.asarray(bits[names[dm]], np.uint8)]; first = False
    S_ = [np.ones(12, np.uint8)] + [np.asarray(bits[q], np.uint8) for q in names] + ([] if first else [lead]); O = np.cumsum([0] + [len(x) for x in S_]); return M.post.to48(M.c.apu(r, np.concatenate(S_), O, int(len(per) / M.FPS * M.c.GRID) + 8, 0)), r
def heard(b, per, bits):
    import run as G; x = G.sound(per) * M.FULL * 63 / 64 * 127 / 128; y, _ = console(b, per, bits); m = min(len(x), len(y)); return M.post.console(x[:m] + y[:m])
if __name__ == "__main__":
    L = pickle.load(open("drums/songs2.pkl", "rb")); k = make({x: L[x] for x in sys.argv[1:]}); x, s, i = data(k); print(k["gain"], i); pickle.dump(k, open("/tmp/kit.pkl", "wb"))
    for n in sys.argv[1:]: S = put(L[n], k, k["per"][n]); q = S["kit"]; print(n, q["report"], "combinations", len(set(q["at"].values())), "entries", sum(map(len, set(q["at"].values()))), "drums left", collections.Counter(d[1] for d in S["drums"]))
