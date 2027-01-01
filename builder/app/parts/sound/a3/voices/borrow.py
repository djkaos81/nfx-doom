# SPDX-License-Identifier: GPL-2.0-or-later
"""Effects as lists for a2/driver/borrow.s, which plays them on voices that the music leaves silent.
compile_with(songs, effects, music_voices=16, ...) -> n8c.Bank; effects = {name: (song of one or two voices, importance)}"""
import sys, os, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "a2/lib")]
import numpy as np, n8c; from build import by, WREG, WAVES
def voices(song, name):
    """[(waveform or None for noise, [(volume, pitch) of every picture])]: what the driver plays when the effect has the engine for itself."""
    if "lists" in song: return song["lists"]                                                        # already measured picture by picture (a4/wad/fxfit.py)
    b = n8c.compile_songs([dict(song, loop=None, bars=[0], fitted=True)], tag=f"fxs_{name}_{os.getpid()}"); b.run(0); mem = np.zeros(512, int); out = {}
    for u, l in enumerate(b.info[0]["per"]):
        for a, v in np.asarray(l).reshape(-1, 2):
            if WAVES <= a < WAVES + 512: mem[a - WAVES] = v
        for v in range(16):
            q = mem[384 + 8 * v:392 + 8 * v]; k = q[5] & 15; w = None if k == 15 else tuple(int(x) - 256 * (x > 127) for x in mem[32 * k:32 * k + 32]); out.setdefault(v, []).append((int(q[6] & 63), int(q[0] + 256 * q[1]), w))
    r = []
    for v, l in out.items():
        on = [i for i, x in enumerate(l) if x[0]]
        if not on: continue
        l = l[:on[-1] + 1]; W = {x[2] for x in l if x[0]}; assert len(W) == 1, f"{name}: a voice with several waveforms"; r.append((W.pop(), [(x[0], x[1]) for x in l]))
    assert 1 <= len(r) <= 2, f"{name}: {len(r)} voices"; return r
def tables(effects, slots=12):
    """(labels, text, waveforms that must stay in the last slots, bytes)"""
    V = {k: voices(s, k) for k, (s, _) in effects.items()}; W = sorted({w for l in V.values() for w, _ in l if w}); first = slots - len(W); names = "bs_prio bs_l0 bs_h0 bs_l1 bs_h1".split(); t = []; size = 0; lab = [[], [], [], []]
    for i, l in enumerate(V.values()):
        for j in range(2):
            if j >= len(l): lab[2 * j].append("0"); lab[2 * j + 1].append("0"); continue
            w, p = l[j]; o = [15 if w is None else first + W.index(w)]; last = None
            for vol, inc in p: o += [vol | 64] if inc == last else [vol, inc & 255, inc >> 8]; last = inc
            o.append(128); size += len(o); lab[2 * j].append(f"<bs{i}_{j}"); lab[2 * j + 1].append(f">bs{i}_{j}"); t.append(f"bs{i}_{j}:\n{by(o)}")
    return names, f"bs_prio: .byte {','.join(str(p) for _, p in effects.values())}\n" + "".join(f"{n}: .byte {','.join(x)}\n" for n, x in zip(names[1:], lab)) + "".join(t), [list(w) for w in W], size + 5 * len(V)
def compile_with(songs, effects, music_voices=16, slots=12, cfg=None, **kw):
    names, txt, W, size = tables(effects, slots); b = n8c.compile_songs(songs, music_voices=music_voices, slots=slots, stay=W, cfg=dict(cfg or {}, BORROW=len(effects), _borrow=(names, txt)), **kw); b.sounds = list(effects); b.sound_bytes = size; return b
