# SPDX-License-Identifier: GPL-2.0-or-later
"""Fewer loudness events, the same sound.  A volume pedal in a MIDI file becomes a loudness event every few pictures, and each of them costs the processor; but the circuit has 64 levels, and many events do not change the level that arrives there.
thin(bank): for every note the events are chosen anew: as few as possible, so that the level written to the circuit is the same in every picture of the note and of its release.  Works on Bank.songs before Bank.finish."""
import numpy as np
def envelope(rows, I, L, R, a):
    """cur - att of a note in every picture (L pictures held, R after it), and whether a loudness event still counts there."""
    row = I["mstart"]; cur = rows[row][1]; cnt = rows[row][0] or 256; far = lambda u: I["ibase"] + a[u] + cur >= 128; rem = 0 if far(0) else rows[row][6]; S = [0]; E = np.zeros(L, int); C = np.zeros(L, bool); rel = None
    for u in range(L):
        if u:
            cnt -= 1
            if not cnt:
                if rel is not None: rel += 1; cnt = I["rfrm"] or 256
                elif rem: rem -= 1; cnt = rows[row][0] or 256; cur += rows[row][5]
                elif rows[row][4]: row = rows[row][4]; cnt = rows[row][0] or 256; cur = rows[row][1]; rem = 0 if far(u) else rows[row][6]; S.append(u)        # (far below hearing the driver leaves out the small steps)
                else: rel = 1; cnt = I["rfrm"] or 256
        E[u] = cur + (rel or 0) * I["rstep"]; C[u] = rel is None and rows[row][4] != 0
    n = rel or 0; r = np.zeros(R, int); cnt = 1
    for u in range(R):
        cnt -= 1
        if not cnt: n += 1; cnt = I["rfrm"] or 256
        r[u] = cur + n * I["rstep"]
    return E, C, r, S
def thin(b, exp6):
    lev = np.array([int(x) for x in exp6][:256]); lev = np.r_[lev, np.zeros(600, int)]; rows = b.pages[0]; before = after = 0
    for s in b.songs:
        for v in range(b.nw):
            ev = s["voices"][v]; out = []; i = 0
            while i < len(ev):
                if ev[i][0] != "n": out.append(ev[i]); i += 1; continue
                j = i + 1
                while j < len(ev) and ev[j][0] in "hla": j += 1
                k = j; R = 0
                while k < len(ev) and ev[k][0] in "rh" and R < 4000: R += ev[k][-1]; k += 1
                note = ev[i:j]; n = sum(e[0] == "a" for e in note); before += n
                if not n: out += note; i = j; continue
                I = b.ins[note[0][2]]; L = sum(e[-1] for e in note); R = 0 if k > j and ev[j][0] != "r" else R; base = I["ibase"]
                a = np.zeros(L, int); t = 0; c = note[0][3]; first = {}
                for e in note:
                    if e[0] == "a": c = e[1]
                    a[t:t + e[-1]] = c
                    if e[0] in "nl": first[t] = e
                    t += e[-1]
                E, C, rel, S = envelope(rows, I, L, R, a); end = np.nonzero(C)[0]; end = int(end[-1]) + 1 if len(end) else 0                          # after this picture loudness events do nothing: the last one counts for the rest
                cand = np.arange(128); g = lambda x: np.where(base + cand + x < 256, lev[np.minimum(base + cand + x, 800)], 0); f = np.array([g(E[u]) == lev[min(base + a[u] + E[u], 800)] for u in range(end)]).reshape(end, 128)
                for u in S:
                    if u < end: f[u] &= (base + cand + E[u] >= 128) == (base + a[u] + E[u] >= 128)
                if end < 2: out += note; after += n; i = j; continue
                fin = a[end - 1]; tail = np.ones(128, bool)
                for x in np.unique(np.r_[E[end:], rel]): tail &= g(x) == lev[min(base + fin + x, 800)]
                tail &= (cand + base + (rel[:1].max(initial=0)) >= 96) == (fin + base + rel[:1].max(initial=0) >= 96); f[end - 1] &= tail
                f[0] &= True; new = {}; u = 0
                while u < end:
                    ok = f[u].copy(); w = u + 1
                    while w < end and (ok & f[w]).any(): ok &= f[w]; w += 1
                    q = np.nonzero(ok)[0]; new[u] = int(q[np.argmin(np.abs(q - int(a[u])))]); u = w
                marks = sorted(set(first) | set(new)); e0 = first[0]; res = []
                for x, y in zip(marks, marks[1:] + [L]):
                    e = (("n", e0[1], e0[2], new[0]) if x == 0 else ("l", first[x][1]) if x in first else ("a", new[x])); d = y - x
                    if x in first and x in new and x and new[x] != cura: res.append(e + (1,)); d -= 1; e = ("a", new[x])                 # pitch first, loudness one picture later
                    if x in new: cura = new[x]
                    if d > 0: res.append(e + (min(d, 250),)); res += [("h", min(250, d - z)) for z in range(250, d, 250)]
                after += sum(e[0] == "a" for e in res)
                if sum(e[0] == "a" for e in res) >= n: res = note
                assert sum(e[-1] for e in res) == L; out += res; i = j
            s["voices"][v] = out
    return before, after
