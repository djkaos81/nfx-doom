# SPDX-License-Identifier: GPL-2.0-or-later
"""Music for the console's own five channels: arranging, compiling, running the real program, and the console's sound.
A piece is arranged by hand (pieces.py): which part of the approved arrangement sounds on which channel, how, and what fills its pauses.  GPL-2.0-or-later"""
import sys, json, pathlib, subprocess, collections, re, numpy as np
H = pathlib.Path(__file__).resolve().parent; R = H.parents[1]; sys.path[:0] = [str(R / "a2/lib"), str(R / "renderer")]
import cores as C, post; from sim import CPU; from numba import njit
A = pathlib.Path("arrangements"); TPB = 96; FPS = C.FPS; HZ = lambda p: 440 * 2 ** ((p - 69) / 12); N0 = 21
P1, P2, TR, NO, DM = range(5); DLEVEL = 32; GAP = {2: .3, 3: .22, 4: .17}
# ---- instruments, the same for all pieces.  env: (duty 0-3 or loudness 0-15, pictures) ...; loop = place to go on from at the end (default: the last one stays)
INS = {}
def ins(name, env, loop=None, arp=None, aloop=None, vib=0, delay=0, det=0, rel=1): INS[name] = dict(env=env, loop=loop, arp=arp, aloop=aloop, vib=vib, delay=delay, det=det, rel=rel)
exec(open(H / "instruments.py").read())
def env_bytes(e, loop):
    o = []; at = []
    for d, v, n in e:
        at.append(len(o))
        while n > 0: m = min(4, n); b = d << 6 | (m - 1) << 4 | v; o.append(b if b != 0x30 else 0x70); n -= m
    return o, at[loop if loop is not None else -1]
def tables(used):
    """used: pairs of instrument and loudness"""
    names = sorted(used); E = []; A_ = []; seen = {}; ei = []; ai = []
    def put(T, body, loop, end):
        key = (id(T), tuple(body), loop)
        if key not in seen: s = len(T); T.extend(body); T.extend([end, s + loop]); seen[key] = s
        return seen[key]
    for k, _ in names:
        i = INS[k]; b, l = env_bytes(i["env"], i["loop"]); ei.append(put(E, b, l, 0x30)); a = i["arp"]; ai.append(255 if not a else put(A_, [x & 255 for x in a], i["aloop"] if i["aloop"] is not None else len(a) - 1, 0x80))
    assert len(E) < 256 and len(A_) < 255 and len(names) <= 64, (len(E), len(A_), len(names))
    per = [min(2047, max(8, int(round(C.CPU / 16 / HZ(p + N0))) - 1)) for p in range(108)]
    shape = [0, 1, 2, 2, 1, 0, -1, -2, -2, -1]; vt = [(round(q * d / 2) & 255) if i < 10 else 0 for d in range(8) for i, q in enumerate(shape + [0] * 6)]
    vol = [0 if not e or not v else max(1, round(e * v / 15)) for e in range(16) for v in range(16)]
    w = lambda n, l: f"{n}:\n" + "".join(".byte " + ",".join(str(x) for x in l[i:i + 24]) + "\n" for i in range(0, len(l), 24))
    return names, "".join(w(n, l) for n, l in dict(voltab=vol, vibt=vt, perl=[x & 255 for x in per], perh=[x >> 8 for x in per]).items()), "".join(w(n, l) for n, l in dict(env=E, arp=A_, in_env=ei, in_arp=ai, in_vib=[INS[k]["vib"] << 4 for k, _ in names], in_vdl=[INS[k]["delay"] for k, _ in names], in_det=[INS[k]["det"] & 255 for k, _ in names], in_rel=[INS[k]["rel"] for k, _ in names], in_vol=[v for _, v in names]).items())
# ---- arranging
class Arr:
    def __init__(s, k):
        s.S = json.load(open(A / f"{k}.json")); s.k = k; B = s.S["bars"]; s.F = B[1]; s.bars = round(s.S["frames"] / s.F); s.ch = [[] for _ in range(5)]; s.loop = 0; s.n = 0; s.q = 3; s.lost = []
    def tick(s, t):
        """pictures -> ticks; to the sixteenth, triplet or 32nd beside it if that is at most one picture away (the approved times are whole pictures, so they jitter round the beat)"""
        x = t * TPB / s.F
        for g in (24, 12, 6, 4, 3):
            q = round(x / g) * g
            if abs(q - x) * s.F / TPB <= (1.01 if g > 4 else .6): return q
        return round(x)
    def notes(s, tr, bars=None):
        a, b = bars or (0, s.bars)
        for n in s.S["tracks"][tr]["notes"]:
            t = s.tick(n["t"])
            if a * TPB <= t < b * TPB: yield t, max(1, s.tick(n["t"] + n["d"]) - t), n
    def add(s, ch, ev): s.n += 1; s.ch[ch].append((s.n, sorted(ev, key=lambda e: e[0])))
    def part(s, ch, tr, i, vol, bars=None, up=0, low=None, high=None, gate=None, shift=0, steps=2, bend=True, legato=0, pick=None, keep=None, fold=None, short=None, high_i=None, low_i=None, at=None):
        """the notes of a part.  up: half steps; low/high: only notes in this range; gate: longest length in ticks; shift: later by ticks (echo); steps: how many loudnesses; pick: top or low of a chord; keep: function"""
        ev = []; N = list(s.notes(tr, bars)); vm = max([n["v"] for _, _, n in N] + [.01])
        if pick:
            g = {}; [g.setdefault(t, []).append((t, d, n)) for t, d, n in N]; N = [sorted(v, key=lambda e: e[2]["p"])[-1 if pick == "top" else 0 if pick == "low" else min(pick, len(v) - 1)] for v in g.values()]
        for t, d, n in N:
            p = round(n["p"]) if at is None else at
            if low is not None and p < low or high is not None and p > high or keep and not keep(t, d, n): continue
            q = (n["v"] / vm) ** .7; q = 1 - min(steps - 1, round((1 - q) / GAP[steps])) * GAP[steps] if ch != TR and steps > 1 else 1; p += up
            if fold:
                while p < fold[0]: p += 12
                while p > fold[1]: p -= 12
            ev.append((t + shift, min(d, gate) if gate else d, p, high_i[1] if high_i and p >= high_i[0] else low_i[1] if low_i and p <= low_i[0] else i, max(1, round(vol * q)), s.curve(n) if bend and n.get("bend") and max(abs(c) for _, c in n["bend"]) > 8 else None))
        s.add(ch, s.join(ev, legato, short)); return s
    def join(s, ev, legato, short):
        """legato: a pause up to this many ticks after a note is closed (its instrument dies away by itself); short: (ticks, instrument) for notes that were let go early"""
        o = []
        for j, (t, d, p, i, v, b) in enumerate(ev):
            if short and d < short[0] and i in short[2:]: i = short[1]
            g = ev[j + 1][0] - t if j + 1 < len(ev) else 10 ** 6
            if g <= 0: s.lost.append((round(t / TPB, 2), p, ev[j + 1][2])); continue
            if d < g <= d + legato: d = g
            else: d = min(g, max(1, round(d / s.q) * s.q))
            o.append((t, d, p, i, v, b))
        return o
    def chord(s, ch, trs, env, vol, bars=None, up=0, legato=3, hold=2, order=None, only=None):
        """parts that strike together, as one voice that runs through their notes, `hold` pictures each"""
        g = {}
        for tr in trs:
            for t, d, n in s.notes(tr, bars): g.setdefault(t, []).append((round(n["p"]), d, n["v"]))
        ev = []
        for t, v in sorted(g.items()):
            p = sorted({q[0] for q in v}); lo = p[0]; iv = [x - lo for x in p]; iv = iv if not order else [iv[k % len(iv)] for k in order]
            if len(p) == 1: i = env
            else:
                i = env + ":" + ",".join(map(str, iv)) + f"/{hold}"
                if i not in INS: INS[i] = dict(INS[env], arp=[x for x in iv for _ in range(hold)], aloop=0)
            ev.append((t, max(q[1] for q in v), lo + up, i, vol, None))
        s.add(ch, s.join(ev, legato, None)); return s
    def curve(s, n): return [(x * TPB / s.F, c) for x, c in n["bend"]]
    def put(s, ch, ev): s.add(ch, ev); return s
    def drums(s, M, bars=None, cym=None):
        """M: key -> [(channel, note, instrument, loudness, length)]; both the drums and the cymbals' tracks"""
        a, b = bars or (0, s.bars); L = [(s.tick(t), int(d.split(":")[1]), 1) for t, d, v in s.S["drums"]] + [(t, int(x["instrument"][4:]), n["v"]) for j, x in enumerate(s.S["tracks"]) if x["instrument"][:4] == "cym-" for t, _, n in s.notes(j)] + [(t, 1000 + int(x["instrument"][3:]), n["v"]) for j, x in enumerate(s.S["tracks"]) if x["instrument"][:3] == "gsp" for t, _, n in s.notes(j)]
        for c in (NO, DM):
            g = {}
            for t, k, v in L:
                if not a * TPB <= t < b * TPB: continue
                for ch, p, i, vol, d, *q in M.get(k, []):
                    if ch == c: e = (q[0] if q else 5, t, d, p, i, vol); g[t] = max(g.get(t, e), e)
            s.add(c, s.join(sorted((t, d, p, i, v, None) for _, t, d, p, i, v in g.values()), 10 ** 6, None))
        return s
    def lines(s):
        """for each channel the notes that are heard: an earlier part goes first, later ones only fill its pauses"""
        out = []; E = s.bars * TPB
        for ch in range(5):
            own = np.zeros(E + 1, int); ev = []
            for _, L in s.ch[ch]:
                mark = []
                for j, (t, d, *r) in enumerate(L):
                    if t >= E:
                        if s.loop is None: continue
                        t -= E
                    n = L[j + 1][0] - t if j + 1 < len(L) and L[j + 1][0] > t else d; d = min(d, max(1, n), E - t)
                    if own[t]: continue
                    k = np.nonzero(own[t:t + d])[0]; d = int(k[0]) if len(k) else d; ev.append([t, d, *r]); mark.append((t, t + d))
                for a, b in mark: own[a:b] = 1
            ev.sort(key=lambda e: e[0]); out.append(ev)
        return out
# ---- compiling
class N_(int): pass                                                                                    # a note among the bytes of a pattern
def tokens(ev, a, b, ch, names, s):
    """the bytes of one stretch [a, b) of ticks; a note that began before goes on.  Notes are marked, so that a pattern can be moved up and down"""
    o = []; dur = ins_ = vol = None; t = a
    def wait(n, first):
        nonlocal dur
        while n > 192: wait(192, first); n -= 192; first = 96 if first == 96 and not isinstance(first, N_) else 97
        if n != dur: o.extend([127 + n] if n <= 64 else [99, n]); dur = n
        o.append(first)
    for e in ev:
        t0, d, p, i, v, _ = e
        if t0 + d <= a or t0 >= b: continue
        go = t0 >= a; st, en = max(a, t0), min(b, t0 + d)
        if st > t: wait(st - t, 96)
        if go and ch != DM:
            if ch != NO and (i, v) != ins_: o.append(192 + names.index((i, v))); ins_ = (i, v)
        cuts = [(st, None)] + [(x, k) for x, k in s.bends.get((ch, t0), []) if st < x < en]
        for j, (x, k) in enumerate(cuts):
            z = cuts[j + 1][0] if j + 1 < len(cuts) else en
            if k is not None: o.extend([98, k & 255])
            wait(z - x, 97 if j or not go else N_(p if ch != NO else s.strokes.setdefault((p, i, v), len(s.strokes))))
        t = en
    if t < b: wait(b - t, 96)
    o.append(127); return o
def bends(s, L):
    """curves of cents -> steps of the period, a picture at a time; new speed at most every other tick"""
    s.bends = {}
    for ch in range(3):
        for t, d, p, i, v, bd in L[ch]:
            if not bd: continue
            per = C.CPU / 16 / HZ(p + (12 if ch == TR else 0)); x = np.array([q[0] for q in bd]); y = np.array([q[1] for q in bd]); f = s.F / TPB; now = 0.; r = []; last = 0
            for u in range(0, d, 2):
                want = per * (2 ** (-np.interp(u + 2, x, y) / 1200) - 1); k = int(np.clip(round((want - now) / (2 * f)), -127, 127))
                if abs(want - now) < per * .004: k = 0
                if k != last: r.append((t + max(u, 1), k)); last = k
                now += k * 2 * f
            s.bends[ch, t] = r
def compile_(s, names, span=None):
    """the piece's tables.  How many ticks a pattern holds is tried and the smallest kept"""
    L = s.lines(); s.strokes = {}; bends(s, L); shift = [0, 0, 12, 0, 0]; E = s.bars * TPB; best = None; s.L = L
    L = [[(t, d, (p - N0 + shift[c] if c < 3 else p), i, v, b) for t, d, p, i, v, b in l] for c, l in enumerate(L)]
    for c in range(3): assert all(0 <= e[2] < 96 for e in L[c]), (s.k, c, [e for e in L[c] if not 0 <= e[2] < 96][:3])
    for sp in ([span] if span else [48, 96, 192, 384]):
        if E % sp: continue
        seq = [[tokens(L[c], a, a + sp, c, names, s) for a in range(0, E, sp)] for c in range(5)]; first = lambda k: next((x for x in k if isinstance(x, N_)), None)
        shape = lambda k: tuple(("n", x - first(k)) if isinstance(x, N_) else x for x in k); at = collections.defaultdict(set); [at[shape(k)].add(int(first(k))) for c in range(3) for k in seq[c] if first(k) is not None]
        def ref(v): lo, hi = min(v), max(v); return max(lo, hi - 31)
        pats = {}; orders = []
        for c in range(5):
            o = []; tr = 0
            for k in seq[c]:
                f = first(k) if c < 3 else None; want = 0
                if f is not None:
                    m = ref(at[shape(k)]); want = int(f) - m
                    if len(at[shape(k)]) > 1 and -32 <= want <= 31: k = [N_(x - want) if isinstance(x, N_) else x for x in k]
                    else: want = 0
                    if any(not 0 <= x < 96 for x in k if isinstance(x, N_)): raise AssertionError("note out of range")
                    if want != tr: o.append(224 + want); tr = want
                o.append(pats.setdefault(tuple(int(x) for x in k), len(pats)))
            if tr and s.loop is not None: o.append(224)                                                # the list begins again without a shift
            orders.append(o)
        size = sum(len(k) + 2 for k in pats) + sum(len(o) + 3 for o in orders)
        if len(pats) <= 190 and (best is None or size < best[0]): best = (size, sp, pats, orders)
    assert best, s.k + f": too many patterns, {len(pats)} {size}"; size, sp, pats, orders = best
    rate = round(TPB / s.F * 65536); w = lambda l: "".join(".byte " + ",".join(str(x) for x in l[i:i + 24]) + "\n" for i in range(0, len(l), 24)); n = len(pats)
    t = f"s_rate: .byte {rate & 255},{rate >> 8 & 255},{rate >> 16}\ns_acc: .word {65535 if rate < 65536 else 0}\ns_ordl: .byte " + ",".join(f"<o{c}" for c in range(5)) + "\ns_ordh: .byte " + ",".join(f">o{c}" for c in range(5)) + "\n"
    X = [f"x{i}" for i in range(n)] + (["x_end"] if s.loop is None else []); t += "patpl: .byte " + ",".join("<" + x for x in X) + "\npatph: .byte " + ",".join(">" + x for x in X) + "\n"
    for c, o in enumerate(orders): t += f"o{c}:\n" + (w(o) + f".byte 191\n.word o{c}\n" if s.loop is not None else w(o) + f"oe{c}: .byte {n},191\n.word oe{c}\n")
    for k, i in pats.items(): t += f"x{i}:\n" + w(k)
    t += "ns_per: .byte " + ",".join(str(p) for p, i, v in s.strokes) + "\nns_ins: .byte " + ",".join(str(names.index((i, v))) for p, i, v in s.strokes) + "\n" if s.strokes else "ns_per:\nns_ins:\n"
    if s.loop is None: t += "x_end: .byte 191,96,127\n"
    s.info = dict(bytes=size + 15, ticks=sp, patterns=n); return t
# ---- the program, run
BANKREG = 0x5F19; BANKF = 0
def build(songs, fx=None, drums=None, out="/tmp/nes5"):
    """songs: {name: Arr}.  -> {name: folder with page.bin}, one set of tables for all"""
    O = pathlib.Path(out); O.mkdir(parents=True, exist_ok=True); tab = tables(set())[1]; (O / "nes5.s").write_text((H / "nes5.s").read_text())
    dm = drums or DRUMS(); (O / "conf.inc").write_text(f"DLEVEL = {DLEVEL}\nBANKF = {BANKF}\n.macro BANK n\n lda #n\n sta ${BANKREG:04X}\n.endmacro\n"); ft, fb = fx or ("fx_pl: .byte 0\nfx_ph: .byte 0\nfx_nl: .byte 0\nfx_nh: .byte 0\nfx_im: .byte 0\n", ""); (O / "tables.inc").write_text(tab + dm["tab"] + ft + '.segment "FX"\n' + fb + '.segment "CODE"\n')
    (O / "drums.bin").write_bytes(dm["bin"]); res = {}
    cfg = "MEMORY { ZP: start=$10, size=$10; R: start=$7E20, size=$1C0; W: start=$6000, size=$1E20, file=\"page.bin\"; F: start=$8000, size=$4000, file=\"fx.bin\"; }\nSEGMENTS { ZEROPAGE: load=ZP, type=zp; BSS: load=R, type=bss, define=yes; CODE: load=W, type=ro, define=yes; SONG: load=W, type=ro, define=yes; FX: load=F, type=ro, define=yes, optional=yes; }\n"
    from concurrent.futures import ThreadPoolExecutor
    def one(k):
        d = O / k; d.mkdir(exist_ok=True); names, _, mine = tables({(e[3], e[4]) for l in songs[k].ch for _, L in l for e in L if e[3]}); (d / "song.inc").write_text(mine + compile_(songs[k], names)); songs[k].info["instruments"] = len(names); (d / "c.cfg").write_text(cfg)
        r = subprocess.run(f"cp ../nes5.s ../conf.inc ../tables.inc . && ca65 -g nes5.s -o o.o && ld65 -C c.cfg o.o -o x -Ln o.lbl -m o.map", shell=True, cwd=d, capture_output=True, text=True); assert r.returncode == 0, k + r.stderr[:1500]
        L = {x.split()[2][1:]: int(x.split()[1], 16) for x in (d / "o.lbl").read_text().splitlines()}; songs[k].info.update(program=L["__CODE_SIZE__"], song=L["__SONG_SIZE__"], page=L["__CODE_SIZE__"] + L["__SONG_SIZE__"], fx=L.get("__FX_SIZE__", 0), memory=L["bssend"] - 0x7E20); return d
    with ThreadPoolExecutor(4) as ex: res = dict(zip(songs, ex.map(one, songs)))
    return res
class Run:
    """the finished program in the processor simulator; per: what it wrote in each picture"""
    def __init__(s, d, seed=None):
        d = pathlib.Path(d); s.cpu = CPU(); m = s.cpu.m
        if seed is not None: m[:0x800] = np.random.default_rng(seed).integers(0, 256, 0x800); m[0x6000:0x8000] = np.random.default_rng(seed + 1).integers(0, 256, 0x2000)
        b = np.frombuffer((d / "page.bin").read_bytes(), np.uint8); m[0x6000:0x6000 + len(b)] = b; s.banks = np.zeros((4, 16384), np.uint8); f = np.frombuffer((d / "fx.bin").read_bytes(), np.uint8); s.banks[BANKF, :len(f)] = f; s.banks = np.tile(s.banks, (64, 1)); s.cpu.bank(s.banks, BANKREG); s.per = []; s.cy = []; s.more = [s.cpu.call(0x6000)[1]]
    def fx(s, n): c, l = s.cpu.call(0x6006, n); s.more.append(l); s.c0 = c; return c
    def stop(s): s.more.append(s.cpu.call(0x6009)[1])
    def tick(s): c, l = s.cpu.call(0x6003); s.cy.append(c); s.per.append(np.concatenate([*s.more, l]) if s.more else l); s.more = []
def regs(per):
    """writes -> the sound model's table of pictures"""
    g = {a: 0 for a in range(0x4000, 0x4018)}; r = np.zeros((len(per), 16), np.int64)
    for u, l in enumerate(per):
        re = [0, 0]; dm = -1; lv = -1
        for a, v in l.tolist():
            if not 0x4000 <= a < 0x4018: continue
            if a == 0x4015:
                if v & 16 and not g[a] & 16: dm = g[0x4012]
                g[a] = v; continue
            g[a] = v
            if a in (0x4003, 0x4007): re[(a - 0x4003) // 4] = 1
            if a == 0x4011: lv = v
        for h in (0, 1): r[u, 4 * h:4 * h + 4] = g[0x4002 + 4 * h] | (g[0x4003 + 4 * h] & 7) << 8, g[0x4000 + 4 * h] >> 6, g[0x4000 + 4 * h] & 15, re[h]
        r[u, 8:16] = g[0x400a] | (g[0x400b] & 7) << 8, g[0x4008] == 255, g[0x400e] & 15, g[0x400e] >> 7, g[0x400c] & 15, -1 if dm < 0 else dm << 8 | g[0x4013], g[0x4010] & 15, lv
    return r
@njit(cache=True)
def apu(regs, rom, n_out, mute):
    """renderer/cores.py's 2A03, cycle by cycle with the console's own mixer, and with $4011 and samples as they lie in memory (address and length numbers)"""
    out = np.zeros(n_out); k = C.GRID / C.CPU; DUTY = C.DUTY; NP = C.NOISE_P; DP = C.DMC_P
    pt = np.zeros(2, np.int64); ps = np.zeros(2, np.int64); tt = 0; ts = 0; nt = 1; lf = 1; dl = 0; dt = 1; dpos = 0; dend = 0; cyc = 0; last = 0; f = -1; nextf = 0.0; per = 428; ptab = np.zeros(31)
    for i in range(1, 31): ptab[i] = 95.88 / (8128.0 / i + 100)
    cur = -1.0; total = int(len(regs) * C.FRAME); r = regs[0]
    while cyc < total:
        if cyc >= nextf:
            f += 1; nextf = (f + 1) * C.FRAME; r = regs[f]
            for c in range(2):
                if r[4*c+3]: ps[c] = 0
            if r[15] >= 0: dl = r[15] & 127
            if r[13] >= 0: dpos = (r[13] >> 8) * 64 * 8; dend = dpos + ((r[13] & 255) * 16 + 1) * 8; per = DP[r[14]]
        if cyc & 1:
            for c in range(2):
                if pt[c] == 0: pt[c] = r[4*c]; ps[c] = (ps[c] + 1) & 7
                else: pt[c] -= 1
        if tt == 0:
            tt = r[8]
            if r[9] and r[8] >= 2: ts = (ts + 1) & 31
        else: tt -= 1
        nt -= 1
        if nt <= 0: nt = NP[r[10]]; fb = (lf ^ (lf >> (6 if r[11] else 1))) & 1; lf = (lf >> 1) | (fb << 14)
        dt -= 1
        if dt <= 0:
            dt = per
            if dpos < dend:
                if rom[dpos >> 3] >> (dpos & 7) & 1:
                    if dl <= 125: dl += 2
                elif dl >= 2: dl -= 2
                dpos += 1
        p = 0
        for c in range(2):
            if not mute >> c & 1 and DUTY[r[4*c+1], ps[c]] and r[4*c] >= 8: p += r[4*c+2]
        t = 15 - ts if ts < 16 else ts - 16; n = 0 if lf & 1 else r[12]
        if mute & 4: t = 0
        if mute & 8: n = 0
        x = t / 8227.0 + n / 12241.0 + (0 if mute & 16 else dl) / 22638.0; v = ptab[p] + (159.79 / (1.0 / x + 100) if x > 0 else 0.0)
        if v != cur:
            if cur >= 0: C._deposit(out, last * k, cyc * k, cur)
            cur = v; last = cyc
        cyc += 1
    C._deposit(out, last * k, cyc * k, cur); return out
def sound(per, rom=None, mute=0):
    """48 kHz as it leaves the console (its three filters)"""
    b = np.zeros(65536, np.uint8); d = rom if rom is not None else np.frombuffer(DRUMS()["bin"], np.uint8); b[:len(d)] = d; r = regs(per); n = int(len(r) / FPS * C.GRID) + 8; return post.console(post.to48(apu(r, b, n, mute)))[:int(len(r) / FPS * 48000)]
def DRUMS():
    f = H / "drums.json"
    if not f.exists(): return dict(tab="d_adr: .byte 0,0,0,0,0,0,0,0\nd_len: .byte 0,0,0,0,0,0,0,0\nd_rate: .byte 0,0,0,0,0,0,0,0\n", bin=b"")
    J = json.loads(f.read_text()); return dict(tab="".join(f"{k}: .byte " + ",".join(map(str, J[k])) + "\n" for k in ("d_adr", "d_len", "d_rate")), bin=bytes(J["bytes"]))
