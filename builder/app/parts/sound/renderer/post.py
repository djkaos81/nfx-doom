# SPDX-License-Identifier: GPL-2.0-or-later
"""Analogue path, loudness and files.  The same treatment is applied to every design."""
import numpy as np, scipy.signal as ss, wave
FS = 48000
def to48(x384):
    """384 kHz grid to 48 kHz: linear-phase low-pass, -80 dB above 24 kHz.
    Before the first sample the console was already on: the resting level of its converters (triangle, sample channel) is constant, not zero.
    With zeros there the filter saw a step at time 0, the high-pass passed it on, and every file began with a thump that no hardware makes."""
    h = ss.firwin(511, 21500, window=("kaiser", 8), fs=384000)
    return ss.resample_poly(x384, 1, 8, window=h * 1.0, padtype="edge" if len(x384) else "constant")
def one_pole(x, fc, kind):
    b, a = ss.butter(1, fc, kind, fs=FS); zi = ss.lfilter_zi(b, a) * x[0]
    return ss.lfilter(b, a, x, zi=zi)[0]
def console(x): return one_pole(one_pole(x, 90, "highpass"), 14000, "lowpass")
def lufs(x):
    """Integrated loudness, ITU-R BS.1770-4, mono."""
    b1, a1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1, -1.69065929318241, 0.73248077421585]
    b2, a2 = [1.0, -2.0, 1.0], [1, -1.99004745483398, 0.99007225036621]
    y = ss.lfilter(b2, a2, ss.lfilter(b1, a1, x)); n, h = int(.4 * FS), int(.1 * FS)
    c = np.concatenate([[0], np.cumsum(y * y)]); e = np.array([(c[i+n] - c[i]) / n for i in range(0, len(y) - n, h)]); e = e[e > 1e-12]
    l = lambda m: -0.691 + 10 * np.log10(m)
    e = e[l(e) > -70]; g = l(e.mean()) - 10; return l(e[l(e) > g].mean())
def write(path, x, bits=16):
    x = np.clip(x, -1, 1)
    if bits == 16:
        d = np.random.default_rng(1).triangular(-1, 0, 1, len(x)); y = np.clip(np.round(x * 32767 + d), -32768, 32767).astype("<i2").tobytes()
    else: y = np.round(x * 8388607).astype("<i4").view("u1").reshape(-1, 4)[:, :3].tobytes()
    with wave.open(str(path), "wb") as w: w.setnchannels(1); w.setsampwidth(bits // 8); w.setframerate(FS); w.writeframes(y)
