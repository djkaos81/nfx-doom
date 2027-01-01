# SPDX-License-Identifier: GPL-2.0-or-later
"""Integer models of the sound hardware.  Every function returns the level the converter would show, averaged over
steps of a 384 kHz grid (exact time average), so that console and FPGA clocks share one time base."""
import numpy as np
from numba import njit
CPU = 1789772.7272727          # NTSC 2A03 clock
FRAME = 29780.5                # CPU cycles per picture
FPS = CPU / FRAME              # 60.0988
FPGA = 50e6
GRID = 384000.0

DUTY = np.array([[0,1,0,0,0,0,0,0],[0,1,1,0,0,0,0,0],[0,1,1,1,1,0,0,0],[1,0,0,1,1,1,1,1]], np.int64)
NOISE_P = np.array([4,8,16,32,64,96,128,160,202,254,380,508,762,1016,2034,4068], np.int64)
DMC_P = np.array([428,380,340,320,286,254,226,214,190,170,160,142,128,106,84,72], np.int64)

@njit(cache=True)
def _deposit(out, t0, t1, v):
    """Adds value v held during [t0, t1) (grid units) to the grid."""
    a = int(t0); b = int(t1); n = len(out)
    if a >= n: return
    if a == b: out[a] += v * (t1 - t0); return
    out[a] += v * (a + 1 - t0)
    for i in range(a + 1, min(b, n)): out[i] += v
    if b < n: out[b] += v * (t1 - b)

@njit(cache=True)
def apu(regs, smp, smp_ofs, n_out, mute):
    """2A03 sound, cycle by cycle, with the non-linear mixer (formulas of the NESdev wiki).
    regs per picture: 0-3 pulse 1 (timer, duty, volume, restart), 4-7 pulse 2, 8 triangle timer, 9 triangle on,
    10 noise period index, 11 noise mode, 12 noise volume, 13 DMC sample (-1 none), 14 DMC rate."""
    out = np.zeros(n_out); k = GRID / CPU
    pt = np.zeros(2, np.int64); ps = np.zeros(2, np.int64); tt = 0; ts = 0; nt = 1; lf = 1
    dl = 40; dt = 1; dpos = 0; dend = 0; cyc = 0; last = 0; F = len(regs); f = -1; nextf = 0.0; per = 428
    ptab = np.zeros(31); ttab = np.zeros(203)
    for i in range(1, 31): ptab[i] = 95.88 / (8128.0 / i + 100)
    cur = -1.0; total = int(F * FRAME); r = regs[0]; lv = np.zeros(2, np.int64); tl = 0; nl = 0
    while cyc < total:
        if cyc >= nextf:
            f += 1; nextf = (f + 1) * FRAME; r = regs[f]
            for c in range(2):
                if r[4*c+3]: ps[c] = 0
            if r[13] >= 0:
                dpos = smp_ofs[r[13]]; dend = smp_ofs[r[13]+1]; per = DMC_P[r[14]]
        if cyc & 1:
            for c in range(2):
                if pt[c] == 0: pt[c] = r[4*c]; ps[c] = (ps[c] + 1) & 7
                else: pt[c] -= 1
        if tt == 0:
            tt = r[8]
            if r[9] and r[8] >= 2: ts = (ts + 1) & 31
        else: tt -= 1
        nt -= 1
        if nt <= 0:
            nt = NOISE_P[r[10]]; fb = (lf ^ (lf >> (6 if r[11] else 1))) & 1; lf = (lf >> 1) | (fb << 14)
        dt -= 1
        if dt <= 0:
            dt = per
            if dpos < dend:
                if smp[dpos]:
                    if dl <= 125: dl += 2
                elif dl >= 2: dl -= 2
                dpos += 1
        p = 0
        for c in range(2):
            if DUTY[r[4*c+1], ps[c]] and r[4*c] >= 8: p += r[4*c+2]
        t = 15 - ts if ts < 16 else ts - 16
        n = 0 if lf & 1 else r[12]
        if mute & 1: p = 0
        if mute & 2: t = 0
        if mute & 4: n = 0
        x = t / 8227.0 + n / 12241.0 + (0 if mute & 8 else dl) / 22638.0
        v = ptab[p] + (159.79 / (1.0 / x + 100) if x > 0 else 0.0)
        if v != cur:
            if cur >= 0: _deposit(out, last * k, cyc * k, cur)
            cur = v; last = cyc
        cyc += 1
    _deposit(out, last * k, cyc * k, cur)
    return out

@njit(cache=True)
def vrc6(regs, n_out):
    """Same counters as OpenFirmware's snd_vrc6.v.  regs per picture: pulse 1 (period, duty, volume, on), pulse 2,
    saw (period, rate, on).  Output 0..61."""
    out = np.zeros(n_out); k = GRID / CPU; t = np.zeros(3, np.int64); s = np.zeros(3, np.int64); acc = 0
    F = len(regs); total = int(F * FRAME); f = -1; nextf = 0.0; cur = 0; last = 0; r = regs[0]
    for cyc in range(total):
        if cyc >= nextf:
            f += 1; nextf = (f + 1) * FRAME; r = regs[f]
            if not r[3]: s[0] = 0
            if not r[7]: s[1] = 0
            if not r[10]: s[2] = 0; acc = 0
        for c in range(2):
            if r[4*c+3]:
                if t[c] == 0: s[c] = (s[c] + 1) & 15; t[c] = r[4*c]
                else: t[c] -= 1
        if r[10]:
            if t[2] == 0:
                s[2] = 0 if s[2] == 13 else s[2] + 1; t[2] = r[8]
                if s[2] == 0: acc = 0
                elif not s[2] & 1: acc = (acc + r[9]) & 255
            else: t[2] -= 1
        v = (r[2] if r[3] and s[0] <= r[1] else 0) + (r[6] if r[7] and s[1] <= r[5] else 0) + (acc >> 3 if r[10] else 0)
        if v != cur: _deposit(out, last * k, cyc * k, float(cur)); cur = v; last = cyc
    _deposit(out, last * k, total * k, float(cur))
    return out

# custom synthesizer -------------------------------------------------------------------------------------------------
# fields per voice and update: 0 increment, 1 volume, 2 wave, 3 width or second wave, 4 morph (0-15), 5 restart, 6 FM: the voice before bends this one's phase
NF = 7
@njit(cache=True)
def psg_wave(ph, sel, width, lfsr):
    """6-bit signed sample of the configurable oscillator from the 22-bit phase; no memory."""
    p = ph >> 16                                    # 6 bits
    if sel == 0: return 31 if p < width else -32    # pulse, width 0-63 of 64
    if sel == 1: return p - 32                      # saw
    q = (ph >> 15) & 127; tri = (q if q < 64 else 127 - q) - 32
    if sel == 2: return tri                         # triangle
    if sel == 3: return (tri & ~3) + 2              # 16-level triangle
    if sel == 4: return (p & ~7) + 4 - 32           # 8-step saw
    if sel == 5: return 31 if lfsr & 1 else -32     # noise clocked by the phase
    return ((p >> 1) + (((ph >> 15) & 63) >> 1)) - 31  # saw plus its octave

@njit(cache=True)
def synth(regs, tick, div, kind, waves, wbits, interp, vshift, n_out, solo, raw_n):
    """Time-shared synthesizer.  One output sample every div FPGA clocks.  regs[update][voice][field].
    kind 0: configurable oscillators, kind 1: wavetable (waves[id][sample], signed 8 bit, 2**wbits samples).
    FM: with field 6 set, the voice before is not heard; the top 6 bits of its product shift this voice's phase (full volume = one cycle).
    The noise shift register is shared by all voices.  The sum saturates to 14 bits.
    Returns (level sum of sample*volume >> vshift on the grid, first raw_n integer samples)."""
    fs = FPGA / div; k = GRID / fs; T, V, _ = regs.shape; N = int(T * tick * fs)
    ph = np.zeros(V, np.int64); lf = 1; out = np.zeros(n_out); raw = np.zeros(raw_n, np.int64)
    cur = 0; last = 0; u = -1; nextu = 0.0; M = (1 << 22) - 1; fb = 0; sh = 22 - wbits; mask = (1 << wbits) - 1; peak = 0
    prev = np.zeros(V, np.int64)
    for i in range(N):
        if i >= nextu:
            u += 1; nextu = (u + 1) * tick * fs
            for v in range(V):
                if regs[u, v, 5]: ph[v] = (regs[u, v, 5] - 1) << 15                         # 1 = start of the wave, 3 = half a step of 32 later
        s = 0
        for v in range(V):
            r = regs[u, v]; o = ph[v]; ph[v] = (o + r[0]) & M
            if r[1] == 0 and not (v + 1 < V and regs[u, v+1, 6]): prev[v] = 0; continue
            if kind == 0:
                if r[2] == 5 and ((o ^ ph[v]) >> 17) & 1:
                    b = (lf ^ (lf >> 1)) & 1; lf = (lf >> 1) | (b << 14)
                y = psg_wave(ph[v], r[2], r[3], lf)
            else:
                p = ph[v]
                if r[6] and v > 0: p = (p + ((prev[v-1] >> 9) << 16)) & M
                a = p >> sh; w = waves[r[2] if r[2] < len(waves) else 0]
                if interp:
                    fr = (p >> (sh - 6)) & 63; y = w[a]; y = y + (((w[(a + 1) & mask] - y) * fr) >> 6)
                else: y = w[a]
                if r[2] == 15:                                                          # noise, clocked by the phase
                    if ((o ^ ph[v]) >> 17) & 1:
                        b = (lf ^ (lf >> 1)) & 1; lf = (lf >> 1) | (b << 14)
                    y = 127 if lf & 1 else -128
                if r[4]:
                    w = waves[r[3]]; z = w[a]
                    if interp: z = z + (((w[(a + 1) & mask] - z) * fr) >> 6)
                    y = y + (((z - y) * r[4]) >> 4)
            y = y * r[1]; prev[v] = y
            if v + 1 < V and regs[u, v+1, 6]: continue
            if solo < 0 or solo == v: s += y
        s >>= vshift
        s = min(8191, max(-8192, s))
        if s > peak: peak = s
        elif -s > peak: peak = -s
        if i < raw_n: raw[i] = s
        if s != cur: _deposit(out, last * k, i * k, float(cur)); cur = s; last = i
    _deposit(out, last * k, N * k, float(cur))
    return out, raw, peak

@njit(cache=True)
def sampler(regs, tick, div, data, start, end, loop, n_out, vshift):
    """Sample player with linear interpolation: 8-bit samples, position with 16 fraction bits.
    regs fields: 0 step, 1 volume 0-255, 2 sample, 5 restart.  loop < 0: one shot."""
    fs = FPGA / div; k = GRID / fs; T, V, _ = regs.shape; N = int(T * tick * fs); pos = np.zeros(V, np.int64); out = np.zeros(n_out); cur = 0; last = 0; u = -1; nextu = 0.0; peak = 0
    for i in range(N):
        if i >= nextu:
            u += 1; nextu = (u + 1) * tick * fs
            for v in range(V):
                if regs[u, v, 5]: pos[v] = 0
        s = 0
        for v in range(V):
            r = regs[u, v]
            if r[1] == 0: continue
            q = r[2]; L = (end[q] - start[q]) << 16; pos[v] += r[0]
            if pos[v] >= L:
                if loop[q] < 0: pos[v] = L; continue
                pos[v] -= L - (loop[q] << 16)
            a = pos[v] >> 16; b = a + 1
            if b >= end[q] - start[q]: b = loop[q] if loop[q] >= 0 else a
            y = data[start[q] + a]; y += ((data[start[q] + b] - y) * ((pos[v] >> 8) & 255)) >> 8; s += y * r[1]
        s = min(8191, max(-8192, s >> vshift)); peak = max(peak, abs(s))
        if s != cur: _deposit(out, last * k, i * k, float(cur)); cur = s; last = i
    _deposit(out, last * k, N * k, float(cur))
    return out, peak
