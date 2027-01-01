# SPDX-License-Identifier: GPL-2.0-or-later
"""Recorded effects (a2/driver/stream.s) in place of the rebuilt ones, for sets that approved.py has made; the music's files stay as they are.
build.py FILE.WAD SETS OUT [--banks 17,18]: OUT gets SETS' pieces, driver/ with the new program and effects (one segment FX_nn for every effect, whole in one bank, any address), and everything linked.  Private: made from the user's own WAD."""
import sys, pathlib, shutil, subprocess, re, json, hashlib, argparse; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / p) for p in ("a5/fx", "a4/wad", "renderer")]
import numpy as np, take, wad, doom, packed as C, stream as S, measure as Q; from concurrent.futures import ProcessPoolExecutor
def one(a):
    k, r, x = a; x = x - x.mean(); x = x * C.gain(x, r); o = S.to(x, r, 48000); D = {K: C.encode(x, r, K, 2) for K in (1, 2)}; d = {K: sum(Q.distance(o, C.heard(B, K, 2))) for K, B in D.items()}; K = 2 if d[1] - d[2] >= .6 else 1; return k, K, D[K]          # the second stream only where it brings the sound nearer
def one4(a): import smooth; k, r, x = a; x = x - x.mean(); return (k, *smooth.choose(x * C.gain(x, r), r))
def table(n, v): return f"{n}: .byte {','.join(map(str, v))}\n"
def source(E, prio, old, bits=2):
    """driver/sound.s: the music's fixed tables as they were, the effects new"""
    seg = re.split(r'(?m)^\.segment "(\w+)"\n', old); part = dict(zip(seg[1::2], seg[2::2])); t = S.LEVELS[bits]; l = [int(round(v * 127)) & 255 for v in t]; same = {}; names = list(E)
    for i, k in enumerate(names): same.setdefault(E[k], i)
    at = [same[E[k]] for k in names]; m = [(10, 19, 18, 35)[E[k][0] - 1 + 2 * (bits == 4)] for k in names]; ex = re.search(r"(?m)^\.export (.*)$", old)[1].split(", "); ex = [x for x in ex if not x.startswith("bs_")] + "bs_prio bs_l bs_h bs_b bs_n bs_k fxt fxnl fxnh fxnv".split()
    o = "; made by a5/fx/build.py; private: made from the user's own WAD\n.export " + ", ".join(ex) + "\n" + '.segment "FIXED"\n' + part["FIXED"] + '.segment "EXTRA"\n' + table("bs_prio", prio) + '.segment "EFFECTS"\n'
    o += table("bs_l", [f"<fx{i}" for i in at]) + table("bs_h", [f">fx{i}" for i in at]) + table("bs_b", [f"<.bank(fx{i})" for i in at]) + table("bs_n", [len(E[k][1]) // n for k, n in zip(names, m)]) + table("bs_k", [E[k][0] for k in names])
    o += table("fxnl", [int(v) & 255 for v in S.NOISE]) + table("fxnh", [int(v) >> 8 for v in S.NOISE]) + table("fxnv", C.HISS) + "fxt:\n" + "".join(".byte " + ",".join(str(l[b >> 8 - bits - bits * j & (1 << bits) - 1]) for b in range(q, q + 32)) + "\n" for j in range(8 // bits) for q in range(0, 256, 32))
    for i, k in enumerate(names):
        if at[i] == i: B = E[k][1]; o += f'.segment "FX_{i:02d}"      ; {k}\nfx{i}:\n' + "".join(".byte " + ",".join(map(str, B[q:q + 40])) + "\n" for q in range(0, len(B), 40))
    return o + '.segment "DMC"\n' + part.get("DMC", "") + (f'.segment "BODY"\n{part["BODY"]}' if "BODY" in part else "")
def fill(E, first, room, banks):
    """effects into banks: the largest first, each into the fullest bank that still has room"""
    left = [room - first] + [room] * (banks - 1); at = {}
    for i, n in sorted(E.items(), key=lambda x: -x[1]): b = min((b for b in range(banks) if left[b] >= n), key=lambda b: left[b]); at[i] = b; left[b] -= n
    return at, left
def link(out, k, banks, to, music_bank=8):
    out = pathlib.Path(out).resolve(); to = pathlib.Path(to); to.mkdir(parents=True, exist_ok=True); t = (out / "driver/sound.s").read_text(); sizes = {i: sum(x.count(",") + 1 for x in b.splitlines() if x.startswith(".byte")) for i, b in re.findall(r'(?ms)^\.segment "FX_(\d+)".*?\n(.*?)(?=^\.segment|\Z)', t)}
    run = lambda *a: subprocess.run([str(x) for x in a], check=True, cwd=to)
    for f in ("driver/n8", "driver/sound", f"pieces/{k}"): run("ca65", "-g", "-I", out / "driver", "-o", to / (pathlib.Path(f).name + ".o"), out / (f + ".s"))
    w = 0x7E20 if "KIT = 1" in (out / "driver/song.inc").read_text() else 0x7E40; prog = 0x1400; at, left = fill(sizes, prog, 0x4000, len(banks))
    (to / "l.cfg").write_text(f"""MEMORY {{ ZP: start=$10, size=$20; RAM: start=$200, size=$400; WORK: start=${w:X}, size=${0x8000 - w:X}; PAGE: start=$6000, size=${w - 0x6000:X}, file="page.bin"; MUS: start=$8000, size=$4000, file="music.bin", bank={music_bank};
 VOI: start=$8000, size=$4000, file="voices.bin"; PRG: start=$C000, size=$3F00, file="fixed.bin";
 {" ".join(f'E{b}: start=$8000, size=$4000, file="effects{b}.bin", bank={b};' for b in banks)} }}
SEGMENTS {{ ZEROPAGE: load=ZP, type=zp; BSS: load=RAM, type=bss; BSS2: load=WORK, type=bss; PAGE_{k}: load=PAGE, type=ro; MUSIC_{k}: load=MUS, type=ro, optional=yes; EXTRA: load=PRG, type=ro; BODY: load=VOI, type=ro; EFFECTS: load=E{banks[0]}, type=ro; {" ".join(f"FX_{i}: load=E{banks[b]}, type=ro;" for i, b in sorted(at.items()))} FIXED: load=PRG, type=ro, align=256; CODE: load=PRG, type=ro; DMC: load=PRG, type=ro, align=64, optional=yes; }}
"""); run("ld65", "-C", "l.cfg", "-o", "o.bin", "-m", "o.map", "-Ln", "o.lbl", "n8.o", "sound.o", f"{k}.o"); return to
def main():
    a = argparse.ArgumentParser(); a.add_argument("wad"); a.add_argument("sets"); a.add_argument("out"); a.add_argument("--banks", default="17,18"); a.add_argument("--take", action="store_true", help="a quiet note of the music may end for an effect's second voice or noise (take.py)"); a.add_argument("--smooth", action="store_true", help="sixteen levels, rounder steps (smooth.py)"); a = a.parse_args(); bits = 4 if a.smooth else 2; sets, out = pathlib.Path(a.sets), pathlib.Path(a.out); banks = [int(x) for x in a.banks.split(",")]; L = wad.lumps(a.wad)
    import pickle; keep = out / "effects.pkl"; key = hashlib.sha256(b"".join((R / "a5/fx" / f).read_bytes() for f in ("stream.py", "packed.py", *(["smooth.py"] if a.smooth else [])))).hexdigest(); E = pickle.loads(keep.read_bytes()) if keep.exists() else {}
    if E.get("key") != key:                                                                              # fitting takes a minute: kept as long as its programs are the same
        with ProcessPoolExecutor(4) as ex: E = {"key": key, **{k: (K, B) for k, K, B in ex.map(one4 if a.smooth else one, [(k, *wad.sound(L[k])) for k in doom.ORDER])}}
        out.mkdir(parents=True, exist_ok=True); keep.write_bytes(pickle.dumps(E))
    E.pop("key")
    (out / "driver").mkdir(parents=True, exist_ok=True); (out / "pieces").mkdir(exist_ok=True); d = sets / "driver"; [shutil.copy(p, out / "pieces" / p.name) for p in (sets / "pieces").glob("*.s")]; shutil.copy(d / "page.inc", out / "driver"); [shutil.copy(R / "a2/driver" / f, out / "driver" / f) for f in ("solo.s", "stream.s", *(["drum.s"] if (d / "drum.s").exists() else []))]
    old = (d / "sound.s").read_text(); prio = [doom.PRIO.get(k, 5) for k in E]; (out / "driver/sound.s").write_text(source(E, prio, old, bits)); inc = (d / "song.inc").read_text(); (out / "driver/song.inc").write_text(inc.rstrip("\n") + "\nSTREAM = 1\n" + ("FX4 = 1\n" if a.smooth else "") + ("FXWORK = 0\n" if a.take else "")); a.take and (out / "driver/stream.s").write_text(take.own_stream((R / "a2/driver/stream.s").read_text()))
    n8 = (d / "n8.s").read_text(); new = (R / "a2/driver/n8.s").read_text(); im = lambda t: re.search(r"(?m)^\.import .*$", t)[0]; new = new[new.index(".setcpu"):]; hd = n8[:n8.index(".include \"song.inc\"")]
    body = new[new.index(".include \"song.inc\""):]; line = n8[n8.index(".include \"song.inc\""):]; pre = line[:line.index("NV = N_WAVE")].replace("bs_l0, bs_h0, bs_l1, bs_h1", "bs_l, bs_h, bs_b, bs_n, bs_k, fxt, fxnl, fxnh, fxnv"); (out / "driver/n8.s").write_text(hd + pre + body[body.index("NV = N_WAVE"):])
    pathlib.Path(out / "effects.json").write_text(json.dumps({k: dict(streams=K, bytes=len(B)) for k, (K, B) in E.items()}, indent=1)); print("data", sum(len(B) for B in {b for _, b in E.values()}))
    P = sorted(p.stem for p in (out / "pieces").glob("*.s"))
    for i, k in enumerate(P):
        t = link(out, k, banks, f"/tmp/n8/fx{k}"); (out / k).mkdir(exist_ok=True); [shutil.copy(t / f, out / k / f) for f in ("music.bin", "page.bin")]
        for f in ("fixed.bin", "voices.bin", "o.lbl", "o.map", *(f"effects{b}.bin" for b in banks)):
            if i == 0: shutil.copy(t / f, out / f)
            elif f.endswith(".bin"): assert (t / f).read_bytes() == (out / f).read_bytes(), f"{f} differs in {k}"
    shutil.copy(out / "driver/song.inc", out / "song.inc"); M = json.loads((sets / "MANIFEST.json").read_text()); sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest(); M["common"] = {f.name: dict(bytes=f.stat().st_size, sha256=sha(f)) for f in sorted(out.glob("*.bin"))}
    for k in P: M["sets"][k]["sha256"] = {f: sha(out / k / f) for f in ("music.bin", "page.bin")}
    (out / "MANIFEST.json").write_text(json.dumps(M, indent=1)); print({k: v["bytes"] for k, v in M["common"].items()})
if __name__ == "__main__": main()
