# SPDX-License-Identifier: GPL-2.0-or-later
"""From the storage tools (phase3/m20/source/doom/audio_link.py), for sets-5: page of 7,712 bytes, driver's memory from $7E20, drum kit in the bank of the voices.
python3 audio_link.py PARTS PLACES.json OUT: called by tools/fit.py when every part read in place has its address.
Links A5's music and effects (phase3/a5/INTERFACE.md, copied to PARTS/audio) for these places: driver, voices, effects, and page and music of each piece.  Writes the parts' files and exports.inc into OUT."""
import json, os, re, shutil, subprocess, sys
PIECES = dict(INTER='intermission', INTRO='title', VICTOR='ending', **{'E1M%d' % i: 'E1M%d' % i for i in range(1, 10)})
CALLS = 'music_play', 'music_tick', 'music_fx', 'music_stop'; MORE = 'musbank', 'fxlean', 'kitdry'
def run(*c, cwd):
    r = subprocess.run(c, cwd=cwd, capture_output=True, text=True); t = r.stdout + r.stderr
    if r.returncode or 'Warning' in t: raise SystemExit(' '.join(c) + '\n' + t)
def effects(src):
    """segments of the recorded effects (interface 1.3), each a part of its own 'sound effect NN'; none in older sets"""
    return re.findall(r'(?m)^\.segment "FX_(\d\d)"', open(src + '/driver/sound.s').read())
def pieces(src): return [n for n in PIECES if os.path.exists('%s/pieces/%s.s' % (src, n))]
def link(src, place, out):
    """place: name of a part -> (bank, address); parts: 'sound driver', 'sound driver, voices', 'sound effects', 'sound effect NN', 'NAME music'"""
    os.makedirs(out, exist_ok=True); inc = open(src + '/driver/song.inc').read()
    for name, part in (('BANKV', 'sound driver, voices'), ('BANKE', 'sound effects')): inc, n = re.subn(r'(?m)^%s = \d+$' % name, '%s = %d' % (name, place[part][0]), inc); assert n == 1, name
    inc, n = re.subn(r'(?m)^BANKK = \d+$', 'BANKK = %d' % place['sound driver, voices'][0], inc); assert n == 1
    shutil.copytree(src + '/driver', out + '/driver', dirs_exist_ok=True); open(out + '/driver/song.inc', 'w').write(inc); O = []      # ca65 looks beside the source first: so a copy of all of it, with our bank numbers
    for n, f in [(n, '%s/driver/%s.s' % (out, n)) for n in ('n8', 'sound')] + [(n, '%s/pieces/%s.s' % (src, n)) for n in pieces(src)]: run('ca65', '-g', '-o', n + '.o', f, cwd=out); O.append(n + '.o')
    M = ['ZP: start=$10, size=$0B, type=rw;', 'RAM: start=$0200, size=$0147, type=rw;', 'WORK: start=$7E20, size=$01E0, type=rw;']; S = ['ZEROPAGE: load=ZP, type=zp;', 'BSS: load=RAM, type=bss;', 'BSS2: load=WORK, type=bss;']; F = {}
    def area(k, part, segs): b, a = place[part]; F[part] = k + '.bin'; M.append('%s: start=$%04X, size=$%04X, bank=%d, file="%s.bin";' % (k, a, (0x10000 if a >= 0xC000 else 0xC000) - a, b, k)); S.extend(q % k for q in segs)
    area('DRIVER', 'sound driver', ['EXTRA: load=%s, type=ro;', 'FIXED: load=%s, type=ro, align=256;', 'CODE: load=%s, type=ro;', 'DMC: load=%s, type=ro, align=64;']); area('VOICES', 'sound driver, voices', ['BODY: load=%s, type=ro;']); area('EFFECT', 'sound effects', ['EFFECTS: load=%s, type=ro;'])
    for n in effects(src): area('X' + n, 'sound effect ' + n, ['FX_' + n + ': load=%s, type=ro;'])
    for n in pieces(src):
        m = PIECES[n]; F[m + ' music tables'] = 'P' + n + '.bin'; M.append('P%s: start=$6000, size=$1E20, file="P%s.bin";' % (n, n)); S.append('PAGE_%s: load=P%s, type=ro;' % (n, n))
        if m + ' music' in place: area('M' + n, m + ' music', ['MUSIC_' + n + ': load=%s, type=ro;'])
        else: M.append('M%s: start=$8000, size=$4000, bank=0, file="M%s.bin";' % (n, n)); S.append('MUSIC_%s: load=M%s, type=ro, optional=yes;' % (n, n))
    open(out + '/audio.cfg', 'w').write('MEMORY {\n  %s\n}\nSEGMENTS {\n  %s\n}\n' % ('\n  '.join(M), '\n  '.join(S))); run('ld65', '-C', 'audio.cfg', '-Ln', 'audio.lab', '-m', 'audio.map', '-o', 'none.bin', *O, cwd=out)
    L = {b: int(a, 16) for a, b in re.findall(r'^al (\w+) \.(\S+)$', open(out + '/audio.lab').read(), re.M)}; return {p: open(out + '/' + f, 'rb').read() for p, f in F.items()}, {n: L[n] for n in CALLS + MORE if n in L}
def main():
    src, places, out = sys.argv[1:4]; J = json.load(open(src + '/parts.json')); data, calls = link(os.path.abspath(src) + '/audio', {k: (v[0], v[1]) for k, v in json.load(open(places)).items()}, os.path.abspath(out)); file = {p['name']: p['file'] for p in J['parts']}
    for name, b in data.items():
        if name in file: open(os.path.join(out, file[name]), 'wb').write(b)
        elif b: sys.exit('no part for ' + name)
    open(out + '/exports.inc', 'w').write(''.join('%s = $%04X\n' % q for q in calls.items()))
if __name__ == '__main__': main()
