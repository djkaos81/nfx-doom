# SPDX-License-Identifier: GPL-2.0-or-later
"""Channel plans, the music driver and rendering.  A design = channels; each channel lists the parts it plays, most important first."""
import sys, pathlib; R = pathlib.Path(__file__).resolve().parents[1]; sys.path += [str(R / d) for d in ("renderer", "instruments", "compositions")]
import numpy as np, cores as c, post
from bank import B, Inst, make_wave
from drums import NOISE, DMC, ROLE, samples
SMP, OFS = samples()
P0 = .14943                                   # peak to peak of one APU pulse at volume 15
EXP_FULL = 1.506 * P0 * 1023 / (15 * 8 * 339 / 256)   # converter range in the same unit, from OpenFirmware's Famicom calibration
TARGET = dict(lead=.050, harm=.033, counter=.031, chord=.021, pad=.013, seq=.017, bass=.060, echo=.015, bell=.030, bellecho=.022, harp=.032, dbl=.024, bdbl=.02, perc=.03, xkick=.06, sub=.071, hdbl=.018, cdbl=.017, fifth=.02, fx=.05)
MIDI = lambda p: 440 * 2 ** ((p - 69) / 12)

def paint(song, plan, m):
    """Which note owns a channel at every update (m updates per picture).  Returns [(start, end, note, role, member)]."""
    T = song.frames * m; own = np.full(T, -1, np.int64); lst = []
    for entry in reversed(plan):
        role, idx = entry if isinstance(entry, tuple) else (entry, None)
        for n in song.parts.get(role, []):
            if isinstance(n.p, tuple) and isinstance(idx, int) and idx >= len(n.p): continue
            a = int(round(song.frame(n.t) * m)); b = max(a + 1, int(round(song.frame(n.t + n.d) * m))); own[a:min(b, T)] = len(lst); lst.append((n, role, idx))
    out = []; i = 0
    while i < T:
        j = i
        while j < T and own[j] == own[i]: j += 1
        if own[i] >= 0:
            n, role, idx = lst[own[i]]; a0 = int(round(song.frame(n.t) * m))
            if i == a0 or j - i >= 4 * m: out.append((i, j, n, role, idx))
        i = j
    return out
def pick(steps, t):
    r = steps[0]
    for s in steps:
        if t >= s[0] - 1e-9: r = s
    return r
def env(I, t, dur):
    """Envelope at time t after the start of a note that is held for dur."""
    h = lambda t: t / I.a if t < I.a else I.s + (1 - I.s) * .5 ** ((t - I.a) / I.d)
    e = h(min(t, dur)); return e if t < dur else e * .5 ** ((t - dur) / I.r)
def voice(song, plan, m, instmap=None, trim=1.0, hold=False):
    """Per update: frequency, envelope x target loudness, instrument, time in note, restart flag."""
    T = song.frames * m; dt = 1 / (c.FPS * m); seg = paint(song, plan, m); f = np.zeros(T); a = np.zeros(T); inst = [None] * T; tn = np.zeros(T); ks = np.zeros(T, bool)
    for k, (i, j, n, role, idx) in enumerate(seg):
        I = (instmap or {}).get(role) or (instmap or {}).get(n.inst) or n.inst; I = B[I] if isinstance(I, str) else I
        end = seg[k+1][0] if k + 1 < len(seg) else T; dur = (j - i) * dt; ks[i] = not n.legato or i == 0 or a[i-1] == 0
        for u in range(i, end):
            t = (u - i) * dt; te = np.floor(t * c.FPS + 1e-6) / c.FPS if hold else t; e = env(I, te, dur) if not n.legato else max(env(I, te + .1, dur + .1), 0)
            if t > dur and e < .02: break
            p = n.p
            if isinstance(p, tuple): p = p[int(t * c.FPS / 1.0) % len(p)] if idx == "arp" else p[idx or 0]
            if n.slide: p += n.slide * max(0, 1 - t / .075)
            ct = 0
            if I.vib[1] and t > I.vib[0]: ct += n.vib * I.vib[1] * min(1, (t - I.vib[0]) / .18) * np.sin(2 * np.pi * I.vib[2] * (t - I.vib[0]))
            for q in range(len(I.bend) - 1):
                (t0, c0), (t1, c1) = I.bend[q], I.bend[q+1]
                if t0 <= t < t1: ct += c0 + (c1 - c0) * (t - t0) / (t1 - t0)
            if I.trem and t > .2: e *= 1 - I.trem * (.5 - .5 * np.cos(2 * np.pi * 5.2 * (t - .2)))
            f[u] = MIDI(p + ct / 100); a[u] = e * n.v * TARGET[role] * I.gain * trim; inst[u] = I; tn[u] = t
    return f, a, inst, tn, ks

STATS = {}
def quant(x, full, steps):
    x = np.asarray(x, float)
    v = np.clip(np.round(x / full * steps), 0, steps).astype(int); STATS["clip"] = STATS.get("clip", 0) + int((x > full * 1.03).sum()); STATS["n"] = STATS.get("n", 0) + int((x > 0).sum()); return v
def apu_regs(song, p1, p2, tri, drums=True, instmap=None, tri_drop=False):
    F = song.frames; r = np.zeros((F, 15), np.int64); r[:, 13] = -1; r[:, 14] = 15; r[:, 8] = 100
    for ch, plan in enumerate((p1, p2)):
        if not plan: continue
        f, a, inst, tn, ks = voice(song, plan, 1, instmap); lasthi = -1
        for u in range(F):
            if inst[u] is None or a[u] <= 0: continue
            d = pick(inst[u].duty, tn[u])[1]; w = [.125, .25, .5, .75][d]; full = P0 * np.sqrt(w * (1 - w))
            per = int(round(c.CPU / 16 / f[u])) - 1; per = min(2047, max(8, per)); hi = per >> 8
            r[u, 4*ch:4*ch+4] = per, d, max(quant(a[u], full, 15), 1 if a[u] > full / 40 else 0), int(ks[u] and hi != lasthi); lasthi = hi
    if tri:
        f, a, inst, tn, ks = voice(song, tri, 1, instmap)
        for u in range(F):
            on = inst[u] is not None and a[u] > TARGET["bass"] * .25
            if on: r[u, 8] = min(2047, max(2, int(round(c.CPU / 32 / f[u])) - 1)); r[u, 9] = 1
            elif u: r[u, 8] = r[u-1, 8]
    if tri_drop:                                                 # the triangle doubles kicks and toms for a few pictures
        for n in song.parts.get("drums", []):
            for i, h in enumerate({"kick": (210, 120, 70, 50), "tom1": (330, 240, 180, 150), "tom2": (260, 190, 140, 120), "tom3": (200, 140, 100, 80), "snare": (340, 230)}.get(n.inst, ()) if n.v > .5 else ()):
                u = song.frame(n.t) + i
                if u < F: r[u, 8] = int(c.CPU / 32 / h) - 1; r[u, 9] = 1
    if drums:
        prio = ["shake", "hat", "tick", "drip", "open", "brush", "kick", "tom1", "tom2", "tom3", "metal", "thud", "gong", "snare", "crash"]; own = np.zeros(F, int) - 1; ds = sorted([n for n in song.parts.get("drums", []) if song.frame(n.t) < F], key=lambda n: (n.t, prio.index(ROLE.get(n.inst, n.inst))))
        role = lambda k: ROLE.get(k, k)
        for n in ds:
            u0 = song.frame(n.t); what = role(n.inst)
            for i, (p, v, *mode) in enumerate(NOISE[n.inst]):
                if u0 + i >= F: break
                if own[u0 + i] == u0 and prio.index(what) < own_k: continue
                if own[u0 + i] >= 0 and r[u0 + i, 12] > v and what in ("shake", "hat", "tick", "open", "drip"): continue
                r[u0 + i, 10:13] = p, mode[0] if mode else 0, min(15, max(1, round(v * min(1.6 if n.inst in ROLE else 1.1, n.v)))) if v else 0; own[u0 + i] = u0
            own_k = prio.index(what)
            for i in range(len(NOISE[n.inst]), 60):                  # an earlier, longer sound does not come back after a new hit
                if u0 + i >= F or what in ("shake", "hat", "tick", "kick", "drip"): break
                if own[u0 + i] < u0: r[u0 + i, 12] = 0
            if n.inst in DMC and (n.inst not in ROLE or n.v > .35): r[u0, 13:15] = DMC[n.inst]
    return r
def grid_len(song): return int(song.frames / c.FPS * c.GRID) + 8
def render_apu(song, regs, mute=0): return c.apu(regs, SMP, OFS, grid_len(song), mute)

def render_vrc6(song, p1, p2, saw, instmap=None):
    F = song.frames; r = np.zeros((F, 11), np.int64); unit = EXP_FULL * 8 * 339 / 256 / 1023         # one volume step
    for ch, plan in enumerate((p1, p2)):
        f, a, inst, tn, ks = voice(song, plan, 1, instmap)
        for u in range(F):
            if inst[u] is None or a[u] <= 0: r[u, 4*ch+3] = u > 0 and r[u-1, 4*ch+3]; r[u, 4*ch] = r[u-1, 4*ch] if u else 100; continue
            d = pick(inst[u].vrc, tn[u])[1]; w = (d + 1) / 16
            r[u, 4*ch:4*ch+4] = min(4095, int(round(c.CPU / 16 / f[u])) - 1), d, quant(a[u], 15 * unit * np.sqrt(w * (1 - w)), 15), 1
    f, a, inst, tn, ks = voice(song, saw, 1, instmap); step = 6 / 8 * unit * np.sqrt((49 - 1) / 12 / 49)  # rms of the 7-level staircase per unit of rate
    for u in range(F):
        if inst[u] is None or a[u] <= 0: r[u, 8] = r[u-1, 8] if u else 100; r[u, 10] = u > 0 and r[u-1, 10]; continue
        r[u, 8:11] = min(4095, int(round(c.CPU / 14 / f[u])) - 1), quant(a[u], 42 * step, 42), 1
    return c.vrc6(r, grid_len(song)) * unit, r

PSG_RMS = {}
def psg_rms(sel, width):
    if (sel, width) not in PSG_RMS:
        y = np.array([c.psg_wave(i << 12, sel, width, i & 1) for i in range(1024)], float); PSG_RMS[sel, width] = np.sqrt(((y - y.mean()) ** 2).mean()) / 32
    return PSG_RMS[sel, width]
@__import__("dataclasses").dataclass
class Synth:
    """A custom design: voices share one engine."""
    voices: int = 4; kind: str = "wt"; wlen: int = 32; wbits: int = 8; vol: int = 6; interp: bool = False; m: int = 1; morph: bool = False; slots: int = 14; div: int = 256
    vshape: bool = False                  # play the VRC6's own shapes
    reload: bool = False                  # the driver may load other waveforms while the piece plays (slots = how many fit at once)
    hold: bool = False                    # loudness keeps 60 updates a second although pitch is updated m times as often
    loud: float = 1.0                     # full scale of the converter reached when all voices peak together (1.0 = never clips)
def synth_regs(song, S, plans, instmap=None, hook=None):
    T = song.frames * S.m; r = np.zeros((T, S.voices, c.NF), np.int64); full = EXP_FULL / 2 / S.voices * S.loud; names = []; fs = c.FPGA / S.div; wid = {}; rms = {}; vs = 2 ** S.vol - 1; sc = 1 << (8 - S.vol)
    def w(name):
        if name == "noise": rms[name] = 1.0; return 15
        if name not in wid and S.reload and len(names) == 15: names.append("sine")     # number 15 means noise
        if name not in wid: wid[name] = len(names); names.append(name); y = make_wave(name, S.wlen, S.wbits) / 128; rms[name] = y.std()
        return wid[name]
    for v, plan in enumerate(plans):
        if plan == "mod": continue
        paired = v > 0 and plans[v-1] == "mod"
        f, a, inst, tn, ks = voice(song, plan, S.m, instmap, hold=S.hold)
        for u in range(T):
            if inst[u] is None or a[u] <= 0:
                if u: r[u, v, 0] = r[u-1, v, 0]; r[u, v, 2:5] = r[u-1, v, 2:5]
                r[u, v, 6] = int(paired)
                continue
            I = inst[u]; x = r[u, v]; x[0] = min(65535, int(round(f[u] / fs * 2 ** 22)))
            if S.kind == "psg":
                _, sel, wd = pick(I.psg, tn[u]); x[2] = sel; x[3] = wd; q = psg_rms(sel, wd)
            else:
                fmon = paired and I.fm; steps = [(0, I.fm[4])] if fmon else [(0, "vsaw")] if S.vshape and I.psg[0][1] in (1, 6) else [(t_, f"v{d_}") for t_, d_ in I.vrc] if S.vshape and I.wt[0][1] not in ("noise", "sine") else I.wt
                if paired: x[6] = 1
                if fmon:
                    ra, dp, hl, su = I.fm[:4]; y = r[u, v-1]; y[0] = min(65535, int(round(f[u] * ra / fs * 2 ** 22))); y[1] = int(round((su + (dp - su) * .5 ** (tn[u] / hl)) * vs)) * sc; y[2] = y[3] = w(I.fm[5])
                st = pick(steps, tn[u]); k = steps.index(st); x[2] = x[3] = w(st[1]); q = rms[st[1]]
                if S.morph and k + 1 < len(steps):
                    nx = steps[k+1]; g = (tn[u] - st[0]) / (nx[0] - st[0]); x[3] = w(nx[1]); x[4] = min(15, int(g * 16)); q = q + (rms[nx[1]] - q) * x[4] / 16
            x[1] = quant(a[u], full * q, vs) * sc; x[5] = 0; x[6] = int(paired)
    if hook: hook(r, w, rms, full, fs, vs, sc)
    if S.reload: STATS["loads"] = load_plan(r, names, S.slots, S.m)[1:]
    elif len(names) > S.slots: fit_waves(r, names, S)
    return r, names, full
def fit_waves(r, names, S):
    """More waveforms than the memory holds: the two that differ least become one (the more used one stays) until all fit."""
    spec = {n: np.abs(np.fft.rfft(make_wave(n, 128, 8))) for n in names}; spec = {n: x / np.linalg.norm(x) for n, x in spec.items()}; use = [int((r[:, :, 2][r[:, :, 1] > 0] == i).sum()) for i in range(len(names))]; to = list(range(len(names)))
    while len(set(to)) > S.slots:
        k = sorted(set(to)); _, a, b = min((np.linalg.norm(spec[names[i]] - spec[names[j]]), *((i, j) if use[i] <= use[j] else (j, i))) for i in k for j in k if i < j); use[b] += use[a]; to = [b if x == a else x for x in to]; STATS.setdefault("merged", []).append((names[a], names[b]))
    k = sorted(set(to)); m = np.arange(16); m[:len(names)] = [k.index(x) for x in to]; r[:, :, 2] = m[r[:, :, 2]]; r[:, :, 3] = m[r[:, :, 3]]; names[:] = [names[i] for i in k]
def load_plan(r, names, slots, m=1):
    """Which waveform sits in which slot when.  Returns events [(update, slot, waveform)], loads after the start, most loads in one picture, most waveforms needed at once."""
    T = len(r); need = [sorted({int(x) for x in r[u, :, 2][(r[u, :, 1] > 0) & (r[u, :, 2] != 15)]}) for u in range(T)]; most = max(map(len, need)); uses = {}
    for u, n in enumerate(need):
        for x in n: uses.setdefault(x, []).append(u)
    nxt = lambda x, u: next((t for t in uses[x][np.searchsorted(uses[x], u):]), 1 << 30); held = {}; last = [-1] * slots; ev = []; first = sorted(uses, key=lambda x: uses[x][0])[:slots]
    for i, x in enumerate(first): held[i] = x; ev.append((0, i, x))
    load = {}
    for u in range(T):
        for x in need[u]:
            if x in held.values(): continue
            free = [i for i in range(slots) if held.get(i) not in need[u]]
            if not free: raise ValueError(f"{most} waveforms at once")
            i = max(free, key=lambda i: nxt(held[i], u) if i in held else 1 << 31); t = u                          # drop the one needed last; load as early as the slot is free, one per picture
            while t > last[i] + 2 and load.get(t // m, 0) >= 1: t -= 1
            load[t // m] = load.get(t // m, 0) + 1; held[i] = x; ev.append((t, i, x))
        for i, x in held.items():
            if x in need[u]: last[i] = u
    return ev, len(ev) - len(first), max(load.values(), default=0), most
def render_synth(song, S, plans, instmap=None, solo=-1, raw=0, hook=None):
    r, names, full = synth_regs(song, S, plans, instmap, hook); W = np.zeros((max(1, len(names)), S.wlen), np.int64)
    for i, n in enumerate(names): W[i] = make_wave(n, S.wlen, S.wbits)
    kind = 0 if S.kind == "psg" else 1; smax = (32 if kind == 0 else 128) * 256; sh = int(round(np.log2(smax * S.voices / S.loud / 8192)))
    g, rawv, peak = c.synth(r, 1 / (c.FPS * S.m), S.div, kind, W, int(np.log2(S.wlen)), S.interp, sh, grid_len(song), solo, raw)
    STATS["peak"] = peak * 2 ** sh / (S.voices * smax) * S.loud
    return g * 2 ** sh / smax * full, r, W, names, rawv

# sampled reference --------------------------------------------------------------------------------------------------
_BANK = None
def bank_samples():
    global _BANK
    if _BANK is None:
        import samples as sm; S = sm.make(); names = list(S); d = np.concatenate([S[n][0] for n in names]); L = [len(S[n][0]) for n in names]; st = np.cumsum([0] + L[:-1])
        rms = [np.sqrt((S[n][0][:sm.SR // 2].astype(float) ** 2).mean()) / 128 for n in names]
        _BANK = names, d, st.astype(np.int64), (st + L).astype(np.int64), np.array([S[n][2] for n in names], np.int64), [S[n][1] for n in names], rms, sm.MAP, sm.SR
    return _BANK
def render_sampler(song, plans, instmap=None, m=16, drums=3, loud=3.0):
    names, d, st, en, lp, f0, rms, MAP, SR = bank_samples(); V = len(plans) + drums; T = song.frames * m; r = np.zeros((T, V, c.NF), np.int64); full = EXP_FULL / 2 / V * loud; fs = c.FPGA / 256
    for v, plan in enumerate(plans):
        f, a, inst, tn, ks = voice(song, plan, m, instmap); rev = {id(B[k]): MAP[k] for k in MAP if k in B}; last = 0
        for u in range(T):
            if inst[u] is None or a[u] <= 0: continue
            q = names.index(rev.get(id(inst[u]), "lead")); I = inst[u]; x = r[u, v]
            x[0] = int(f[u] / f0[q] * SR / fs * 65536); x[2] = q; g = a[u]
            if lp[q] < 0: g = g / max(env(I, tn[u], 1e9), .05)                # one-shot samples carry their own decay
            x[1] = quant(g, full * rms[q], 255); x[5] = int(ks[u] or tn[u] == 0)
    lanes = [("kick",), ("snare", "tom1", "tom2", "tom3"), ("hat", "open", "crash")]; lev = dict(kick=.085, snare=.07, tom1=.07, tom2=.07, tom3=.07, hat=.02, open=.022, crash=.045); rate = dict(tom1=1.5, tom2=1.2, tom3=.95)
    for i in range(drums):
        ev = [n for n in song.parts.get("drums", []) if n.inst in lanes[i]]; ev.sort(key=lambda n: n.t)
        for j, n in enumerate(ev):
            u0 = song.frame(n.t) * m; u1 = song.frame(ev[j+1].t) * m if j + 1 < len(ev) else T; k = n.inst; q = names.index("tom" if k[:3] == "tom" else k); u1 = min(T, u1, u0 + int(1.2 * 961))
            r[u0:u1, len(plans) + i, 0] = int(rate.get(k, 1) * SR / fs * 65536); r[u0:u1, len(plans) + i, 1] = quant(np.array([lev[k] * n.v]), full * rms[q], 255)[0]; r[u0:u1, len(plans) + i, 2] = q; r[u0, len(plans) + i, 5] = 1
    sh = int(np.ceil(np.log2(128 * 256 * V / loud / 8192))); full = EXP_FULL / 2 / 8192 * 2 ** sh * 1.0
    g, peak = c.sampler(r, 1 / (c.FPS * m), 256, d, st, en, lp, grid_len(song), sh); STATS["peak"] = peak / 8191
    return g * (EXP_FULL / 2 / V * loud) * 2 ** sh / 32768, r
