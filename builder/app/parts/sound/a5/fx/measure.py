# SPDX-License-Identifier: GPL-2.0-or-later
"""How far a rebuilt sound is from the recording: 40 mel bands, windows of 23 ms and of 6 ms (attacks), dB, only where the recording is within 45 dB of its peak.  No measure replaces an ear."""
import numpy as np, scipy.signal as ss
def mel(x, sr, win, hop, n=40, hi=5400):
    f, t, S = ss.stft(np.r_[np.zeros(win), x, np.zeros(win)], sr, nperseg=win, noverlap=win - hop, nfft=max(win, 1024), padded=False, boundary=None); P = np.abs(S) ** 2; m = lambda h: 2595 * np.log10(1 + h / 700); e = 700 * (10 ** (np.linspace(m(80), m(hi), n + 2) / 2595) - 1); W = np.maximum(0, np.minimum((f[None] - e[:-2, None]) / (e[1:-1] - e[:-2])[:, None], (e[2:, None] - f[None]) / (e[2:] - e[1:-1])[:, None])); return W @ P
def distance(a, b, sr=48000):
    n = max(len(a), len(b)); a = np.r_[a, np.zeros(n - len(a))]; b = np.r_[b, np.zeros(n - len(b))]; r = []
    for win, hop in ((1104, 480), (288, 144)):
        A, B = mel(a, sr, win, hop), mel(b, sr, win, hop); top = A.max(); fl = top * 10 ** -4.5; g = A.sum() / B.sum(); d = np.abs(10 * np.log10(A + fl) - 10 * np.log10(B * g + fl)); w = np.sqrt(A.sum(0) / A.sum(0).max()); r.append(float((d.mean(0) * w).sum() / w.sum()))
    return r
def likeness(a, b, sr=48000, lag=600):
    """correlation of the two waves, best within 12 ms"""
    n = max(len(a), len(b)) + lag; A = np.fft.rfft(a, 2 * n); B = np.fft.rfft(b, 2 * n); c = np.fft.irfft(A.conj() * B); c = np.r_[c[-lag:], c[:lag]]; return float(c.max() / np.sqrt((a ** 2).sum() * (b ** 2).sum() + 1e-12))
