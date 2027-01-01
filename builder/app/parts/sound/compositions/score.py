# SPDX-License-Identifier: GPL-2.0-or-later
"""Small score language: every design plays the same Song; only channel plans and instruments differ."""
import re
from dataclasses import dataclass, field, replace
STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
QUAL = {"": (0,4,7), "m": (0,3,7), "maj7": (0,4,7,11), "m7": (0,3,7,10), "7": (0,4,7,10), "sus": (0,5,7), "sus2": (0,2,7), "dim": (0,3,6), "aug": (0,4,8),
        "add9": (0,4,7,14), "madd9": (0,3,7,14), "m6": (0,3,7,9), "5": (0,7,12), "mmaj7": (0,3,7,11), "maj7#11": (0,4,6,11)}
def pitch(s):
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", s); return STEP[m[1].upper()] + (m[2] == "#") - (m[2] == "b") + 12 * (int(m[3]) + 1)
def chord(s):
    m = re.fullmatch(r"([A-G][#b]?)([^/]*)(?:/([A-G][#b]?))?", s); pc = lambda x: (STEP[x[0]] + x.count("#") - x.count("b")) % 12
    return pc(m[1]), QUAL[m[2]], pc(m[3]) if m[3] else pc(m[1])

@dataclass
class Note:
    t: float; d: float; p: object; v: float = 1.0; inst: str = ""; slide: float = 0; vib: float = 1.0; legato: bool = False
    # t and d in sixteenths; p is a MIDI number or a tuple (chord); slide: semitones from which the note glides in
@dataclass
class Song:
    name: str; title: str; bar: int; groove: list; chords: list = field(default_factory=list); parts: dict = field(default_factory=dict); sections: list = field(default_factory=list); tail: int = 0; cut: int = 0       # cut: length in pictures, for footage
    @property
    def bars(self): return len(self.chords)
    def add(self, role, notes): self.parts.setdefault(role, []).extend(notes)
    def echo(self, delay, v=1.0):
        self.add("echo", [replace(n, t=n.t + delay, v=n.v * v) for n in self.parts["lead"] if n.t + delay < self.bars * self.bar])
    def frame(self, t):
        """Picture number at which sixteenth t starts."""
        g = self.groove; L = sum(g); i = int(t // 1); fr = t - i; q, r = divmod(i, len(g)); return round(q * L + sum(g[:r]) + fr * g[r])
    @property
    def frames(self): return self.cut or self.frame(self.bars * self.bar + self.tail)
    def excerpt(self, bar, n):
        """n bars from bar on, as a song of its own."""
        a, b = bar * self.bar, (bar + n) * self.bar; return replace(self, chords=self.chords[bar:bar+n], sections=[(self.name, 0)], tail=0, parts={k: [replace(x, t=x.t - a, d=min(x.d, b - x.t)) for x in v if a <= x.t < b] for k, v in self.parts.items()})

def line(text, t0=0.0, v=1.0, tr=0, inst="", gate=1.0):
    """'F#5/3 r/2 ~A5/4!': note/length in sixteenths; ~ glides from the note before, ! accent, ? soft, ' staccato."""
    out = []; t = t0; prev = None
    for tok in text.replace("|", " ").split():
        m = re.fullmatch(r"(~?)(r|[A-Ga-g][#b]?-?\d)/([\d.]+)([!?']*)", tok)
        if not m: raise ValueError(tok)
        d = float(m[3])
        if m[2] != "r":
            p = pitch(m[2]) + tr; a = v * (1.18 if "!" in m[4] else .72 if "?" in m[4] else 1)
            out.append(Note(t, d * (.45 if "'" in m[4] else gate), p, a, inst, slide=(prev - p) if m[1] and prev else 0, legato=bool(m[1]))); prev = p
        t += d
    return out, t - t0
def check(text, bar):
    """Every |-separated bar must be full."""
    for i, b in enumerate(text.split("|")):
        n = sum(float(x.split("/")[1].rstrip("!?'")) for x in b.split())
        if abs(n - bar) > 1e-6: raise ValueError(f"bar {i+1}: {n} of {bar}: {b}")
    return text
def voicing(ch, lo, n=3, prev=None):
    """n chord notes from lo upwards, the inversion closest to prev."""
    root, q, _ = chord(ch); pcs = [(root + x) % 12 for x in q]
    if len(pcs) > n: pcs = [pcs[1], pcs[3], pcs[2]][:n] if n == 3 else pcs[:n]       # drop the root: the bass has it
    best = None
    for s in range(lo, lo + 12):
        if s % 12 not in pcs: continue
        v = [s]; x = s + 1
        while len(v) < n:
            if x % 12 in pcs and x % 12 not in [y % 12 for y in v]: v.append(x)
            x += 1
        c = sum(abs(a - b) for a, b in zip(v, prev)) if prev else abs(s - lo - 4)
        if best is None or c < best[0]: best = (c, v)
    return tuple(best[1])
def below(lead, ch, scale):
    """Harmony note under a lead note: diatonic third, or the next chord tone when that clashes."""
    root, q, _ = chord(ch); pcs = {(root + x) % 12 for x in q}; p = lead - 3
    while p % 12 not in scale: p -= 1
    if lead % 12 in pcs and p % 12 not in pcs:
        p = lead - 3
        while p % 12 not in pcs: p -= 1
    if p % 12 not in pcs and {(p - 1) % 12, (p + 1) % 12} & pcs:                             # no semitone rubs against the chord
        while p % 12 not in pcs: p -= 1
    return p
