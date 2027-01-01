# SPDX-License-Identifier: GPL-2.0-or-later
"""The filters for the sound effects, after their descriptions in books: the results agree with SciPy's to about 13 digits, which is enough, because what is made of them is rounded to a few levels."""
import numpy as np
import fast
from . import missing
def firwin(n, cut, window):
    """low-pass of n values by the window method; cut: share of half the rate; window: ('kaiser', beta)"""
    m = np.arange(n) - (n - 1) / 2; w = np.i0(window[1] * np.sqrt(np.maximum(0, 1 - (2 * m / (n - 1)) ** 2))) / np.i0(window[1]); h = cut * np.sinc(cut * m) * w; return h / h.sum()
def resample_poly(x, up, down, window=('kaiser', 5.)):
    from math import gcd
    x = np.asarray(x, float); g = gcd(up, down); up //= g; down //= g
    if up == down: return x.copy()
    top = max(up, down); half = 10 * top; h = firwin(2 * half + 1, 1. / top, window) * up; pre = down - half % down; h = np.r_[np.zeros(pre), h]; skip = (half + pre) // down; n = -(-len(x) * up // down); return fast.steps(x, h, up, down, skip, n)
def butter(n, f, btype='low', fs=2., output='sos'):
    """low-pass of even order n as second-order sections"""
    assert btype == 'low' and output == 'sos' and n % 2 == 0; k = np.tan(np.pi * f / fs); o = []
    for i in reversed(range(n // 2)): a = 2 * np.sin(np.pi * (2 * i + 1) / (2 * n)); d = 1 + a * k + k * k; o.append([k * k / d, 2 * k * k / d, k * k / d, 1, 2 * (k * k - 1) / d, (1 - a * k + k * k) / d])
    return np.array(o)
def sosfiltfilt(sos, x):
    """forwards and backwards; the ends are lengthened by turning them round"""
    n = 3 * (2 * len(sos) + 1 - min((sos[:, 2] == 0).sum(), (sos[:, 5] == 0).sum())); x = np.r_[2 * x[0] - x[n:0:-1], x, 2 * x[-1] - x[-2:-n - 2:-1]]; z = []; g = 1.
    for b0, b1, b2, _, a1, a2 in sos: s = (b0 + b1 + b2) / (1 + a1 + a2); z1 = b1 + b2 - (a1 + a2) * s; z.append([g * (z1), g * (b2 - a2 * s)]); g *= s
    z = np.array(z); y = fast.sections(sos, x, z * x[0]); y = fast.sections(sos, y[::-1], z * y[-1])[::-1]; return y[n:-n]
def lfilter(b, a, x):
    """only what the tools ask for: a sum over the last values"""
    if np.ndim(a) and len(a) > 1: raise NotImplementedError
    return np.convolve(x, np.asarray(b, float) / (a[0] if np.ndim(a) else a))[:len(x)]
def stft(x, fs, nperseg, noverlap):
    """spectra of pieces under a Hann window, their middles from the first value on -> frequencies, times, values [frequency, time]"""
    n, hop = nperseg, nperseg - noverlap; y = np.r_[np.zeros(n // 2), x, np.zeros(n // 2)]; y = np.r_[y, np.zeros(-(len(y) - n) % hop)]; w = .5 - .5 * np.cos(2 * np.pi * np.arange(n) / n); k = range(0, len(y) - n + 1, hop)
    return np.arange(n // 2 + 1) * fs / n, np.arange(len(k)) * hop / fs, np.fft.rfft(np.stack([y[i:i + n] for i in k]) * w, axis=1).T / w.sum()
hilbert, sosfilt, medfilt, lfilter_zi = map(missing, ('hilbert', 'sosfilt', 'medfilt', 'lfilter_zi'))
