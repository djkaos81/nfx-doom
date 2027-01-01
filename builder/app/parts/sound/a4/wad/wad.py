# SPDX-License-Identifier: GPL-2.0-or-later
"""Reads sounds and music from a WAD file that the user supplies.  wad.py FILE.WAD: list of its sounds and pieces."""
import struct, sys
def lumps(path):
    d = open(path, "rb").read(); k, n, o = struct.unpack_from("<4sii", d); assert k in (b"IWAD", b"PWAD"), "not a WAD file"; r = {}
    for i in range(n): p, s, t = struct.unpack_from("<ii8s", d, o + 16 * i); r[t.rstrip(b"\0").decode("ascii", "replace").upper()] = d[p:p + s] if 0 <= p <= len(d) and p + s <= len(d) else b""
    return r
def sound(l):
    """DS lump: 8-bit samples, 16 pad bytes at both ends -> rate, samples -1 to 1"""
    import numpy as np; f, rate, n = struct.unpack_from("<HHI", l); assert f == 3, "not a sampled sound"; x = np.frombuffer(l, np.uint8, min(n, len(l) - 8), 8).astype(float) / 128 - 1; return rate, x[16:-16] if len(x) > 64 else x
def mus(l):
    """MUS lump -> list of (tick of 1/140 s, channel, kind, a, b)"""
    assert l[:4] == b"MUS\x1a", "not a MUS piece"; n, p, ch, sec, ni = struct.unpack_from("<HHHHH", l, 4); e = p + n; t = 0; r = []; vel = [100] * 16
    while p < e:
        c = l[p]; p += 1; k = c >> 4 & 7; h = c & 15
        if k == 0: r.append((t, h, "off", l[p] & 127, 0)); p += 1
        elif k == 1:
            a = l[p]; p += 1
            if a & 128: vel[h] = l[p] & 127; p += 1
            r.append((t, h, "on", a & 127, vel[h]))
        elif k == 2: r.append((t, h, "bend", l[p], 0)); p += 1
        elif k == 3: r.append((t, h, "sys", l[p] & 127, 0)); p += 1
        elif k == 4: r.append((t, h, "ctl", l[p] & 127, l[p + 1] & 127)); p += 2
        elif k == 6: r.append((t, h, "end", 0, 0)); break
        if c & 128:
            d = 0
            while True:
                x = l[p]; p += 1; d = d << 7 | x & 127
                if not x & 128: break
            t += d
    return r
if __name__ == "__main__":
    for k, l in lumps(sys.argv[1]).items():
        if k.startswith("DS") and len(l) > 8: r, x = sound(l); print(f"{k:9s} {r:6d} Hz {len(x) / r:6.2f} s")
        elif k.startswith("D_"): print(f"{k:9s}", "music" if l[:4] == b"MUS\x1a" else l[:4], f"{len(l)} bytes", f"{mus(l)[-1][0] / 140:.1f} s" if l[:4] == b"MUS\x1a" else "")
