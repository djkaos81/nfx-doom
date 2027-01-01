# SPDX-License-Identifier: GPL-2.0-or-later
"""nesound.py WAD ARRANGEMENTS WORK OUT [WORKERS] : music and effects for the console's own five channels (a5/nes), made from the player's file: what a5/nes/deliver.py writes.
Kept is one of four ways and one strength for each effect (choices/nes-effects.json; the search listens to all of them), and how the console's channels sound (choices/nes-voices.json, measured from the sound model, the same for everybody)."""
import json, os, pathlib, shutil, subprocess, sys, types
import portable, sound
def tools(work, songs='.'):
    """nes.py asks a shell to copy three files and to call assembler and linker"""
    sound.ready(work); p = sound.S + '/a5/nes'; p in sys.path or sys.path.insert(0, p); import nes; nes.A = pathlib.Path(songs); go = subprocess.run
    def run(command, shell, cwd, **k):
        assert command.startswith('cp ../nes5.s ../conf.inc ../tables.inc . && '); r = None; [shutil.copyfile(str(cwd) + '/../' + f, str(cwd) + '/' + f) for f in ('nes5.s', 'conf.inc', 'tables.inc')]
        for c in command.split(' && ')[1:]:
            r = go(c.split(), cwd=cwd, **k)
            if r.returncode: break
        return r
    nes.subprocess = types.SimpleNamespace(run=run); return nes
def effect(a):
    n, wad_, work, way, drive = a; tools(work); import nesfx as F, wad, numpy as np; X = F.X; z = {k: np.array(v) for k, v in json.load(open(portable.H + '/choices/nes-voices.json')).items()}; A, B, HA, HB = (z[k] for k in ('A', 'B', 'HA', 'HB'))
    F.setup(A, B); x = wad.sound(wad.lumps(wad_)[n])[1]; ref = float(B.sum(1).max()); s = np.sort(X.power(X.spectra(x)).sum(1))[-3:].mean(); x = x * np.sqrt(max(float(np.median(A[1].sum(1))), 1e-9) * 1.15 / s) * drive
    if way == 'old': w, h, _ = X.fit(x, A, B, ref, switch=True); P, N = [(k, round(v * 15 / 63), int(np.argmin(abs(X.PITCH.astype(int) - q)))) for k, v, q in w], [(round(v * 15 / 63), z) for v, z in h]
    elif way == 'fit': P, N, _ = F.fit(x, A, B, ref)
    else: P, N, _ = F.calm(x, A, B, HA, HB, ref, 1. if way == 'v1' else .4)
    return n, F.write(P, N)
def main(wad_, songs, work, out, workers=4):
    import multiprocessing; tools(work, songs); import pieces, nesfx as F
    with sound.Pool(workers, multiprocessing.get_context('spawn')) as X: J = {n: dict(lists=[list(map(int, l)) for l in L]) for n, L in X.map(effect, [(n, wad_, work, *q) for n, q in json.load(open(portable.H + '/choices/nes-effects.json')).items()])}
    O = pathlib.Path(out); shutil.rmtree(O, ignore_errors=True); O.mkdir(parents=True); B = pieces.B; D = pieces.build({k: B[k](double=8) if k == 'E1M1' else B[k]() for k in B}, fx=F.tables_fx(J), out=work + '/nes5'); P = {k: (d / 'page.bin').read_bytes() for k, d in D.items()}
    labels = {k: {x.split()[2]: int(x.split()[1], 16) for x in (d / 'o.lbl').read_text().splitlines()} for k, d in D.items()}; n, = {l['.__CODE_SIZE__'] for l in labels.values()}; fx, = {(d / 'fx.bin').read_bytes() for d in D.values()}
    at = [i for i in range(n) if len({p[i] for p in P.values()}) > 1]; first = P['E1M1'][:n]                        # the few bytes of the program that differ from piece to piece
    for k, p in P.items(): (O / (k + '.song.bin')).write_bytes(p[n:])
    for f, b in (('program', first), ('effects', fx), ('samples', pieces.DRUMS()['bin']), ('addresses', b''.join(bytes(P[k][i] for i in at) for k in P))): (O / (f + '.bin')).write_bytes(b)
    (O / 'addresses.json').write_text(json.dumps(dict(places=[0x6000 + i for i in at], order=list(P))))
if __name__ == '__main__':
    a = [os.path.abspath(x) for x in sys.argv[1:5]]; main(*a, int(sys.argv[5]) if len(sys.argv) > 5 else 4)
