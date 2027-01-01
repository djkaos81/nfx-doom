# SPDX-License-Identifier: GPL-2.0-or-later
"""The music compiler: songs in the common format -> data for the A2 driver.  One path for MIDI, Furnace and written scores.
compile_bank(songs, options) -> Bank with .run(i): plays song i in the 6502 simulator, .sound(i): what the console would play, .report(i)."""
from song import *; from build import *; import pack, copy, collections, re
NOISE_ID = 63; N0 = 12                                                                                      # note 0 of the driver = MIDI 12
D0 = .43; inc = lambda p: min(65535, int(round(HZ(p) / FS_CHIP * 2 ** 22)))
att_of = lambda x: 255 if x < 10 ** (-60 / 20) else max(0, int(round(-40 * np.log10(x))))
def mlevel(cents, up=1.): return min(31, max(1, int(round(2 * np.log2(max(1e-3, up * inc(N0) * abs(2 ** (cents / 1200) - 1)) / D0)))))      # up: the driver scales bends in steps of half an octave; a drum is always played at one pitch, so its place inside the step is known
def fixed_tables():
    ex = lambda n: [min(n, int(round(n * 10 ** (-x / 40)))) if x < 120 else 0 for x in range(256)]; s8 = [0, .7071, 1, .7071, 0, -.7071, -1, -.7071]; v = [int(round(q * D0 * 2 ** (l / 2))) if l else 0 for l in range(32) for q in s8]; f = [inc(p + N0) for p in range(96)]
    pul = [min(2047, max(8, int(round(c.CPU / 16 / HZ(p + N0))) - 1)) for p in range(96)]; vp = [int(round(-q * 2 ** (l / 2) * .32)) if l else 0 for l in range(32) for q in s8]
    return dict(exp6=ex(63), exp4=ex(15), exptri=[0xff if x < 120 else 0x80 for x in range(256)], viblo=v, vibhi=[x >> 8 for x in v], vibp=[max(-127, min(127, x)) for x in vp], frlo=[x & 255 for x in f], frhi=[x >> 8 for x in f], aplo=[x & 255 for x in pul], aphi=[x >> 8 | 8 for x in pul], nlevel=[(p // 6) << 3 for p in range(96)], alevel=[max(0, 15 - p // 6) << 3 for p in range(96)]), f, [x | 0x800 for x in pul]
class Bank:
    share = 0                                                                                          # 1: crowded bars are planned over all parts (see crowded)
    def __init__(s, voices=16, slots=12, tol=(1, 1, 2), reserve_slots=0, ring=1): s.ring = ring; s.seen = {}; s.merge = {}; s.home = {}; s.nw = voices; s.slots = slots; s.tol = tol; s.pages = [[(0, 255, 0, 0, 0, 0, 0)], [(0, 255, 0, 0, 0, 0, 0)]]; s.nodes = [{}, {}]; s.page = 0; s.over = 0; s.nv = voices; s.ins = []; s.key = {}; s.waves = []; s.wid = {}; s.fix = []; s.drum = {}; s.dm = []; s.songs = []; s.info = []; s.group = {}; s.resident = reserve_slots; s.late = [0] * voices; s.stay = []                  # stay: waveforms that are in the last slots all the time (effects on borrowed voices)
    rows = property(lambda s: s.pages[s.page]); node = property(lambda s: s.nodes[s.page])                  # two sets of envelope steps: 0 the music's wavetable voices, 1 effects and the console's channels
    def wave(s, w):
        k = tuple(int(x) for x in w)
        if k not in s.wid: s.wid[k] = len(s.waves); s.waves.append(list(k))
        return s.wid[k]
    def wave_run(s, ws):
        """Waveforms of one envelope, next to each other -> number of the first."""
        k = tuple(tuple(int(x) for x in w) for w in ws)
        if len(k) == 1: return s.wave(k[0])
        if k not in s.wid: s.wid[k] = len(s.waves); [s.wid.setdefault(x, len(s.waves) + i) for i, x in enumerate(k)]; s.waves += [list(x) for x in k]
        return s.wid[k]
    def fast(s, A, i, e):
        """Steps of half a decibel a picture that the curve needs from here on, rounded up."""
        j = min(e - 1, i + 6); return -(-abs(A[j] - A[i]) // max(1, j - i))
    def chain(s, seq, loop=None):
        """seq: (attenuation, waveform, vibrato) a picture -> index of the first row.  A row is a start value and up to 255 equal steps, so that a long even decay is one row; rows are shared, equal endings too."""
        n = len(seq); seg = []; i = 0; stop = {loop} if loop else set(); A = [min(x[0], 120) for x in seq]
        def ramp(i, e, t):
            """The longest row from picture i on: (pictures covered, pictures a step, step, steps)."""
            a = A[i]; j = i + 1; f_ = 0
            while j < e and abs(A[j] - a) < t: j += 1
            if j == e: return e - i, e - i, 0, 0                                                       # level to the end of the stretch
            bst = (j - i, j - i, 0, 0)
            for st in (1, 2, 3, 4, 6, 8, 12, -1, -2, -3, -4, -6, -8):
                if abs(st) > max(1, 2 * s.fast(A, i, e)): continue                                       # small steps: a jump of 2 dB every sixth picture is heard, half a decibel every second one is not
                k = next((q for q in range(i + 1, min(e, i + 200)) if (A[q] - a) * (1 if st > 0 else -1) >= max(abs(st), 6)), None) or min(e - 1, i + 199); est = (k - i) * abs(st) / max(1, abs(A[k] - a))
                for fr in {max(1, int(est)), max(1, int(est)) + 1, max(1, int(round(est)))}:
                    c_ = 0; q = i
                    while q < e and abs(A[q] - (a + st * ((q - i) // fr))) <= t and 0 <= a + st * ((q - i) // fr) <= 122: q += 1
                    m = (q - i) // fr if q < e else -(-(q - i) // fr); m = min(m, 256)
                    if m > 1 and fr < 256 and min(m * fr, e - i) > bst[0] + 2: bst = (min(m * fr, e - i), fr, st, m - 1)
            return bst
        while i < n:
            e = i + 1
            while e < n and e not in stop and seq[e][1:] == seq[i][1:] and (seq[e][0] >= 120) == (seq[i][0] >= 120): e += 1
            t = s.tol[0 if i < 6 else 1 if i < 20 else 2]
            if seq[i][0] >= 120: L, fr, st, rp = min(e - i, 255), min(e - i, 255), 0, 0
            else: L, fr, st, rp = ramp(i, e, t); L = min(L, 255) if not rp else L; fr = min(fr, 255)
            if rp and (i + L < i + fr * (rp + 1)): rp = max(0, -(-L // fr) - 1); L = min(L, fr * (rp + 1)); last = L - fr * rp
            seg.append((i, fr, seq[i][0], *seq[i][1:], st, rp)); i += fr * (rp + 1) if i + fr * (rp + 1) <= e else (e - i if False else L)
            if i > e: i = e
        def rows_of(x): return x[1:]                                                                   # frames, attenuation, waveform, vibrato, step, steps
        if loop is not None and loop < n:
            k = next(q for q, x in enumerate(seg) if x[0] == loop); body = tuple(rows_of(x) for x in seg[k:])
            if ("loop", body) not in s.node:
                at = len(s.rows); s.node["loop", body] = at
                for q, x in enumerate(body): s.rows.append((*x[:4], at + (q + 1) % len(body), *x[4:]))
            nx = s.node["loop", body]; seg = seg[:k]
        else:
            x = rows_of(seg.pop())
            if x[5]: seg.append((0, *x)); x = (0, max(0, min(255, x[1] + x[4] * (x[5] + 0))), x[2], x[3], 0, 0)
            key = ("end", *x[1:4])
            if key not in s.node: s.node[key] = len(s.rows); s.rows.append((0, *x[1:4], len(s.rows), 0, 0))
            nx = s.node[key]
        for x in reversed(seg):
            x = rows_of(x); key = (*x[:4], nx, *x[4:])
            if key not in s.node: s.node[key] = len(s.rows); s.rows.append(key)
            nx = s.node[key]
        return nx
    def group_of(s, I, layer, gain, wave=None, fast=False):
        """All key zones of one layer of an instrument, next to each other -> number of the first."""
        L = layer or {}; key = (json.dumps(I, sort_keys=True), json.dumps(L, sort_keys=True), round(gain, 5), wave, s.page)
        if key in s.group: return s.group[key]
        s.group[key] = len(s.ins)
        for z in I["zones"]:
            vol = L.get("volume") or z["volume"]; own = bool(L.get("volume")); lp = None if own else z.get("loop"); vl = None if own else z.get("vloop"); wl = None if L.get("wave") else z.get("wloop"); tr = I.get("tremolo") or {}; vib = L.get("vibrato") or I["vibrato"]; dl = int(L.get("delay", 0))
            if L.get("noise"): wt, first = [(0, 0)], NOISE_ID
            else:
                wt = [(0, wave)] if wave is not None and wave < len(I["waves"]) else L.get("wave") or [(a, w + L.get("wave_shift", 0)) for a, w in z["wave"]]; ids = list(dict.fromkeys(w for _, w in wt)); first = s.wave_run([I["waves"][w] for w in ids]); wt = [(a, ids.index(w)) for a, w in wt]
            v0, v1 = int(vib["delay"] * c.FPS) + 1, int((vib["delay"] + vib["ramp"]) * c.FPS) + 1; pt = (L if L.get("noise") else I).get("pitch"); n = max(len(vol), v1 + 1 if vib["depth"] >= 3 else 0, max(a for a, _ in wt) + 1, int(pt[-1][0]) + 2 if pt else 0); loop = None
            if vl and vl[1] > vl[0]: loop = vl[0]; n = vl[1]
            if tr.get("depth"): per = max(2, int(round(c.FPS / tr["rate"]))); loop = max(loop or 0, len(vol) - 1 if lp is not None else 0) if not vl else 0; n = loop + per
            if wl and wl[1] > wl[0] and loop is None: loop = wl[0]; n = wl[1]
            seq = []; moved = False
            for f in range(n):
                g = wrap(f, vl); e = vol[g] if g < len(vol) else vol[-1] if lp is not None or vl else 0.
                if tr.get("depth"): e *= 10 ** (-tr["depth"] / 20 * (.5 - .5 * np.cos(2 * np.pi * f / per)))
                cents = bend(pt, f) if pt else 0.; m = 0
                if abs(cents) >= 2: m = mlevel(cents, 2 ** ((round(I["pitch_key"]) - N0) % 6 / 12) if "pitch_key" in I and I.get("category") == "percussion" else 1.) << 3 | (2 if cents > 0 else 6); moved = True
                elif vib["depth"] >= 3 and f >= v0: m = mlevel(vib["depth"] * (1 if f >= v1 else .5)) << 3; moved = True
                elif moved: m = 1 << 3 | 4
                seq.append((att_of(e), steps(wt, wrap(f, wl)), m))
            if lp is None and not vl and seq[-1][0] < 120 and not tr.get("depth") and not L.get("sustain"): seq.append((255, seq[-1][1], seq[-1][2]))
            seq = [(255, seq[0][1], 0)] * dl + seq; loop = None if loop is None else loop + dl
            peak = gain * L.get("gain", 1.) * I.get("gain", 1.) * z.get("trim", 1.) / (FULL * 63 / 64); base = max(0, int(round(-40 * np.log10(peak)))); st = 6.02 / .5 / (max(.004, L.get("release", I["release"])) * c.FPS); b, a = min(((b, a) for b in range(1, 6) for a in range(1, 97)), key=lambda q: abs(q[1] / q[0] - st) / st + q[0] * .02)
            det = L.get("cents", 0) + 1200 * np.log2(L.get("ratio", 1.)); det -= 100 * round(det / 100); fl = 1 if L.get("phase", 0) > 1 else 0; idet = 0 if abs(det) < 1.5 else mlevel(det) << 3 | (2 if det > 0 else 6)
            if L.get("fixed"):
                q = min(65535, int(round(L["fixed"] / FS_CHIP * 2 ** 22))); q in s.fix or s.fix.append(q); fl |= 128; idet = s.fix.index(q) + 1
            s.ins.append(dict(mstart=s.chain(seq, loop), rstep=a, rfrm=b, ibase=min(200, base), iflag=fl, iwav=first, idet=idet))
        return s.group[key]
    def plain(s, seq, rel=(40, 1)):
        k = ("plain", tuple(seq), rel); was = s.page; s.page = 1
        if k not in s.key: s.key[k] = len(s.ins); s.ins.append(dict(mstart=s.chain(list(seq)), rstep=rel[0], rfrm=rel[1], ibase=0, iflag=0, iwav=0, idet=0))
        s.page = was; return s.key[k]
    # ---------------------------------------------------------------- one song
    def crowded(s, song, bars, F, nv):
        """Bars in which the parts together would take more voices than there are, because each part spreads its notes over several: {(part, bar): (voices it may use, its notes only ring)}.
        First the parts give up voices they do not need at any moment; then instruments that only ring on (piano, harp, plucked strings, bells) let old notes end early, down to the largest chord struck at once."""
        cap = {}; cuts = list(bars) + [F]; P = []; avail = nv
        for ti, tr in enumerate(song["tracks"]):
            I = song["instruments"][tr["instrument"]]; ns = sorted((n for n in tr["notes"] if n["t"] < F), key=lambda n: n["t"]); ring = int(min(60, 3.5 * I["release"] * c.FPS)); top = lambda ms, at: max((sum(m["t"] <= x < m["t"] + m["d"] for m in ms) for x in at), default=0)
            m = top(ns, {n["t"] for n in ns}); lanes = tr.get("lanes") or min(8, m + (min(s.ring, tr.get("ring", 1)) if ring > 9 else 0))
            if any(x.get("phase", 0) > 1 for x in I["layers"]): avail -= 2 * lanes; continue
            P.append((ti, ns, lanes, I.get("category") in ("keys", "plucked", "bell") and "rgan" not in I["name"], top))
        for b in range(len(bars)):
            a, z = cuts[b], cuts[b + 1]; Q = []
            for ti, ns, lanes, soft, top in P:
                R = [n for n in ns if n["t"] < z and n["t"] + n["d"] > a]
                if not R: continue
                at = {max(a, n["t"]) for n in R}; chord = max((sum(n["t"] == x for n in R) for x in at), default=1); Q.append([ti, min(lanes, len(R)), min(lanes, top(R, at)), min(lanes, max(1, chord)), soft])
            if sum(q[1] for q in Q) <= avail: continue
            while sum(q[1] for q in Q) > avail:
                w = [q for q in Q if q[1] > q[2]] or [q for q in Q if q[4] and q[1] > q[3]]
                if not w: break
                max(w, key=lambda q: q[1] - (q[2] if q[1] > q[2] else 0))[1] -= 1
            cap.update({(q[0], b): (q[1], q[4]) for q in Q})
        return cap
    def add(s, song, music_voices=None, spread=True):
        nv = music_voices or s.nw; late = [(0, 1, 0, 2, 0, 1, 0, 2)[v % 8] if spread else 0 for v in range(s.nw)]; F = song["frames"]; loop = song.get("loop", 0); rep = dict(title=song["title"], notes=0, notes_dropped=0, layer_notes_dropped=0, tails=0, warnings=[]); bars = [b for b in song.get("bars") or [] if b < F] or list(range(0, F, 96)); bars = sorted(set(bars) | {0} | ({loop} if loop else set())); cuts = bars + [F]; units = []
        cap = s.crowded(song, bars, F, nv) if s.share else {}
        for ti, tr in enumerate(song["tracks"]):
            I = song["instruments"][tr["instrument"]]; ns = sorted((n for n in tr["notes"] if n["t"] < F), key=lambda n: (n["t"], -n["p"])); rep["notes"] += len(ns)
            if not ns: continue
            held = I["zones"][0].get("loop") is not None or I["zones"][0].get("vloop"); ring = int(min(60, 3.5 * I["release"] * c.FPS)); ev = sorted([(n["t"], 1) for n in ns] + [(min(F, n["t"] + n["d"]), -1) for n in ns]); k = m = 0
            for _, q in sorted(ev): k += q; m = max(m, k)
            lanes = tr.get("lanes") or min(8, m + (min(s.ring, tr.get("ring", 1)) if ring > 9 else 0)); L = [[] for _ in range(lanes)]; end = [0] * lanes; age = [-1] * lanes; bi = 0; cnt = 0
            for n in ns:
                while bi + 1 < len(bars) and n["t"] >= bars[bi + 1]:                                      # at a bar line the choice starts again from the first voice, so that equal bars look equal
                    bi += 1; age = [-1 if end[i] <= bars[bi] else age[i] for i in range(lanes)]
                if (ti, bi) in cap:                                                                       # a crowded bar: this part keeps to fewer voices
                    q, soft = cap[ti, bi]; lim = min(q, lanes); on = [i for i in range(lanes) if L[i] and L[i][-1]["t"] + L[i][-1]["d"] > bars[bi]]; idle = [i for i in on if end[i] <= n["t"]]; old = [i for i in on if end[i] > n["t"] > L[i][-1]["t"]]
                    if soft:
                        while len(on) > lim and [i for i in old if L[i][-1]["t"] < bars[bi]]:                 # what still rings from the bar before ends here, the oldest first
                            i = min((i for i in old if L[i][-1]["t"] < bars[bi]), key=lambda i: L[i][-1]["t"]); x = L[i][-1]; L[i][-1] = dict(x, d=bars[bi] - x["t"]); end[i] = bars[bi]; rep["tails"] += 1; old.remove(i); on.remove(i)
                    if idle: i = min(idle, key=lambda i: (end[i], i))
                    elif len(on) < lim or not (old and soft):
                        i = min((i for i in range(lanes) if end[i] <= n["t"]), key=lambda i: (i not in on, age[i], i), default=None)
                        if i is None: i = min(range(lanes), key=lambda i: end[i]); rep["notes_dropped"] += L[i][-1]["t"] == n["t"]; L[i][-1] = dict(L[i][-1], d=n["t"] - L[i][-1]["t"]); rep["tails"] += 1
                    else: i = min(old, key=lambda i: L[i][-1]["t"]); L[i][-1] = dict(L[i][-1], d=n["t"] - L[i][-1]["t"]); rep["tails"] += 1
                    cnt += 1; age[i] = cnt; end[i] = min(F, n["t"] + n["d"]); L[i].append(dict(n, d=max(1, end[i] - n["t"]))); continue
                free = [i for i in range(lanes) if end[i] <= n["t"]]
                if not free: i = min(range(lanes), key=lambda i: end[i]); rep["notes_dropped"] += L[i][-1]["t"] == n["t"]; L[i][-1] = dict(L[i][-1], d=n["t"] - L[i][-1]["t"]); rep["tails"] += 1
                else: i = min(free, key=lambda i: (age[i], i))
                cnt += 1; age[i] = cnt; end[i] = min(F, n["t"] + n["d"]); L[i].append(dict(n, d=max(1, end[i] - n["t"])))
            L = [[n for n in l if n["d"] > 0] for l in L]; lay = layers(I); lay[0] = lay[0] if I.get("noise_voice") else None; pair = next((x for x in lay[1:] if x.get("phase")), None)
            for li, notes in enumerate(L):
                if not notes: continue
                sets = [[lay[0], pair]] if pair else [[lay[0]]]; sets += [[x] for x in lay[1:] if x is not pair]; fx = tr.get("voices"); assert not fx or len(L) * len(sets) <= len(fx) and not pair, f"{tr['name']}: {len(L)} lanes x {len(sets)} layers on voices {fx}"
                for q, group in enumerate(sets): units.append(dict(fixed=fx and fx[li * len(sets) + q], track=ti, lane=li, rank=(q, -tr.get("priority", 1), li), soft=s.soft(I, q), ev=[s.events(song, tr, I, x, notes, F) for x in group], act=s.active(notes, bars, F, 0 if tr.get("late") else ring if q == 0 else ring // 2), notes=notes, layer=group[0], pair=bool(pair and q == 0)))
        N = len(cuts) - 1; owner = [[None] * nv for _ in range(N)]; pv = nv - len(song.get("echo_voices") or ())
        for u in units:                                                                                 # locked pairs keep two neighbouring voices for the whole piece
            if u["pair"]:
                pv -= 2; pv -= pv & 1
                for b in range(N): owner[b][pv] = (u, 0); owner[b][pv + 1] = (u, 1)
            if u["fixed"] is not None and song["tracks"][u["track"]].get("late"):                            # an echo: its voice plays everything some pictures later, for the whole piece; parts may take turns bar by bar
                late[u["fixed"]] = song["tracks"][u["track"]]["late"]
                for b in range(N):
                    if u["act"][b]: assert owner[b][u["fixed"]] is None, f"two echoes on voice {u['fixed']} in bar {b + 1}: {song['tracks'][owner[b][u['fixed']][0]['track']]['name']}, {song['tracks'][u['track']]['name']}, {u['rank']}, {owner[b][u['fixed']][0]['rank']}"; owner[b][u["fixed"]] = (u, 0)
            elif u["fixed"] is not None:                                                                    # a layer that the game can fade keeps its own voices
                for b in range(N): assert owner[b][u["fixed"]] is None; owner[b][u["fixed"]] = (u, 0)
        kit = song.get("kit"); kunit = [dict(kit=k, track=-1, lane=k, rank=(0, -99, k), soft=0, notes=[], pair=False, fixed=None, act=[any(x < cuts[b + 1] and y > cuts[b] for x, y in kit["busy"][k]) for b in range(N)]) for k in range(3)] if kit else []
        for u in kunit:                                                                                 # a lane of the drum kit (a2/driver/drum.s) keeps its two voices in every bar in which it sounds
            for b in range(N):
                if u["act"][b]:
                    for v in (2 * u["kit"], 2 * u["kit"] + 1): assert v < nv and owner[b][v] is None, f"the kit's voice {v} is taken in bar {b + 1}"; owner[b][v] = (u, 0)
        last = [-1] * nv
        for b in range(N):
            want = sorted((u for u in units if not u["pair"] and u["fixed"] is None and u["act"][b]), key=lambda u: u["rank"]); room = [v for v in range(nv) if owner[b][v] is None and v not in (song.get("layer_voices") or ()) and v not in (song.get("echo_voices") or ())];
            if s.share and len(want) > len(room): want.sort(key=lambda u: (u["rank"][0], not any(n["t"] < cuts[b + 1] and n["t"] + n["d"] > cuts[b] for n in u["notes"]), u["rank"]))          # voices that only fade out make room first
            keep = want[:len(room)]
            guest = {}
            for u in want[len(room):] if kit else []:                                                      # what finds no voice plays between the strokes on the drums' voices, in the pair whose drums take the least from it; a stroke ends its note
                a, z = cuts[b], cuts[b + 1]; best = None
                for k in range(3):
                    if not kunit[k]["act"][b]: continue
                    B_ = [(max(a, x), min(z, y)) for x, y in kit["busy"][k] if x < z and y > a]; ns = [dict(n, d=min([n["t"] + n["d"], z] + [x for x, _ in B_ if x > n["t"]]) - n["t"]) for n in u["notes"] if a <= n["t"] < z and not any(x <= n["t"] < y for x, y in B_)]; ns = [dict(n, cut=1) if any(x == n["t"] + n["d"] for x, _ in B_) else n for n in ns]
                    for v in (2 * k + 1, 2 * k):
                        if (b, v) in guest or not ns: continue
                        q = sum(n["d"] for n in ns) + .01 * (v & 1)
                        if best is None or q > best[0]: best = q, v, ns
                if best: guest[b, best[1]] = u, best[2]
            hosted = {id(u): (v, ns) for (_, v), (u, ns) in guest.items()}
            for u in [x for x in want[len(room):] if id(x) in hosted]:
                v, ns = hosted[id(u)]; k = sum(cuts[b] <= n["t"] < cuts[b + 1] for n in u["notes"]) - len(ns); rep["notes_dropped" if u["rank"][0] == 0 else "layer_notes_dropped"] += k; rep["between_drums"] = rep.get("between_drums", 0) + len(ns); tr = song["tracks"][u["track"]]; I = song["instruments"][tr["instrument"]]
                owner[b][v] = (dict(u, ev=[s.events(song, tr, I, u["layer"], ns, F)], guest=True), 0)
            want = want[:len(room)] + [u for u in want[len(room):] if id(u) not in hosted]
            for u in want[len(room):]:
                k = sum(cuts[b] <= n["t"] < cuts[b + 1] for n in u["notes"]); rep["notes_dropped" if u["rank"][0] == 0 else "layer_notes_dropped"] += k
                if k and u["rank"][0] == 0: rep["warnings"].append(f"bar {b + 1}: more notes than voices; {k} notes of '{song['tracks'][u['track']]['name']}' are left out")
            for u in keep:
                v = next((v for v in room if b and owner[b-1][v] and owner[b-1][v][0] is u), None)
                if v is not None: owner[b][v] = (u, 0); room.remove(v)
            for u in sorted(keep, key=lambda u: u["soft"]):
                if any(o and o[0] is u for o in owner[b]): continue
                v = next((v for v in room if u.get("home") == v and not (b and owner[b-1][v])), None)
                if v is None: v = min(room, key=lambda v: (abs(late[v] - u["soft"]) if u["soft"] else 3 * late[v], last[v] == b - 1 and b > 0, last[v], v))
                owner[b][v] = (u, 0); u["home"] = v; room.remove(v)
            for v in range(nv):
                if owner[b][v]: last[v] = b
        cutev = {(id(u), k): split(e, cuts) for u in units for k, e in enumerate(u["ev"])}; cutev.update({(id(o[0]), 0): split(o[0]["ev"][0], cuts) for w in owner for o in w if o and o[0].get("guest")}); V = []
        for v in range(s.nw):
            out = []; held = False
            for b in range(N):
                o = owner[b][v] if v < nv else None; L = cuts[b + 1] - cuts[b]; prev = owner[b-1][v] if b and v < nv else None
                if o is None: e = [("r" if b and prev or not b else "h", L)] if L <= 250 else [("r" if b and prev or not b else "h", 250), ("h", L - 250)]
                elif "kit" in o[0]: e = s.long("h" if b and prev and prev[0] is o[0] else "x", L)
                else:
                    e = list(cutev[id(o[0]), o[1]][b])
                    if (prev is None or prev[0] is not o[0] or not b) and e and e[0][0] in "hla": e = s.silent_start(e)
                out += e
            V.append(merge_holds(out))
        nat, rep["console"] = s.console(song, cuts); song_ = dict(opening=song.get("opening"), voices=V + nat, bounds=bars, loop=loop, entries=song.get("entries"), still=song.get("still"), late=late + [0] * 4, kinds=["w"] * s.nw + ["a", "a", "a", "d"]); s.over and rep["warnings"].append(f"{s.over} notes are above 3,051 Hz, the highest pitch of the engine, and sound too low"); s.over = 0; s.songs.append(song_); s.info.append(dict(song=song, rep=rep, frames=F, nv=nv, cuts=cuts, owner=owner)); return rep
    def soft(s, I, q):
        """0: must start on time; 1, 2: starts softly or only thickens another voice, so it may come one or two pictures later, and a chord does not cost everything in one picture."""
        if q: return 1 + (q - 1) % 2
        v = I["zones"][0]["volume"]; k = next((i for i, x in enumerate(v) if x > .5), 0); return 0 if k < 3 else 1 if k < 6 else 2
    def silent_start(s, e):
        o = []; L = 0
        for i, x in enumerate(e):
            if x[0] in "hla": L += x[-1]
            else: return s.long("r", L) + e[i:]
        return s.long("r", L)
    def long(s, k, L): return [(k, min(250, L))] + [("h", min(250, L - i)) for i in range(250, L, 250)] if L else []
    def active(s, notes, bars, F, ring):
        a = [False] * len(bars); ends = bars[1:] + [F]
        for n in notes:
            i = bisect.bisect_right(bars, n["t"]) - 1
            while i < len(bars) and bars[i] < n["t"] + n["d"]: a[i] = True; i += 1
        return a
    def events(s, song, tr, I, L, notes, F):
        """One layer of one lane."""
        base = {}; out = []; t = 0; Q = L or {}; high = 12 * np.log2(Q.get("ratio", 1.)); notes = notes if Q.get("noise") else [n for n in notes if HZ(n["p"] + high) * Q.get("cycles", 1) <= 15000 and (L is None or HZ(n["p"] + high) <= 3051)]; s.over += sum(HZ(n["p"] + high) > 3051 for n in notes if not Q.get("noise")); sem = int(round((Q.get("cents", 0) + 1200 * np.log2(Q.get("ratio", 1.))) / 100)); arp = I.get("arp") if not Q.get("noise") else None
        cut_ = False
        for i, n in enumerate(notes):
            if n["t"] > t: out += s.long("r" if not cut_ else "x", n["t"] - t) if out else s.long("r", n["t"] - t)
            w = n.get("wave"); g = base.setdefault(w, s.group_of(I, L, tr["gain"], w)); v = n["v"]; Z = [k for k, z in enumerate(I["zones"]) if z.get("vlo", 0) <= v < z.get("vhi", 9)] or list(range(len(I["zones"]))); z = next((k for k in Z if I["zones"][k]["lo"] <= n["p"] <= I["zones"][k]["hi"]), Z[-1]); ins = g + z; a0 = min(110, att_of(max(v, .002) ** I.get("velocity", 1.))); d = n["d"]; cut_ = bool(n.get("cut")); P = []
            bd = n.get("bend"); am = n.get("amp"); last = None; la = None; lo = 0
            det = s.ins[ins]["idet"] if not s.ins[ins]["iflag"] & 128 else 0
            for f in range(d):
                p = n["p"] + sem + (arp["notes"][(f // max(1, arp["speed"])) % len(arp["notes"])] if arp and arp["notes"] else 0); cb = bend(bd, f) if bd else 0.; q = p + cb / 100
                if abs(q - round(q)) < .02 and 0 <= int(round(q)) - N0 <= 95: x = int(round(q)) - N0
                else: x = ("f", inc(q + (Q.get("cents", 0) + 1200 * np.log2(Q.get("ratio", 1.))) / 100 - sem if det else q))
                a = a0 if not am else min(120, a0 + att_of(steps(am, f)))
                if f == 0: P.append(["n", x, ins, a, 1]); last, la = q, a; continue
                if last is not None and abs(q - last) * 100 >= (3 if bd else .5) and not (Q.get("fixed")): P.append(["l", x, 1]); last = q
                elif abs(a - la) >= 1: P.append(["a", a, 1]); la = a
                elif P[-1][-1] < 250: P[-1][-1] += 1
                else: P.append(["h", 1])
            out += [tuple(x) for x in P]; t = n["t"] + d
        if t < F: out += s.long("x" if cut_ else "r", F - t)
        return out
    def console(s, song, cuts):
        """Pulses, triangle, noise and samples of the console."""
        F = song["frames"]; nats = song.get("native", []); V = []
        for ch in range(3):
            ns = sorted((n for t in nats if t["channel"] == ch for n in t["notes"] if n["t"] < F), key=lambda n: n["t"]); out = []; t = 0
            for i, n in enumerate(ns):
                e = min(F, n["t"] + n["d"], ns[i + 1]["t"] if i + 1 < len(ns) else F)
                if n["t"] < t or e <= n["t"]: continue
                if n["t"] > t: out += s.long("x", n["t"] - t)
                vol = n.get("vol") or [15]; am = n.get("amp"); L = min(e - n["t"], 250); du = n.get("duty") or [n.get("duty0") or 0]; q = [(att_of((vol[min(f, len(vol) - 1)] / 15) * (steps(am, f) if am else 1.)) if ch < 2 else 0, (du[min(f, len(du) - 1)] & 3) << 6 | 0x30 if ch < 2 else 0, 0) for f in range(max(len(vol), len(du), am[-1][0] + 1 if am else 1))]; ar = n.get("arp") or [0]; k = s.plain(q); P = []; last = None
                for f in range(e - n["t"]):
                    p = n["p"] + (12 if ch == 2 else 0) + (ar[min(f, len(ar) - 1)] if abs(ar[min(f, len(ar) - 1)]) < 200 else 0) + bend(n.get("bend"), f) / 100
                    if f and abs(p - last) < .03:
                        if P[-1][-1] < 250: P[-1][-1] += 1
                        else: P.append(["h", 1])
                        continue
                    x = max(0, min(95, int(round(p)) - N0)) if abs(p - round(p)) < .02 else ("f", 0x800 | min(2047, max(8, int(round(c.CPU / 16 / HZ(p))) - 1))); last = p; P.append(["n", x, k, att_of(n["v"]) if ch < 2 else 0, 1] if not f else ["l", x, 1])
                out += [tuple(x) for x in P]; t = e
            V.append(out + s.long("x", F - t) if t < F else out)
        r = native_regs(song); hits = {t for t, _, _ in song.get("drums", []) if t < F} | {n["t"] for x in nats if x["kind"] == "noise" for n in x["notes"] if n["t"] < F}; strokes = song.get("kit", {}).get("at", {}); hits |= {t for t in strokes if t < F}; cut = sorted(hits | {0}) + [F]; out = []
        for a0, b0 in zip(cut, cut[1:]):
            if a0 in strokes: out += [("n", s.dmc(("kit", strokes[a0])), s.plain([(255, 0, 0)]), 0, min(250, b0 - a0))] + s.long("h", b0 - a0 - 250 if b0 - a0 > 250 else 0); continue      # strokes of the drum kit (a5/drums/kitlib.py)
            pat = [(int(r[u, 10]), int(r[u, 12]), int(r[u, 11])) for u in range(a0, min(b0, a0 + 90))]; L = max([k + 1 for k, x in enumerate(pat) if x[1]], default=0); pat = tuple(pat[:L]); dm = (int(r[a0, 13]), int(r[a0, 14])); s.seen[pat, dm] = s.seen.get((pat, dm), 0) + 1; pat = s.merge.get((pat, dm), pat); L = len(pat)
            if not L and dm[0] < 0: out += s.long("x", b0 - a0); continue
            k = next((k for k in s.drum if k[1] == dm and k[0][:len(pat)] == pat and (len(pat) >= 90 or len(k[0]) == len(pat) or b0 - a0 <= len(pat))), None)
            if k is None: k = (pat, dm); s.drum[k] = (s.dmc(dm), s.plain([(att_of(v / 15), p | m << 7, 0) for p, v, m in pat] + [(255, 0, 0)]))
            d, i = s.drum[k]; out += [("n", d, i, 0, min(250, b0 - a0))] + s.long("h", b0 - a0 - 250 if b0 - a0 > 250 else 0)
        V.append(out); return V, dict(**{k: any(e[0] == "n" for e in V[i]) for i, k in enumerate(("pulse1", "pulse2", "triangle"))}, noise_or_samples=any(e[0] == "n" for e in out))
    def dmc(s, dm):
        if dm not in s.dm: s.dm.append(dm)
        return s.dm.index(dm)
    # ---------------------------------------------------------------- waveforms
    def uses(s, song, page=0):
        """(first picture, last picture + 1, waveform, voice) of every stretch in which a voice sounds with one waveform."""
        out = []
        for v, ev in enumerate(song["voices"][:s.nw]):
            t = song.get("late", [0] * 99)[v]; i = 0; n = len(ev)
            while i < n:
                e = ev[i]
                if e[0] != "n": t += e[-1]; i += 1; continue
                t0 = t; t += e[-1]; i += 1
                while i < n and ev[i][0] in "hla": t += ev[i][-1]; i += 1
                I = s.ins[e[2]]; row = I["mstart"]; u = t0; at = 0; w = None; W0 = I["iwav"]
                while u < t:
                    f, a, w, _, nx, st, rp = s.pages[page][row]; w += W0; f = (f or 256) * (rp + 1); b = min(t, u + f)
                    if a < 120: out.append((u, b, w, v))
                    at = a + st * rp; u = b
                    if nx == row: 
                        if a < 120 and u < t: out.append((u, t, w, v))
                        break
                    row = nx
                if i < n and ev[i][0] == "r" and at < 96: k = (96 - at - e[3] - I["ibase"]) // I["rstep"] * I["rfrm"]; k > 0 and out.append((t, min(t + k + 1, t + ev[i][-1] + sum(x[-1] for x in itertools.takewhile(lambda x: x[0] == "h", ev[i+1:]))), w, v))
        return [x for x in out if x[1] > x[0]]
    def schedule(s, song, F, loop):
        """Which waveform is in which slot when: known from the score, so the one that is needed latest makes room.  Loads go to an earlier picture in which nothing else is loaded."""
        U = sorted((a, b, w) for a, b, w, v in s.uses(song) if w != NOISE_ID); per = collections.defaultdict(list)
        for a, b, w in U:
            if per[w] and a <= per[w][-1][1]: per[w][-1][1] = max(per[w][-1][1], b)
            else: per[w].append([a, b])
        spans = sorted((a, b, w) for w, l in per.items() for a, b in l); slots = s.slots; have = [None] * slots; busy = [0] * slots; ld = [(0, NOISE_ID, 15 | 32)]; used = collections.Counter(); alias = 0; at_once = 0; starts = {w: [a for a, _ in l] for w, l in per.items()}; W = np.array(s.waves, float) if s.waves else np.zeros((1, 32)); sp = np.abs(np.fft.rfft(W))[:, 1:]; sp /= np.linalg.norm(sp, axis=1)[:, None] + 1e-9; m = {}
        busyp = np.zeros(F + 260); 
        for v, ev in enumerate(song["voices"]):
            t = song.get("late", [0] * 99)[v]
            for e in ev:
                if t < F: busyp[t] += 1 if e[0] == "n" else .3
                t += e[-1]
        for a, b, w in spans:
            if w in have: k = have.index(w); busy[k] = max(busy[k], b); continue
            def nxt(k):
                if have[k] is None: return 1 << 30
                l = starts[have[k]]; i = bisect.bisect_left(l, a); return l[i] if i < len(l) else (1 << 29) + (l[0] if loop is not None else 0)
            free = [k for k in range(slots) if busy[k] <= a]
            if not free:                                                                                # thirteen at once: the most similar one that sounds takes its place
                k = min(range(slots), key=lambda k: float(np.linalg.norm(sp[have[k]] - sp[w]))); ld.append((a, w, k | 32)); busy[k] = max(busy[k], b); alias += 1; continue
            k = max(free, key=lambda k: (busy[k] + 2 < a or a == 0, nxt(k))); t = a
            if song.get("entries") or song.get("opening"):                                               # the arrangements of an adaptive piece keep their common waveforms in the same places, so a change loads little
                h = s.home; own = [k for k in free if h.get(w) == k]; none = [k for k in free if k not in h.values()]; k = own[0] if own else max(none, key=lambda k: (busy[k] + 2 < a or a == 0, nxt(k))) if none and w not in h else k; h.setdefault(w, k)
            if a > 0:
                q = [u for u in range(max(busy[k] + (busy[k] > 0), 0, a - 90), a) if not used[u]]
                if q: t = min(q, key=lambda u: (busyp[u], -u))
            ld.append((t, w, k)); used[t] += 1; have[k] = w; busy[k] = b
        ev = sorted((a, 1) for a, b, w in spans) + [(b, -1) for a, b, w in spans]; k = 0
        for _, q in sorted(ev): k += q; at_once = max(at_once, k)
        return sorted(ld, key=lambda x: x[0]), dict(waves=len(per), at_once=at_once, loads=sum(1 for x in ld if not x[2] & 32), replaced_by_similar=alias, most_in_a_picture=max(collections.Counter(x[0] for x in ld if not x[2] & 32 and x[0]).values(), default=0)), spans
    def around(s, ld, spans, F):
        """A piece that repeats from its first picture: what the slots hold at the beginning must come back for the next pass, but not all in one picture.  Every load goes to a quiet picture between the last note that uses the slot and the first one of the next pass that needs it.
        Returns the list and the place in it where the next pass goes on: only loads that find no such picture, and entries that cost nothing, stay behind it."""
        now = {}; ev = sorted([(t, 0, i, w, k) for i, (t, w, k) in enumerate(ld)] + [(a, 1, 0, w, b) for a, b, w in spans]); first = {}; last = {}; hold = {}; since = {}
        for t, what, _, w, k in ev:
            if not what:
                if w != NOISE_ID: now[w] = k & 15
                if not k & 32: hold[k & 15] = w; since[k & 15] = t
            elif w in now: sl = now[w]; first.setdefault(sl, t); last[sl] = max(last.get(sl, 0), k)
        begin = [q for q in ld if q[0] == 0]; rest = [q for q in ld if q[0] > 0]; used = collections.Counter(t for t, w, k in rest if not k & 32); busy = np.zeros(F); head = []; tail = []; stay = []
        for a, b, w in spans: busy[a % F] += 1                                                       # notes begin here
        for q in begin:
            _, w, k = q
            if k & 96 or w == NOISE_ID: stay.append(q); continue
            if hold[k] == w: head.append(q); continue                                              # still there
            lo = max(last.get(k, 0), since[k]) + 2; hi = F + min(first.get(k, F), F); c = [u for u in range(max(lo, hi - 200), hi) if u != F and not used[u % F]]
            if not c: stay.append(q); continue
            u = min(c, key=lambda u: (busy[u % F] + .5 * busy[(u - 1) % F] + .25 * busy[(u - 2) % F], -abs(u - F))); used[u % F] += 1; head.append(q); rest.append((u % F, w, k))
        return head + stay + sorted(rest, key=lambda q: q[0]), len(head)
    def live(s, ld, starts, E):
        """What must be in the slots when the piece is entered at picture E: (waveform, slot) for everything that sounds later without being loaded again."""
        have = {}; out = []
        if E == 0:                                                                                    # the beginning loads what it needs; before a change some of that can be fetched earlier
            for t, w, k in ld:
                if t <= 12 and not k & 96 and k not in have: have[k] = w; out.append((t, w, k))
            return [(w, k) for _, w, k in sorted(out)]
        for t, w, k in ld:
            if t < E and not k & 96: have[k] = w
        for k, w in sorted(have.items()):
            gone = min((t for t, w_, k_ in ld if t >= E and k_ == k), default=1 << 30); q = [a for a, _, w_ in starts if w_ == w and E <= a < gone]
            if q: out.append((max(0, min(q) - E), w, k | 128 * (gone < E + 16)))             # bit 7: soon replaced, so it is of use only before the change
        return [(w, k) for _, w, k in sorted(out)]
    def effect(s, song):
        """A sound effect: its voices are started one by one with the driver's `sfx`, on whatever voices the game keeps free.  Its waveforms stay in reserved slots."""
        n = len(s.songs); s.page = 1; s.add(dict(song, loop=None, bars=[0]), spread=False); s.page = 0; s.info[n]["effect"] = True; s.info[n]["voices"] = [v for v, e in enumerate(s.songs[n]["voices"][:s.nw]) if any(x[0] == "n" for x in e)]; return n
    def resident_waves(s): return [s.wave(w) for w in s.stay] + sorted({w for x, i in zip(s.songs, s.info) if i.get("effect") for _, _, w, _ in s.uses(x, 1) if w != NOISE_ID})
    def full(s):
        a, b = map(len, s.pages)
        if len(s.waves) > 63: return f"{len(s.waves)} waveforms (63 fit)"
        return "" if max(a, b) <= 256 and len(s.ins) <= 255 else f"{a} envelope steps for music, {b} for effects and console channels (256 each fit) and {len(s.ins)} instrument variants (255 fit)"
    def finish(s, cfg=None, tag="bank", steps=(.5, 1, 2, 4, 8), **kw):
        fx, nf, na = fixed_tables(); pack.NF.clear(); any(i["idet"] for i in s.ins) or pack.NF.update(w=nf, a=na)
        if s.full(): raise OverflowError(s.full())
        cfg = dict(cfg or {}, PAGE2=len(s.pages[0]), EFFECTV=s.nv if any(i.get("effect") for i in s.info) or (cfg or {}).get("ADAPT") else s.nw)
        if cfg.get("ONE_LAYOUT"): cfg.update(PAGE2=256, ROWS=len(s.pages[0]))
        s.packed = best(s.songs, steps, **kw); q = s.packed.get("quiet_id", 0); s.packed["quiet"] = str(q) if q < 192 else f"$FA, {q - 192}"; loads = []
        for x, inf in zip(s.songs, s.info):
            F = inf["frames"]; ld, inf["waves"], inf["spans"] = s.schedule(x, F, x["loop"]) if not inf.get("effect") else ([], {}, []); ld = sorted(ld + [(0, w, s.slots + k) for k, w in enumerate(s.resident_waves())], key=lambda q: q[0]) if not inf.get("effect") else [(0, NOISE_ID, 15 | 32)]; o = []; lp = 0
            if x["loop"]:                                                                                # the loop starts in the middle: bring back what was there
                st = {}; [st.__setitem__(k & 31, (w, k)) for t, w, k in ld if t <= x["loop"] and not k & 32]; fin = {}; [fin.__setitem__(k & 31, (w, k)) for t, w, k in ld if not k & 32]; ld += [(F - 1 - i, w, k) for i, (sl, (w, k)) in enumerate(st.items()) if fin.get(sl) != (w, k)]; ld.sort(key=lambda q: q[0])
            if x.get("opening"):                                                                          # wanted by the composer: until a slot is loaded again it holds this waveform instead of its own
                w_ = s.wave(tuple(x["opening"]["wave"])); own = {w for t0, _, w, v in s.uses(x) if v in x["opening"]["not"] and t0 < 900}; first = {}; [first.setdefault(k, j) for j, (t, w, k) in enumerate(ld) if t <= 12 and not k & 96 and w != NOISE_ID and w not in own]; ld = [q for j, (t, w, k) in enumerate(ld) for q in ([(t, w_, k), (t, w, k | 32)] if j in first.values() else [(t, w, k)])]
            marks = [0] * len(x.get("entries") or ()); again = 0
            if (cfg or {}).get("SOLO") and x["loop"] == 0 and not marks: ld, again = s.around(ld, inf["spans"], F)
            if marks: ld = sorted(ld + [(E, 0, 64) for E in x["entries"] if E], key=lambda q: (q[0], not q[2] & 64)); st_ = [q[:3] for q in s.uses(x)]; inf["live"] = [s.live(ld, st_, E) for E in x["entries"]]
            for k, (t, w, sl) in enumerate(ld):
                if again and k == again: lp = len(o)
                if sl & 64: marks[x["entries"].index(t)] = len(o)
                nx = (ld[k + 1][0] if k + 1 < len(ld) else F) - t; o.append((min(nx, 250), w, sl)); nx -= min(nx, 250)
                if x["loop"] and t < x["loop"] <= t + (ld[k + 1][0] if k + 1 < len(ld) else F) - t:
                    r = o.pop(); tot = r[0] + nx; a = x["loop"] - t; o += [(min(a, 250), w, sl)] + [(min(250, a - i), 0, 64) for i in range(250, a, 250)]; lp = len(o); nx = tot - a
                    while nx > 0: o.append((min(nx, 250), 0, 64)); nx -= 250
                    continue
                while nx > 0: o.append((min(nx, 250), 0, 64)); nx -= 250
            inf["loads"] = ld; loads.append((o, lp if x["loop"] is not None else None, marks))
        if cfg.get("_theme"): cfg["_theme"] = cfg["_theme"](s); cfg["_fx"] = {i: x["voices"] for i, x in enumerate(s.info) if x.get("effect")}                                       # adaptive music: its tables name the sections by their labels
        tab = dict(fx); R_ = s.pages[0] + ([(0,) * 7] * (256 - len(s.pages[0])) if cfg.get("ONE_LAYOUT") else []) + s.pages[1]; tab.update({n: [r[k] for r in R_] for k, n in enumerate(("mfrm", "matt", "mwav", "mvib", "mnxt", "mstp", "mrep"))}); tab.update({k: [i[k] for i in s.ins] for k in ("mstart", "rstep", "rfrm", "ibase", "iflag", "iwav", "idet")}); tab.update(fixlo=[x & 255 for x in s.fix] or [0], fixhi=[x >> 8 for x in s.fix] or [0], **s.kit_tables() if cfg.get("KIT") else dict(dmcrate=[d[1] | 0x20 if d[0] >= 0 else 0 for d in s.dm] or [0], dmcaddr=[d[0] for d in s.dm] or [-1], dmclen=[(len(sample_bytes(d[0])) - 1) // 16 if d[0] >= 0 else 0 for d in s.dm] or [0]))
        s.dmcs = [] if cfg.get("KIT") else sorted({d[0] for d in s.dm if d[0] >= 0}); s.dir, s.seg = assemble(tab, s.packed, loads, s.waves, s.nw, cfg, tag); s.dmcat = [(int(re.search(rf"(\w+) \.dmc{k}\n", (s.dir / "o.lbl").read_text()).group(1), 16) - 0xC000) // 64 for k in s.dmcs]; z = s.packed["size"]; s.size = dict(music=z["music"], envelopes=7 * len(R_), instruments=7 * len(s.ins) + 2 * len(s.fix) + 3 * max(1, len(s.dm)), waveforms=34 * len(s.waves), loads=sum(3 * len(o) + 3 for o, *_ in loads), headers=sum(2 + 2 * len(x["voices"]) + 2 for x in s.songs)); s.size["total"] = sum(s.size.values()); return s
    def kit_tables(s):
        """combinations of strokes: number of the first stroke of each (0: a drum of the old kind), then lane + 4 * drum + 128 for the last one, attenuation + 128 for a sample"""
        first = []; x = [0]; y = [0]; at = {}
        for d in s.dm:
            if d[0] != "kit": assert d[0] < 0, "an old one-bit sample beside the kit"; first.append(0); continue
            if d[1] not in at: at[d[1]] = len(x); x += [z | i << 2 | 128 * (k + 1 == len(d[1])) for k, (z, i, a, q) in enumerate(d[1])]; y += [a | 128 * bool(q) for z, i, a, q in d[1]]
            first.append(at[d[1]])
        assert len(x) <= 256 and len(first) <= 96, (len(x), len(first)); return dict(dmcrate=first or [0], dmcaddr=x, dmclen=y)
    def run(s, i=0, extra=0): P = Player(s.dir, s.seg, i); cy, per = P.run(s.info[i]["frames"] + extra); s.info[i].update(cycles=cy, start=P.start, per=per); return cy, per
    def regs(s, i=0):
        """What the driver wrote, as the renderer's tables."""
        per = s.info[i]["per"]; r = np.zeros((len(per), s.nw, c.NF), np.int64); a = np.zeros((len(per), 15), np.int64); m = np.zeros(512, int); W = {tuple(int(x) & 255 for x in w): (k if k < 15 else k + 1) for k, w in enumerate(s.waves)}; g = {0x4000 + k: 0 for k in range(24)}; wav = [0] * 12; owe = {}
        for u, l in enumerate(per):
            re = [0, 0]; dm = -1; ld = False; ph = {}
            for ad, v in l.tolist():
                if ad >= WAVES + 512: continue                                                  # a bank register
                if ad >= WAVES:
                    m[ad - WAVES] = v; ld |= ad < WREG
                    if ad >= WREG and (ad - WREG) % 8 == 4: ph[(ad - WREG) // 8] = v
                else:
                    g[ad] = v
                    if ad in (0x4003, 0x4007): re[(ad - 0x4003) // 4] = 1
                    if ad == 0x4015 and v & 16: dm = s.dmcs[bisect.bisect_right(s.dmcat, g[0x4012]) - 1]
            if ld: wav = [W.get(tuple(m[32 * k:32 * k + 32]), 0) for k in range(12)]
            for v in range(s.nw): b = m[384 + 8 * v:392 + 8 * v]; r[u, v, 0] = b[0] | b[1] << 8; r[u, v, 1] = b[6] << 2; q = b[5] & 15; r[u, v, 2] = r[u, v, 3] = q if q == 15 else wav[q]; r[u, v, 5] = {None: 0, 0: 1, 1: 3}[ph.get(v)]
            for h in (0, 1): a[u, 4*h:4*h+4] = g[0x4002 + 4*h] | (g[0x4003 + 4*h] & 7) << 8, g[0x4000 + 4*h] >> 6, g[0x4000 + 4*h] & 15, re[h]
            a[u, 8:15] = g[0x400a] | (g[0x400b] & 7) << 8, g[0x4008] == 255, g[0x400e] & 15, g[0x400e] >> 7, g[0x400c] & 15, dm, g[0x4010] & 15 if dm >= 0 else 15
        return r, a, [w for w in s.waves[:15]] + ([[0] * 32] if len(s.waves) > 15 else []) + s.waves[15:]
    def sound(s, i=0):
        r, a, W = s.regs(i); n = int(len(r) / c.FPS * c.GRID) + 8; g, _, pk = c.synth(r, 1 / c.FPS, 256, 1, np.array(W or [[0] * 32], np.int64), 5, False, 4, n, -1, 0); s.info[i]["peak"] = round(pk / 8192, 3); L = int(len(r) / c.FPS * 48000); x = post.console(post.to48(g * 16 / 32768 * FULL))[:L]
        if a[:, [2, 6, 12]].any() or a[:, 9].any() or (a[:, 13] >= 0).any(): y = post.console(post.to48(c.apu(a, SMP, OFS, n, 0)))[:L]; x = x[:len(y)] + y[:len(x)]
        return x
    def report(s, i=0, budget=12):
        f = s.info[i]; r = dict(f["rep"]); fr = 29780.5 / 100
        if "cycles" in f:                                                                            # the budget: which bars hold pictures that cost more than allowed
            k = np.nonzero(f["cycles"][1:] > budget * fr)[0] + 1; bars = sorted({bisect.bisect_right(f["cuts"], int(u)) for u in k}); r["warnings"] = list(r["warnings"]) + ([f"{len(k)} pictures cost more than {budget:g}% of the processor (bars {', '.join(map(str, bars[:12]))}{' ...' if len(bars) > 12 else ''})"] if len(k) else [])
        if "cycles" in f: cy = f["cycles"]; r.update(cpu_average=round(float(cy[1:].mean()) / fr, 2), cpu_95=round(float(np.percentile(cy[1:], 95)) / fr, 2), cpu_99=round(float(np.percentile(cy[1:], 99)) / fr, 2), cpu_most=round(float(cy[1:].max()) / fr, 2), cpu_first=round(float(cy[0]) / fr, 1), cpu_start=round(f["start"] / fr, 1))
        r.update(seconds=round(f["frames"] / c.FPS, 1), **{f"wave_{k}" if not k.startswith("wave") else k: v for k, v in f["waves"].items()}); return r
import json, bisect, itertools
def compile_song(song, voices=16, music_voices=None, tag="one", **kw): b = Bank(voices); b.add(song, music_voices); return b.finish(tag=tag, **kw)

def join_hits(seen, keep):
    """Strokes of the drums that differ only a little (what still rings below them, a slightly different strength) become one, until only `keep` are left: {(stroke, sample): stroke}, largest and mean difference in dB."""
    K = list(seen); n = len(K); m = 90; P = np.zeros((n, m)); A = np.full((n, m), -30.)
    for i, (pat, _) in enumerate(K):
        for u, (p, v, md) in enumerate(pat): P[i, u] = p + 40 * md; A[i, u] = 20 * np.log10(max(v, .5) / 15)
    w = np.maximum(A[:, None], A[None]); w = 10 ** (w / 30) * (.96 ** np.arange(m)); D = ((np.abs(A[:, None] - A[None]) + 3 * np.minimum(np.abs(P[:, None] - P[None]), 5) * (np.minimum(A[:, None], A[None]) > -28)) * w).sum(2) / 8.
    D += np.array([[0 if a[1] == b[1] else 1e6 for b in K] for a in K]); c = np.array([seen[k] for k in K], float); to = np.arange(n); alive = np.ones(n, bool); C = D * c[:, None] + np.where(np.eye(n) > 0, 1e12, 0)
    while alive.sum() > keep:
        i, j = np.unravel_index(np.argmin(np.where(alive[:, None] & alive[None], C, 1e12)), C.shape)
        if C[i, j] >= 1e6: break
        to[to == i] = j; alive[i] = False; c[j] += c[i]; C[j] = D[j] * c[j]; C[j, j] = 1e12
    d = np.array([D[i, to[i]] for i in range(n)]); return {K[i]: K[to[i]][0] for i in range(n) if to[i] != i}, float(d.max()), float((d * [seen[k] for k in K]).sum() / sum(seen.values()))
TOLERANCE = [(1, 1, 2), (1, 2, 3), (2, 2, 4), (2, 3, 5), (3, 4, 7)]                                        # half decibels a loudness curve may be off: first pictures, next 14, later
def unlock(I):
    """A locked pair (64 steps) as one ordinary voice: the mean of the odd and the even steps."""
    L = next((x for x in I["layers"] if x.get("phase", 0) > 1), None)
    if not L: return I
    if not L.get("wave_shift"): return dict(I, layers=[x for x in I["layers"] if x is not L])                        # the same waveform twice, for loudness only: one voice plays as loudly as it can
    n = L["wave_shift"]; W = [[int(round((a + b) / 2)) for a, b in zip(I["waves"][k], I["waves"][k + n])] for k in range(n)]; return dict(I, waves=W, layers=[x for x in I["layers"] if x is not L], gain=I.get("gain", 1.) * (1 + L.get("gain", 1.)))
def compile_songs(songs, music_voices=None, tag="bank", cfg=None, tol=None, effects=(), **kw):
    """Songs of one bank, simplified step by step only if they do not fit: first the ringing of a note may be cut by the next one of its part, then loudness curves become coarser.  What was done is in every report's warnings."""
    kw_ = dict(kw); raw = songs; songs = [prepare(x) for x in songs]; ring = kw_.pop("ring", 1); drop = {}; kw_.pop("_single", None); stay = kw_.pop("stay", []); share = kw_.pop("_share", 0)
    for r in ([ring, 0] if ring else [0]):
        for t in ([tol] if tol else TOLERANCE):
            b = Bank(tol=t, ring=r, **kw_); b.share = share; b.stay = stay; [b.add(x, music_voices or x.get("max_voices")) for x in songs]; [b.effect(x) for x in effects]; b.slots = kw_.get("slots", 12) - len(b.resident_waves())
            if b.slots < 6: raise OverflowError(f"the effects need {len(b.resident_waves())} waveforms at any time; that leaves only {b.slots} places for the music")
            b.nv = music_voices or b.nw
            if not b.full(): break
        else:                                                                                          # the drums' strokes that are nearly the same become one
            seen = b.seen; n = len(seen); joined = None
            while n > 12 and len(b.pages[0]) <= 256 and len(b.waves) <= 63 and b.full():
                n = int(n * .85); mg, *far = join_hits(seen, n); t = TOLERANCE[2]; b = Bank(tol=t, ring=r, **kw_); b.share = share; b.stay = stay; b.merge = mg; [b.add(x, music_voices or x.get("max_voices")) for x in songs]; [b.effect(x) for x in effects]; b.slots = kw_.get("slots", 12) - len(b.resident_waves()); b.nv = music_voices or b.nw; joined = (len(seen), n, *far)
            b.joined = joined
            if not b.full(): drop[r] = (sum(i["rep"]["notes_dropped"] for i in b.info), b)
            if not b.full() and not drop[r][0]: break
            if not b.full(): continue
            raise OverflowError(f"{b.full()} even with coarse loudness curves: use fewer instruments in one bank")
        drop[r] = (sum(i["rep"]["notes_dropped"] for i in b.info), b)
        if not drop[r][0]: break
    r = min(drop, key=lambda q: (drop[q][0], -q)); b = drop[r][1]
    for i in b.info:
        if r < ring: i["rep"]["warnings"].append("more notes than voices: fading notes make room for the next note of the same part")
        if b.tol != (tol or TOLERANCE[0]): i["rep"]["warnings"].append(f"loudness curves are rounded to {b.tol[1] / 2:g} dB, later {b.tol[2] / 2:g} dB, to fit 256 envelope steps")
    if getattr(b, "joined", None): [i["rep"]["warnings"].append("%d different strokes of the drums became %d (the difference is %.1f dB on average, %.1f at most)" % (b.joined[0], b.joined[1], b.joined[3], b.joined[2])) for i in b.info if not i.get("effect")]
    if drop[r][0] and not share:
        q = compile_songs(raw, music_voices, tag, cfg, tol, effects, **dict(kw, _share=1))
        if sum(i["rep"]["notes_dropped"] for i in q.info) < drop[r][0]: [i["rep"]["warnings"].append("in crowded bars the parts keep to fewer voices and old notes ring shorter, so that fewer notes are lost") for i in q.info if not i.get("effect")]; return q
    if drop[r][0] and not kw.get("_single") and any(x.get("phase", 0) > 1 for S in raw for I in S["instruments"].values() for x in I["layers"]):
        q = compile_songs([dict(S, instruments={k: unlock(I) for k, I in S["instruments"].items()}) for S in raw], music_voices, tag, cfg, tol, effects, **dict(kw, _single=1))
        if sum(i["rep"]["notes_dropped"] for i in q.info) < drop[r][0]: [i["rep"]["warnings"].append("instruments of two locked voices play with one voice here, so that no note is lost") for i in q.info if not i.get("effect")]; return q
    if (cfg or {}).get("_thin"): b.thinned = cfg["_thin"](b)                                           # a5/quieter.py: fewer loudness events, the same levels
    b.finish(cfg, tag); return b
