# SPDX-License-Identifier: GPL-2.0-or-later
"""Drum kit: noise-channel patterns (period index, volume per picture) and 1-bit DPCM samples made by calculation."""
import numpy as np
NOISE = {  # kind: [(period, volume), ...]
 "kick":  [(8, 9), (12, 5)], "snare": [(4, 15), (5, 12), (6, 9), (6, 6), (6, 4), (6, 3), (6, 2), (6, 1)], "hat": [(1, 7), (0, 4), (0, 1)],
 "open":  [(1, 9), (1, 7), (0, 5), (0, 4), (0, 3), (0, 2), (0, 2), (0, 1), (0, 1)],
 "crash": [(3, 13), (2, 12), (2, 11), (1, 10)] + [(1, round(10 * .955 ** i)) for i in range(48)],
 "tom1": [(9, 4)], "tom2": [(10, 4)], "tom3": [(11, 4)], "tick": [(2, 3), (0, 1)], "thud": [(12, 4), (13, 3), (14, 2), (14, 1)], "drip": [(2, 3), (1, 2), (1, 1)], "gong": [(13, 5), (12, 5)] + [(12, max(1, round(5 * .96 ** i))) for i in range(40)],
 "metal": [(13, 8), (12, 5), (12, 3), (12, 2), (12, 1)]}
DMC = {"kick": (0, 15), "snare": (1, 15), "tom1": (2, 15), "tom2": (2, 14), "tom3": (2, 13), "thud": (0, 13), "gong": (2, 11)}       # sample number, rate
def _encode(x, mid=40):
    lv = mid; bits = []
    for v in x:
        up = v + mid > lv; bits.append(up); lv = min(126, lv + 2) if up else max(0, lv - 2)
    while abs(lv - mid) > 1: up = lv < mid; bits.append(up); lv += 2 if up else -2
    while len(bits) % 128 != 8: bits.append(len(bits) % 2)                                       # hardware lengths are 16n + 1 bytes
    return np.array(bits, np.int64)
def samples():
    fs = 1789772.727 / 54; rng = np.random.default_rng(7); t = np.arange(int(.13 * fs)) / fs
    kick = 44 * np.exp(-t / .055) * np.sin(2 * np.pi * (52 * t + 150 * .022 * (1 - np.exp(-t / .022)))) + 14 * np.exp(-t / .003) * rng.uniform(-1, 1, len(t))
    t2 = t[:int(.12 * fs)]; n = np.convolve(rng.normal(0, 1, len(t2)), [.35, .35, .3], "same")
    snare = 42 * np.exp(-t2 / .035) * n + 24 * np.exp(-t2 / .03) * np.sin(2 * np.pi * (185 * t2 + 90 * .012 * (1 - np.exp(-t2 / .012))))
    tom = 36 * np.exp(-t / .06) * np.sin(2 * np.pi * (120 * t + 90 * .03 * (1 - np.exp(-t / .03)))) + 8 * np.exp(-t / .004) * rng.uniform(-1, 1, len(t))
    s = [_encode(x) for x in (kick, snare, tom)]
    return np.concatenate(s), np.cumsum([0] + [len(x) for x in s]).astype(np.int64)

NOISE["brush"] = [(4, 15), (5, 11), (6, 7), (6, 4), (6, 2), (6, 1)]                                   # a soft snare: only the noise, because a one-bit sample has no loudness

# Drum kits fitted to recordings by a2/library/kits.py: names like "power:36".  ROLE says which drum of the first kit they behave like when two meet on the noise channel.
import json, os, pathlib
ROLE = {}; BODY = {}; KITS = {}
def add_kits(path=pathlib.Path(__file__).resolve().parents[1] / "a4/library/free/kits.json" if os.environ.get("N8SOUNDS") == "free" else pathlib.Path(__file__).with_name("kits.json")):
    if not path.exists(): return
    J = json.loads(path.read_text()); KITS.update(J["kits"])
    for k, d in J["drums"].items():
        NOISE[k] = [tuple(x) for x in d["noise"]]; ROLE[k] = d["role"]
        if d.get("sample"): DMC[k] = tuple(d["sample"])
        if d.get("body"): BODY[k] = d["body"]
add_kits()
