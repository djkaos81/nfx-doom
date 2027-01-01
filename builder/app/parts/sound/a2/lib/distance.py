# SPDX-License-Identifier: GPL-2.0-or-later
"""How far a clip is from its source: mean difference in dB between A-weighted band spectra (32 bands of about 1/4 octave, 30 ms steps), over the time-frequency cells the source or the copy can be heard in.  A help for choosing, not a verdict."""
import numpy as np, scipy.signal as ss, compile as C
def bands(x):
    f, t, Z = ss.stft(x, 48000, nperseg=4096, noverlap=4096 - 1440, padded=False); P = np.abs(Z) ** 2 * (C.aw(np.maximum(f, 1))[:, None]) ** 2; e = np.geomspace(60, 14000, 33); return np.array([P[(f >= a) & (f < b)].sum(0) if ((f >= a) & (f < b)).any() else P[int(np.argmin(np.abs(f - a)))] for a, b in zip(e, e[1:])])
def distance(ref, x):
    A, B = bands(ref), bands(x); n = min(A.shape[1], B.shape[1]); A, B = A[:, :n], B[:, :n]; k = max(A.max(), B.max()) * 1e-5; a, b = 10 * np.log10(A + k), 10 * np.log10(B + k); m = np.maximum(a, b) > 10 * np.log10(k) + 6; w = np.maximum(a, b)[m] - 10 * np.log10(k); return float((np.abs(a - b)[m] * w).sum() / w.sum())
