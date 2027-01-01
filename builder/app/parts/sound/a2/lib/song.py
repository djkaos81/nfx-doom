# SPDX-License-Identifier: GPL-2.0-or-later
"""The common music format of A2 and its way to the chip.  MIDI, Furnace and the score language all end here; the listening tests, the editor's export and the 6502 data come from here.
song = dict(format="n8wave-song", title, frames, instruments={id: instrument}, tracks=[dict(name, instrument, gain, notes=[dict(t, d, p, v, bend?)])], drums=[(t, kind, v)], sections=[(name, picture)])
Times are pictures (60.0988 a second), pitch a MIDI number, v 0..1."""
from player import *
import compile as C
from arrange import apu_regs, SMP, OFS, load_plan
def note(t, d, p, v=1., bend=None): return dict(t=int(t), d=max(1, int(d)), p=p, v=round(float(v), 3), **(dict(bend=bend) if bend else {}))
def from_score(S, parts, instruments, title=None):
    """S: score.Song; parts: {part name: (instrument id, gain)}."""
    tr = []
    for part, (ins, gain) in parts.items():
        out = []
        for n in S.parts.get(part, []):
            a, b = S.frame(n.t), S.frame(n.t + n.d)
            for p in n.p if isinstance(n.p, tuple) else (n.p,): out.append(note(a, b - a, p, min(1., n.v * .85), [[0, n.slide * 100], [4, 0]] if n.slide else None))
        tr.append(dict(name=part, instrument=ins, gain=gain, notes=sorted(out, key=lambda x: x["t"])))
    return dict(format="n8wave-song", version=1, title=title or S.title, frames=S.frames, instruments=instruments, tracks=tr, drums=[(S.frame(n.t), n.inst, n.v) for n in S.parts.get("drums", []) if S.frame(n.t) < S.frames], sections=[(a, S.frame(b * S.bar)) for a, b in S.sections])
def finer(I, gain):
    """Loudness moves from the volume register into the waveform.  A quiet voice at volume 9 of 63 can only change in steps of a decibel, and each step is a small jump: the roughness of soft and fading notes.
    The same voice with a waveform a quarter as high plays at volume 36, with steps a quarter as large.  Every stage of a sound gets a waveform as high as it needs."""
    import copy; J = copy.deepcopy(I); W = J["waves"]; pairs = any(L.get("phase") for L in J["layers"]); own = any(L.get("wave") for L in J["layers"]); g0 = gain * J.get("gain", 1.) * max([1.] + [L.get("gain", 1.) for L in J["layers"]]); new = []; seen = {}
    if I.get("noise_voice") or not W or max(map(len, W)) != 32: return I
    def scaled(w, f):
        f = round(2 ** (round(2 * np.log2(f)) / 2), 4); k = (w, f)
        if k not in seen: seen[k] = len(new); new.append([int(round(x * f)) for x in W[w]])
        return seen[k], f
    if pairs or own:                                                                               # voices with waveforms of their own: one height for all
        f = min(1., max(.2, g0 * max(z.get("trim", 1.) for z in J["zones"]) / FULL)); f = min(1., 2 ** (np.ceil(2 * np.log2(f)) / 2)); J["waves"] = [[int(round(x * f)) for x in w] for w in W]; J["gain"] = J.get("gain", 1.) / f; return J
    for z in J["zones"]:
        v = list(z["volume"]); st = [list(x) for x in z["wave"]]; tr = z.get("trim", 1.); ends = [a for a, _ in st[1:]] + [len(v)]
        top = 0.; o = []
        for (a, w), b in zip(st, ends):
            q = max(v[a:b] or [v[-1]]) if a < len(v) else v[-1]; need = q * g0 * tr / FULL; f = min(1., max(.2, need)); f = min(1., 2 ** (np.ceil(2 * np.log2(f)) / 2)); n, f = scaled(w, f); o.append([a, n, f])
        r = [x / next(f for a, _, f in reversed(o) if a <= i or a == o[0][0]) for i, x in enumerate(v)]; top = max(r); z["volume"] = [round(x / top, 4) for x in r]; z["trim"] = tr * top; z["wave"] = [[a, n] for a, n, _ in o]
        if z.get("level"): z.pop("level")
    if any(L.get("volume") and not L.get("noise") for L in J["layers"]): return finer_plain(I, gain)
    J["waves"] = new; return J
def finer_plain(I, gain):
    """Instruments whose voices fade each in their own way (bells): one height for all."""
    import copy; J = copy.deepcopy(I); f = min(1., max(.25, gain * J.get("gain", 1.) * max(z.get("trim", 1.) for z in J["zones"]) / FULL)); f = min(1., 2 ** (np.ceil(2 * np.log2(f)) / 2)); J["waves"] = [[int(round(x * f)) for x in w] for w in J["waves"]]; J["gain"] = J.get("gain", 1.) / f; return J
def prepare(song):
    """The song with instruments fitted to the loudness at which its parts play them."""
    if song.get("fitted"): return song
    ins = {}; tr = []; fit = lambda t: t.get("fit", t["gain"]); key = lambda t: f"{t['instrument']}@{fit(t):.4f}"                     # fit: an echo uses the waveforms of the part that it repeats
    def used(t, I):
        """Only the key zones that the notes touch: the others would cost ROM and waveform numbers."""
        Z = {id(zone(I, n["p"], n["v"])) for q in song["tracks"] if key(q) == key(t) for n in q["notes"]}; return dict(I, zones=[z for z in I["zones"] if id(z) in Z] or I["zones"][:1])
    for t in song["tracks"]:
        k = key(t); ins[k] = ins.get(k) or finer(used(t, song["instruments"][t["instrument"]]), fit(t)); tr.append(dict(t, instrument=k))
    return dict(song, instruments=ins, tracks=tr, fitted=True)
def arrange(song, voices=16, slots=12, m=1, reserve=()):
    """Voices, then waveform slots.  Nothing is dropped without being counted in the report."""
    ch = Chip(song["frames"], voices, m); V = [v for v in range(voices) if v not in reserve]; free = {v: 0 for v in V}; end = dict(free); rep = dict(notes=0, layers_dropped=0, notes_cut=0, layers_cut=0, tails_cut=0, too_loud=0); lay = []
    ev = sorted(((n["t"], -tr.get("priority", 1), i, n, tr) for i, tr in enumerate(song["tracks"]) for n in tr["notes"] if n["t"] < song["frames"]), key=lambda x: x[:3])
    for nid, (t, _, _, n, tr) in enumerate(ev):
        I = song["instruments"][tr["instrument"]]; rep["notes"] += 1
        for k, L in enumerate(layers(I)):
            idle = [v for v in V if end[v] <= t]
            if idle: v = min(idle, key=lambda v: end[v])
            else:
                rel = [v for v in V if free[v] <= t]
                need = not k or "phase" in (L or {})                                          # both halves of a locked pair belong to the note
                if not need and rel and any(ch.main.get(v) for v in rel): rel = [v for v in rel if not ch.main.get(v)]          # an extra layer never ends the ringing of a real note
                if rel: v = min(rel, key=lambda v: free[v]); rep["tails_cut"] += 1
                elif not need: rep["layers_dropped"] += 1; continue
                else: v = min(V, key=lambda v: (free[v] - t) + 100000 * (ch.main.get(v, 0) == 1)); rep["notes_cut" if ch.main.get(v) else "layers_cut"] += 1
            e = ch.note(v, I, t, n["d"], n["p"], n["v"], tr["gain"], L, nid, n.get("bend"), n.get("amp"), bool(n.get("cut")), n.get("wave")); ch.main[v] = int(k == 0 or "phase" in (L or {})); vol = (L or {}).get("volume"); free[v] = min(t + n["d"], t + len(vol)) if vol else t + n["d"]; end[v] = (e or t * m) / m
    r = ch.r; sub = fit_waves(r, ch.waves, slots); lv, n_load, most_l, most = load_plan(r, ch.waves, slots, m); rep.update(voices=max(int((x[:, 1] > 0).sum()) for x in r), waves=len({int(x) for x in np.unique(r[:, :, 2][r[:, :, 1] > 0])} - {15}), waves_at_once=most, loads=n_load, most_loads_in_a_picture=most_l, substituted=sub); ch.loads = lv; ch.report = rep; return ch
def fit_waves(r, waves, slots):
    """Where more than `slots` waveforms would sound together, the two most alike become one for as long as it lasts.  Returns the number of note pictures changed."""
    W = np.array(waves, float) if waves else np.zeros((1, 32)); sp = np.abs(np.fft.rfft(W))[:, 1:]; sp /= np.linalg.norm(sp, axis=1)[:, None] + 1e-9; n = 0
    for u in range(len(r)):
        on = (r[u, :, 1] > 0) & (r[u, :, 2] != 15); need = {int(x) for x in r[u, on, 2]}
        while len(need) > slots - 1:                                          # one slot stays free so that the next waveform can be loaded before it is needed
            a, b = min(((float(np.linalg.norm(sp[i] - sp[j])), i, j) for i in need for j in need if i < j))[1:]; q = on & (r[u, :, 2] == b); r[u, q, 2] = r[u, q, 3] = a; n += int(q.sum()); need.discard(b)
    return n
def native_regs(song):
    """The console's own channels from notes: pulses, triangle and noise.  Drums of the kit share the noise channel and win."""
    F, r = drums(song); n = song["frames"]
    for tr in song.get("native", []):
        c_ = tr["channel"]; k = tr["kind"]; last = -1
        for x in tr["notes"]:
            v = x.get("vol") or [15]; du = x.get("duty") or []; ar = x.get("arp") or [0]
            for u in range(x["t"], min(n, x["t"] + x["d"])):
                f = u - x["t"]; q = v[f] if f < len(v) else v[-1]; a = x["v"] * steps(x["amp"], f) if x.get("amp") else x["v"]; p = x["p"] + (ar[min(f, len(ar) - 1)] if abs(ar[min(f, len(ar) - 1)]) < 200 else 0) + bend(x.get("bend"), f) / 100; d = du[min(f, len(du) - 1)] if du else x.get("duty0") or 0; lv = min(15, int(round(q * a)))
                if k == "pulse":
                    per = min(2047, max(8, int(round(c.CPU / 16 / HZ(p))) - 1)); r[u, 4*c_:4*c_+4] = per, d & 3, lv, int(f == 0 and per >> 8 != last); last = per >> 8
                elif k == "triangle": r[u, 8] = min(2047, max(2, int(round(c.CPU / 32 / HZ(p))) - 1)); r[u, 9] = int(lv > 0)
                elif k == "noise" and not r[u, 12]: r[u, 10:13] = 15 - int(round(p)) % 16, d & 1, lv
    return r
def drums(song):
    class F: frames = song["frames"]; frame = staticmethod(lambda t: int(t)); parts = dict(drums=[type("N", (), dict(t=t, inst=k, v=v)) for t, k, v in song.get("drums", [])])
    return F, apu_regs(F, None, None, None)
def render(song, voices=16, slots=12, m=1, interp=False, reserve=()):
    """(sound, report)"""
    song = prepare(song)
    ch = arrange(song, voices, slots, m, reserve); x = ch.render(interp); rep = ch.report
    if song.get("drums") or song.get("native") or song.get("apu") is not None: a = np.asarray(song["apu"], np.int64) if song.get("apu") is not None else native_regs(song); y = post.console(post.to48(c.apu(a, SMP, OFS, int(song["frames"] / c.FPS * c.GRID) + 8, 0)))[:len(x)]; x = x[:len(y)] + y
    rep["peak"] = round(float(ch.peak), 3); return x, rep
def render_source(song, sources, release, tune=None):
    """The same notes played by the original sounds, no limits, with the console drums."""
    n = int(song["frames"] / c.FPS * 48000); x = np.zeros(n)
    for tr in song["tracks"]:
        k = tr["instrument"]; x += play_source(sources[k], [(a["t"], a["d"], a["p"], a["v"]) for a in tr["notes"]], song["frames"], release[k], (tune or {}).get(k), gain=tr["gain"])[:n]
    if song.get("drums"): F, a = drums(song); x = x + post.console(post.to48(c.apu(a, SMP, OFS, int(F.frames / c.FPS * c.GRID) + 8, 0)))[:n]
    return x
