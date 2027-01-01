# SPDX-License-Identifier: GPL-2.0-or-later
"""Plays notes with hardware instruments: the same tables and rounding as the 6502 driver (60 updates a second, loudness in half decibels), then the exact integer model of the chip.
Also plays the source sounds without limits, through the same console filter, for reference."""
import sys, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "renderer"), str(R / "a2/lib")]
import numpy as np, scipy.signal as ss, cores as c, post
FS_CHIP = c.FPGA / 256; FULL = 1.506 * .14943 * 1023 / (15 * 8 * 339 / 256) / 8 / 2                    # one voice at volume 64 and wave peak 128, in the console mixer's unit.  The last / 2: music uses the upper half of the volume range and the mixer turns the engine down by one bit, so that volume steps are half as large
HZ = lambda p: 440 * 2 ** ((p - 69) / 12); NOISE = 15
def zone(I, p, v=1.):
    Z = [z for z in I["zones"] if z.get("vlo", 0) <= v < z.get("vhi", 9)] or I["zones"]; return next((z for z in Z if z["lo"] <= p <= z["hi"]), Z[-1])
def wrap(f, lp): return f if not lp or f < lp[1] or lp[1] <= lp[0] else lp[0] + (f - lp[0]) % (lp[1] - lp[0])
def steps(tab, u):
    r = tab[0][1]
    for a, w in tab:
        if u >= a: r = w
    return r
def halfdb(x): return 0 if x <= 10 ** (-48 / 20) else 10 ** (round(20 * np.log10(x) * 2) / 40)
def bend(tab, u):
    if not tab: return 0.
    q = np.array(tab, float); return float(np.interp(u, q[:, 0], q[:, 1]))
def layers(I):
    """The voices of one note.  The first is the instrument itself: a waveform voice, the first half of a locked pair, or noise that follows the keys (noise_voice = clock as a multiple of the note)."""
    q = dict(noise=1, ratio=I["noise_voice"]) if I.get("noise_voice") else dict(phase=1) if any(L.get("phase") for L in I.get("layers", [])) else None; return [q] + I.get("layers", [])
class Chip:
    """Collects voices as tables [picture, voice]; m = updates per picture."""
    def __init__(s, frames, voices=16, m=1, volbits=6): s.m = m; s.vb = volbits; s.r = np.zeros((frames * m, voices, c.NF), np.int64); s.waves = []; s.ids = {}; s.owner = np.full((frames * m, voices), -1); s.main = {}
    def wave(s, w):
        k = tuple(w)
        if k not in s.ids:
            if len(s.waves) == NOISE: s.waves.append([0] * len(w))
            s.ids[k] = len(s.waves); s.waves.append(list(w))
        return s.ids[k]
    def note(s, v, I, t, dur, p, vel=1.0, level=.05, L=None, nid=0, bends=None, amp=None, cut=False, wave=None):
        """One layer of a note on voice v, start and length in pictures.  level = loudness of the loudest picture (rms-like, console units)."""
        L = L or {}; z = zone(I, p, vel); ratio = L.get("ratio", 1.); pp = p + 12 * np.log2(ratio) + L.get("cents", 0) / 100; vol = L.get("volume") or z["volume"]; tab = [(0, NOISE)] if L.get("noise") else [(a, s.wave(I["waves"][w])) for a, w in (L.get("wave") or [(a, w + L.get("wave_shift", 0)) for a, w in z["wave"]])]
        loop = None if L.get("volume") else z.get("loop"); vloop = None if L.get("volume") else z.get("vloop"); trem = I.get("tremolo"); arp = I.get("arp"); wl = None if L.get("wave") else z.get("wloop"); T = len(s.r); rel = .008 if cut else L.get("release", I["release"]); vib = L.get("vibrato") or I["vibrato"]; m = s.m; peak = level * vel ** I.get("velocity", 1.) * L.get("gain", 1.) * I.get("gain", 1.) * z.get("trim", 1.); last = 0.; u0 = int(round((t + L.get("delay", 0)) * m)); s.r[u0:, v, 1] = 0; s.owner[u0:, v] = -1; u1 = max(u0 + 1, int(round((t + dur) * m)))
        if HZ(pp) * L.get("cycles", 1) > 15000 or (L and not L.get("noise") and HZ(pp) > 3051): return
        if wave is not None and wave < len(I["waves"]) and not L.get("noise"): tab = [(0, s.wave(I["waves"][wave]))]
        end = u0
        for u in range(u0, T):
            f = (u - u0) // m
            if u < u1: end = u + 1; g_ = wrap(f, vloop); e = vol[g_] if g_ < len(vol) else (vol[-1] if loop is not None or vloop else 0.); last = e
            else:
                e = last * .5 ** ((u - u1) / m / c.FPS / rel)
                if e < 1 / 90 or (s.owner[u, v] >= 0 and s.owner[u, v] != nid): break
            tt = (u - u0) / m / c.FPS
            if trem and trem["depth"]: e *= 10 ** (-trem["depth"] / 20 * (.5 - .5 * np.cos(2 * np.pi * trem["rate"] * tt)))
            if amp: e *= steps(amp, f)
            g = halfdb(e) * peak; ce = bend(I.get("pitch"), f) if not L.get("noise") else bend(L.get("pitch"), f)
            if arp and arp["notes"] and not L.get("noise"): ce += 100 * arp["notes"][(f // max(1, arp["speed"])) % len(arp["notes"])]
            if bends: ce += bend(bends, f)
            if vib["depth"] and tt > vib["delay"]: ce += vib["depth"] * min(1, (tt - vib["delay"]) / max(.01, vib["ramp"])) * np.sin(2 * np.pi * vib["rate"] * (tt - vib["delay"]))
            x = s.r[u, v]; x[0] = min(65535, int(round((HZ(pp + ce / 100) if not L.get("fixed") else L["fixed"]) / FS_CHIP * 2 ** 22))); q = min(2 ** s.vb - 1, int(round(g / FULL * 2 ** s.vb))) if g > 0 else 0; x[1] = q << (8 - s.vb); x[2] = x[3] = steps(tab, wrap(f, wl)) if u < u1 or not L.get("relwave") else s.wave(I["waves"][L["relwave"]]); s.owner[u, v] = nid; end = u + 1; x[5] = L.get("phase", 0) if u == u0 else 0
        return end
    def render(s, interp=False, wbits=5):
        r = s.r; W = np.array(s.waves or [[0] * 32], np.int64); n = int(len(r) / s.m / c.FPS * c.GRID) + 8
        g, _, pk = c.synth(r, 1 / (c.FPS * s.m), 256, 1, W, wbits, interp, 4, n, -1, 0); s.peak = pk / 8192; return post.console(post.to48(g * 16 / 32768 * FULL))[:int(len(r) / s.m / c.FPS * 48000)]
def play(I, notes, frames, level=.05, voices=16, m=1, interp=False, wbits=5, chip=None, volbits=6):
    """notes: (start picture, length, pitch, loudness 0-1).  Every layer takes a voice; the oldest voice is reused."""
    ch = chip or Chip(frames, voices, m, volbits); lay = layers(I); free = [0] * voices
    for i, (t, d, p, v) in enumerate(sorted(notes)):
        for L in lay: k = int(np.argmin(free)); ch.note(k, I, t, d, p, v, level, L, nid=i); free[k] = t + d + (12 if t + d < 1e9 else 0)
    return ch.render(interp, wbits)
def level(x, r=1.):
    """Loudness of a source note with the same weight as the instrument compiler uses."""
    import compile as C; F = np.abs(np.fft.rfft(x)) * C.lw(np.maximum(20, np.fft.rfftfreq(len(x), 1 / 48000) * r)); return float(np.sqrt((F ** 2).sum() * 2) / len(x) + 1e-9)
def play_source(S, notes, frames, rel=.1, tune=None, gain=.05):
    """S: {midi: samples at 48 kHz}.  Nearest recording, resampled; the only treatment is the release and the console filter."""
    n = int(frames / c.FPS * 48000); y = np.zeros(n + 48000); keys = np.array(sorted(S))
    for t, d, p, v in notes:
        k = int(keys[np.argmin(np.abs(keys - p))]); x = S[k]; a = np.abs(x); sm = ss.lfilter([1/96]*96, 1, a); on = max(0, int(np.argmax(sm > .06 * sm.max())) - 96); f = (tune or {}).get(k, k); r = HZ(p) / HZ(f)
        L = int((d / c.FPS + 6 * rel) * 48000); pos = on + np.arange(L) * r; pos = pos[pos < len(x) - 2]; i = pos.astype(int); fr = pos - i; z = x[i] * (1 - fr) + x[i+1] * fr; e = np.ones(len(z)); q = int(d / c.FPS * 48000); e[q:] = .5 ** (np.arange(len(z) - q) / 48000 / rel) if len(z) > q else 1; f_ = min(len(z), 960); e[-f_:] *= np.linspace(1, 0, f_)
        if len(z) < q: pass
        ref = level(x[on:on + 24000], r); b = int(t / c.FPS * 48000); z = z * e * v * gain / ref; z = z[:max(0, len(y) - b)]; y[b:b + len(z)] += z
    return post.console(y[:n] + 1e-9)
