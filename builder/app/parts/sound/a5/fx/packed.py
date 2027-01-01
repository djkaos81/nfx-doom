# SPDX-License-Identifier: GPL-2.0-or-later
"""A recorded sound as the bytes that a game would hold, and back: what is heard is always made from the bytes.
picture:  noise (loudness in the high four bits, speed in the low four), then for each stream its loudness and 32 values of 2 or 4 bits.   10 bytes for one stream of 2 bits, 18 for one of 4 or two of 2, 35 for two of 4.
One stream is played by two voices with the same table at the same place (twice the loudness, no more data); two streams are two voices half a step apart.  One more voice makes the noise."""
import numpy as np, scipy.signal as ss, stream as S, measure as Q
HISS = np.r_[0, np.round(np.geomspace(2, 63, 15))].astype(int)
def loud(x): return max(np.sqrt(np.mean(x[i:i + 2400] ** 2)) for i in range(0, max(1, len(x) - 2400), 480))
def gain(x, sr, base=1.3):
    """nearly the recordings' own proportions; soft ones are lifted half the way, because the music plays on"""
    o = S.to(x, sr, 48000); l = loud(o); return min(base * (.36 / l) ** .5, 1.85 / np.abs(o).max(), 4.)
def encode(x, sr, K, bits):
    n0 = len(x); e = np.sqrt(ss.lfilter(np.ones(400) / 400, 1, x ** 2)); keep = np.nonzero(e > e.max() * .012)[0]; x = x[:keep[-1] + 1] if len(keep) else x; x = np.r_[x[:-110], x[-110:] * np.linspace(1, 0, 110)]
    amp = 2. if K == 1 else 1.; T, V, J = S.layered(x / amp, sr, K, bits, alone=.35); o = S.to(x, sr, 48000); y = S.play(T, V) * amp; h = S.hiss(o, y, len(T), K * 32 * S.FPS / 2 * .86); best = None
    for g in (0, .4, .6, .8, 1.):
        z = h.copy(); z[:, 0, 0] = np.round(z[:, 0, 0] * g); a = Q.distance(o, S.play(T / 1., V, z) * 1 + (amp - 1) * y / amp)
        if best is None or sum(a) < best[0]: best = sum(a), z
    z = best[1]; B = bytearray()
    for u in range(len(T)):
        v = int(np.abs(HISS - z[u, 0, 0]).argmin()); B.append(v << 4 | int(np.abs(S.NOISE - z[u, 0, 1]).argmin()))
        for k in range(K):
            B.append(int(V[u, k])); j = J[u, k].reshape(-1, 8 // bits); B += bytes(int(sum(int(a) << bits * (8 // bits - 1 - i) for i, a in enumerate(r))) for r in j)
    return bytes(B)
def decode(B, K, bits):
    m = 1 + K * (1 + 4 * bits); P = np.frombuffer(B, np.uint8).reshape(-1, m); n = len(P); l = np.round(S.LEVELS[bits] * 127).astype(int); T = np.zeros((n, K, 32), int); V = np.zeros((n, K), int); z = np.zeros((n, 1, 2), int); z[:, 0, 0] = HISS[P[:, 0] >> 4]; z[:, 0, 1] = S.NOISE[P[:, 0] & 15]
    for k in range(K):
        q = P[:, 1 + k * (1 + 4 * bits):][:, :1 + 4 * bits]; V[:, k] = q[:, 0]; T[:, k] = l[np.stack([q[:, 1:] >> bits * (8 // bits - 1 - i) & ((1 << bits) - 1) for i in range(8 // bits)], 2).reshape(n, 32)]
    return T, V, z
def heard(B, K, bits):
    T, V, z = decode(B, K, bits); T = np.concatenate([T] * (2 if K == 1 else 1), 1); V = np.concatenate([V] * (2 if K == 1 else 1), 1); return S.play(T, V, z, 1 if K == 1 else 0)
