# SPDX-License-Identifier: GPL-2.0-or-later
"""Textures of the map -> 32 x 32 texels of four values each, with a table that says what the values are (ramp, change of level)."""
import numpy as np
from . import colour as C
FULL = 21                              # level of the light window for a fully lit sector
def shrink(pic, pal, w, h, sx, sy):
    """w x h texels, each the mean of sx x sy dots in linear light; clear dots give None (mask)"""
    lin = C.linear(np.array(pal)); D = np.array([-1 if v is None else v for v in pic.dots]).reshape(pic.h, pic.w)
    D = np.tile(D, (-(-h * sy // pic.h), -(-w * sx // pic.w)))[:h * sy, :w * sx]; m = D >= 0; R = lin[np.maximum(D, 0)] * m[..., None]
    n = m.reshape(h, sy, w, sx).sum((1, 3)); return R.reshape(h, sy, w, sx, 3).sum((1, 3)) / np.maximum(n, 1)[..., None], n * 2 >= sx * sy
def kmeans(X, k, W=None, it=30, seed=0):
    r = np.random.default_rng(seed); best = None
    for t in range(6):
        c = X[r.choice(len(X), k, replace=len(X) < k)]
        for _ in range(it):
            a = ((X[:, None] - c[None]) ** 2).sum(2).argmin(1); n = np.array([X[a == j].mean(0) if (a == j).any() else X[r.integers(len(X))] for j in range(k)])
            if np.allclose(n, c): break
            c = n
        e = ((X[:, None] - c[None]) ** 2).sum(2); s = e.min(1).sum()
        if best is None or s < best[0]: best = s, c, e.argmin(1)
    return best[1], best[2]
def quantise(lin, mask=None, gain=1.0, contrast=1.0):
    """-> values (h, w) 0..3 and the Lab colour of each value; with a mask value 0 is clear"""
    L = C.lab(lin); X = L.reshape(-1, 3).copy(); mean = X[:, 0].mean(); X[:, 0] = mean + (X[:, 0] - mean) * contrast; L0 = X[:, 0].copy(); q = np.hypot(X[:, 1], X[:, 2]) / np.maximum(L0, .12); X[:, 0] = np.where(L0 > 0, .10 * np.clip(1.4 - 2 * q, 0, 1) + 1.05 * L0, 0) * gain; Y = X * [1, 1.6, 1.6]
    if mask is not None and not mask.all():
        ok = mask.reshape(-1); c, a = kmeans(Y[ok], 3); o = np.zeros(len(X), int); s = np.argsort(c[:, 0]); r = np.empty(3, int); r[s] = [1, 2, 3]; o[ok] = r[a]; c = np.vstack([[0, 0, 0], c[s]])
    else:
        k = min(4, len(np.unique(Y.round(5), axis=0))); c, a = kmeans(Y, k); s = np.argsort(c[:, 0]); r = np.empty(k, int); r[s] = range(k); o = r[a]; c = np.vstack([c[s]] + [c[s][-1:]] * (4 - k))
    return o.reshape(lin.shape[:2]).astype(np.uint8), c / [1, 1.6, 1.6]
