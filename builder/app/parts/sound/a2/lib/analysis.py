# SPDX-License-Identifier: GPL-2.0-or-later
"""Analysis of one recorded or synthesized note: pitch, loudness curve, harmonics over time, noise, vibrato.  Everything on the NES picture clock."""
import numpy as np, scipy.signal as ss, soundfile as sf, re
FS = 48000; FPS = 1789772.7272727 / 29780.5; CENT = lambda a, b: 1200 * np.log2(a / b)
NAMES = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
def load(path):
    x, fs = sf.read(path, always_2d=True); x = x.mean(1)
    if fs != FS: x = ss.resample_poly(x, FS, fs) if FS % fs or True else x
    return x
def note_name(name):
    """Pitch class from a file name such as ..._A#3_v1 or C4_f (None when there is none)."""
    m = re.findall(r"(?:^|_)([A-G])([#s]?)(-?\d)(?=[_.])", name); return (NAMES[m[-1][0]] + (m[-1][1] != "")) % 12 if m else None
def pitch(x, lo=27, hi=4400, pc=None):
    """Median pitch of the steady part: normalised autocorrelation, checked against the pitch class when it is known."""
    a = np.abs(ss.hilbert(ss.sosfilt(ss.butter(2, [30, 6000], "band", fs=FS, output="sos"), x))); on = int(np.argmax(ss.lfilter([1/480]*480, 1, a) > .3 * ss.lfilter([1/480]*480, 1, a).max())); s = x[on + 2400: on + 2400 + 16384]
    s = s - s.mean(); n = len(s); F = np.fft.rfft(s * np.hanning(n), 4 * n); r = np.fft.irfft(np.abs(F) ** 2)[:2 * n]; w = np.fft.irfft(np.abs(np.fft.rfft(np.hanning(n), 4 * n)) ** 2)[:2 * n]; r = r / np.maximum(w / w[0], .05) / r[0]
    a, b = int(FS / hi), min(int(FS / lo), n - 2); pk = [i for i in range(max(a, 2), b) if r[i] > r[i-1] and r[i] >= r[i+1]]; best = max(r[i] for i in pk); cand = [i for i in pk if r[i] > .86 * best]
    def f_of(i): d = (r[i-1] - r[i+1]) / 2 / (r[i-1] - 2 * r[i] + r[i+1]); return FS / (i + d)
    fs_ = [f_of(i) for i in cand]
    if pc is not None:
        ok = [f for f in fs_ if abs((69 + 12 * np.log2(f / 440) - pc + 6) % 12 - 6) < 1.2]; fs_ = ok or fs_
    return fs_[0]
def partial(x, c, n, f):
    """Amplitudes of the frequencies f in n samples around c (Hann window)."""
    a = c - n // 2; i = np.arange(n); s = np.zeros(n); lo, hi = max(0, a), min(len(x), a + n)
    if hi > lo: s[lo - a:hi - a] = x[lo:hi]
    w = np.hanning(n); t = (i - n // 2) / FS; return np.abs(np.exp(-2j * np.pi * np.outer(f, t)) @ (s * w)) * 2 / w.sum()
def analyse(x, f0=None, pc=None, seconds=3.0, kmax=120, inharmonic=False, fast=False):
    """Returns pitch, onset, frames at 60 a second: gain (loudness curve), harmonics[frame, k], cents (pitch curve), noise share, vibrato.  fast: all spectra from one padded transform per picture instead of exact sums (about 15 times quicker, same to a tenth of a decibel)."""
    f0 = f0 or pitch(x, pc=pc); a = np.abs(x); sm = ss.lfilter([1/96]*96, 1, a); on = max(0, int(np.argmax(sm > .06 * sm.max())) - 96); x = np.r_[np.zeros(4800), x[on:]]; on = 4800
    T = int(min(seconds, (len(x) - on) / FS - .02) * FPS); n = int(max(5 * FS / f0, .040 * FS)); K = int(min(kmax, 15000 / f0)); H = np.zeros((T, K)); ce = np.zeros(T); g = np.zeros(T); g_all = np.zeros(T); B = 0.
    if inharmonic:                                                            # stretched partials of a stiff string: f_k = k f0 sqrt(1 + B k^2)
        c = on + int(.25 * FS); m = int(.18 * FS); best = 0
        for b in np.r_[0, np.geomspace(2e-5, 4e-3, 40)]:
            k = np.arange(1, min(K, 24) + 1); q = partial(x, c, m, k * f0 * np.sqrt((1 + b * k * k) / (1 + b))); v = np.sum(np.sqrt(q))
            if v > best: best, B = v, b
    k = np.arange(1, K + 1); st = k * np.sqrt((1 + B * k * k) / (1 + B)); last = 0.
    if fast: Q = 1 << 16; df = FS / Q; win = np.hanning(n); norm = 2 / win.sum()
    for u in range(T):
        c = on + int((u + .5) / FPS * FS)
        if fast: a_ = c - n // 2; s_ = np.zeros(n); lo_, hi_ = max(0, a_), min(len(x), a_ + n); s_[lo_ - a_:hi_ - a_] = x[lo_:hi_]; F_ = np.abs(np.fft.rfft(s_ * win, Q)) * norm; partial_ = lambda f: np.interp(f / df, np.arange(len(F_)), F_, right=0.)
        else: partial_ = lambda f: partial(x, c, n, f)
        if u > 2:
            q = min(K, 8); d = np.arange(-60, 61, 4) + last; v = [np.sum(np.sqrt(partial_(st[:q] * f0 * 2 ** (z / 1200)))) for z in d]; last = .5 * last + .5 * d[int(np.argmax(v))]
        ce[u] = last; H[u] = partial_(st * f0 * 2 ** (last / 1200)); m = max(int(FS / f0), int(FS / FPS)); s = x[on + int(u / FPS * FS):on + int(u / FPS * FS) + m]; g_all[u] = np.sqrt((s ** 2).mean() + 1e-18)
    har = np.sqrt((H ** 2).sum(1) / 2); y = x[on:on + int(.05 * FS)]; noise = float(np.clip(1 - (har[:3].mean() / (g_all[:3].mean() + 1e-12)) ** 2, 0, 1))
    late = slice(min(T - 1, 20), T); v = dict(depth=0., rate=0.); q = ce[late] - ss.medfilt(ce[late], 15) if T > 60 else np.zeros(1)
    if len(q) > 40:
        z = np.abs(np.fft.rfft((q - q.mean()) * np.hanning(len(q)), 1024)); f = np.fft.rfftfreq(1024, 1 / FPS); b = (f > 3.5) & (f < 8.5); r = float(f[b][np.argmax(z[b])]); v = dict(depth=float(min(60, np.std(q) * 1.41)), rate=r)
    return dict(f0=f0, B=float(B), gain=g_all / g_all.max(), H=H, cents=ce, noise=noise, vibrato=v, onset=on, x=x)
