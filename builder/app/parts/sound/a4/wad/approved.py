# SPDX-License-Identifier: GPL-2.0-or-later
"""The production sets of a WAD's music: one set for every piece, all with the same small driver (a2/driver/solo.s), the effects stored once in a bank of their own.
approved.py ARRANGEMENTS EFFECTS.pkl OUTDIR [--voices N] [--keep NAME=N,...] [PIECE ...]
ARRANGEMENTS/PIECE.json: a finished arrangement in the common song format (made from the user's own WAD, private).  EFFECTS.pkl: what doom.effects returns.
Written: fixed.bin, voices.bin, effects.bin once, PIECE/music.bin and PIECE/page.bin, ADDRESSES.txt, MANIFEST.json (sizes, processor, checksums).
Every set is compiled twice, first to learn how large each table must be, then with every table at the place that suits all sets.  A piece that is too large for its bank gets more music voices or is reported; nothing is left out silently."""
import sys, pathlib, json, pickle, shutil, hashlib, argparse; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / p) for p in ("a4/wad", "a3/adaptive", "a3/player", "a3/voices", "a2/lib", "renderer", "a5")]
import numpy as np, music, adaptive, borrow, quieter, n8c; from build import Player as P0; from collections import Counter; from concurrent.futures import ProcessPoolExecutor
BANKS = dict(reg=0x5F19, copy=0, music=8, voices=9, effects=17, zp=0x10, ram=0x200); ONCE = ("INTRO",)          # pieces that end
WORK = dict(MAXLOAD=8, WLATE=2, WWAVE=3, WDEC=3, MAXDEC=6)                                                     # how work is spread over the pictures: as in the version that was approved
def ready(name, S, vel=5, drum_levels=3):
    """Whole bars, and as many different strengths as the approved version has."""
    S = dict(S, title=name, tracks=[dict(t) for t in S["tracks"]]); bar = S["bars"][1] - S["bars"][0]; n = max(1, round(S["frames"] / bar)); S["frames"] = n * bar; S["bars"] = [bar * i for i in range(n)]
    for t in S["tracks"]:
        t["notes"] = [q for q in t["notes"] if q["t"] < S["frames"]]; m = music.levels(Counter(q["v"] for q in t["notes"]), drum_levels if S["instruments"][t["instrument"]].get("category") == "percussion" else vel); t["notes"] = [dict(q, v=float(m[q["v"]])) for q in t["notes"]]
    S["drums"] = [q for q in S["drums"] if q[0] < S["frames"]]
    for d in {d for _, d, _ in S["drums"]}: m = music.levels(Counter(v for _, e, v in S["drums"] if e == d), drum_levels); S["drums"] = [(t, e, float(m[v]) if e == d else v) for t, e, v in S["drums"]]
    S.pop("entries", None); S["loop"] = None if name in ONCE else 0; return S
class Player(P0):
    """The set as a game uses it: music_play, then one music_tick a picture, music_fx by name."""
    def __init__(s, b): super().__init__(b.dir, b.seg, 0); s.b = b; s.cy = []; s.per = []; s.start, l = s.cpu.call(s.L["music_play"], 0); s.first = [l]
    def fx(s, name): s.first.append(s.cpu.call(s.L["music_fx"], s.b.sounds.index(name))[1])
    def tick(s): c, l = s.cpu.call(s.L["music_tick"]); s.cy.append(c + 6); s.per.append(np.concatenate([*s.first, l])); s.first = []
def _thin(b): return quieter.thin(b, n8c.fixed_tables()[0]["exp6"])
DRUMS = None                                                                                                  # measured loudness of the drums (--drums FILE), else it is measured here (minutes)
SINGLE = ()                                                                                                   # pieces whose instruments of two locked voices play with one, as in the version that was approved (--single)
SHORT = ()                                                                                                    # pieces whose fading notes make room for the next note of the same part, as in the version that was approved (--short)
KIT = None                                                                                                    # with --kit: (bank text, samples) of a5/drums/kitlib.py; its data lie in the bank of the voices
def drums(J, lanes=3, few={}, thin=(), chip=()):
    """the drums of the games' kit in place of today's; one kit for all pieces -> [(piece, song)], what the kit takes"""
    global KIT; sys.path.insert(0, str(R / "a5/drums")); import kitlib; J = [(k, ready(k, S)) for k, S in J]; cut = lambda S: dict(S, frames=min(S["frames"], 3000), tracks=[dict(t, notes=[n for n in t["notes"] if n["t"] < 3000]) for t in S["tracks"]], drums=[d for d in S["drums"] if d[0] < 3000]); h = {k: cut(S) for k, S in J if kitlib.hits(S)}; h = {k: S if {q for _, q, _ in kitlib.hits(S)} == {q for _, q, _ in kitlib.hits(dict(J)[k])} else dict(J)[k] for k, S in h.items()}; K = kitlib.make(h, known=DRUMS); x, s, info = kitlib.data(K); KIT = x, s; return [(k, dict(kitlib.put(S, K, K["per"].get(k, {}), lanes=few.get(k, lanes), thin=k in thin, chip=k in chip, home=True), done=1)) for k, S in J], dict(info, gain=K["gain"], bits=K["bits"], per=K["per"])
def compiled(name, S, fx, r, voices, tag):
    if KIT is None: return borrow.compile_with([ready(name, S)], fx, music_voices=voices, tag=tag + name, cfg=dict(ONE_LAYOUT=0xC000, SOLO=1, BANKED=dict(BANKS), _together=r, _thin=_thin, **WORK))
    if name in SINGLE: S = dict(S, instruments={k: n8c.unlock(I) for k, I in S["instruments"].items()})
    names, txt, _, size = borrow.tables(fx, 12); b = n8c.compile_songs([S], music_voices=voices, slots=8, ring=int(name not in SHORT), _single=1, _share=int(name in SINGLE), tag=tag + name, cfg=dict(ONE_LAYOUT=0xC000, SOLO=1, BANKED=dict(BANKS, kit=BANKS["voices"]), _together=r, _thin=_thin, BORROW=len(fx), _borrow=(names, txt), KIT=1, KSIN=8, KTAB=11, _kit=KIT, **WORK)); b.sounds = list(fx); b.sound_bytes = size; return b
def one(a):
    name, S, fx, room, voices, tag = a; r = [] if room is None else room
    try: b = compiled(name, S, fx, r, voices, tag); return b, r[-1] if room is None else None, ""
    except Exception as e: import traceback, os; os.environ.get("TB") and traceback.print_exc(); return None, None, f"{name}: {type(e).__name__} {str(e)[:160]}"
def timed(a):
    import time; t = time.time(); r = one(a); b = r[0]; print(f"   {a[0]} {a[4]} voices, {time.time() - t:.0f} s", r[2] or dict(left_out=b.info[0]["rep"]["notes_dropped"], doubling=b.info[0]["rep"]["layer_notes_dropped"], music=b.seg["MUSIC"], page=b.seg["PAGE"]), flush=True); return r
def trial(J, fx, voices, tag):
    with ProcessPoolExecutor(4) as ex: return list(ex.map(timed, [(k, S, fx, None, voices.get(k, 12), tag) for k, S in J]))
def silent():
    """EFFECTS = -: a click in place of every rebuilt effect, for sets that a5/fx/build.py gives recorded effects afterwards; so nothing of the WAD's sounds stays behind"""
    import doom; return {k: (dict(lists=[(None, [(1, 100)]), (None, [(1, 100)])]), doom.PRIO.get(k, 5)) for k in doom.ORDER}
def play(b, seconds=None):
    q = Player(b); [q.tick() for _ in range(b.info[0]["frames"])]; return q
def sets(J, fx, out, voices, tag="approved"):
    A = trial(J, fx, voices, tag); bad = [a[2] for a in A if a[2]]
    if bad: raise SystemExit("\n".join(bad))
    room = {n: max(a[1][n] for a in A) for n in A[0][1]}
    with ProcessPoolExecutor(4) as ex: B = list(ex.map(one, [(k, S, fx, room, voices.get(k, 12), tag) for k, S in J]))
    bad = [b[2] for b in B if b[2]]
    if bad: raise SystemExit("\n".join(bad))
    B = [b[0] for b in B]; D = [pathlib.Path(b.dir) for b in B]; common = ("fixed.bin", "voices.bin", "effects.bin")
    for f in common: assert all((d / f).read_bytes() == (D[0] / f).read_bytes() for d in D), f + " differs between the sets"
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True); [shutil.copy(D[0] / f, out / f) for f in (*common, "n8.s", "solo.s", "borrow.s", *(["drum.s"] if KIT else []), "song.inc", "c.cfg", "o.lbl", "o.map")]; M = {}
    with ProcessPoolExecutor(4) as ex: Q = list(ex.map(_figures, B))
    for (k, _), b, d, q in zip(J, B, D, Q): (out / k).mkdir(exist_ok=True); [shutil.copy(d / f, out / k / f) for f in ("music.bin", "page.bin", "song.s", "o.lbl")]; M[k] = q
    objects(J, D, out)
    L = {x.split()[2][1:]: x.split()[1][2:] for x in (out / "o.lbl").read_text().splitlines()}; sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()
    M = dict(common={f: dict(bytes=(out / f).stat().st_size, sha256=sha(out / f)) for f in common}, sets={k: dict(v, sha256={f: sha(out / k / f) for f in ("music.bin", "page.bin")}) for k, v in M.items()}); (out / "MANIFEST.json").write_text(json.dumps(M, indent=1))
    (out / "ADDRESSES.txt").write_text("\n".join(f"{x:12s} ${L[x]}" for x in "music_play music_tick music_fx music_stop musbank bs_prio".split()) + "\n\nEach set has one piece, number 0.  Copy page.bin to $6000, write the bank of music.bin to musbank, then call music_play with A = 0.\neffects: " + ", ".join(f"{i} {n}" for i, n in enumerate(B[0].sounds)) + "\n"); pickle.dump(B, open(out / "banks.pkl", "wb")); return B, M
HEAD = "; made by a4/wad/approved.py; private: made from the user's own WAD\n"
def objects(J, D, out):
    """The same music as assembler files for a game's own linker.  driver/: the program, its fixed tables, the effects; the addresses of the page's tables come as numbers (page.inc), because every piece has them at the same place.
    pieces/PIECE.s: segments PAGE_PIECE (runs at $6000) and MUSIC_PIECE (whole in one bank, at any address of $8000-$BFFF)."""
    import re; (out / "driver").mkdir(exist_ok=True); (out / "pieces").mkdir(exist_ok=True); part = {}
    for (k, _), d in zip(J, D):
        t = (d / "song.s").read_text(); q = re.split(r'(?m)^\.segment "(\w+)"\n', t); seg = dict(zip(q[1::2], q[2::2])); music = seg.get("MUSIC", ""); assert "musbank:\n" not in seg["DATA"] or True
        page = re.sub(r"(?m)^musbank: \.byte .*$", "musbank: .byte <.bank(start)", seg["DATA"]); assert "<.bank(start)" in page
        (out / "pieces" / f"{k}.s").write_text(HEAD + "".join(f".import {x}\n" for x in sorted(set(re.findall(r"\bdmc\d+\b", page)))) + f'.scope {k}\n.segment "PAGE_{k}"\n{page}.segment "MUSIC_{k}"\nstart:\n{music}.endscope\n'); part[k] = {n: seg.get(n, "") for n in ("FIXED", "EXTRA", "EFFECTS", "DMC", "BODY")}
    d = D[0]; f = part[J[0][0]]; assert all(p == f for p in part.values()); at = {n: a for a, n in re.findall(r"al (\w+) \.(\w+)", (d / "o.lbl").read_text())}; imp = re.search(r"(?m)^\.import (.*)$", (d / "n8.s").read_text()).group(1).split(";")[0].strip().split(", "); page = [n for n in imp if 0x6000 <= int(at[n], 16) < 0x8000]; here = [n for n in imp if n not in page]
    (out / "driver" / "page.inc").write_text("; tables in the page at $6000, the same places for every piece\n" + "".join(f"{n} = ${int(at[n], 16):04X}\n" for n in page)); dm = sorted(set(re.findall(r"(?m)^(dmc\d+):", f["DMC"]))); 
    (out / "driver" / "sound.s").write_text(HEAD + ".export " + ", ".join(here + dm) + "\n" + "".join(f'.segment "{n}"\n{re.sub(r"(?m)^.export.*$", "", x)}' for n, x in f.items() if x))
    t = (d / "n8.s").read_text().replace(".import " + ", ".join(imp), ".import " + ", ".join(here) + '\n.include "page.inc"'); (out / "driver" / "n8.s").write_text(t); [shutil.copy(d / x, out / "driver" / x) for x in ("solo.s", "borrow.s", *(["drum.s"] if KIT else []), "song.inc")]
def work(out): return 0x7E20 if "KIT = 1" in (pathlib.Path(out) / "driver/song.inc").read_text() else 0x7E40                     # where the page ends and the driver's work memory begins
def link(out, k, music=0x8000, effects=0x8000, bank=8, to=None):
    """One piece linked at other addresses -> the four files (for tests, and an example of a linker file)."""
    import subprocess; out = pathlib.Path(out).resolve(); to = pathlib.Path(to or f"/tmp/n8/link{k}"); to.mkdir(parents=True, exist_ok=True)
    (to / "l.cfg").write_text(f"""MEMORY {{ ZP: start=$10, size=$20; RAM: start=$200, size=$400; WORK: start=${work(out):X}, size=${0x8000 - work(out):X}; PAGE: start=$6000, size=${work(out) - 0x6000:X}, file="page.bin"; MUS: start=${music:X}, size=${0xC000 - music:X}, file="music.bin", bank={bank};
 VOI: start=$8000, size=$4000, file="voices.bin"; EFF: start=${effects:X}, size=${0xC000 - effects:X}, file="effects.bin"; PRG: start=$C000, size=$3F00, file="fixed.bin"; }}
SEGMENTS {{ ZEROPAGE: load=ZP, type=zp; BSS: load=RAM, type=bss; BSS2: load=WORK, type=bss; PAGE_{k}: load=PAGE, type=ro; MUSIC_{k}: load=MUS, type=ro, optional=yes; EXTRA: load=PRG, type=ro; BODY: load=VOI, type=ro; EFFECTS: load=EFF, type=ro; FIXED: load=PRG, type=ro, align=256; CODE: load=PRG, type=ro; DMC: load=PRG, type=ro, align=64, optional=yes; }}
"""); run = lambda *a: subprocess.run([str(x) for x in a], check=True, cwd=to)
    for f in ("driver/n8", "driver/sound", f"pieces/{k}"): run("ca65", "-g", "-I", out / "driver", "-o", to / (pathlib.Path(f).name + ".o"), out / (f + ".s"))
    run("ld65", "-C", "l.cfg", "-o", "o.bin", "-m", "o.map", "-Ln", "o.lbl", "n8.o", "sound.o", f"{k}.o"); return to
def _figures(b):
    q = play(b); [q.tick() for _ in range(600)]; c = np.array(q.cy[1:]) / 297.805; r = b.info[0]["rep"]; return dict(music=b.seg["MUSIC"], page=b.seg["PAGE"], seconds=round(b.info[0]["frames"] / 60.0988, 1), cpu=dict(average=round(float(c.mean()), 2), p99=round(float(np.percentile(c, 99)), 2), most=round(float(c.max()), 2), first=round(q.cy[0] / 297.805, 1), start=round(q.start / 297.805, 1)), notes=r["notes"], left_out=r["notes_dropped"], doubling_left_out=r["layer_notes_dropped"], says=r["warnings"])
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("arrangements"); a.add_argument("effects"); a.add_argument("out"); a.add_argument("pieces", nargs="*"); a.add_argument("--voices", type=int, default=12); a.add_argument("--keep", default=""); a.add_argument("--trial", action="store_true"); a.add_argument("--kit", action="store_true"); a.add_argument("--lanes", type=int, default=3); a.add_argument("--few", default=""); a.add_argument("--thin", default=""); a.add_argument("--chip", default=""); a.add_argument("--short", default=""); a.add_argument("--single", default=""); a.add_argument("--drums", default=""); a = a.parse_args(); D = pathlib.Path(a.arrangements); J = [(k, json.load(open(D / f"{k}.json"))) for k in a.pieces or sorted(f.stem for f in D.glob("*.json"))]; fx = silent() if a.effects == "-" else pickle.load(open(a.effects, "rb"))[0]; v = {k: a.voices for k, _ in J}; v.update({x.split("=")[0]: int(x.split("=")[1]) for x in a.keep.split(",") if x})
    DRUMS = json.loads(pathlib.Path(a.drums).read_text()) if a.drums else None; SHORT = tuple(a.short.split(",")); SINGLE = tuple(a.single.split(","))
    if a.kit: J, info = drums(J, a.lanes, {x.split("=")[0]: int(x.split("=")[1]) for x in a.few.split(",") if x}, a.thin.split(","), a.chip.split(",")); print("kit", {k: v for k, v in info.items() if k not in ("bits", "per")}, {k: S["kit"]["report"] for k, S in J}); pathlib.Path(a.out).mkdir(parents=True, exist_ok=True); pickle.dump(info, open(pathlib.Path(a.out) / "kit.pkl", "wb"))
    if a.trial:
        for (k, _), (b, _, e) in zip(J, trial(J, fx, v, "trial")): print(k, e or _figures(b), flush=True)
    else:
        B, M = sets(J, fx, a.out, v); print({k: v["bytes"] for k, v in M["common"].items()}); [print(k, {x: y for x, y in v.items() if x not in ("sha256",)}) for k, v in M["sets"].items()]; print("sets together", sum(v["music"] + v["page"] for v in M["sets"].values()))
