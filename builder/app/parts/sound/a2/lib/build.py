# SPDX-License-Identifier: GPL-2.0-or-later
"""Tables + packed songs -> assembled driver and data; runs songs and reads the registers back."""
from pack import *; from sim import CPU
import tempfile, itertools, re
def by(l): l = [int(x) & 255 for x in l]; return "\n".join(".byte " + ",".join(map(str, l[i:i+24])) for i in range(0, len(l), 24)) + "\n"
FIXED = ("exp6", "exp4", "exptri", "viblo", "vibhi", "vibp", "frlo", "frhi", "aplo", "aphi", "nlevel", "alevel")                        # the same for every game
TABLES = ("mfrm", "matt", "mwav", "mvib", "mnxt", "mstp", "mrep", "mstart", "rstep", "rfrm", "ibase", "iflag", "iwav", "idet", "fixlo", "fixhi", "dmcrate", "dmcaddr", "dmclen")
def sample_bytes(k):
    """One-bit sample k of the drum kit as the console plays it: first bit lowest, 16n + 1 bytes."""
    from arrange import SMP, OFS
    b = np.packbits(np.asarray(SMP[OFS[k]:OFS[k + 1]], np.uint8), bitorder="little").tobytes(); assert len(b) % 16 == 1; return b
CAP = dict({k: 512 for k in TABLES[:7]}, **{k: 256 for k in TABLES[7:14]}, fixlo=128, fixhi=128, dmcrate=96, dmcaddr=96, dmclen=96)
def one_layout(t, tab, end, base=None):
    """The same data with every table at an address that does not depend on the song, so that all songs of a cartridge share one copy of the driver.
    The unused ends of the tables are filled with patterns, order lists and waveforms.  t: data of assemble(); returns (source text, bytes used from DATA on)."""
    size = lambda x: sum((2 if q[0] == ".word" else 1) * (q[1].split(";")[0].count(",") + 1) for q in (re.sub(r"^\w+:\s*", "", l.strip()).split(None, 1) for l in x.splitlines()) if len(q) == 2 and q[0] in (".byte", ".word"))
    cap = dict(CAP, late0=24, durtab=64, atttab=16, patl=448, path=448, phrl=256, phrh=256, wavel=64, waveh=64, songs=64); part = re.split(r"(?m)^(?=[A-Za-z_][A-Za-z0-9_]*:)", t); fix = {}; blob = []
    for x in part:
        if not x.strip(): continue
        n = x.split(":")[0]
        if n in cap: fix[n] = x
        elif re.match(r"[eq]\d+_\d+$|m\d+$|[am]\d+_\d+(_\d+)?$", n) and blob: blob[-1] += x                                                  # belongs behind what comes before it
        else: blob.append(x)
    if size(fix["songs"]) > 64: cap["songs"] = 128                                                    # an adaptive piece with its stingers; it has a driver of its own anyway
    assert set(cap) == set(fix), set(cap) ^ set(fix); at = DATA; put = []; hole = []; where = {}
    for n in sorted(cap, key=lambda n: (cap[n] % 256 != 0, -cap[n], n)):
        l = size(fix[n]); assert l <= cap[n], (n, l, cap[n]); two = n in TABLES[:7]; p0 = base if two else l                      # rows: the first set of 256 is only partly used, too
        if two:
            v = [int(x) & 255 for x in tab[n]]; hole.append((at + p0, at + 256)); hole.append((at + 256 + len(v) - 256, at + 512)); put += [(at, f"{n}:\n{by(v[:p0])}", p0), (at + 256, by(v[256:]), len(v) - 256)]
        else: hole.append((at + l, at + cap[n])); put.append((at, fix[n], l))
        where[n] = at; at += cap[n]
    hole = [h for h in hole if h[1] > h[0]]; top = at
    for x in sorted(blob, key=lambda x: -size(x)):
        l = size(x); h = min((h for h in hole if h[1] - h[0] >= l), key=lambda h: h[1] - h[0], default=None)
        if h: hole.remove(h); put.append((h[0], x, l)); h[1] - h[0] > l and hole.append((h[0] + l, h[1]))
        else: put.append((top, x, l)); top += l
    if top > end: raise OverflowError(f"{top - DATA} bytes, the window has {end - DATA}")
    out = ""; pos = DATA
    for a, x, l in sorted(put, key=lambda q: (q[0], q[2])):
        assert a >= pos, (hex(a), hex(pos), x[:20]); out += (f".res {a - pos}, $FF\n" if a > pos else "") + x; pos = a + l
    return out, top - DATA, sum(b - a for a, b in hole), {n: a for n, a in where.items()}
PAGE, STATE = 0x6000, 0x7E40                                                                              # work RAM of the music, and where the driver's own state begins in it
def paged(t, tab, base, top):
    """For a game with 16 KB banks at $8000 and 8 KB of work RAM at $6000: tables of envelopes and instruments into the RAM page, with as much music as fits up to top; the rest into the music's bank.
    The driver is built together with this music.  -> (source of the page, source of the bank, bytes used in the page, {table: address})"""
    size = lambda x: sum((2 if q[0] == ".word" else 1) * (q[1].split(";")[0].count(",") + 1) for q in (re.sub(r"^\w+:\s*", "", l.strip()).split(None, 1) for l in x.splitlines()) if len(q) == 2 and q[0] in (".byte", ".word"))
    index = ("late0", "durtab", "atttab", "patl", "path", "phrl", "phrh", "wavel", "waveh", "songs"); fix = {}; rest = {}; blob = []
    for x in re.split(r"(?m)^(?=[A-Za-z_][A-Za-z0-9_]*:)", t):
        if not x.strip(): continue
        n = x.split(":")[0]
        if n in TABLES: fix[n] = x
        elif n in index: rest[n] = x
        elif re.match(r"[eq]\d+_\d+$|m\d+$|[am]\d+_\d+(_\d+)?$", n) and blob: blob[-1] += x
        else: blob.append(x)
    at = PAGE; put = []; hole = []; where = {}
    for n in TABLES[:7]: v = [int(x) & 255 for x in tab[n]]; where[n] = at; hole += [(at + base, at + 256), (at + len(v), at + 512)]; put += [(at, f"{n}:\n{by(v[:base])}", base), (at + 256, by(v[256:]), len(v) - 256)]; at += 512
    def take(l, lim=None, whole=False):                                                                   # the smallest hole; a table stays inside one page of 256
        nonlocal at; q = [(h[1] - h[0], h, p) for h in hole for p in (h[0], (h[0] | 255) + 1) if p + l <= h[1] and (whole or p >> 8 == p + l - 1 >> 8)]
        if q: _, h, p = min(q); hole.remove(h); hole.extend(z for z in ((h[0], p), (p + l, h[1])) if z[1] > z[0]); return p
        p = at if whole or at >> 8 == at + l - 1 >> 8 else (at | 255) + 1
        if lim and p + l > lim: return None
        if p > at: hole.append((at, p))
        at = p + l; return p
    for n in sorted(fix, key=lambda n: -size(fix[n])):
        if n not in where: l = size(fix[n]); where[n] = p = take(l); put.append((p, fix[n], l))
    assert at <= top, f"tables of {at - PAGE} bytes, the page has {top - PAGE}"; bank = "".join(rest.values())
    for x in sorted(blob, key=lambda x: -size(x)):
        l = size(x); p = take(l, top, True)
        if p is None: bank += x
        else: put.append((p, x, l))
    out = ""; pos = PAGE
    for a, x, l in sorted(put, key=lambda q: (q[0], q[2])): assert a >= pos; out += (f".res {a - pos}, $FF\n" if a > pos else "") + x; pos = a + l
    return out, bank, at - PAGE, where
def sizes(t):
    """{label: bytes up to the next label} of a source text"""
    size = lambda x: sum((2 if q[0] == ".word" else 1) * (q[1].split(";")[0].count(",") + 1) for q in (re.sub(r"^\w+:\s*", "", l.strip()).split(None, 1) for l in x.splitlines()) if len(q) == 2 and q[0] in (".byte", ".word"))
    return {x.split(":")[0]: size(x) for x in re.split(r"(?m)^(?=[A-Za-z_][A-Za-z0-9_]*:)", t) if x.strip()}
def together(t, tab, base, top, room, loose=False):
    """Like paged(), for several sets of music that share one driver (fixed.bin and voices.bin are the same for all): every table that the driver names has the same address in every set.
    room: {table: bytes}, the most that any of the sets needs for it; the ends that a set does not use are filled with its patterns.  A set = its page.bin at $6000 and its music.bin in a bank of its own.
    loose: every table of the driver lies in the page, so that the rest can lie at any address of its bank.
    -> (source of the page, source of the bank, bytes used in the page, {table: address})"""
    size = lambda x: sum(sizes(x).values()) if re.match(r"\w+:", x) else 0
    fix = {}; blob = []; last = False
    for x in re.split(r"(?m)^(?=[A-Za-z_][A-Za-z0-9_]*:)", t):
        if not x.strip(): continue
        n = x.split(":")[0]
        if n in room: fix[n] = x; last = False; continue
        if last and not re.match(r"(?:[ophwl]\d|pat[lh]|phr[lh])", n): blob[-1] += x                                         # what may belong behind the text before it stays there
        else: blob.append(x)
        last = True
    rows, end = room.get("#rows", 256), room.get("#end", 512); names = [n for n in room if n[0] != "#"]; assert set(fix) == set(names), set(fix) ^ set(names); where = {}; put = []; at = PAGE; free = []
    for n in TABLES[:7]: v = [int(x) & 255 for x in tab[n]]; where[n] = at; free += [(at + rows, at + 256), (at + end, at + 512)]; put += [(at, f"{n}:\n{by(v[:base])}", base), (at + 256, by(v[256:]), len(v) - 256)]; at += 512
    def table(n):
        nonlocal at; l = size(fix[n]); r = room[n]; assert l <= r, (n, l, r); h = min((h for h in free if h[1] - h[0] >= r), key=lambda h: h[1] - h[0], default=None) if at < 0x8000 else None
        if h: a = h[0]; free.remove(h); free.append((a + r, h[1]))                                    # behind the rows of the envelopes, where no set needs the place
        else:
            if at < 0x8000 and at >> 8 != at + r - 1 >> 8: free.append((at, (at | 255) + 1)); at = (at | 255) + 1
            a = at; at += r
        where[n] = a; put.append((a, fix[n], l))
    inpage = [n for n in names if n not in TABLES[:7] and (loose or n in TABLES or n == "musbank")]
    for n in sorted(inpage, key=lambda n: (-room[n], n)): table(n)
    assert at <= top, f"tables of {at - PAGE} bytes, the page has {top - PAGE}"; at = 0x8000
    for n in sorted((n for n in names if n not in inpage and n not in TABLES), key=lambda n: (-room[n], n)): table(n)
    hole = []; pos_ = PAGE
    for a, _, l in sorted((q for q in put if q[0] < 0x8000 and q[2]), key=lambda q: q[0]): a > pos_ and hole.append((pos_, a)); pos_ = max(pos_, a + l)
    pos_ < top and hole.append((pos_, top)); pos_ = 0x8000
    for a, _, l in sorted((q for q in put if q[0] >= 0x8000 and q[2]), key=lambda q: q[0]): a > pos_ and hole.append((pos_, a)); pos_ = max(pos_, a + l)
    at = max(at, pos_)
    for x in sorted(blob, key=lambda x: -size(x)):
        l = size(x); h = min((h for h in hole if h[1] - h[0] >= l), key=lambda h: h[1] - h[0], default=None)
        if h: hole.remove(h); put.append((h[0], x, l)); h[1] - h[0] > l and hole.append((h[0] + l, h[1]))
        else: put.append((at, x, l)); at += l
    if at > 0xC000: raise OverflowError(f"{at - 0x8000} bytes of music, the bank has 16384")
    out = ["", ""]; pos = [PAGE, 0x8000]
    for a, x, l in sorted(put, key=lambda q: (q[0], q[2])): k = a >= 0x8000; assert a >= pos[k], (hex(a), hex(pos[k]), x[:30]); out[k] += (f".res {a - pos[k]}, $FF\n" if a > pos[k] else "") + x; pos[k] = a + l
    return out[0], out[1], pos[0] - PAGE, where
def assemble(tab, packed, loads, waves, nw, cfg=None, tag="x"):
    """tab: dict of the tables above; packed: pack.encode result; loads: per song a list of (wait, waveform, slot byte) and the loop index; waves: 32 values each."""
    tab.setdefault("mstp", [0] * len(tab["mfrm"])); tab.setdefault("mrep", [0] * len(tab["mfrm"]))
    tab.setdefault("iwav", [0] * len(tab["mstart"]))
    cfg = dict(cfg or {}); lay = cfg.pop("ONE_LAYOUT", 0); base = cfg.pop("ROWS", 0); start = lay or 0xC600; ram = cfg.get("RAMVOL"); bk = cfg.pop("BANKED", None)
    c = dict(EFFECTV=nw, PAGE2=0, PHASES=8, PHSHIFT=5, VSPEED=23, PREFETCH=3); c.update(cfg or {}); c.update(dict(BANKREG=bk["reg"], BANKM=bk["music"], BANKV=bk["voices"], **({"BANKCOPY": bk["copy"]} if bk.get("copy") else {}), **({"BANKE": bk["effects"]} if bk.get("effects") else {}), **({"SETS": 1} if c.get("_together") is not None else {})) if bk else {}); d = pathlib.Path(tempfile.gettempdir()) / "n8" / tag; d.mkdir(parents=True, exist_ok=True)
    (d / "song.inc").write_text(f"N_WAVE = {nw}\nWREG = ${WREG:x}\nWAVES = ${WAVES:x}\n" + "".join(f"{k} = {v}\n" for k, v in c.items() if k[0] != "_"))
    lab = lambda n, l: f"{n}:\n{by(l)}"; ex = FIXED + TABLES + ("durtab", "atttab", "patl", "path", "phrl", "phrh", "wavel", "waveh", "songs", "late0")
    head = ".export " + ", ".join(ex) + (", exp6rom, exp4rom" if ram else "") + "\n.segment \"FIXED\"\n" + "".join(lab(k, tab[k]) if not (ram and k in ("exp6", "exp4")) else f"{k} = ${ram + 256 * (k == 'exp4'):x}\n" + lab(k + "rom", tab[k]) for k in FIXED) + ".segment \"DATA\"\n"
    t = "".join(lab(k, tab[k]) if k != "dmcaddr" or cfg.get("KIT") else "dmcaddr:\n" + "".join(f".byte <((dmc{x} - $C000) / 64)\n" if x >= 0 else ".byte 0\n" for x in tab[k]) for k in TABLES)
    P, H = packed["pats"], packed["phr"]; ptrs = lambda n, k, pre: f"{n}l:\n" + "".join(f".byte <{pre}{i}\n" for i in range(k)) + f"{n}h:\n" + "".join(f".byte >{pre}{i}\n" for i in range(k))
    t += lab("late0", [1 + x for x in (packed.get("late") or [[0] * 24])[0]][:nw + 4])
    t += lab("durtab", packed["durs"] or [0]) + lab("atttab", packed["atts"] or [0]) + ptrs("pat", len(P), "p") + ptrs("phr", len(H), "h") + ptrs("wave", len(waves), "w") + "songs:\n" + "".join(f".word g{i}\n" for i in range(len(packed["orders"])))
    for i, (os, (ld, lp, *en)) in enumerate(zip(packed["orders"], loads)):
        only = c["_fx"].get(i) if c.get("_fx") else None                                             # effects that are only started voice by voice need no more than these voices
        if only is not None: t += f"g{i}:\n" + "".join(f"o{i}_{v}:\n{by(os[v][0])}.byte $FF, <e{i}, >e{i}\n" for v in only) + f"e{i}: .byte {packed['quiet']}, $FF, <e{i}, >e{i}\n"; continue
        t += f"g{i}: .word l{i}\n" + "".join(f".word o{i}_{v}\n" for v in range(len(os)))
        for v, (b, at, mk) in enumerate(os):
            if at is None: t += f"o{i}_{v}:\n{by(b)}" + f"q{i}_{v}: .byte $FF, <e{i}_{v}, >e{i}_{v}\n"      # no loop: silence for ever
            else:
                q = sorted([(at, 0, f"e{i}_{v}:\n")] + [(x, 1, f"a{i}_{v}_{k}:\n") for k, x in enumerate(mk)] + [(len(b), 2, "")]); t += f"o{i}_{v}:\n{by(b[:q[0][0]])}" + "".join(n + by(b[x:y[0]]) for (x, _, n), y in zip(q, q[1:])) + f".byte $FF, <e{i}_{v}, >e{i}_{v}\n"
        if any(at is None for _, at, _ in os): t += "".join(f"e{i}_{v}: .byte {packed['quiet']}, $FF, <e{i}_{v}, >e{i}_{v}\n" for v, (b, at, _) in enumerate(os) if at is None)
        lab_ = {}; [lab_.setdefault(x, []).append(f"m{i}_{k}:\n") for k, x in enumerate(en[0] if en else [])]; k = lp if lp is not None else None; short = lambda w, n, k: [0xE0, w] if k & 64 else [0xF0, n, k & 15, w] if k & 32 else [k << 4 | w, n] if w < 15 else [k << 4 | 15, n, w]      # solo.s: slot and wait share a byte
        if c.get("SOLO"): assert not lab_; ld = [short(*x) for x in ld]
        row = lambda l, j0: "".join("".join(lab_.get(j0 + j, [])) + by(x) for j, x in enumerate(l)) if lab_ else by(x for e in l for x in e)
        t += f"l{i}:\n" + row(ld[:k], 0) + f"m{i}:\n" + (row(ld[k:], k) if k is not None else ".byte $E0, 250\n" if c.get("SOLO") else ".byte 250, 0, 64\n") + (f".byte $FF, <m{i}, >m{i}\n" if c.get("SOLO") else f".byte <m{i}, >m{i}, $FF\n")
    t += "".join(lab(f"p{i}", x) for i, x in enumerate(P)) + "".join(lab(f"h{i}", x) for i, x in enumerate(H)) + "".join(lab(f"w{i}", x) for i, x in enumerate(waves))
    state = STATE - 192 if c.get("ROOMS") else STATE - 32 * bool(c.get("KIT"))                                      # the room's notes lie before the rest of the state
    apart = c["_borrow"] if c.get("_borrow") and bk and bk.get("effects") else None                       # the lists of the effects in a bank of their own; only their importance stays within reach of any bank
    if apart: c["_borrow"] = None
    if c.get("SOLO"): t += "mptr:\n.word patl, path, phrl, phrh, patl+192, path+192\n"; ex = tuple(x for x in ex if x not in ("patl", "path", "phrl", "phrh")) + ("mptr",); head = head.replace(" patl, path, phrl, phrh,", " mptr,")
    named = TABLES + ("late0", "durtab", "atttab", "patl", "path", "phrl", "phrh", "wavel", "waveh", "songs", "musbank") + tuple(c["_theme"][0] if c.get("_theme") else ()) + tuple(c["_borrow"][0] if c.get("_borrow") else ()); named = tuple(x for x in named if x not in ("patl", "path", "phrl", "phrh")) + ("mptr",) if c.get("SOLO") else named; room = c.get("_together")
    if bk and room is not None:                                                                       # one of several sets of music for one driver
        t += f"musbank: .byte {bk['music']}\n" + "".join(c[k][1] for k in ("_theme", "_borrow") if c.get(k)); z = sizes(t)
        if not isinstance(room, dict): room.append({**{n: z[n] for n in named}, "#rows": base, "#end": len(tab["mfrm"])}); room = room[-1]                 # first pass: only the sizes are asked for
        room = {**{n: room[n] for n in named}, **{n: v for n, v in room.items() if n[0] == "#"}}
        ex += ("musbank",); head = ".export musbank\n" + head; t, more, used_, fixed_ = together(t, tab, base, bk.get("top", state), room, bool(c.get("SOLO")))
    elif bk: t, more, used_, fixed_ = paged(t, tab, base, bk.get("top", state))
    elif lay: t, *used_ = one_layout(t, tab, lay, base); c["_"] = used_
    if bk: t += '.segment "MUSIC"\n' + more
    if c.get("_theme"): t += "" if room is not None else c["_theme"][1]; ex += tuple(c["_theme"][0]); [(d / f).write_text((R / "a3/adaptive" / f).read_text()) for f in ("adapt.s", "ambient.s", "car.s", "fx.s")]; c.get("ENGINE") and [(d / "engine.s").write_text((R / "a3/adaptive/engine.s").read_text()), (d / "engine.inc").write_text(c["_engine"])]; c.get("ROOMS") and (d / "room.s").write_text((R / "a2/driver/room.s").read_text()); head = ".export " + ", ".join(c["_theme"][0]) + "\n" + head                    # adaptive music: tables of states, sections and transitions
    if c.get("SOLO"): (d / "solo.s").write_text((R / "a2/driver/solo.s").read_text())
    if c.get("_borrow"): t += "" if room is not None else c["_borrow"][1]; ex += tuple(c["_borrow"][0]); head = ".export " + ", ".join(c["_borrow"][0]) + "\n" + head; (d / "borrow.s").write_text((R / "a2/driver/borrow.s").read_text())      # effects on borrowed voices
    if apart: q = apart[1].split("\n", 1); assert q[0].startswith("bs_prio:"); t += f'.segment "EXTRA"\n{q[0]}\n.segment "EFFECTS"\n{q[1]}'; c.get("STREAM") and (d / "stream.s").write_text((R / "a2/driver/stream.s").read_text()); ex += tuple(apart[0]); head = ".export " + ", ".join(apart[0]) + "\n" + head; (d / "borrow.s").write_text((R / "a2/driver/borrow.s").read_text())
    t = head + t; used = [] if cfg.get("KIT") else sorted({x for x in tab["dmcaddr"] if x >= 0}) if not lay else [0, 1, 2]
    if used: t += ".export " + ", ".join(f"dmc{x}" for x in used) + '\n.segment "DMC"\n' + "".join(".align 64\n" + lab(f"dmc{x}", sample_bytes(x)) for x in used)
    kb = bk.get("kit") if bk and cfg.get("KIT") else None; kown = kb is not None and kb not in (bk["voices"], bk.get("effects"))
    if cfg.get("KIT"):                                                                                    # the drum kit (a5/drums/kitlib.py): its bank (one of its own or that of the voices or effects), its samples between $C000 and $FFFF
        x, smp = cfg["_kit"]; kn = tuple(dict.fromkeys(re.findall(r"(?m)^(k(?:x0|x1|xn|sine|sa|sl|d_(?!none)\w+)):", x))); ex += kn; t = ".export " + ", ".join(kn) + "\n" + t + '.segment "%s"\n' % ("KITB" if kown else "BODY" if kb == bk["voices"] else "EFFECTS") + x + '.segment "DMC"\n' + smp; (d / "drum.s").write_text((R / "a2/driver/drum.s").read_text())
        with open(d / "song.inc", "a") as f: f.write(f"BANKK = {kb}\n.macro KITSEGMENT\n.segment \"{'KITB' if kown else 'BODY' if kb == bk['voices'] else 'EFFECTS'}\"\n.endmacro\n")
    (d / "song.s").write_text(t)
    if bk: conf = f"MEMORY {{ ZP: start=${bk.get('zp', 16):x}, size=$20; RAM: start=${bk.get('ram', 0x200):x}, size=$400; WORK: start=${state:x}, size=${0x8000 - state:x}; PAGE: start=${PAGE:x}, size=${state - PAGE:x}, file=\"page.bin\"; MUS: start=$8000, size=$4000, file=\"music.bin\"; VOI: start=$8000, size=$4000, file=\"voices.bin\"; {'EFF: start=$8000, size=$4000, file="effects.bin"; ' if apart else ''}{'KITM: start=$8000, size=$4000, file="kit.bin"; ' if kown else ''}PRG: start=$C000, size=$3F00, file=\"fixed.bin\"; }}\nSEGMENTS {{ ZEROPAGE: load=ZP, type=zp; BSS: load=RAM, type=bss; BSS2: load=WORK, type=bss; DATA: load=PAGE, type=ro; MUSIC: load=MUS, type=ro; EXTRA: load=PRG, type=ro, optional=yes; BODY: load=VOI, type=ro; {'EFFECTS: load=EFF, type=ro; ' if apart else ''}{'KITB: load=KITM, type=ro, align=256; ' if kown else ''}FIXED: load=PRG, type=ro, align=256; CODE: load=PRG, type=ro; DMC: load=PRG, type=ro, align=64, optional=yes; }}\n"
    else: conf = f"MEMORY {{ ZP: start=$10, size=$20; RAM: start=$200, size=$5FE; SNG: start=${DATA:x}, size=${start - DATA:x}, file=%O; PRG: start=${start:x}, size=${0xFF00 - start:x}, file=%O; }}\nSEGMENTS {{ ZEROPAGE: load=ZP, type=zp; BSS: load=RAM, type=bss; BSS2: load=RAM, type=bss; DATA: load=SNG, type=ro; EXTRA: load=SNG, type=ro, optional=yes; FIXED: load=PRG, type=ro, align=256; CODE: load=PRG, type=ro; BODY: load=PRG, type=ro; DMC: load=PRG, type=ro, align=64, optional=yes; }}\n"
    (d / "c.cfg").write_text(conf)
    (d / "n8.s").write_text((R / "a2/driver/n8.s").read_text().replace('.include "song.inc"', '.include "song.inc"\n.import ' + ", ".join(ex), 1))
    for a in ("n8", "song"): subprocess.run(["ca65", "-g", "-I", str(d), "-o", str(d / (a + ".o")), str(d / (a + ".s"))], check=True)
    subprocess.run(["ld65", "-C", "c.cfg", "-o", str(d / "o.bin"), "-m", str(d / "o.map"), "-Ln", str(d / "o.lbl"), str(d / "n8.o"), str(d / "song.o")], check=True, cwd=d)
    if bk: at = {n: int(a, 16) for a, n in re.findall(r"al (\w+) \.(\w+)", (d / "o.lbl").read_text())}; assert all(at[k] == v for k, v in fixed_.items()), "a table is not at its place"; return d, dict(BANKED=bk, PAGE=used_, **{k.upper(): (d / f"{k}.bin").stat().st_size for k in ("music", "voices", "fixed") + (("effects",) if apart else ()) + (("kit",) if kown else ())}, DATA=used_)
    if lay: at = {n: a for a, n in re.findall(r"al (\w+) \.(\w+)", (d / "o.lbl").read_text())}; assert all(int(at[k], 16) == v for k, v in used_[2].items()), "a table is not at its fixed place"
    seg = {}
    for l in (d / "o.map").read_text().splitlines():
        p = l.split()
        if len(p) >= 4 and "=" not in l and p[0] in ("CODE", "BODY", "DATA", "EXTRA", "BSS", "FIXED", "ZEROPAGE") and p[0] not in seg: seg[p[0]] = int(p[3], 16)
    seg["DATA"] += seg.get("EXTRA", 0); seg["START"] = start; return d, seg
class Player:
    def __init__(s, d, seg, song=0):
        if seg.get("BANKED"): s.start = s.banked(d, seg["BANKED"], song); return
        L = {l.split()[2][1:]: int(l.split()[1], 16) for l in (d / "o.lbl").read_text().splitlines()}; s.L = L; b = np.frombuffer((d / "o.bin").read_bytes(), np.uint8); s.cpu = CPU(); n = seg["DATA"]; s.cpu.m[DATA:DATA + n] = b[:n]; st = seg.get("START", 0xC600); s.cpu.m[st:st + len(b) - n] = b[n:]; ("exp6rom" in L) and s.cpu.m.__setitem__(slice(L["exp6"], L["exp6"] + 512), s.cpu.m[L["exp6rom"]:L["exp6rom"] + 512].copy()); s.start = s.cpu.call(L["init"], song)[0]
    def banked(s, d, bk, song):
        s.L = {l.split()[2][1:]: int(l.split()[1], 16) for l in (d / "o.lbl").read_text().splitlines()}; s.cpu = CPU(); b = lambda k: np.frombuffer((d / f"{k}.bin").read_bytes(), np.uint8); s.banks = np.zeros((256, 16384), np.uint8)
        for k, n in (("music", bk["music"]), ("voices", bk["voices"])) + ((("effects", bk["effects"]),) if bk.get("effects") else ()) + ((("kit", bk["kit"]),) if (d / "kit.bin").exists() and bk.get("kit") not in (None, bk["voices"], bk.get("effects")) else ()): x = b(k); s.banks[n, :len(x)] = x
        x = b("page"); s.cpu.m[PAGE:PAGE + len(x)] = x; x = b("fixed"); s.cpu.m[0xC000:0xC000 + len(x)] = x; s.cpu.m[0x8000:0xC000] = 0; s.cpu.bank(s.banks, bk["reg"]); return s.cpu.call(s.L["init"], song)[0]
    def frame(s): c, l = s.cpu.call(s.L["play"]); return c + 6, l
    def run(s, n):
        cy = []; per = []
        for _ in range(n): c, l = s.frame(); cy.append(c); per.append(l)
        return np.array(cy), per
def state(per, nw):
    """Register contents after every picture: (pictures, 512 expansion bytes), (pictures, 24 console bytes)."""
    m = np.zeros(512, np.uint8); g = np.zeros(24, np.uint8); A = np.zeros((len(per), 512), np.uint8); G = np.zeros((len(per), 24), np.uint8)
    for u, l in enumerate(per):
        for a, v in l:
            if a >= WAVES: m[a - WAVES] = v
            elif 0x4000 <= a < 0x4018: g[a - 0x4000] = v
        A[u] = m; G[u] = g
    return A, G
