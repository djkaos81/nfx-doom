# SPDX-License-Identifier: GPL-2.0-or-later
"""Adaptive pieces: several arrangements of one theme, compiled into one bank, and the tables by which adapt.s finds its way between them.
compile_theme(T) -> n8c.Bank with .theme (names and numbers).  Player(bank) runs the assembled driver as a game would; render(bank, per) makes the sound.

T: arrangements = {name: (song in the common format, dict(next=None | name | "wanted", prio=, stay=beats, layer=(number, curve) or None))}, transitions = {(from, to): (when, via or None, keep)}, default likewise,
stingers = {name: function(chord) -> song}, chords = {name: [chord of every bar]}, bars = bars of a section, curves = {name: 8 half-decibel values}."""
import sys, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / p) for p in ("a2/lib", "a2/compositions", "compositions", "a2/importers", "renderer")]
sys.path.append(str(R / 'a3/voices')); import re, numpy as np, n8c, borrow; from build import Player as P0, by; from score import chord
WHEN = dict(beat=0, bar=3, section=127); LAYERV = 10; MUSIC = 12
def car_tables(gears=((0, 0, 30), (10, 34, 66), (22, 50, 82), (36, 66, 100), (50, 80, 127))):
    """gears: (speed / 4 from which it is used, engine at that point, engine at its end): the engine's 128 steps are two octaves from 58 Hz (lower ones do not fit the register once the second channel is detuned)"""
    r = []; ends = [g[0] for g in gears[1:]] + [64]
    for (a, lo, hi), e in zip(gears, ends): r += [round(lo + (hi - lo) * i / (e - a - 1)) for i in range(e - a)]
    p = [round(1789773 / 16 / (58 * 2 ** (i / 64))) - 1 for i in range(64)]; return dict(cgear=r, cperl=[x & 255 for x in p], cperh=[x >> 8 for x in p])
def forecast_table(i, dear, entries, once):
    """dear: 0, 1 or 2 for every picture of arrangement i -> its list for adapt.s: from one dear picture to the next, round the loop, and the way in for every section."""
    n = len(dear); at = [u for u in range(n) if dear[u]]; o = []; lab = lambda k: f"g{i}_{k}"
    if not at: return f"f{i}:\n" + "".join(f".byte 127\n.word {lab(0)}\n" for _ in entries) + f"{lab(0)}: .byte 127,0\n.word {lab(0)}\n"
    def bytes_(d, v):
        r = []
        while d > 127: r.append(127); d -= 127
        return r + ([126, 1 | 128 * (v > 1)] if d == 127 else [d | 128 * (v > 1)])      # (126: one harmless false alarm; 127 only waits)
    for k, u in enumerate(at):
        nx = at[(k + 1) % len(at)]; d = nx - u if k + 1 < len(at) else nx + n - u; end = k + 1 == len(at)
        if end and once: o.append(f"{lab(k)}: .byte 127,0\n.word {lab(k)}\n"); continue
        l = bytes_(d, dear[nx]); o.append(f"{lab(k)}: .byte " + ",".join(map(str, l)) + "\n" + (f".byte 0\n.word {lab(0)}\n" if end else ""))
    way = ""
    for e in entries:
        k = next((k for k, u in enumerate(at) if u >= e), None)
        if k is None: k, d = (0, at[0] + n - e) if not once else (len(at) - 1, 254)
        else: d = at[k] - e
        way += f".byte {min(d + 1, 255)}\n.word {lab(k)}\n"
    return f"f{i}:\n" + way + "".join(o)
DEAR = 9., 13.               # percent of a picture from which one counts as dear and as very dear
def forecast(b, meta):
    """Plays every arrangement by itself with its layers on and notes the dear pictures."""
    r = {}
    for i, k in enumerate(b.theme["names"]):
        P = Player(b, k); P.param(0, 255); P.param(1, 255); n = b.info[i]["frames"]; once = bool(meta[k][1].get("next")); [P.tick() for _ in range(n if once else 2 * n)]; c = np.array(P.cy[-n:]) / 297.805; r[k] = [int(x >= DEAR[0]) + int(x >= DEAR[1]) for x in c]
    return r
ROOMS = ["none", "corridor", "hall", "cavern", "open", "tunnel", "cabin"]
def room_tables(T, S, A, b, lab, w, out):
    """For the echo (a2/driver/room.s): the room of every arrangement (T["rooms"] = {name: room}, others keep what the game chose) and, bar by bar, up to three voices on which the leading part plays."""
    import allocate; sets = []; n = len(S); own = T["rooms"] if isinstance(T["rooms"], dict) else {}
    lab("rm_def", w(ROOMS.index(own[a]) if a in own else 255 for a in A))
    for x in "lh": lab("rm_" + x, "".join(f".byte {'<' if x == 'l' else '>'}rm{i}\n" for i in range(n)))
    for i, s in enumerate(S):
        q = b.info[i]; cuts = q["cuts"]; sg = q["song"]; R_ = allocate.roles(sg); C = allocate.cuts_of(sg); bars = s["bars"]; ids = []; I = sg["instruments"]
        for t0 in bars:
            c = max(k for k, x in enumerate(cuts[:-1]) if x <= t0); rb = max(k for k, x in enumerate(C[:-1]) if x <= t0); by_ = {}
            for v, o in enumerate(q["owner"][c]):
                if o and not o[1] and not o[0]["rank"][0] and o[0]["fixed"] is None: k = sum(cuts[c] <= x["t"] < cuts[c + 1] for x in o[0]["notes"]); k and by_.setdefault(o[0]["track"], []).append((-k, v))
            cat = lambda t: I[sg["tracks"][t]["instrument"]].get("category"); order = [t for t in by_ if R_[t].get(rb) not in ("bass", "percussion") and cat(t) != "percussion"]
            order.sort(key=lambda t: ({"melody": 0, "counter": 2}.get(R_[t].get(rb), 3) - (1.5 if cat(t) in ("plucked", "bell") and R_[t].get(rb) != "melody" else 0), sum(x for x, _ in by_[t])))
            z = tuple(sorted(v for _, v in sorted(by_[order[0]])[:3])) if order else (); z += (255,) * (3 - len(z)); z in sets or sets.append(z); ids.append(sets.index(z))
        out.append(f"rm{i}:\n" + w(ids))
    for k, x in enumerate("abc"): lab("rs_" + x, w(z[k] for z in sets))
def compile_theme(T, tag="theme", **kw):
    A = list(T["arrangements"]); S = [T["arrangements"][a][0] for a in A]; O = [T["arrangements"][a][1] for a in A]; sort_ = lambda c: re.sub(r"(maj7|7|/[A-G][#b]?)", "", c); chords = sorted({sort_(c) for a in A for c in T["chords"][a]}); SP = T.get("stprio"); stings = sorted(T["stingers"], key=SP.get) if SP else list(T["stingers"]); root = lambda c: re.match(r"[A-G][#b]?", c)[0]; pc = lambda c: chord(root(c))[0] % 12; kinds = sorted({c[len(root(c)):] for c in chords})
    # voices 10 and 11 follow the number of the game wherever one arrangement has a layer: then no arrangement may put other notes there, they would be silent; without any layer they are ordinary voices
    faded = any(o.get("layer") for o in O)
    lv = T.get("voices", MUSIC) - 2                                                                 # the layer: the last two of the music voices
    if faded: S = [dict(s, layer_voices=[lv, lv + 1], tracks=[dict(t, voices=[lv + (t["name"] == "lay2")]) if t["name"] in ("lay1", "lay2") else t for t in s["tracks"]]) for s in S]
    # a signal is stored once for every kind of harmony (major, minor ...) and moved to the root of the moment
    of = {k: [c for c in chords if c[len(root(c)):] == k] for k in kinds}; away = lambda a, r: (a - r + 5) % 12 - 5; ref = {k: min(l, key=lambda r: max(abs(away(pc(c), pc(r))) for c in l)) for k, l in of.items()}; fx = [T["stingers"][k](ref[q]) for k in stings for q in kinds]
    for q in fx: q["still"] = True
    def tables(b):
        n = len(A); ix = A.index; w = lambda l: ".byte " + (",".join(str(int(x) & 255) for x in l) or "0") + "\n"; names = []; out = []
        def lab(k, text): names.append(k); out.append(f"{k}:\n{text}")
        lab("ar_fpb", w(o["beat"] for o in O)); lab("ar_beats", w(T["bars"] * 4 if s["entries"][1:] else round(s["frames"] / o["beat"]) for s, o in zip(S, O))); lab("ar_secs", w(len(s["entries"]) for s in S)); lab("ar_next", w(255 if not o.get("next") else 254 if o["next"] == "wanted" else ix(o["next"]) for o in O)); lab("ar_prio", w(o.get("prio", 1) for o in O)); lab("ar_min", w(o.get("stay", 0) for o in O)); lab("ar_row", w(n * i for i in range(n)))
        cu = list(T["curves"]); lay = [o.get("layer") or (0, "off") for o in O]; lab("ar_par", w(l[0] for l in lay)); lab("ar_cur", w(8 * cu.index(l[1]) for l in lay)); lab("curve", "".join(w(T["curves"][k]) for k in cu)); tr = [T["transitions"].get((a, z)) or T["transitions"].get(("*", z)) or T["transitions"].get((a, "*")) or T["default"] for a in A for z in A]
        lab("ch_rule", w(WHEN[t[0]] | 128 * bool(t[2]) for t in tr)); lab("ch_via", w(255 if t[1] is None else ix(t[1]) for t in tr))
        for x in "lh": lab("ar_sec" + x, "".join(f".byte {'<' if x == 'l' else '>'}t{i}\n" for i in range(n))); lab("ar_ch" + x, "".join(f".byte {'<' if x == 'l' else '>'}c{i}\n" for i in range(n))); lab("st_" + x, "".join(f".byte {'<' if x == 'l' else '>'}z{i}\n" for i in range(len(fx))))
        lab("st_row", w(len(kinds) * i for i in range(len(stings)))); lab("hm_kind", w(kinds.index(c[len(root(c)):]) for c in chords)); lab("hm_move", w(away(pc(c), pc(ref[c[len(root(c)):]])) for c in chords)); assert not any(0xFD in o[0] for i in range(len(fx)) for o in b.packed["orders"][n + i]), "a signal that moves by itself cannot be moved"; b.theme_bytes = 0
        for i, s in enumerate(S): out.append(f"t{i}:\n" + "".join(f".word r{i}_{k}\n" for k in range(len(s["entries"]))) + f"c{i}:\n" + w(chords.index(sort_(c)) for c in T["chords"][A[i]]))
        for i, s in enumerate(S):
            for k in range(len(s["entries"])): lv = b.info[i]["live"][k]; out.append(f"r{i}_{k}:\n.word m{i}_{k}\n" + "".join(f".word a{i}_{v}_{k}\n" for v in list(range(T.get('voices', MUSIC))) + list(range(b.nw, b.nw + 4))) + f".byte {len(lv)}\n" + (w(x for q in lv for x in q) if lv else ""))
        if T.get("forecast"):
            for x in "lh": lab("fc_" + x, "".join(f".byte {'<' if x == 'l' else '>'}f{i}\n" for i in range(n)))
            for i, s in enumerate(S): out.append(forecast_table(i, T["forecast"][A[i]], s["entries"], bool(O[i].get("next"))))
        for i in range(len(fx)): vs = b.info[n + i]["voices"]; assert 0 < len(vs) <= 4, (stings, vs); out.append(f"z{i}: .byte {len(vs)}\n" + "".join(f".word o{n + i}_{v}\n" for v in vs))
        if SP:                                                                                         # importance and length of the signals (adapt.s, STPRIO)
            lab("st_prio", w(SP[k] for k in stings)); long = [max([1] + [-(-(b.info[n + len(kinds) * i + j]["frames"]) // 4) for j in range(len(kinds))]) for i in range(len(stings))]; assert max(long) < 256, "a signal is longer than 17 seconds"; lab("st_len", w(long))
        if T.get("fx"):
            P, N_ = [(0, 0)], [(0, 0)]; at = lambda L, l: 0 if not l else (len(L), L.extend([*l, (0, 0)]))[0]; ps, ns = zip(*((at(P, p), at(N_, [(128 | v, h) for v, h in q or []])) for p, q in T["fx"].values())); assert len(P) < 256 and len(N_) < 256
            for k, l in dict(fxps=ps, fxns=ns, fxpa=[p[0] for p in P], fxpb=[p[1] for p in P], fxna=[p[0] for p in N_], fxnb=[p[1] for p in N_]).items(): lab(k, w(l))
        if T.get("rooms"): room_tables(T, S, A, b, lab, w, out)
        if T.get("car"): [lab(k, w(l)) for k, l in car_tables().items()]
        txt = "".join(out); b.theme_bytes = sum((2 if l.split()[-2 if ':' not in l else -2] == ".word" else 1) * (l.count(",") + 1) for l in txt.splitlines() if ".byte" in l or ".word" in l); return names, txt
    if T.get("gamefx"): names_, text_, W_, _ = borrow.tables(T["gamefx"], 10 if T.get("drumkit") else 12); kw.update(BORROW=len(T["gamefx"]), _borrow=(names_, text_))
    if T.get("gamefx") and T.get("drumkit"): assert len(W_) == 3; W_ = W_[2:]                      # as the games have always sounded: the effects' three places hold the saw and the two waves of the signals, not the sine and square they were written for (found 28 Dec 2026; changing that is a question for the listener)
    if T.get("stream"): kw.update(BORROW=T["stream"]["n"], STREAM=1, _borrow=(T["stream"]["names"], T["stream"]["text"]))                                       # recorded sounds (a5/fx): three waveform places and a bank of their own
    KIT_ = T.get("drumkit"); places = 9 - 2 * bool(T.get("engine")) - bool(KIT_) if T.get("stream") else 12 - 2 * bool(KIT_)                              # the drum kit takes one waveform place (sine); the place of its cymbals is that of the second recorded effect
    b = n8c.compile_songs(S, music_voices=T.get("voices", MUSIC), **(dict(slots=places) if T.get("stream") or KIT_ else {}), tag=tag, effects=fx, **(dict(stay=W_) if T.get('gamefx') else {}), cfg=dict(dict(ONE_LAYOUT=0xC000, ADAPT=1, LAYERV=lv if faded else T.get('voices', MUSIC), **(T.get('engine') or {}), _theme=tables, **(dict(FXN=len(T["fx"])) if T.get("fx") else {}), **(dict(ROOMS=1) if T.get("rooms") else {}), **(dict(CAR=1) if T.get("car") else {}), **(dict(FORECAST=1) if T.get("forecast") else {}), **(dict(STPRIO=1) if SP else {}), **(dict(KIT=1, KSIN=places if T.get('stream') else 10, KTAB=11, _kit=KIT_) if KIT_ else {})), **kw)); b.theme = dict(fx=list(T.get("fx") or T.get("gamefx") or []), names=A, stingers=stings, chords=chords, titles=[s["title"] for s in S]); return b
class Player(P0):
    """The driver as a game uses it: events by name, one call of music_tick a picture."""
    def __init__(s, b, first):
        super().__init__(b.dir, b.seg, 0); s.b = b; s.cy = []; s.per = []; s.where = []; s.first = []; s.owe = [s.call("music_play", b.theme["names"].index(first))]; s.first = [s.last]          # (what music_play writes belongs to the first picture: the first waveforms)
    def call(s, f, a=0, x=0, y=0): c, l = s.cpu.call(s.L[f], a, x, y); s.last = l; return c
    def state(s, name): s.owe.append(s.call("music_state", s.b.theme["names"].index(name)))
    def param(s, k, v): s.owe.append(s.call("music_param", int(v), k))
    def room(s, name): s.owe.append(s.call("music_room", ROOMS.index(name)))
    def sting(s, name): s.owe.append(s.call("music_sting", s.b.theme["stingers"].index(name)))
    def fx(s, name): s.owe.append(s.call("music_fx", s.b.theme["fx"].index(name))); s.first.append(s.last)
    def ambient(s, k): s.owe.append(s.call("music_ambient", dict(none=0, fire=1, wind=2, crypt=3, car=4)[k])); s.first.append(s.last)
    def ram(s, k): return int(s.cpu.m[s.L[k]])
    def tick(s): c = s.call("music_tick") + 6; s.cy.append(c); s.per.append(np.concatenate([*s.first, s.last])); s.first = []; s.where.append((s.ram("acur"), s.ram("asec"), s.ram("abl"), s.ram("abt"), s.ram("gatt"), s.ram("aprep")))
def render(b, per):
    b.info[0]["per"] = per; b.info[0]["cycles"] = np.zeros(len(per)); return b.sound(0)
