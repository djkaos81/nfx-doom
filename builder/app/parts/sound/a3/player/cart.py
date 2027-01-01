# SPDX-License-Identifier: GPL-2.0-or-later
"""Songs in the common format, and an instrument bank for the browser -> one ROM of the N8 sound module (mapper 722, 142.RBF).
Every song group ("unit") is compiled by n8c with the shared layout, so that all of them use one copy of the driver; a unit takes one to three banks of 8 KB at $6000-$BFFF."""
import sys, pathlib, json, math, re, subprocess, shutil; H = pathlib.Path(__file__).resolve().parent; R = H.parents[1]; sys.path[:0] = [str(H), str(R / "a2/lib"), str(R / "a2/importers"), str(R / "a2/compositions"), str(R / "renderer"), str(R / "instruments")]
import numpy as np, n8c, look, midi; from build import DATA, by; from song import HZ, FS_CHIP, finer; import cores as c
from multiprocessing import Pool
BANK_SIZE = 8192; CFG = dict(ONE_LAYOUT=0xC000, RAMVOL=0x600); BANK = 8192; FPS = c.FPS
DRIVER = "cur dat din dur duty fhi flo ins iofs nk pgh pl rep rh run silent slot tim trn".split()
def ascii_(x, n): x = "".join(q if 32 <= ord(q) < 96 else " " for q in x.upper().replace("\u2019", "'").replace("_", " ")); return x[:n].ljust(n)
SHORT = [("ELECTRIC", "EL."), ("ACOUSTIC", "AC."), ("ORCHESTRA", "ORCH."), ("SYNTHESIZER", "SYN"), ("SYNTH", "SYN"), ("STRINGS", "STR."), ("GUITAR", "GTR"), ("RECORDED", "REC."), ("CHORUSED", "CHOR."), ("PLUCKED DOUBLE", "DOUBLE"), (", ", " "), ("SECTION", "SECT."), ("PIANO", "PNO")]
def short(x, n=14):
    x = x.upper()
    for a, b in SHORT:
        if len(x) <= n: break
        x = x.replace(a, b)
    return ascii_(x, n)
tiles = lambda x: ".byte " + ",".join(str(ord(q) - 32) for q in x) + "\n"
class Unit: __module__ = "cart"
def names_of(b):
    """Name of every instrument variant of a compiled bank."""
    N = [""] * len(b.ins)
    for k, g in b.group.items():
        I = json.loads(k[0])
        for z in range(len(I["zones"])): N[g + z] = I["name"]
    return N
def image(b): n = b.seg["DATA"]; d = (b.dir / "o.bin").read_bytes(); return d[:n], d[n:]
def compile_unit(a):
    """(tag, songs, with checks) -> Unit, or the reason why it does not fit."""
    tag, songs, full = a
    try: b = n8c.compile_songs(songs, tag=tag, cfg=CFG)
    except OverflowError as e: return str(e)
    except AssertionError as e: return f"tables: {e}"
    u = Unit(); u.data, u.driver = image(b); u.names = names_of(b); u.size = b.size; u.songs = [dict(title=s["title"], source=s.get("source", ""), frames=i["frames"], loop=int(s.get("loop") is not None)) for s, i in zip(songs, b.info)]; u.dir = str(b.dir); u.dropped = [i["rep"]["notes_dropped"] for i in b.info]; u.waves = len(b.waves); u.variants = len(b.ins); u.sound = u.regs = None
    if full:
        u.report = []; u.regs = []
        for i in range(len(songs)): b.run(i); u.report.append(b.report(i)); u.regs.append(b.info[i]["per"])
    return u
def pack_units(songs, most=6, check=True):
    """Songs that fit together share instruments and tables; first fit, longest first is not used because the order of the playlist does not matter for the banks."""
    with Pool(4) as p: one = p.map(compile_unit, [(f"u{i}", [s], False) for i, s in enumerate(songs)], 1)
    for s, u in zip(songs, one):
        if isinstance(u, str): raise OverflowError(f"{s['title']}: {u}")
    size = [len(u.data) for u in one]; todo = sorted(range(len(songs)), key=lambda i: -size[i]); groups = []
    pages = lambda n: -(-n // BANK)
    for i in todo:                                                                                    # a song joins a group if that saves a bank
        best = None
        for g in groups:
            if len(g["ids"]) >= most or g["n"] + size[i] - 5000 > 3 * BANK: continue
            ids = g["ids"] + [i]; u = compile_unit((f"g{ids[0]}", [songs[k] for k in ids], False))
            if isinstance(u, str): continue
            if sum(u.dropped) > sum(sum(one[k].dropped) for k in ids): continue
            save = pages(g["n"]) + pages(size[i]) - pages(len(u.data))
            if save > 0 and (best is None or save > best[0]): best = (save, g, ids, u)
            if save > 0: break
        if best: _, g, ids, u = best; g.update(ids=ids, n=len(u.data))
        else: groups.append(dict(ids=[i], n=size[i]))
    with Pool(4) as p: U = p.map(compile_unit, [(f"p{g['ids'][0]}", [songs[k] for k in g["ids"]], check) for g in groups], 1)
    for g, u in zip(groups, U): u.ids = g["ids"]
    return U
# ---------------------------------------------------------------- instrument browser
SETS = dict(gm="GENERAL MIDI", gs="GS VARIATION", perc="PERCUSSION", hand="OWN LIBRARY"); NOTE = "C C#D D#E F F#G G#A A#B "
nn = lambda p: NOTE[2 * (p % 12):2 * (p % 12) + 2].strip() + str(p // 12 - 1)
def kind(I): k = I["key"]; return "hand" if not k.startswith("gs") else "perc" if k.startswith("gsp") else "gs" if "v" in k else "gm"
def loud(I):
    """Track gain and, for every key zone, half decibels down: the loudness of a General MIDI module, as the MIDI converter sets it."""
    LV = midi.GS; k = I["key"]; t = I.get("transpose", 0); mid = [min(max((z["lo"] + z["hi"]) // 2, 24), 96) - t for z in I["zones"]]
    if kind(I) == "perc": x = LV["drums_gm"].get(k[3:], LV["drums_gm"]["56"]) - LV["own"].get(k, LV["drums_gm"]["56"]) if k in LV["own"] else 0; return .05 * 10 ** (x / 20) * 1.27 ** 2, [0] * len(mid)
    if kind(I) == "hand": return midi.OWN_LEVEL.get(k, midi.LEVEL.get(I["category"], .03)), [0] * len(mid)
    g, o = midi.smooth(LV["gm"].get(k, [-99])), midi.smooth(LV["own"].get(k, [-99]))
    if not g or not o: return midi.LEVEL.get(I["category"], .03), [0] * len(mid)
    d = [max(-14, min(14, midi.at(g, p) - midi.at(o, p))) for p in mid]; m = max(d); return .05 * 10 ** (m / 20) * 1.27 ** LV["velocity"][k], [int(round(2 * (m - x))) for x in d]
def browser_unit(a):
    tag, I_ = a; Z = dict(format="n8wave-song", version=1, title="browser", frames=250, loop=0, instruments={}, tracks=[], drums=[], bars=[0], fitted=True); b = n8c.Bank(16); b.add(Z); rec = []
    for I in I_:
        gain, down = loud(I); gain = min(gain, .16); J = finer({k: v for k, v in I.items()}, gain); lay = []; n0 = len(b.waves); r0 = len(b.pages[0]); i0 = len(b.ins); zs = [z for z in J["zones"] if z.get("vlo", 0) <= .8 < z.get("vhi", 9)]
        for q, L in enumerate(n8c.layers(J)):
            g = b.group_of(J, L if q or J.get("noise_voice") or any(x.get("phase") for x in J["layers"]) else None, gain); Q = L or {}; sem = int(round((Q.get("cents", 0) + 1200 * math.log2(Q.get("ratio", 1.))) / 100)); top = 95 if Q.get("noise") or Q.get("fixed") else min(90, int(math.floor(69 + 12 * math.log2(3051 / 440) - 12)))
            top = min(top, int(math.floor(12 * math.log2(15000 / Q.get("cycles", 1) / 440) + 57))) if not Q.get("noise") else top; lay.append((g, (sem + I.get("transpose", 0)) & 255, top))
        zones = []
        for zi, z in enumerate(J["zones"]):
            if z not in zs: continue
            W = set()
            for g, _, _ in lay:
                i = b.ins[g + zi]; row = i["mstart"]; seen = set()
                while row not in seen: seen.add(row); _, at, w, _, nx, _, _ = b.pages[0][row]; at < 120 and i["iwav"] != n8c.NOISE_ID and W.add(w + i["iwav"]); row = nx
            zones.append((min(127, z["hi"] - I.get("transpose", 0) - 12) & 127, zi, down[zi], sorted(W)[:12]))
        zones[-1] = (127, *zones[-1][1:]); lo, hi = max(0, J["zones"][0]["lo"] - I.get("transpose", 0)), min(108, J["zones"][-1]["hi"] - I.get("transpose", 0)); own = I.get("pitch_key"); mid = int(round(own)) if own else 84 if I.get("program") in (9, 112) else 60 if lo <= 60 <= hi and I["category"] != "bass" else 36 if I["category"] == "bass" else (lo + hi) // 2
        rec.append(dict(key=I["key"], name=I["name"], set=kind(I), prog=I.get("program"), bank=I.get("bank", 0), lay=lay, zones=zones, home=min(83 - I.get("transpose", 0), max(12, mid - 12)), waves=len(b.waves) - n0, bytes=7 * (len(b.pages[0]) - r0 + len(b.ins) - i0) + 34 * (len(b.waves) - n0), lo=lo, hi=hi))
    full = b.full()
    if full: return str(full)
    try: b.finish(cfg=CFG, tag=tag)
    except (OverflowError, AssertionError) as e: return str(e)
    u = Unit(); u.data, u.driver = image(b); u.rec = rec; u.names = names_of(b); u.dir = str(b.dir); u.waves = len(b.waves); u.variants = len(b.ins); u.rows = len(b.pages[0]); return u
def browser_part(a):
    """As many instruments of a list as fit into each unit."""
    tag, I = a; U = []; i = 0
    while i < len(I):
        n = min(len(I) - i, 24); lo, hi = 1, n; best = None
        while lo <= hi:
            m = (lo + hi + 1) // 2 if best else min(hi, 12); m = max(lo, min(hi, m)); u = browser_unit((f"{tag}x", I[i:i + m]))
            if isinstance(u, str): hi = m - 1
            else: best = (m, u); lo = m + 1
        if not best: raise OverflowError(f"{I[i]['name']}: {u}")
        U.append(best[1]); i += best[0]
    return U
def browser(ins):
    k = -(-len(ins) // 4)
    with Pool(4) as p: return [u for q in p.map(browser_part, [(f"b{j}", ins[j * k:(j + 1) * k]) for j in range(4) if ins[j * k:(j + 1) * k]], 1) for u in q]
# ---------------------------------------------------------------- the ROM
def link(units, bu, tracks, out, info, mapper=722, tag="rom"):
    """units: song groups; bu: groups of the browser; tracks: (unit, song) in playing order."""
    d = pathlib.Path("/tmp/n8") / tag; shutil.rmtree(d, ignore_errors=True); d.mkdir(parents=True); allu = units + bu; drv = {u.driver for u in allu}; assert len(drv) == 1, "the units do not share one driver"
    # names, tables of the units, records of the tracks and of the instruments, each in a bank of its own at $6000
    NM = []; at = {}
    def name(x):
        x = short(x)
        if x not in at: at[x] = 0x6000 + 14 * len(NM); NM.append(x)
        return at[x]
    ut = [[name(n) for n in u.names] + [name("")] * (256 - len(u.names)) for u in units]; assert len(NM) * 14 <= BANK; utb = []                                    # two pages a unit: low, high
    for i, t in enumerate(ut):
        if i % 16 == 0: utb.append(bytearray())
        utb[-1] += bytes(x & 255 for x in t) + bytes(x >> 8 for x in t)
    trk = bytearray(); ta = []
    for u, s in tracks:
        S = units[u].songs[s]; F = S["frames"]; st = max(1, F // 26); ta.append(0x6000 + len(trk)); trk += bytes([u, s, F & 255, F >> 8 & 255, F >> 16, S["loop"], st & 255, st >> 8, round(F / FPS) & 255, round(F / FPS) >> 8]) + bytes(ord(q) - 32 for q in ascii_(S["title"], 24) + ascii_(S["source"], 24))
    rec = [bytearray()]; idx = []
    for k, u in enumerate(bu):
        for r in u.rec:
            z = b"".join(bytes([h, i, a, len(w), *w]) for h, i, a, w in r["zones"]); no = f"{r['prog'] + 1:03d}" if r["set"] in ("gm", "gs") else f"KEY {r['key'][3:]}" if r["set"] == "perc" else ""; lay = list(r["lay"]) + [(0, 0, 0)] * (4 - len(r["lay"]))
            T = ascii_(f"{no} {r['name']}".strip(), 26) + ascii_(f"{SETS[r['set']]}" + (f", BANK {r['bank']}" if r["set"] == "gs" else ""), 26) + ascii_(f"{len(r['lay'])} VOICE{'S' * (len(r['lay']) > 1)} {r['waves']} WAVES {r['bytes']} BYTE" , 26)
            q = bytes([len(units) + k, r["home"], len(r["zones"]), len(r["lay"])]) + b"".join(bytes(x) for x in lay) + bytes(ord(x) - 32 for x in T) + z
            if len(rec[-1]) + len(q) > BANK: rec.append(bytearray())
            idx.append((len(rec) - 1, 0x6000 + len(rec[-1]))); rec[-1] += q
    meta = [bytes(trk) + b"\0" * (4096 - len(trk))]; assert len(trk) <= 4096 and len(idx) * 3 <= 4096; first = 2; REC0 = first + 2 + len(utb); meta[0] += b"".join(bytes([REC0 + b, a & 255, a >> 8]) for b, a in idx); meta += [bytes(ord(q) - 32 for x in NM for q in x)] + [bytes(x) for x in utb] + [bytes(x) for x in rec if x or bu]
    n = first + len(meta); banks = {first + i: m for i, m in enumerate(meta)}; ub = []
    for u in allu:
        k = -(-len(u.data) // BANK); assert k <= 3; ub.append([n + min(j, k - 1) for j in range(3)])
        for j in range(k): banks[n + j] = u.data[j * BANK:(j + 1) * BANK]
        n += k
    total = next(x for x in (16, 32, 64) if x >= n + 2) if n + 2 <= 64 else None
    if not total: raise OverflowError(f"{n + 2} banks of 8 KB; the cartridge has 64")
    lab = lambda k, l: f"{k}: {by(l)}"; E = dict(look.POS, LCD=look.LCD, GREY=look.GREY, MET0=look.MET0, BAR0=look.BAR0, PRG0=look.PRG0, PRG1=look.PRG1, LISTLEN=look.LISTLEN, NPAGES=6, NTRACKS=len(tracks), TRACKBANK=first, INDEXBANK=first, INDEX=0x7000, NAMEBANK=first + 1, NINST=max(1, len(idx)), NBANKS=total, R_NZ=2, R_LAY=4, R_TEXT=16, R_BODY=94, INC440=round(440 / FS_CHIP * 2 ** 22), PER440=round(c.CPU / 16 / 440) - 1, HAVEBROWSER=int(bool(idx)))
    (d / "player.inc").write_text("".join(f"{k} = {v}\n" for k, v in E.items())); (d / "units.inc").write_text(lab("ub6", [x[0] for x in ub]) + lab("ub8", [x[1] for x in ub]) + lab("uba", [x[2] for x in ub]) + lab("trkl", [x & 255 for x in ta]) + lab("trkh", [x >> 8 for x in ta]) + ".export trkl, trkh\n")
    sine = [round(100 * math.sin(2 * math.pi * (i + .5) / 32)) for i in range(32)]; import layered as Y; sys.path.insert(0, str(R / "a2/listening-tests")); sys.argv, av = ["x"], sys.argv; import gameplay as G; sys.argv = av; ch = [round(HZ(p) / FS_CHIP * 2 ** 22) for p in (33, 45, 52, 57, 60, 64, 69, 72, 76, 81, 45.08, 57.08, 64.08, 69.08, 72.08, 76.08)]
    (d / "pages.bin").write_bytes(look.screens(info(total, n)))
    (d / "data.s").write_text('.segment "DATA8"\n.export pages, pal, testw, chol, choh, unb, unl, unh, states, loops, suml, sumh, fill\npages: .incbin "pages.bin"\n' + lab("pal", look.PAL) + lab("testw", Y.SINE + G.SQ + G.SAW) + lab("chol", ch) + lab("choh", [x >> 8 for x in ch]) + lab("unb", [first + 2 + i // 16 for i in range(len(units))]) + lab("unl", [0] * len(units)) + lab("unh", [0x60 + 2 * (i % 16) for i in range(len(units))])
        + "states: " + "".join(tiles(x).replace("\n", "\n") for x in ()) + ".byte " + ",".join(str(ord(q) - 32 + look.LCD) for x in ("STOP    ", "PLAY    ", "PAUSE   ") for q in x) + "\nloops: .byte " + ",".join(str(ord(q) - 32 + look.LCD) for x in ("ALL ", "ONE ", "ONCE") for q in x) + "\nsuml: .res 64, 0\nsumh: .res 64, 0\nfill: .res 2, 0\n")
    for f in ("kernel.s", "screens.s", "browser.s", "calib.s"): shutil.copy(H / f, d / f)
    sc = (d / "screens.s").read_text(); (d / "screens.s").write_text(sc.replace(".export page_enter", ".import pages, pal, testw, chol, choh, unb, unl, unh, states, loops, suml, sumh, trkl, trkh\n.export page_enter", 1))
    w = pathlib.Path(units[0].dir if units else bu[0].dir); [shutil.copy(w / f, d / f) for f in ("n8.s", "song.inc", "song.o")]; x = (d / "n8.s").read_text(); have = " ".join(re.findall(r"^\s*\.export(.*)$", x, re.M)); want = [q for q in DRIVER if not re.search(rf"\b{q}\b", have)]; (d / "n8.s").write_text(x + "\n.export " + ", ".join(want) + "\n")
    (d / "rom.cfg").write_text("""MEMORY { ZP: start=$10, size=$20; KZ: start=$30, size=$D0; VB: start=$100, size=$80; RAM: start=$200, size=$400;
 SNG: start=$6000, size=$6000, file="sng.bin"; SCR: start=$8000, size=$2000, file="b0.bin", fill=yes, fillval=$FF; DAT: start=$A000, size=$2000, file="b1.bin", fill=yes, fillval=$FF;
 PRG: start=$C000, size=$3FFA, file="fix.bin", fill=yes, fillval=$00; V: start=$FFFA, size=6, file="vec.bin"; }
SEGMENTS { ZEROPAGE: load=ZP, type=zp; KZP: load=KZ, type=zp; KVB: load=VB, type=bss; BSS: load=RAM, type=bss; BSS2: load=RAM, type=bss; KBSS: load=RAM, type=bss; DATA: load=SNG, type=ro; SCREENS: load=SCR, type=ro; DATA8: load=DAT, type=ro;
 FIXED: load=PRG, type=ro, align=256; CODE: load=PRG, type=ro; BODY: load=PRG, type=ro; DMC: load=PRG, type=ro, align=64; KERNEL: load=PRG, type=ro; VECT: load=V, type=ro; }
""")
    for f in ("n8", "kernel", "screens", "data"): subprocess.run(["ca65", "-g", "-I", str(d), "--bin-include-dir", str(d), "-o", str(d / (f + ".o")), str(d / (f + ".s"))], check=True)
    subprocess.run(["ld65", "-C", "rom.cfg", "-o", "x.bin", "-m", "rom.map", "-Ln", "rom.lbl"] + [f + ".o" for f in ("n8", "song", "kernel", "screens", "data")], check=True, cwd=d)
    fix = (d / "fix.bin").read_bytes() + (d / "vec.bin").read_bytes(); assert fix[:len(units[0].driver if units else bu[0].driver)] == next(iter(drv)), "the linked driver differs from the compiled one"; banks[0] = (d / "b0.bin").read_bytes(); banks[1] = (d / "b1.bin").read_bytes(); banks[total - 2], banks[total - 1] = fix[:BANK], fix[BANK:]
    P = [bytearray(banks.get(i, b"").ljust(BANK, b"\xff")) for i in range(total)]; L = {q.split()[2][1:]: int(q.split()[1], 16) for q in (d / "rom.lbl").read_text().splitlines()}; s = [sum(x) & 65535 for x in P]; o, oh, of = (L[k] - 0xA000 for k in ("suml", "sumh", "fill")); assert max(len(x) for x in P) == BANK
    for i in range(total):
        if i != 1: P[1][o + i], P[1][oh + i] = s[i] & 255, s[i] >> 8
    base = sum(P[1]); T, f = next((T, f) for T in range(65536) for f in [(T - base - (T & 255) - (T >> 8)) & 65535] if f < 510); P[1][o + 1], P[1][oh + 1], P[1][of], P[1][of + 1] = T & 255, T >> 8, min(f, 255), f - min(f, 255); assert sum(P[1]) & 65535 == T
    prg = b"".join(P); hd = bytearray(b"NES\x1a" + bytes([total // 2, 1, (mapper & 15) << 4 | 1, (mapper & 0xF0) | 8, mapper >> 8, 0, 0, 0, 0, 0, 0, 0])); out = pathlib.Path(out); out.write_bytes(bytes(hd) + prg + look.chr_rom()); return dict(rom=str(out), banks=total, used=n + 2, labels=L, dir=str(d), units=ub)
