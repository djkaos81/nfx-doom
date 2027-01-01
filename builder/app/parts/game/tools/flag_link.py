#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""flag_link.py PARTS PLACES.json OUT : called by fit.py of the storage tools when every part that is read in place has its address: links kernel, menus, loader and rules for these places,
and writes the levels' banks of work memory, which hold the addresses of the textures.  Where the packed parts lie is taken from the run before (tools/flag.py calls fit.py twice)."""
import json, math, os, re, shutil, subprocess, sys
H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [H, os.path.dirname(os.path.abspath(__file__))]
from wad2nes import ram
import rulesfor
MAPS = ['E1M%d' % k for k in range(1, 10)]; COLOURS = 0x7800
PROGRAMS = {'kernel': ('fixed', 'game code', dict(at=0xE200)), 'kernel, second piece': ('fixed', 'game code', dict(at=0xDE78)), 'vectors': ('fixed', 'game code', dict(at=0xFFD0)), 'menus': ('plain', 'game code', dict(at=0x8000)), 'directions': ('plain', 'game code', dict(align=256)), 'loader, walls maker, unpacker': ('plain', 'game code', dict(at=0x8000)), **rulesfor.PROGRAMS}
def run(*c, cwd=None):
    r = subprocess.run(c, cwd=cwd, capture_output=True, text=True); t = r.stdout + r.stderr
    if r.returncode or 'Warning' in t: raise SystemExit(' '.join(map(str, c)) + '\n' + t)
def rules_file(src, f): return open(src + '/m21/rules/' + f).read()
def effect(src):
    """number of the effect that the rules ask for when a switch is pressed"""
    sys.path.insert(0, src + '/m21/rules/comp'); import rules; return rules.FX.index(rules.FXOF['switch'])
SAVED = 'SECF NLINK VSEC NWAKE SHOTP FXK NLOOSE CID STILL NMTR POWT HLATE MDBL DPK NCORP CN MFLAG MST MNUM TKIND TXL TXH TYL TYH TSEC TZ MHP MTIC MDIR MCNT MREA MANG MTGT GONE HAVE NLIV LHEAD LASTSEC NKEY NKALL PREG PX PY LASTSQ SDIRTY SVIEW GATECH VMOLD DEAD PAGE CALLIN'      # what nes/slots.s must know of the rules
def switches(J, where, src, qbank):
    """switches.inc: see nes/switch.s"""
    q = dict(l.split()[:0:-1] for l in rules_file(src, 'build/q.lab').splitlines()); NMV = int(re.search(r'^NMV = (\d+)', rules_file(src, 'src/ram.inc'), re.M)[1])
    t = '; written by tools/flag_link.py\nNMV = %d\n' % NMV + ''.join('%s = $%s\n' % (n, q['.' + n.lower()][2:]) for n in ('RTRIG', 'RFROM', 'DSEC', 'VSEC')) + ''.join('Q_%s = $%s\n' % (n, q['.' + n.lower()][2:]) for n in SAVED.split()) + 'B_Q = %d\n.define Q_HPQ %s\n' % (qbank, re.search(r'^hpq: .byte (.*)', rules_file(src, 'build/hp.inc'), re.M)[1]) + ''.join('sw_%s: .byte %s\n' % (s, ', '.join('%ssw%d' % (c, i) for i in range(len(MAPS)))) for s, c in (('lo', '<'), ('hi', '>')))
    def eight(e): bank, at = where[bytes.fromhex(e['texels'])]; m = e['material']; return [at & 255, at >> 8, bank, *(v >> 1 for v in m), sum((v & 1) << 7 - k for k, v in enumerate(m))]
    for i, m in enumerate(MAPS): t += 'sw%d:\n' % i + ''.join(' .byte %s\n' % ', '.join(map(str, [k['rule'], int(k['again']), k['texture'], J[m]['textures'][k['texture']]['place'], 0, *eight(J[m]['textures'][k['texture']]), *eight(k['pressed'])])) for k in J[m]['switches']) + ' .byte 0\n'
    return t
def link(src, place, out, streams):
    """place: name -> [bank, address, size]; streams: report.json of the run before.  -> {part: bytes}"""
    shutil.rmtree(out, ignore_errors=True); shutil.copytree(src + '/m21/nes', out); J = json.load(open(src + '/m21/link.json')); b = lambda n: place.get(n, [1, 0x8000])[0]; a = lambda n: place.get(n, [1, 0x8000])[1]; w = lambda f, t: open(os.path.join(out, f), 'w').write(t); F = {}
    # names of the data
    com = a('sky, palettes, status bar, faces, weapons'); N = dict(J['names'], turn=a('directions') + 512, **{k: com + v for k, v in J['common'].items()}, t_shade=COLOURS, t_colour=COLOURS + 1024, t_pair=COLOURS + 1536, t_skymat=COLOURS + 1792, t_pal=COLOURS + 1808)
    w('data.inc', '; written by tools/flag_link.py\n' + '\n'.join(J['inc']) + '\n' + ''.join('%s = $%04X\n' % q for q in N.items())); w('klev.inc', ram.inc()); [shutil.copy(src + '/m21/inc/' + f, out) for f in os.listdir(src + '/m21/inc')]
    lab = os.path.join(out, '../linked0/exports.inc')
    x = open(lab).read() if os.path.exists(lab) else ''.join('%s = $C000\n' % n for n in ('music_play', 'music_tick', 'music_fx', 'music_stop', 'musbank', 'kitdry')); w('music.inc', x)
    # the levels
    e = b''
    for m in MAPS:
        v = J['levels'][m]; X, Y = v['LEVEL_X0'] * 8, v['LEVEL_Y0'] * 8; q = place.get(m + ' tables', [1, 0x8000]); pics = b('tables of distance and pictures')
        e += bytes([0, v['other'], 0, q[0], q[1] & 255, q[1] >> 8, place[m + ' music'][0] if m + ' music' in place else pics, 0, 0, X & 255, X >> 8 & 255, Y & 255, Y >> 8 & 255, v['N_MOVERS'], v['w'], v['h'], 0, int(v.get('N_MOVING', v['N_MOVERS']) > 16)])        # as nes/levels.py; page: the rules' tables
    open(out + '/levels.bin', 'wb').write(e); w('levels.inc', 'N_LEVELS = 9\nLV_SIZE = 18\n')
    # the loader's lists
    S = {p['name']: p for p in streams['parts'] if p['kind'] == 'stream'} if streams else {}; nx = {}
    if streams: R = streams['ribbon']; nx = {p['bank']: (n['addr'], n['bank']) for p, n in zip(R, R[1:])}
    n = len(J['lists']); t = 'list_lo: .byte %s\nlist_hi: .byte %s\n' % tuple(', '.join(['%slist%d' % (s, i) for i in range(n)] + ['%simg%d' % (s, i) for i in range(len(MAPS))]) for s in '<>')
    for i, l in enumerate(J['lists']):
        t += 'list%d:\n' % i
        for name, step in l:
            if name == '%s first contents' % (MAPS + [''] * n)[i]: t += 'img%d:\n' % i
            if name: p = S.get(name, dict(address=0x8000, bank=0)); y = nx.get(p['bank'], (0, 0)); t += ' .byte 5, %d, %d, %d, %d, %d, %d ; %s\n' % (p['address'] & 255, p['address'] >> 8, p['bank'], y[0] & 255, y[0] >> 8, y[1], name)
            t += ' .byte ' + ', '.join(map(str, bytes.fromhex(step))) + '\n'
        t += ' .byte 0\n'
    open(out + '/data.inc', 'a').write('L_IMG = %d\n' % n)      # behind the lists: a level's first contents alone, a place within its list
    import flag; t += 'nooks: .byte %s\nnookm: .byte %s\n' % tuple(', '.join(str(v) for v in q) for q in zip(*((b | (c == 6) << 6, m) for b, c, m in reversed(flag.NOOKS)))) + 'NOOKN = %d\n' % len(flag.NOOKS)
    w('lists.inc', t); w('loads.inc', 'N_LISTS = %d\n' % n)
    opt = ['-D', 'RATE=2', '-D', 'COMMON', '-D', 'MUSIC', '-D', 'SHELL', '-D', 'LOADS', '-D', 'NINE', '-D', 'COLOURS=$A7', '-D', 'GAME_AT=%d' % J['m0'], '-D', 'W_COPY', '-g'] + [x for q in os.environ.get('STATE', '').split() for x in ('-D', q)] + (['-D', 'LINES'] if os.environ.get('MAPPER') in ('753', '755', '756', '765') else []) + (['-D', 'LINEIRQ'] if os.environ.get('MAPPER') in ('753', '756', '765') else []) + (['-D', 'HIGHBAR'] if os.environ.get('MAPPER') in ('753', '765') else [])
    for k, v in dict(B_TURN='directions', B_PICS='tables of distance and pictures', B_COMMON='sky, palettes, status bar, faces, weapons', B_SHELL='menus', B_LOAD='loader, walls maker, unpacker', B_GAME='rules', B_PAGEM='intermission music', B_ENDM='ending music', B_NESFX='own voices, effects').items(): opt += ['-D', '%s=%d' % (k, b(v))]
    q = [round(16384 * math.sin(i * math.pi / 512)) for i in range(256)]; open(out + '/sinq.bin', 'wb').write(bytes(v & 255 for v in q) + bytes(v >> 8 for v in q))
    if 'SEEN' in os.environ.get('STATE', ''): q = dict(l.split()[:0:-1] for l in open(src + '/m21/rules/build/q.lab')); w('seen.inc', 'SID = $%s\nREPN = $%s\nREPWHO = $%s\nREPDOT = REPWHO + 12\nR_AMMO = $%s\nR_KEYS = $%s\nR_OWNED = $%s\n' % tuple(q['.' + n][2:] for n in ('sid', 'repn', 'tbuf', 'ammo', 'keys', 'owned')))
    where = {bytes.fromhex(k): (b('textures %d' % (n & 63)) | n & 192, a('textures %d' % (n & 63)) + at - 0x8000) for k, n, at in J['pool']}; w('switches.inc', switches(J['J'], where, src, b('questions to the map, list maker'))); opt += ['-D', 'SWITCHES', '-D', 'FX_SWITCH=%d' % effect(src)]
    for f in ('kernel', 'shell', 'load', 'rz', 'turn'): run('ca65', *opt, '-o', f + '.o', f + '.s', cwd=out)
    M = {'ZP': ('$001B', '$0045', 0), 'RAM': ('$0347', '$0199', 0), 'ZL': ('$00', '$0F', 0), 'LR': ('$0580', '$0180', 0), 'LOW': ('$DE78', '$0388', 1), 'KERN': ('$E200', '$1800', 1), 'VEC': ('$FFD0', '$0030', 1), 'SH': ('$8000', '$4000', 1), 'LD': ('$8000', '$4000', 1), 'TU': ('$%04X' % a('directions'), '$0400', 1)}
    w('k.cfg', 'MEMORY {\n' + ''.join('  %s: start=%s, size=%s, type=%s;\n' % (k, s, z, 'ro, file="%s.bin"' % k if f else 'rw') for k, (s, z, f) in M.items()) + '}\nSEGMENTS {\n  RZZP: load=ZL, type=zp; ZEROPAGE: load=ZP, type=zp; BSS: load=RAM, type=bss; LOWK: load=LOW, type=ro, optional=yes; FIXED: load=KERN, type=ro; TOP: load=VEC, type=ro, optional=yes; VECTORS: load=VEC, type=ro, start=$FFFA; SHELL: load=SH, type=ro, align=256; SHELL2: load=SH, type=ro;\n  LOADER: load=LD, type=ro; WALLS: load=LD, type=ro; TURN: load=TU, type=ro; RZCOPY: load=LD, type=ro; RZ: load=LD, run=LR, type=ro, define=yes;\n}\n')
    run('ld65', '-C', 'k.cfg', '-Ln', 'kernel.lab', '-m', 'kernel.map', '-o', 'none', 'shell.o', 'kernel.o', 'load.o', 'rz.o', 'turn.o', cwd=out); rd = lambda f: open(out + '/' + f, 'rb').read()
    F.update({'kernel': rd('KERN.bin'), 'kernel, second piece': rd('LOW.bin'), 'vectors': rd('VEC.bin'), 'menus': rd('SH.bin'), 'directions': rd('TU.bin'), 'loader, walls maker, unpacker': rd('LD.bin')}); F.update(rulesfor.link(src, place, out + '/rules'))
    for m in MAPS: F[m + ' level bank'] = ram.image(J['J'][m], where)[0]
    return F
def main():
    src, places, out = sys.argv[1:4]; f = src + '/m21/places-of-streams.json'; P = {p['name']: p['file'] for p in json.load(open(src + '/parts.json'))['parts']}; F = link(os.path.abspath(src), json.load(open(places)), os.path.abspath(out), json.load(open(f)) if os.path.exists(f) else None)
    for n, b in F.items(): open(os.path.join(out, P[n]), 'wb').write(b)
if __name__ == '__main__': main()
