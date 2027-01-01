# SPDX-License-Identifier: GPL-2.0-or-later
"""Music and sounds for a first-person game from a WAD file that the user supplies.  Nothing of the WAD is in this repository, and what this program makes must stay with the owner of the file.
doom.py FILE.WAD OUTDIR --sets [E1M1,E1M9,...]  the music of each level and of the intermission in sets that share fixed.bin and voices.bin (each: page.bin for $6000 and a music bank of its own).
    Without names: E1M1.  An effect has the same number in every level.  What does not fit is left out and reported: QUIET, then INTRO, then the ends of the longest effects (a tenth at most), then the longest effects (never those of the first level).
doom.py FILE.WAD OUTDIR [--music E1M1,INTRO] [--reg 5F19] [--banks 8,9] [--effects DSPISTOL,...]
OUTDIR gets the driver with its data (fixed.bin, music.bin, page.bin, voices.bin), ADDRESSES.txt, REPORT.txt and recordings to listen to (listen/)."""
import sys, pathlib, argparse, shutil, tempfile, pickle; R = pathlib.Path(__file__).resolve().parents[2]; sys.path[:0] = [str(R / "a4/wad")]
import numpy as np, scipy.signal as ss, scipy.io.wavfile as wavfile, wad, mus2mid, fxfit as X
from concurrent.futures import ProcessPoolExecutor
ORDER = "DSPISTOL DSSHOTGN DSPOPAIN DSPLPAIN DSITEMUP DSDOROPN DSDORCLS DSPODTH1 DSBGDTH1 DSPOSIT1 DSBGSIT1 DSFIRSHT DSFIRXPL DSCLAW DSBAREXP DSWPNUP DSPSTART DSPSTOP DSSWTCHN DSOOF DSNOWAY DSPLDETH DSPUNCH DSGETPOW DSPODTH2 DSPODTH3 DSPOSIT2 DSPOSIT3 DSBGSIT2 DSBGDTH2 DSSLOP DSPOSACT DSBGACT DSSWTCHX".split()
IMPORTANT = {9: "DSPLDETH DSBAREXP", 8: "DSPLPAIN DSOOF DSSHOTGN DSPISTOL", 7: "DSITEMUP DSWPNUP DSGETPOW DSFIRXPL DSPUNCH DSCLAW", 6: "DSPODTH1 DSPODTH2 DSPODTH3 DSBGDTH1 DSBGDTH2 DSPOPAIN DSFIRSHT DSNOWAY", 5: "DSPOSIT1 DSPOSIT2 DSPOSIT3 DSBGSIT1 DSBGSIT2 DSSWTCHN DSSWTCHX", 4: "DSDOROPN DSDORCLS DSSLOP", 3: "DSPSTART DSPSTOP", 2: "DSPOSACT DSBGACT"}
PRIO = {k: p for p, l in IMPORTANT.items() for k in l.split()}
def steady(l, cents):
    """Small changes of pitch and of silent pictures are not worth three bytes: the pitch stays while the new one is near."""
    o = []; last = None
    for v, p in l:
        if last is None or v and abs(1200 * np.log2(p / last)) > cents: last = p
        o.append((v, last))
    while o and o[-1][0] == 0: o.pop()
    return o
def _job(a): x, W, B, ref = a; return X.fit(x, X.wave_atoms(W, X.PITCH), B, ref)
def effects(L, names, K=3, loud=62.):
    """-> {name: (lists for borrow.py, importance)}, waveforms, errors.  loud: volume (of 63) that a sound's loudest picture reaches"""
    S = {}
    for k in names:
        r, x = wad.sound(L[k]); x = x - x.mean()
        if r != X.SR: x = ss.resample_poly(x, X.SR, r)
        rms = np.sqrt((X.spectra(x) ** 2).mean(1)).max(); S[k] = x / rms * 100 * loud / 63 * min(1.15, max(.7, (rms / .35) ** .4))                    # the loud ones stay a little louder than the soft ones
    sh, w = X.harmonic_shapes(S.values()); W = [X.shape_to_wave(c) for c in X.codebook(sh, w, K)]; B = X.noise_atoms(X.NOISE); ref = 4 * B.sum(1).max() * (loud / 63) ** 2
    with ProcessPoolExecutor() as ex: Q = list(ex.map(_job, [(S[k], W, B, ref) for k in names]))
    r = {}; err = {}
    for k, (wv, nz, e) in zip(names, Q):
        a = steady([(v, p) for _, v, p in wv], 25); b = steady(nz, 140); l = ([(tuple(W[wv[0][0]]), a)] if a else []) + ([(None, b)] if b else [])
        if len(l) == 2 and max(v for v, _ in b) > max(v for v, _ in a): l.reverse()
        r[k] = (dict(lists=l), PRIO.get(k, 5)); err[k] = e
    return r, W, err, S
def main():
    a = argparse.ArgumentParser(); a.add_argument("wad"); a.add_argument("out"); a.add_argument("--music", default="E1M1,INTRO"); a.add_argument("--reg", default="5F19"); a.add_argument("--banks", default="8,9"); a.add_argument("--effects", default=""); a.add_argument("--level", type=float, default=-5); a.add_argument("--zp", default="10"); a.add_argument("--ram", default="200"); a.add_argument("--waves", type=int, default=3); a = a.parse_args()
    import music, adaptive; L = wad.lumps(a.wad); names = [k for k in (a.effects.split(",") if a.effects else ORDER) if k in L]; out = pathlib.Path(a.out); (out / "listen").mkdir(parents=True, exist_ok=True); mb, vb = map(int, a.banks.split(","))
    fx, W, err, S = effects(L, names, a.waves); P = []; tmp = pathlib.Path(tempfile.mkdtemp())
    for k in a.music.split(","): f = tmp / f"{k}.mid"; mus2mid.convert(L["D_" + k])[0].save(str(f)); P.append((k, f, k != "INTRO"))
    b = music.build(P, fx, tag="doom", level=a.level, SAMEPLACE=1, BANKED=dict(reg=int(a.reg, 16), copy=0, music=mb, voices=vb, zp=int(a.zp, 16), ram=int(a.ram, 16))); report(b, out, err, S, names)
    d = pathlib.Path(b.dir)
    for n in "n8.s adapt.s ambient.s borrow.s song.s song.inc c.cfg fixed.bin music.bin page.bin voices.bin o.lbl".split(): shutil.copy(d / n, out / n)
    Q = {x.split()[2][1:]: x.split()[1][2:] for x in (d / "o.lbl").read_text().splitlines()}; pickle.dump(b, open(tmp / "b.pkl", "wb")); print("bank", tmp / "b.pkl")
    (out / "ADDRESSES.txt").write_text("\n".join(f"{x:15s} ${Q[x]}" for x in "music_play music_state music_fx music_tick music_ahead music_heavy".split()) + "\n\npieces: " + ", ".join(f"{i} {n}" for i, n in enumerate(b.theme["names"])) + "\neffects: " + ", ".join(f"{i} {n}" for i, n in enumerate(b.theme["fx"])) + "\nbytes: " + ", ".join(f"{k} {v}" for k, v in b.seg.items() if k in ("PAGE", "MUSIC", "VOICES", "FIXED")) + "\n")
INTER_FX = ["DSPISTOL", "DSBAREXP", "DSPSTOP"]
SILENT = dict(lists=[(None, [(0, 0)])])                                                                 # takes the place of an effect that is left out, so that the numbers stay
def _set(a):
    """One set of music, with as much as fits.  room: sizes of the driver's tables that suit all sets, None = find out what this set needs"""
    import music, re; J, room, stage, forecast = a; stage = dict(stage)
    while True:
        fx = {k: (SILENT, p) if k in stage["fx"] else (stage["cut"].get(k, s), p) for k, (s, p) in J["fx"].items()}; r = [] if room is None else room
        try:
            b = music.build(J["pieces"][:1 + stage["intro"]], fx, tag=J["own"], level=-5, quiet=stage["quiet"], forecast=forecast, SAMEPLACE=1, _together=r, BANKED=dict(reg=0x5F19, copy=0, music=J["bank"], voices=J["voices"], zp=0x10, ram=0x200))
            return b, r[-1] if room is None else None, stage
        except OverflowError as e:
            n = re.match(r"(\d+) bytes of music", str(e)); n = int(n[1]) - 16384 if n else 0; print(J["tag"], {k: list(v) if k == "cut" else v for k, v in stage.items()}, e, flush=True)
            if stage["intro"] and stage["quiet"]: stage["quiet"] = False
            elif stage["intro"]: stage["intro"] = 0
            elif J["first"] or not n: raise
            else:
                n += 16; have = {**J["fx"], **{k: (x, 0) for k, x in stage["cut"].items()}}; order = sorted((k for k in have if k not in stage["fx"]), key=lambda k: -size(have[k][0])); cut = {}
                for k in order:                                                                          # a few bytes: the longest sounds end a little earlier (at most a tenth)
                    if n <= 0: break
                    if k not in stage["cut"]: cut[k] = c = shorter(have[k][0], n); n -= size(have[k][0]) - size(c)
                if n <= 0: stage["cut"] = {**stage["cut"], **cut}; continue
                n += sum(size(have[k][0]) - size(c) for k, c in cut.items())
                for k in order:
                    if n <= 0: break
                    stage["fx"] = [*stage["fx"], k]; n -= size(have[k][0])
                if n > 0: raise
def size(s): return sum(sum(1 if i and q[1] == l[i - 1][1] else 3 for i, q in enumerate(l)) for _, l in s["lists"])
def shorter(s, n):
    """The sound without its last pictures: n bytes less, but at most a tenth of its length."""
    m = max(len(l) for _, l in s["lists"]); o = s
    for e in range(m - 1, m - m // 10 - 1, -1):
        o = dict(s, lists=[(w, l[:e]) for w, l in s["lists"]])
        if size(s) - size(o) >= n: break
    return o
def sets(path, out, levels="E1M1", voices=9):
    """Every set is built twice: first to learn the sizes of its tables, then with every table at the place that suits all sets."""
    import music, adaptive; L = wad.lumps(path); out = pathlib.Path(out); tmp = pathlib.Path(tempfile.mkdtemp()); J = []; levels = levels.split(","); every = [k for k in ORDER if k in L]
    def mid(k): f = tmp / f"{k}.mid"; mus2mid.convert(L["D_" + k])[0].save(str(f)); return (k, f, k != "INTRO")
    fx, _, err, S = effects(L, every); fi, _, ei, Si = effects(L, INTER_FX); banks = [8, *range(11, 11 + len(levels) - 1), 10]
    for i, k in enumerate(levels): J.append(dict(own=f"{tmp.name}{k}", tag=k if len(levels) > 1 else "level", first=i == 0, pieces=[mid(k), mid("INTRO")], fx=fx, bank=banks[i], voices=voices, err=err, S=S, names=every))
    J.append(dict(own=f"{tmp.name}INTER", tag="intermission", first=True, pieces=[mid("INTER")], fx=fi, bank=banks[-1], voices=voices, err=ei, S=Si, names=INTER_FX)); stage = [dict(quiet=True, intro=len(j["pieces"]) - 1, fx=[], cut={}) for j in J]
    with ProcessPoolExecutor(min(4, len(J))) as ex:
        A = list(ex.map(_set, [(j, None, s, None) for j, s in zip(J, stage)])); room = {n: max(a[1][n] for a in A) for n in A[0][1]}
        B = list(ex.map(_set, [(j, room, a[2], a[0].forecast) for j, a in zip(J, A)])); stage = [b[2] for b in B]; B = [b[0] for b in B]
    D = [pathlib.Path(b.dir) for b in B]; same = [all((d / f).read_bytes() == (D[0] / f).read_bytes() for d in D) for f in ("fixed.bin", "voices.bin")]; assert all(same), same
    for j, b, d, s in zip(J, B, D, stage):
        o = out / j["tag"]; (o / "listen").mkdir(parents=True, exist_ok=True); report(b, o, j["err"], j["S"], [k for k in j["names"] if k not in s["fx"]]); [shutil.copy(d / n, o / n) for n in "music.bin page.bin o.lbl song.s song.inc c.cfg".split()]
    for n in "fixed.bin voices.bin n8.s adapt.s ambient.s borrow.s".split(): shutil.copy(D[0] / n, out / n)
    Q = {x.split()[2][1:]: x.split()[1][2:] for x in (D[0] / "o.lbl").read_text().splitlines()}
    (out / "ADDRESSES.txt").write_text("\n".join(f"{x:15s} ${Q[x]}" for x in "music_play music_state music_fx music_tick music_ahead music_heavy musbank".split()) + "".join(f"\n\n{j['tag']}: music.bin in bank {j['bank']} (or the number that the game writes to musbank after copying the page), page.bin to $6000\n  pieces: " + ", ".join(f"{i} {n}" for i, n in enumerate(b.theme["names"])) + "\n  effects: " + ", ".join(f"{i} {n}" + (" (left out: silent)" if n in s["fx"] else f" (ends after {max(len(l) for _, l in s['cut'][n]['lists'])} instead of {max(len(l) for _, l in j['fx'][n][0]['lists'])} pictures)" if n in s["cut"] else "") for i, n in enumerate(b.theme["fx"])) + f"\n  bytes: music {b.seg['MUSIC']}, page {b.seg['PAGE']}" for j, b, s in zip(J, B, stage)) + f"\n\nvoices.bin in bank {voices}, {B[0].seg['VOICES']} bytes; fixed.bin at $C000, {B[0].seg['FIXED']} bytes\n"); pickle.dump(B, open(tmp / "b.pkl", "wb")); print("sets", tmp / "b.pkl")
def report(b, out, err, S, names):
    import adaptive; T = [f"sizes {({k: v for k, v in b.seg.items() if k != 'BANKED'})}, waveform places for the music {b.slots}"]
    for i, k in enumerate(b.theme["names"]):
        q = adaptive.Player(b, k); n = b.info[i]["frames"]; [q.tick() for _ in range(n)]; c = np.array(q.cy) / 297.805; r = b.info[i]["rep"]; T.append(f"{k}: {n / 60.0988:.0f} s, processor {c.mean():.1f} % on average, {np.percentile(c, 99):.1f} % 99th, {c.max():.1f} % most; notes {r['notes']}, left out {r['notes_dropped']}"); T += ["  " + w for w in r["warnings"]]
        y = adaptive.render(b, q.per); wavfile.write(out / "listen" / f"{k}.wav", 48000, (np.clip(y * .9 / max(.9, np.abs(y).max()), -1, 1) * 32767).astype(np.int16))
    q = adaptive.Player(b, b.theme["names"][0]); k0 = 0
    for k in names:
        q.fx(k); [q.tick() for _ in range(100)]
    c = np.array(q.cy) / 297.805; T.append(f"first piece with every effect once: {c.mean():.1f} % on average, {np.percentile(c, 99):.1f} % 99th, {c.max():.1f} % most"); y = adaptive.render(b, q.per); wavfile.write(out / "listen" / "effects-in-music.wav", 48000, (np.clip(y * .9 / max(.9, np.abs(y).max()), -1, 1) * 32767).astype(np.int16))
    T += ["", "effect, mean distance of its spectrum from the recording (dB in 30 bands, model)"] + [f"  {k:9s} {err[k]:.1f}" for k in names]; (out / "REPORT.txt").write_text("\n".join(T) + "\n"); print("\n".join(T[:12]))
if __name__ == "__main__": sets(*[x for x in sys.argv[1:] if x != "--sets"][:3]) if "--sets" in sys.argv else main()
