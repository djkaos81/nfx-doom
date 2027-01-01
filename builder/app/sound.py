# SPDX-License-Identifier: GPL-2.0-or-later
"""sound.py WAD WORK OUT [WORKERS] : music and sound effects from the player's file -> OUT/parts.json, OUT/A5_*.bin, OUT/audio, as the last step wants them.
The notes come from the file: the MUS piece becomes a MIDI file, the importer gives every channel its part.  Ours are the instruments and how loud each part and each drum of a piece is (choices/music.json, choices/drums.json, a4/wad/drums.json)."""
import concurrent.futures, json, multiprocessing, os, pathlib, pickle, shutil, sys, tempfile
Pool = concurrent.futures.ProcessPoolExecutor
import portable
S = portable.H + '/parts/sound'; RECIPE = portable.H + '/choices/music.json'
PATHS = [S + '/' + p for p in 'a5/fx a4/wad a3/adaptive a3/player a3/voices a2/lib a2/importers a2/library renderer synthesis instruments a5'.split()]
PIECES = 'E1M1 E1M2 E1M3 E1M4 E1M5 E1M6 E1M7 E1M8 E1M9 INTER INTRO VICTOR'.split(); VOICES = dict(VICTOR=16, INTRO=16, INTER=14, E1M2=13, E1M8=13, E1M9=13)
FEW = dict(VICTOR=1, E1M2=2, E1M3=2, E1M8=2, E1M9=2, INTER=1); SINGLE = tuple('E1M1 E1M4 E1M6 E1M7 E1M8 E1M9 INTER INTRO VICTOR'.split()); SHORT = ('E1M2', 'E1M5'); ROOM = portable.H + '/choices/room.json'
CYMBALS = {52: 'China', 55: 'Splash', 59: 'Ride 2', 46: 'Open hat', 49: 'Crash', 51: 'Ride', 53: 'Ride bell', 57: 'Crash 2'}; HANGS = (49, 52, 55, 57)
RECIPE = portable.H + '/choices/music.json'
def ready(work):
    os.makedirs(work, exist_ok=True); tempfile.tempdir = work; os.environ['TMPDIR'] = work; first = ([] if os.environ.get('BUILDER_KEEP') else [portable.H + '/stand_in']) + PATHS; sys.path[:] = first + [p for p in sys.path if p not in first]; portable.install()
def notes(lumps, n, work):
    """the piece as the importer gives it, cymbals as parts of their own -> song"""
    import mus2mid, playlist as P, sounds
    P.BANK = sounds.bank(); f = 'D_%s.mid' % n; mus2mid.convert(lumps['D_' + n])[0].save(work + '/' + f); G, _ = P.convert((dict(file=f, title='D_' + n, loop=True, melody=0), work)); hits = {}; key = lambda d: int(d[1].split(':')[1])
    for t, d, v in G['drums']:
        k = key((t, d))
        if k in CYMBALS: hits.setdefault(k in HANGS, []).append((t, k, v))
    G['drums'] = [d for d in G['drums'] if key(d) not in CYMBALS]; G['tracks'] = [dict(t) for t in G['tracks']]; G['hits'] = hits; return G
def cymbals(G, length):
    """length: of the sound of each cymbal, in pictures; a stroke ends where the next one of its kind begins"""
    o = []
    for Q in G['hits'].values():
        ends = sorted(t for t, _, _ in Q)
        for k in sorted({k for _, k, _ in Q}):
            q = [(t, v) for t, i, v in Q if i == k]; top = max(v for _, v in q); o.append(dict(name=CYMBALS[k], instrument='cym-%d' % k, notes=[dict(t=t, d=max(1, min(length(k), next((e for e in ends if e > t), 10 ** 9) - t)), p=69, v=round(v / top, 4)) for t, v in q]))
    return o
FROM = ('frames', 'loop', 'bars', 'sections')
def arrange(G, R):
    L = lambda k: len(R['instruments']['cym-%d' % k]['zones'][0]['volume']); T = [dict(name=a['name'], notes=a['notes'], **r) for a, r in zip(G['tracks'] + cymbals(G, L), R['tracks'], strict=True)]
    return dict({k: G[k] for k in FROM}, tracks=T, instruments=R['instruments'], drums=[[t, d, R['drums'][d][repr(v)]] for t, d, v in G['drums']], **R['more'])
def arrangement(a):
    """a piece of the player's file in our arrangement: its notes, our instruments and loudness"""
    n, wad_, work = a; ready(work); import wad; return n, json.loads(json.dumps(arrange(notes(wad.lumps(wad_), n, work), json.load(open(RECIPE))['pieces'][n]), default=float))
def setting(A, kit=None):
    A.DRUMS = json.load(open(S + '/a4/wad/drums.json')); A.SHORT = SHORT; A.SINGLE = SINGLE; A.KIT = kit
def kit():
    """the drums as values for the voices (a5/drums, from CC0 recordings): the same for everybody, so they are kept in choices/drums.json; how loud each piece has them comes with its own strokes"""
    import kitlib as K, numpy as np; f = portable.H + '/choices/drums.json'
    def made(songs, over=None, known=None):
        J = json.load(open(f)); per = {k: {q: (known['per'][k][str(q)], max(h[2] for h in K.hits(S) if h[1] == q)) for q in {h[1] for h in K.hits(S)}} for k, S in songs.items()}
        return dict(gain=dict(J['gain']), bits={k: np.array(b) for k, b in J['bits']}, per=per, drums={q: dict(P=np.array(d['P']), T=[np.array(t) for t in d['T']], ap=np.array(d['ap']), n=d['n']) for q, d in J['drums']})
    K.make = made
def one(a):
    """one piece compiled; room: how large each table must be for all twelve"""
    n, song, kit, work, room = a; ready(work); import approved as A; setting(A, kit); b, r, e = A.one((n, song, A.silent(), room, VOICES.get(n, 12), 'q' if room is None else 'p'))
    if e: raise SystemExit(e)
    return n, b, r
def make(wad_, work, workers=4, note=print):
    X = Pool(workers, multiprocessing.get_context('spawn')); J = list(X.map(arrangement, [(n, wad_, work) for n in PIECES])); note('Arrangements of the music'); d = work + '/arrangements'; os.makedirs(d, exist_ok=True); [json.dump(q, open(d + '/' + n + '.json', 'w')) for n, q in J]; ready(work); import approved as A; setting(A); sys.path.insert(0, S + '/a5/drums'); kit(); J, _ = A.drums(J, 3, FEW, [''], ['']); note('Drums'); 
    told = lambda f: (note('Music ' + f.result()[0]), f.result())[1]; go = lambda room: {n: (b, r) for n, b, r in map(told, concurrent.futures.as_completed([X.submit(one, (n, q, A.KIT, work, room)) for n, q in J]))}; room = json.load(open(ROOM)) if os.path.exists(ROOM) and not os.environ.get('BUILDER_KEEP') else None
    if room is None: B = go(None); room = {k: max(r[k] for _, r in B.values()) for k in next(iter(B.values()))[1]}; json.dump(room, open(ROOM, 'w'))
    B = go(room); D = [pathlib.Path(B[n][0].dir) for n, _ in J]; o = pathlib.Path(work + '/sets'); o.mkdir(exist_ok=True)
    for f in ('fixed.bin', 'voices.bin', 'effects.bin'): assert all((d / f).read_bytes() == (D[0] / f).read_bytes() for d in D), f + ' differs between the pieces'
    A.objects(J, D, o); return o
def effect(a):
    """one recorded effect as the bytes the game holds.  How many streams it gets and how strong its noise is was found by listening tests in numbers (a5/fx/smooth.py): kept in choices/effects.json"""
    n, wad_, work, kept = a; ready(work); import build as B, wad, fast, stream as F, packed as C, smooth as M, measure as Q; F._chip = lambda T, v, z, d, S, once, same: fast.chip(T, v, z, d, S, once, same); M.icm = fast.icm; M.with_helpers(0, 0, 30.); r, x = wad.sound(wad.lumps(wad_)[n]); P2, store, count, play = F.P2, _noise, [0], F.play; played = play
    def p2(z, W, win):
        k = z.tobytes(); count[0] = 0
        if k not in store: F.play = play; store[k] = P2(z, W, win); F.play = played
        return store[k]
    F.P2 = p2
    x = x - x.mean(); x = x * C.gain(x, r); far = Q.distance; dry = M.dry
    if kept is None or len(kept) == 2:                                                   # the search: the weight of the changes from step to step, then the noise's loudness; how many streams was found before
        K = kept[0]; edge = M.fewest(x, r, K); best = []
        def distance(o, y): d = far(o, y); best.append(sum(d)); return d
        Q.distance = distance
        try: b = M.encode(x, r, K)
        finally: Q.distance = far; F.P2 = P2
        return n, K, b, (best.index(min(best)), edge)
    K, g, M.EDGE = kept; calls = [0]
    def once(*a): calls[0] += 1; return dry(*a) if calls[0] == 1 else 0.                 # only the first is needed; the others would be compared
    M.dry = once; Q.distance = lambda o, y: [0.] if count.__setitem__(0, count[0] + 1) or count[0] - 1 == g else [1.]
    try: return n, K, M.encode(x, r, K), (g, M.EDGE)
    finally: Q.distance = far; F.P2 = P2; M.dry = dry
_noise = {}
def effects(wad_, work, workers=4, note=print):
    """the recorded effects in place of the stand-ins -> folder with driver/ and pieces/"""
    import importlib, doom; X = Pool(workers, multiprocessing.get_context('spawn')); f = portable.H + '/choices/effects.json'; kept = json.load(open(f)); kept = {n: k[:2] for n, k in kept.items()} if os.environ.get('BUILDER_KEEP') else kept
    E = list(X.map(effect, [(n, wad_, work, kept.get(n)) for n in doom.ORDER])); os.environ.get('BUILDER_KEEP') and json.dump({n: (K, *g) for n, K, _, g in E}, open(f, 'w')); return {n: (K, b) for n, K, b, _ in E}
def together(E, sets, out, wad_, work):
    """driver/ and pieces/ with the recorded effects: main() of a5/fx/build.py, which finds the effects ready and links nothing yet"""
    ready(work); import build as B, hashlib; assert hasattr(B, 'source'), 'the wrong build.py'
    root = pathlib.Path(S); key = hashlib.sha256(b''.join((root / 'a5/fx' / f).read_bytes() for f in ('stream.py', 'packed.py', 'smooth.py'))).hexdigest(); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); pickle.dump({'key': key, **E}, open(out + '/effects.pkl', 'wb')); json.dump(dict(common={}, sets={n: {} for n in PIECES}), open(sets + '/MANIFEST.json', 'w'))
    def link(o, k, banks, to): d = pathlib.Path(out + '/none'); d.mkdir(exist_ok=True); [(d / f).write_bytes(b'') for f in ('music.bin', 'page.bin', 'fixed.bin', 'voices.bin', 'o.lbl', 'o.map', *('effects%d.bin' % b for b in banks))]; return d
    B.link = link; sys.argv = ['build.py', wad_, sets, out, '--take', '--smooth', '--banks', '17,18,19']; B.main(); p = pathlib.Path(out + '/driver/song.inc'); p.write_text(p.read_text() + 'FXSAFE = 1\nFXHELP = 1\nFXINC = 1210\n')              # no value changes while it is played, silent voices join, 30 steps a picture
def parts(src, out):
    """the finished set as parts for the last step (game/tools/audio_parts.py)"""
    sys.path.insert(0, portable.H + '/parts/game/tools'); import audio_parts; shutil.rmtree(out, ignore_errors=True); sys.argv = ['audio_parts.py', src, out]; audio_parts.main(); return out
def main(wad_, work, out, workers=4, note=print):
    ready(work); E = effects(wad_, work, workers); note('Sound effects'); sets = make(wad_, work, workers, note); Pool(1, multiprocessing.get_context('spawn')).submit(together, E, str(sets), work + '/sets-with-effects', wad_, work).result(); parts(work + '/sets-with-effects', out)
    X = Pool(1, multiprocessing.get_context('spawn')); import nesound; X.submit(nesound.main, wad_, work + '/arrangements', work + '/five', out + '/nes', workers).result(); note('Music and effects for the console\'s own voices'); return out
if __name__ == '__main__':
    a = [os.path.abspath(x) for x in sys.argv[1:]]
    main(*a[:3], int(sys.argv[4]) if len(sys.argv) == 5 else 4, lambda t: print('@', t, flush=True))
