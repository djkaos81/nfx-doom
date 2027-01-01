# SPDX-License-Identifier: GPL-2.0-or-later
"""A folder of MIDI files -> ready ROMs of the N8 sound module.
usage: playlist.py OUT_FOLDER SOURCE [--name MYMUSIC] [--build TEXT] [--no-instruments] [--check] [--also LIBRARY.json]
SOURCE is a folder (.mid, .midi, .fur and .json songs, in the order of their names) or a list in JSON:
  {"name": "MYMUSIC", "tracks": [{"file": "a.mid", "title": "...", "source": "...", "loop": true, "melody": 4, "map": {"3": "gs048"}, "cut": [95.5]}, ...]}
  title, source: shown by the player; loop: the piece starts again at once (also set by a "loopstart" marker); melody: dB by which melody lines are lifted; map: channel or track -> instrument; kits: false plays every drum kit as the old standard drums; cut: own places to divide a long piece, in seconds
  voices: how many voices the piece may use, echo included (4 to 16; the rest stays silent, for effects); what gives way is chosen by musical importance and listed in the report ("strict": true: nothing is chosen, notes are lost only where no voice is left)
  room: "room", "hall", "cave" or "outdoors": an echo played by the engine; layers: false keeps second layers only on piano and harp (needed by most pieces with a room); transpose: semitones for the whole piece, without drums; drums: loudness of the drums in dB, or false; touch: soft notes of pianos, guitars, basses and brass get a duller sound of their own; deep: low parts of one note at a time use two voices, which removes most of the buzz of low notes
  parts: {"3": {...}, "Flute": {...}}: settings for a channel or a named part: instrument, volume (dB), transpose, velocity (1 = as it is, 0.5 = flatter, 2 = steeper), keep (-2 to 2: less or more important), role ("melody", "counter", "bass", "inner"),
         console ("pulse1", "pulse2" or "triangle": the part moves to the console's own voice), omit (true)
What it does: converts, picks the instruments of the General MIDI set, divides pieces that do not fit into 24 KB at a quiet bar line, lets pieces share instruments where that saves memory, fills the banks,
makes a second ROM if one is not enough, and writes OUT/NAME1.NES ..., OUT/report.txt and OUT/report.json."""
import sys, json, pathlib, argparse, re, collections; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from cart import *; sys.path.insert(0, str(R / 'a3/voices')); import sounds, make_a2, allocate, ambience, touch, bass
def pretty(n): return re.sub(r"\s+", " ", re.sub(r"[_\-]+", " ", re.sub(r"^\d+[\s_.\-]+", "", n))).strip().title()
def convert(a):
    """One file -> (song, what the converter said)."""
    e, path = a; p = pathlib.Path(path) / e["file"]; k = p.suffix.lower()
    if k in (".mid", ".midi"):
        S, r = midi.load(str(p), BANK, {str(x): y for x, y in e.get("map", {}).items()}, title=e.get("title"), kits=e.get("kits", True), **({"melody": e["melody"]} if "melody" in e else {})); marked = any(x == "loopstart" for x, _ in S.get("sections", []))
        for t in S["tracks"]:                                                                          # the loudest note of a part sets its gain
            v = S["instruments"][t["instrument"]].get("velocity") or 1.; m = max(n["v"] for n in t["notes"]); t["gain"] *= m ** v; t["notes"] = [dict(n, v=round(n["v"] / m, 4)) for n in t["notes"]]
        S, r["strengthened"] = midi.strengthen(S, 3); S = dict(S, loop=S["loop"] if marked else 0 if e.get("loop") else None)
    elif k == ".fur": import fur, furnace; S, r = furnace.to_song(fur.read(str(p)), BANK); r = dict(warnings=furnace.text(r).splitlines())
    else: S, r = json.load(open(p)), dict(warnings=[])
    S["title"] = e.get("title") or (S["title"] if k == ".json" else pretty(p.stem)); S["source"] = e.get("source", "")
    if set(e) & {"voices", "room", "layers", "transpose", "drums", "parts", "touch", "deep"}: r = dict(r, warnings=list(r.get("warnings", []))); S = settings(dict(S, instruments=dict(S["instruments"])), e, r["warnings"])
    return S, r
def console(t, kind, song):
    """A part on one of the console's own voices: one note at a time, the highest (the lowest on the triangle)."""
    tri = kind == "triangle"; out = []; m = {}
    for n in t["notes"]:
        if n["t"] not in m or (n["p"] < m[n["t"]]["p"]) == tri: m[n["t"]] = n
    for _, n in sorted(m.items()):
        if out: out[-1]["d"] = min(out[-1]["d"], n["t"] - out[-1]["t"])
        out.append(dict(t=n["t"], d=n["d"], p=n["p"] + 12 * max(0, -int((n["p"] - 33) // 12)), v=1. if tri else round(max(.2, min(1., t["gain"] * n["v"] / .06)), 3), vol=[15] if tri else [11, 14, 15, 15, 14, 13, 13, 12, 12, 11, 11, 10], **({"bend": n["bend"]} if n.get("bend") else {}), **({} if tri else {"duty": [1, 1, 2]})))
    return dict(kind="triangle" if tri else "pulse", channel=dict(pulse1=0, pulse2=1, triangle=2)[kind], name=t["name"], notes=[n for n in out if n["d"] > 0]), len(t["notes"]) - len(out)
def settings(S, e, says):
    """The person's own choices for a piece."""
    P = {str(k).lower(): v for k, v in (e.get("parts") or {}).items()}; T = []; nat = list(S.get("native") or []); roles_ = {}; used = set(); up = e.get("transpose", 0)
    for t in S["tracks"]:
        k = next((k for k in (str(t.get("channel", "")), t["name"].strip().lower()) if k in P), None); q = P.get(k, {}); used.add(k); perc = S["instruments"][t["instrument"]].get("category") == "percussion"
        if q.get("omit"): says.append(f"{t['name']}: left out as you asked, {len(t['notes'])} notes"); continue
        t = dict(t)
        if q.get("instrument"):
            if q["instrument"] not in BANK: raise SystemExit(f"{t['name']}: there is no instrument '{q['instrument']}'")
            t["instrument"] = q["instrument"]; S["instruments"][q["instrument"]] = BANK[q["instrument"]]
        if q.get("volume"): t["gain"] *= 10 ** (q["volume"] / 20)
        if q.get("velocity"): t["notes"] = [dict(n, v=round(n["v"] ** q["velocity"], 4)) for n in t["notes"]]
        if (d := q.get("transpose", 0) + (0 if perc else up)): t["notes"] = [dict(n, p=n["p"] + d) for n in t["notes"]]
        if q.get("keep"): t["keep"] = max(-2, min(2, int(q["keep"])))
        if q.get("role"): roles_[t["name"]] = q["role"]
        if q.get("console"): n, lost = console(t, q["console"], S); nat.append(n); says.append(f"{t['name']}: played by the console's {q['console']}, one note at a time" + (f"; {lost} notes of chords left out" if lost else "")); continue
        T.append(t)
    says += [f"parts: there is no channel or part '{k}'" for k in P if k not in used]
    if len({n["channel"] for n in nat}) < len(nat): raise SystemExit(f"{S['title']}: two parts on the same console voice")
    S = dict(S, tracks=T, instruments={t["instrument"]: S["instruments"][t["instrument"]] for t in T}, roles=roles_, **({"native": nat} if nat else {})); d = e.get("drums")
    if d is not None and d is not True: S["drums"] = [] if d is False else [(t, k, v * 10 ** (d / 20)) for t, k, v in S["drums"]]
    if e.get("layers") is False: S = ambience.lean(S)
    if e.get("touch"): S, r = touch.touch(S); says.append("soft notes with a duller sound: " + (", ".join(f"{k.strip()} {n}" for k, n in r.items()) or "none"))
    room = e.get("room"); taps = len(ambience.SPACES[room]) if room else 0; nv = max(4, min(16, int(e.get("voices", 16)))) - taps
    if not e.get("strict") and ("voices" in e or room) and allocate.voices(allocate.requests(S)) > 0:
        S, r = allocate.reduce(S, nv); says.append(f"{r['asked']} notes at once on {nv} voices: {r['omitted']} of {r['notes']} notes left out, {r['shortened']} end early; melody {r['melody']}, bass {r['bass']}"); S["changes"] = r["changes"]
    if "voices" in e: S["max_voices"] = nv + taps                                                         # the compiler too keeps to these voices; the others stay silent and free for effects
    if e.get("deep"): S, made = bass.deep(S, room=nv); says.append("low parts on two voices, without the buzz of the steps: " + (", ".join(made) or "none"))
    if room: S, r = ambience.echo(S, room, nv + taps); says.append(f"{room}: echo of {', '.join(r['parts'])}")
    return S
def part(S, a, b):
    """The pictures a to b as a piece of its own."""
    T = [dict(t, notes=[dict(x, t=x["t"] - a, d=min(x["d"], b - x["t"])) for x in t["notes"] if a <= x["t"] < b]) for t in S["tracks"]]; T = [t for t in T if t["notes"]]
    return dict(S, frames=b - a, loop=None, sections=[], tracks=T, instruments={t["instrument"]: S["instruments"][t["instrument"]] for t in T}, drums=[(t - a, k, v) for t, k, v in S["drums"] if a <= t < b], native=[dict(t, notes=[dict(x, t=x["t"] - a, d=min(x["d"], b - x["t"])) for x in t["notes"] if a <= x["t"] < b]) for t in S.get("native") or []], bars=sorted({0, *[x - a for x in S["bars"] if a <= x < b]}))
def quiet_bar(S, share=.5):
    """A bar line near the wanted place over which few notes are held and at which many voices change."""
    N = [(x["t"], x["t"] + x["d"]) for t in S["tracks"] for x in t["notes"]]; F = S["frames"]; best = min((b for b in S["bars"] if .15 * F < b < .85 * F), key=lambda b: 3 * sum(s < b - 4 and e > b + 4 for s, e in N) + 40 * abs(b / F - share) - 4 * sum(1 for t in S["tracks"] if min((abs(x["t"] - b) for x in t["notes"][:1]), default=999) < 60), default=None)
    return best or F // 2
def fit(a):
    """A piece -> the piece or its parts, each small enough for one group of banks."""
    i, S, cut, says = a; todo = [S]
    if cut: q = [0] + [min(S["bars"], key=lambda b: abs(b - c * FPS)) for c in cut] + [S["frames"]]; todo = [part(S, a, b) for a, b in zip(q, q[1:])]
    out = []
    while todo:
        Z = todo.pop(0); u = compile_unit((f"f{i}_{len(out)}", [Z], False))
        if not isinstance(u, str): out.append(Z); continue
        if Z["frames"] < 600: raise OverflowError(f"{S['title']}: {u}")
        b = quiet_bar(Z); todo[:0] = [part(Z, 0, b), part(Z, b, Z["frames"])]; says.append(f"divided at {b / FPS:.1f} s: {u}")
    if len(out) > 1: out = [dict(Z, title=f"{S['title'][:19].strip()} {k + 1}/{len(out)}") for k, Z in enumerate(out)]
    return out, says
def main():
    global BANK
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("out"); a.add_argument("source"); a.add_argument("--name"); a.add_argument("--build", default=""); a.add_argument("--no-instruments", action="store_true"); a.add_argument("--check", action="store_true", help="run every piece in the simulator: processor load for the report"); a.add_argument("--also"); a.add_argument("--units", help="also write the song groups for a3/tests/rom_songs.py"); a = a.parse_args(); src = pathlib.Path(a.source)
    M = dict(tracks=[dict(file=p.name) for p in sorted(src.iterdir()) if p.suffix.lower() in (".mid", ".midi", ".fur", ".json")]) if src.is_dir() else json.load(open(src)); base = src if src.is_dir() else src.parent; name = re.sub(r"[^A-Z0-9]", "", (a.name or M.get("name") or "MUSIC").upper())[:7]; out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True); BANK = sounds.bank()
    if a.also: j = json.load(open(a.also)); BANK.update({I.get("key") or I["name"].lower(): I for I in (j if isinstance(j, list) else j["instruments"])})
    if not M["tracks"]: raise SystemExit("no songs found")
    with Pool(4) as p:
        C = p.map(convert, [(e, str(base)) for e in M["tracks"]], 1); P = p.map(fit, [(i, S, e.get("cut"), []) for i, ((S, _), e) in enumerate(zip(C, M["tracks"]))], 1)
    songs = [Z for q, _ in P for Z in q]; U = pack_units(songs, check=a.check); a.units and __import__("pickle").dump(U, open(a.units, "wb")); W = [] if a.no_instruments else browser(make_a2.instruments()); order = sorted([(i, k) for i, u in enumerate(U) for k in range(len(u.ids))], key=lambda x: U[x[0]].ids[x[1]])
    # ROMs: the pieces keep their order; a group of pieces that share banks stays together
    banks = lambda u: -(-len(u.data) // BANK_SIZE); room = 64 - 2 - 2 - 12; roms = [[]]; used = 0
    for i in sorted(range(len(U)), key=lambda i: min(U[i].ids)):
        if used + banks(U[i]) > room or sum(len(U[j].ids) for j in roms[-1]) + len(U[i].ids) > 68: roms.append([]); used = 0
        roms[-1].append(i); used += banks(U[i])
    rep = []; files = []
    for n, q in enumerate(roms):
        tr = sorted([(q.index(i), k) for i, k in order if i in q], key=lambda x: U[q[x[0]]].ids[x[1]]); f = out / f"{name}{n + 1}.NES"; use = [U[i] for i in q]
        try: r = link(use, W, tr, f, make_a2.info(a.build or name), tag=f"pl{n}"); extra = bool(W)
        except OverflowError: r = link(use, [], tr, f, make_a2.info(a.build or name), tag=f"pl{n}"); extra = False
        files.append(dict(rom=f.name, banks_used=r["used"], banks=r["banks"], instruments=extra, tracks=[use[u].songs[s]["title"] for u, s in tr]))
    for (S, r), (q, says), e in zip(C, P, M["tracks"]):
        w = r.get("warnings", []); rep.append(dict(file=re.sub(r"^[0-9a-f]{8}-", "", e["file"]), title=S["title"], seconds=round(S["frames"] / FPS, 1), parts=len(q), says=list(w) + says, tracks={t["name"]: t["instrument"] for t in S["tracks"]}))
    for (S, r), e in zip(C, M["tracks"]):
        if S.get("changes"): f = out / (re.sub(r"[^A-Za-z0-9]+", "-", S["title"]).strip("-") + "-changes.csv"); w = __import__("csv").DictWriter(open(f, "w", newline=""), list(S["changes"][0])); w.writeheader(); w.writerows(S["changes"])
    size = []
    for u in U:
        for k, i in enumerate(u.ids):
            z = dict(title=u.songs[k]["title"], seconds=round(u.songs[k]["frames"] / FPS, 1), group_bytes=len(u.data), shared_with=len(u.ids) - 1, notes_left_out=u.dropped[k])
            if a.check: z.update({x: u.report[k][x] for x in ("cpu_average", "cpu_99", "cpu_most", "notes")})
            size.append((i, z))
    size = [z for _, z in sorted(size, key=lambda q: q[0])]; json.dump(dict(roms=files, songs=rep, pieces=size), open(out / "report.json", "w"), indent=1); T = ["ROMS"]
    for f in files: T += [f"{f['rom']}: {f['banks'] * 8} KB, {f['banks_used'] * 8} KB used, {len(f['tracks'])} pieces" + ("" if f["instruments"] else ", no room for the instrument page")]
    T += ["", "PIECES (length, KB with instruments, processor on average / busiest hundredth / most, notes left out)"] + [f"{z['title'][:26]:26s} {int(z['seconds']) // 60}:{int(z['seconds']) % 60:02d} {z['group_bytes'] / 1024:6.1f} KB" + (f" with {z['shared_with']} more" if z["shared_with"] else "") + (f"  {z['cpu_average']}% / {z['cpu_99']}% / {z['cpu_most']}%" if a.check else "") + f"  {z['notes_left_out']}" for z in size] + ["", "WHAT THE CONVERTER CHANGED OR COULD NOT DO"]
    for r in rep: T += [r["title"] + (":" if r["says"] else ": nothing")] + ["  " + str(x) for x in r["says"]]
    (out / "report.txt").write_text("\n".join(T) + "\n"); print("\n".join(T)); return U
if __name__ == "__main__": main()
