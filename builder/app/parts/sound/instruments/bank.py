# SPDX-License-Identifier: GPL-2.0-or-later
"""Original instruments.  One definition drives every design; each design only sees the timbre fields it can play."""
import numpy as np
from dataclasses import dataclass, field
# ---- waveforms: harmonic amplitudes (index = harmonic - 1) with optional phase rule
def harm(*a, ph="sine"):
    return np.array(a, float), ph
def saw(n, roll=1.0): return np.array([1 / k ** roll for k in range(1, n + 1)])
def pulse(n, w, roll=1.0): return np.array([np.sin(np.pi * k * w) / k ** roll for k in range(1, n + 1)])
WAVES = {
 "sine": harm(1), "tri": harm(1, 0, -1/9, 0, 1/25, 0, -1/49),
 "lead": harm(1, .72, .55, .42, .38, .22, .16, .12, .08, .05), "leadhot": harm(1, .85, .8, .62, .55, .45, .34, .28, .22, .18, .14, .1),
 "soft": harm(1, .32, .16, .06, .03), "brass": harm(1, .95, .8, .7, .5, .42, .3, .22, .15, .1), "brassmid": harm(1, .75, .5, .32, .2, .1, .05),
 "bass1": harm(1, .9, .75, .55, .45, .32, .25, .18, .12, .1), "bass2": harm(1, .7, .42, .22, .12, .05), "bass3": harm(1, .42, .14, .04),
 "stab": harm(1, .15, .62, .05, .3, 0, .2, 0, .1), "stab2": harm(1, .1, .3, 0, .06),
 "strings": (saw(12, 1.15), "schroeder"), "warm": (saw(6, 1.5), "schroeder"), "organ2": harm(1, .5, .12, .3, 0, .08, 0, .1), "organ": harm(1, .8, .62, .4, 0, .3, 0, .28),
 "pluck1": (pulse(14, .18, 1.0), "sine"), "pluck2": harm(1, .5, .28, .1, .05), "bell1": harm(.55, 0, 0, .75, 0, 0, .5, 0, 0, 0, .4, 0, .3), "bell2": harm(1, 0, 0, .42, 0, 0, .12),
 "metal": harm(.3, 0, .4, 0, 0, .8, .2, 0, .7, 0, 0, .5, 0, .6), "grit": (pulse(15, .31, .6), "schroeder"), "reed": harm(.6, .1, 1, .1, .7, .05, .45, 0, .3, 0, .15),
}
def make_wave(name, n=32, bits=8):
    if name[0] == "v" and (name == "vsaw" or name[1:].isdigit()):                            # the VRC6's own shapes, as a waveform table
        i = np.arange(n); y = (np.floor(i * 7 / n) / 3 - 1) if name == "vsaw" else np.where(i < (int(name[1:]) + 1) * n // 16, 1., -1.)
        return np.round(y * (2 ** (bits - 1) - 1)).astype(np.int64) << (8 - bits)
    a, rule = WAVES[name]; x = np.arange(n) / n; K = min(len(a), n // 2 - 1); y = np.zeros(n)
    for k in range(1, K + 1):
        y += a[k-1] * np.sin(2 * np.pi * (k * x + (k * (k - 1) / (2 * K) if rule == "schroeder" else 0)))
    y -= y.mean(); q = 2 ** (bits - 1) - 1; return np.round(y / np.abs(y).max() * q).astype(np.int64) << (8 - bits)

@dataclass
class Inst:
    a: float = .004; d: float = .3; s: float = .6; r: float = .06      # attack s, decay half-life s, sustain level, release half-life s
    vib: tuple = (.25, 0, 5.6)                                           # delay s, depth cents, rate Hz
    trem: float = 0; bend: tuple = ()                                    # bend: (time s, cents) breakpoints
    duty: list = field(default_factory=lambda: [(0, 2)])                 # APU duty steps (time, value)
    vrc: list = field(default_factory=lambda: [(0, 7)])                  # VRC6 duty steps
    psg: list = field(default_factory=lambda: [(0, 0, 32)])              # (time, oscillator, width)
    wt: list = field(default_factory=lambda: [(0, "lead")])              # (time, waveform); the advanced design blends between steps
    fm: tuple = (); gain: float = 1.0                                    # fm: (ratio, depth 0-1, decay half-life, sustain depth, carrier wave, modulator wave)
B = {
 "lead":    Inst(.004, .22, .72, .07, (.2, 16, 5.8), duty=[(0, 2), (.035, 1)], vrc=[(0, 7), (.035, 4)], psg=[(0, 0, 32), (.035, 0, 20)], wt=[(0, "leadhot"), (.05, "lead")]),
 "lead2":   Inst(.006, .22, .66, .07, (.22, 14, 5.6), duty=[(0, 1)], vrc=[(0, 3)], psg=[(0, 0, 16)], wt=[(0, "lead"), (.06, "soft")]),
 "bass":    Inst(.002, .16, .55, .03, bend=((0, 60), (.012, 0)), duty=[(0, 2)], vrc=[(0, 7)], psg=[(0, 1, 0)], wt=[(0, "bass1"), (.045, "bass2"), (.16, "bass3")]),
 "stab":    Inst(.002, .07, .18, .05, duty=[(0, 1), (.03, 2)], vrc=[(0, 3), (.03, 6)], psg=[(0, 0, 14), (.03, 0, 28)], wt=[(0, "stab"), (.05, "stab2")]),
 "strings": Inst(.09, .8, .85, .16, (.15, 9, 5.1), duty=[(0, 2)], vrc=[(0, 6)], psg=[(0, 1, 0)], wt=[(0, "warm"), (.12, "strings")]),
 "pluck":   Inst(.001, .055, .12, .05, duty=[(0, 0), (.03, 1)], vrc=[(0, 1), (.03, 3)], psg=[(0, 0, 8), (.03, 0, 16)], wt=[(0, "pluck1"), (.035, "pluck2")]),
 "flute":   Inst(.05, .7, .82, .14, (.28, 13, 5.0), duty=[(0, 2)], vrc=[(0, 7)], psg=[(0, 2, 0)], wt=[(0, "soft")], gain=1.05),
 "solo":    Inst(.03, .6, .85, .12, (.35, 22, 5.4), duty=[(0, 2), (.12, 1), (.5, 2)], vrc=[(0, 7), (.12, 5)], psg=[(0, 0, 32), (.06, 0, 26), (.12, 0, 22), (.3, 0, 26)], wt=[(0, "soft"), (.08, "reed"), (.4, "lead")]),
 "cello":   Inst(.08, .9, .8, .15, (.3, 10, 4.8), duty=[(0, 1)], vrc=[(0, 4)], psg=[(0, 4, 0)], wt=[(0, "warm"), (.15, "strings")]),
 "vpad":    Inst(.16, 1.2, .8, .3, (.4, 6, 4.2), duty=[(0, 2)], vrc=[(0, 7)], psg=[(0, 2, 0)], wt=[(0, "warm"), (.3, "organ2"), (.9, "warm")]),
 "harp":    Inst(.002, .16, .05, .16, duty=[(0, 1), (.04, 2)], vrc=[(0, 3), (.04, 7)], psg=[(0, 0, 16), (.03, 2, 0)], wt=[(0, "pluck1"), (.04, "pluck2"), (.16, "soft")], gain=1.15),
 "vbass":   Inst(.012, .5, .6, .12, duty=[(0, 2)], vrc=[(0, 7)], psg=[(0, 6, 0), (.08, 2, 0)], wt=[(0, "bass2"), (.12, "bass3")]),
 "bell":    Inst(.001, .34, .02, .34, duty=[(0, 1), (.05, 2)], vrc=[(0, 2), (.05, 7)], psg=[(0, 0, 10), (.03, 3, 0)], wt=[(0, "bell1"), (.07, "bell2"), (.45, "sine")], fm=(3.5, .55, .22, .04, "sine", "sine")),
 "hotlead": Inst(.002, .2, .75, .05, (.16, 20, 6.2), duty=[(0, 0), (.03, 1)], vrc=[(0, 2), (.03, 4)], psg=[(0, 0, 10), (.035, 1, 0)], wt=[(0, "grit"), (.05, "leadhot")], fm=(1, .30, .3, .16, "sine", "sine")),
 "metalbell": Inst(.001, .2, .05, .2, duty=[(0, 0)], vrc=[(0, 0)], psg=[(0, 0, 6)], wt=[(0, "metal"), (.08, "bell1")], fm=(2.76, .9, .12, .2, "sine", "sine")),
 "brass":   Inst(.012, .16, .6, .05, (.3, 8, 5), duty=[(0, 1), (.05, 2)], vrc=[(0, 4), (.05, 7)], psg=[(0, 1, 0)], wt=[(0, "brassmid"), (.03, "brass"), (.12, "brassmid")]),
 "abass":   Inst(.001, .09, .5, .02, bend=((0, 200), (.015, 0)), duty=[(0, 2)], vrc=[(0, 7)], psg=[(0, 6, 0)], wt=[(0, "grit"), (.03, "bass1"), (.1, "bass2")], fm=(1, .55, .05, .2, "sine", "sine")),
 "solobass": Inst(.004, .5, .7, .1, (.4, 14, 5), duty=[(0, 2)], vrc=[(0, 7)], psg=[(0, 1, 0)], wt=[(0, "bass1"), (.08, "bass2"), (.3, "bass3")]),
 "zap":     Inst(.001, .04, .1, .03, bend=((0, 90), (.02, 0)), duty=[(0, 0)], vrc=[(0, 1)], psg=[(0, 0, 8)], wt=[(0, "metal"), (.025, "pluck2")]),
 # percussion on spare cartridge voices
 "nsnare":  Inst(.001, .035, .02, .02, duty=[(0, 0)], psg=[(0, 5, 0)], wt=[(0, "noise")]),
 "nhat":    Inst(.001, .012, .0, .01, psg=[(0, 5, 0)], wt=[(0, "noise")]),
 "xtom":    Inst(.001, .06, .0, .03, bend=((0, 1500), (.02, 600), (.06, 100), (.12, 0)), psg=[(0, 2, 0)], wt=[(0, "sine")]),
}
