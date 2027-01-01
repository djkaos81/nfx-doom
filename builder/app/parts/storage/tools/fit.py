#!/usr/bin/env python3
"""fit.py PARTSDIR OUTDIR [--cpu] [--grow PERCENT] : gives every part of a cartridge a real place, links the file with ld65, reads it back, and writes the report.      SPDX-License-Identifier: GPL-2.0-or-later

PARTSDIR/parts.json lists the parts (docs/FIT.md).  Kinds:
  fixed    in the fixed bank, at its address or after the part before it
  plain    read in place: whole in one switched bank, at `at` or aligned to `align`
  piece    read in place, but small: goes wherever a bank end has room
  stream   packed with rz; all streams lie end to end in the "ribbon", a chain of what is left of the banks, and are unpacked while something loads
Output: OUTDIR/layout.nes, layout.lab and layout.map (of ld65), layout.inc (address and bank of every part), report.json, report.csv, REPORT.md.
--cpu: the 6502 unpacker in the file is run on every stream.  --grow 50: every forecast that is read in place and not in the fixed bank becomes so much longer (at most a bank), to see how much the guesses may be wrong.
Exit code 1 if anything has no place, 2 if the file read back differs.  Nothing counts as fitting that is not in the linked file."""
import collections, csv, json, os, random, re, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(H, '../pack'), os.path.join(H, '../tests')]; import rz
K = 16384; sym = lambda n: re.sub(r'[^A-Za-z0-9]+', '_', n)
def sh(*c, cwd=None):
    r = subprocess.run(list(map(str, c)), cwd=cwd, capture_output=True, text=True); t = r.stdout + r.stderr
    if r.returncode or 'Warning' in t or 'Error' in t: raise SystemExit('%s\n%s' % (' '.join(map(str, c)), t))
def main():
    src, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); os.makedirs(out, exist_ok=True); J = json.load(open(src + '/parts.json')); P = J['parts']; grow = int(sys.argv[sys.argv.index('--grow') + 1]) if '--grow' in sys.argv else 0; FB = J['fixed_bank']; asm = os.path.join(H, '../asm'); fail = []
    for p in P:
        p['data'] = open(os.path.join(src, p['file']), 'rb').read()
        if grow and p['label'] == 'forecast' and p['kind'] != 'fixed': n = min(len(p['data']) * (100 + grow) // 100, 8192 if p['kind'] == 'stream' else K); p['data'] = (p['data'] * 3)[:n]
        if grow and p['label'] == 'forecast': p['data'] = random.Random(p['name']).randbytes(len(p['data'])); p['file'] = os.path.join(out, 'grown_%03d.bin' % P.index(p)); open(p['file'], 'wb').write(p['data'])
        p['raw'] = len(p['data']); p['sym'] = sym(p['name'])
    assert len({p['sym'] for p in P}) == len(P), 'two parts have one name'
    S = [p for p in P if p['kind'] == 'stream']; bad = [p['name'] for p in S if not 0 < p['raw'] <= 8192]; assert not bad, ('a stream unpacks into one window of 8 KB', bad)
    order = {g: i for i, g in enumerate(J['ribbon_order'])}; S.sort(key=lambda p: order[p['maps'][0]]); groups = [g for g in J['ribbon_order'] if any(p['maps'][0] == g for p in S)]
    # the unpacker and its directory stand together: 3 bytes a group (where its first stream is), 3 a bank (piece after the one there), 3 a stream (target and bank of work memory)
    sh('ca65', '-I', asm, '-o', out + '/rz.o', asm + '/rz.s'); seg = subprocess.run(['od65', '--dump-segsize', out + '/rz.o'], capture_output=True, text=True).stdout; code = {n: int(re.search(r'\b%s:\s+(\d+)' % n, seg)[1]) for n in ('RZ', 'RZCOPY')}
    DIR = dict(name='unpacker and its directory', kind='plain', owner='M20', label='real', sym='rz_all', raw=sum(code.values()) + 3 * len(groups) + 96 + 3 * len(S), special='rz'); DIR['class'] = 'game code'; P.append(DIR)
    # ---- fixed bank
    at = 0xC000; fixed = sorted((p for p in P if p['kind'] == 'fixed'), key=lambda p: p.get('at', 0) or 1e9); has = []; loose = [p for p in fixed if 'at' not in p]
    for p in [p for p in fixed if 'at' in p]: p['bank'], p['addr'] = FB, p['at']; has.append([p['at'], p['at'] + p['raw']])
    has.sort(); assert all(a[1] <= b[0] for a, b in zip(has, has[1:])) and has[-1][1] <= 0x10000, 'parts of the fixed bank overlap'
    for p in loose:
        gaps = [(b[0] - a[1], a[1]) for a, b in zip([[0xC000, 0xC000]] + has, has + [[0x10000, 0x10000]]) if b[0] - a[1] >= p['raw']]
        if not gaps: fail.append((p['name'], p['raw'], 'fixed bank')); continue
        p['bank'], p['addr'] = FB, min(gaps)[1]; has.append([p['addr'], p['addr'] + p['raw']]); has.sort()
    fixfree = [(b[0] - a[1], a[1]) for a, b in zip([[0xC000, 0xC000]] + has, has + [[0x10000, 0x10000]]) if b[0] > a[1]]
    # ---- plain parts: those with an address first, then big ones first into the bank where the least is left
    B = {n: [] for n in range(32) if n != FB}; end = {n: 0x8000 for n in B}
    def put(p, n, a): p['bank'], p['addr'] = n, a; p['pad'] = a - end[n]; B[n].append(p); end[n] = a + p['raw']
    for p in sorted((p for p in P if p['kind'] == 'plain'), key=lambda p: (-('in_bank' in p), -('at' in p), -p['raw'])):
        A = lambda n: p['at'] if 'at' in p else (end[n] + p.get('align', 1) - 1) & -p.get('align', 1); C = [(0xC000 - A(n) - p['raw'], n) for n in B if p.get('in_bank', n) == n and A(n) >= end[n] and A(n) + p['raw'] <= 0xC000]
        if not C: fail.append((p['name'], p['raw'], 'no bank has so much in one piece')); continue
        n = min(C)[1]; put(p, n, A(n))
    # ---- programs and music that hold addresses: linked again for the places they have now; no size may change
    exports = ''
    for i, tool in enumerate(J.get('link_with', []) if not fail else []):
        d = '%s/linked%d' % (out, i); sh('rm', '-rf', d); os.makedirs(d); json.dump({p['name']: [p['bank'], p['addr'], p['raw']] for p in P if 'addr' in p}, open(out + '/places.json', 'w'), indent=1); sh(sys.executable, tool, src, out + '/places.json', d)
        for p in P:
            f = os.path.join(d, p.get('file', '?'))
            if not os.path.exists(f): continue
            b = open(f, 'rb').read(); assert len(b) == p['raw'], ('size changed by the address', p['name'], p['raw'], len(b)); p['data'], p['file'] = b, f
        exports += open(d + '/exports.inc').read() if os.path.exists(d + '/exports.inc') else ''
    with ProcessPoolExecutor() as X:
        for p, z in zip(S, X.map(__import__("fast").pack, [p['data'] for p in S], chunksize=4)): p['packed'] = z
    # ---- small pieces: fill the smallest bank ends, so that the ribbon has few joints
    for p in sorted((p for p in P if p['kind'] == 'piece'), key=lambda p: -p['raw']):
        C = [(0xC000 - end[n] - p['raw'], n) for n in B if end[n] > 0x8000 and end[n] + p['raw'] <= 0xC000] or [(0, n) for n in B if end[n] == 0x8000]
        if not C: fail.append((p['name'], p['raw'], 'program memory is full')); continue
        n = min(C)[1]; put(p, n, end[n])
    # ---- ribbon
    need = sum(len(p['packed']) for p in S); tails = [(n, end[n]) for n in sorted(B, key=lambda n: (end[n] == 0x8000, n)) if 0xC000 - end[n] >= 16]; ribbon = []; off = 0
    for n, a in tails:
        if off >= need: break
        z = min(0xC000 - a - 3, need - off); ribbon.append(dict(bank=n, addr=a, off=off, len=z)); off += z; end[n] = a + 3 + z
    if off < need: fail.append(('packed streams', need - off, 'program memory is full: so many bytes too much'))
    blob = b''.join(p['packed'] for p in S); q = 0
    for p in S:
        e = [r for r in ribbon if r['off'] <= q][-1] if ribbon else None
        if e: p['bank'], p['addr'] = e['bank'], e['addr'] + 3 + q - e['off']
        q += len(p['packed'])
    if fail: print('NOT PLACED'); [print('  %-45s %7d  %s' % f) for f in fail]
    ok = not fail
    if ok: link(J, src, out, P, S, B, ribbon, blob, groups, FB, code, exports)
    cyc = check(J, out, P, S, ribbon, groups, '--cpu' in sys.argv) if ok else {}
    report(J, out, P, S, B, end, ribbon, fixfree, fail, cyc, need); sys.exit(0 if ok else 1)
def link(J, src, out, P, S, B, ribbon, blob, groups, FB, code, exports):
    open(out + '/ribbon.bin', 'wb').write(blob); a = ['; written by tools/fit.py', '.linecont +']; seg = []
    def s(name, load, start, lines): a.append('.segment "%s"' % name); a.extend(lines); seg.append((load, start, '  %s: load=B%02d, type=ro, start=$%04X;' % (name, load, start)))
    for i, p in enumerate(P):
        if p['kind'] == 'stream': continue
        if p.get('special') == 'rz':
            a += ['.export rib_first, rib_next, rib_to']; x = p['addr']; seg += [(p['bank'], x, '  RZ: load=B%02d, run=RZRUN, type=rw, define=yes;' % p['bank']), (p['bank'], x + code['RZ'], '  RZCOPY: load=B%02d, type=ro, start=$%04X;' % (p['bank'], x + code['RZ']))]
            nx = {r['bank']: n for r, n in zip(ribbon, ribbon[1:])}; T = ['rib_first:  ; ' + ', '.join(groups)] + ['  .addr s_%s\n  .byte <.bank(s_%s)' % ((next(p for p in S if p['maps'][0] == g)['sym'],) * 2) for g in groups] + ['rib_next:'] + [('  .addr r_%d\n  .byte <.bank(r_%d)' % (nx[n]['bank'], nx[n]['bank']) if n in nx else '  .byte 0, 0, 0') for n in range(32)] + ['rib_to:'] + ['  .addr $%04X\n  .byte $%02X' % (p.get('at_ram', 0x6000), 0xA0 + p.get('ram', 3)) for p in S]; s('RZDIR', p['bank'], x + sum(code.values()), T); continue
        if p.get('fill') == 'textures': T = sorted((q for q in P if q['kind'] == 'piece'), key=lambda q: q['name']); body = ['  .byte ' + ', '.join('%s(p_%s)' % (f, q['sym']) for q in T[i:i + 8]) for f in ('<', '>', '<.bank') for i in range(0, len(T), 8)]
        else: body = ['  .incbin "%s"' % os.path.join(src, p['file'])]
        s('P%03d' % i, p['bank'], p['addr'], ['.export p_%s' % p['sym'], 'p_%s:' % p['sym']] + body)
    for i, r in enumerate(ribbon):
        n = ribbon[i + 1] if i + 1 < len(ribbon) else None; T = ['r_%d:' % r['bank']] + (['  .addr r_%d\n  .byte <.bank(r_%d)' % (n['bank'], n['bank'])] if n else ['  .byte 0, 0, 0']); q = 0; at = r['off']; stop = r['off'] + r['len']
        for p in S:
            e = q + len(p['packed'])
            if q >= at and q < stop:
                if q > at: T.append('  .incbin "ribbon.bin", %d, %d' % (at, q - at)); at = q
                T += ['.export s_%s' % p['sym'], 's_%s:' % p['sym']]
            q = e
        if stop > at: T.append('  .incbin "ribbon.bin", %d, %d' % (at, stop - at))
        s('R%02d' % r['bank'], r['bank'], r['addr'], T)
    M = ['  B%02d: start=$%s, size=$4000, bank=%d, fill=yes, fillval=$FF, file=%%O;' % (n, 'C000' if n == FB else '8000', n) for n in range(32)]
    open(out + '/layout.s', 'w').write('\n'.join(a) + '\n'); open(out + '/layout.cfg', 'w').write('MEMORY {\n  RZZPM: start=$0000, size=$0010, type=rw;\n  RZRUN: start=$0580, size=$0180, type=rw;\n%s\n}\nSEGMENTS {\n  RZZP: load=RZZPM, type=zp;\n%s\n}\n' % ('\n'.join(M), '\n'.join(q[2] for q in sorted(seg))))
    sh('ca65', '-g', '-o', 'layout.o', 'layout.s', cwd=out); sh('ld65', '-C', 'layout.cfg', '-Ln', 'layout.lab', '-m', 'layout.map', '-o', 'prg.bin', 'layout.o', 'rz.o', cwd=out)
    c = open(os.path.join(src, 'chr.bin'), 'rb').read(); g = open(out + '/prg.bin', 'rb').read(); assert len(g) == 0x80000 and len(c) == 0x80000, (len(g), len(c)); m = J['mapper']; open(out + '/layout.nes', 'wb').write(b'NES\x1a' + bytes([32, 64, (m & 15) << 4 | 1, m & 0xF0 | 8, m >> 8]) + bytes(7) + g + c); os.remove(out + '/prg.bin')
    L = {x[1]: int(x[0], 16) for x in re.findall(r'^al (\w+) \.(\S+)$', open(out + '/layout.lab').read(), re.M)}
    for p in P:
        if p.get('special'): assert L['rz_install'] == p['addr'] + code['RZ']; continue
        n = ('s_' if p['kind'] == 'stream' else 'p_') + p['sym']; assert L[n] == p['addr'], ('ld65 put it elsewhere', n, hex(L[n]), hex(p['addr']))
    open(out + '/layout.inc', 'w').write('; written by tools/fit.py: address (p_ read in place, s_ packed stream) and program bank (b_) of every part\n' + ''.join('%s_%s = $%04X\nb_%s = %d\n' % ('s' if p['kind'] == 'stream' else 'p', p['sym'], p['addr'], p['sym'], p['bank']) for p in P) + ''.join('%s = $%04X\n' % (n, L[n]) for n in ('rz_install', 'rz_unpack', 'rz_show', 'rz_src', 'rz_bank', 'rz_next', 'rz_dst', 'rz_ram', 'rib_first', 'rib_next', 'rib_to')) + exports)
def check(J, out, P, S, ribbon, groups, cpu):
    """reads everything back from the linked file, not from what this program remembers"""
    f = open(out + '/layout.nes', 'rb').read()[16:]; bad = []; bank = lambda n: f[n * K:n * K + K]
    for p in P:
        if p['kind'] != 'stream' and not p.get('special') and not p.get('fill'):
            if bank(p['bank'])[p['addr'] & 0x3FFF:][:p['raw']] != p['data']: bad.append(p['name'])
    text = b''; n, a = ribbon[0]['bank'], ribbon[0]['addr']; seen = set()                # walk the chain by its own links
    while True:
        assert n not in seen; seen.add(n); q = bank(n)[a - 0x8000:]; text += q[3:]; n, a = q[2], q[0] | q[1] << 8
        if a == 0: break
    at = 0
    for p in S:
        if rz.unpack(text[at:at + len(p['packed'])], p['raw']) != p['data']: bad.append(p['name'])
        at += len(p['packed'])
    cyc = {}
    if cpu:                                                                               # the 6502 program itself, group after group, only with what stands in the file
        import test_rz; M = test_rz.Machine(name='rz'); [M.bank(n, bank(n)) for n in range(32)]; L = {x[1]: int(x[0], 16) for x in re.findall(r'^al (\w+) \.(\S+)$', open(out + '/layout.lab').read(), re.M)}; d = next(p for p in P if p.get('special')); D = bank(d['bank']); M.L = L; M.m[:] = 0; M.put(0x8000, list(D)); M.call('rz_install'); T = lambda n, i: D[(L[n] & 0x3FFF) + 3 * i:][:3]; i = 0
        for g, name in enumerate(groups):
            e = T('rib_first', g); M.put('rz_src', list(e)); M.put('rz_next', list(T('rib_next', e[2]))); cyc[name] = 0
            for p in [p for p in S if p['maps'][0] == name]:
                M.put('rz_dst', list(T('rib_to', i))); i += 1; M.put(0x1E, [d['bank'], 0xA1]); c = M.call('rz_unpack'); r = p.get('ram', 3); o = bytes(M.ram[r * 8192:r * 8192 + p['raw']]); cyc[name] += c; p['cycles'] = c
                if o != p['data']: bad.append('6502: ' + p['name'])
    if bad: print('READ BACK DIFFERENT:', bad); sys.exit(2)
    print('linked, read back, all', len(P), 'parts equal' + (', the 6502 unpacked all %d streams' % len(S) if cpu else '')); return cyc
def twins(P, n=32):
    """the same n bytes in two parts: what is stored twice"""
    at = {}; w = collections.Counter()
    for p in P:
        if 'data' not in p or p['label'] == 'forecast': continue
        for i in range(0, len(p['data']) - n + 1, n):
            c = p['data'][i:i + n]
            if len(set(c)) < 4: continue
            if c in at and at[c] != p['name']: w[at[c], p['name']] += n
            at.setdefault(c, p['name'])
    return w.most_common(12)
def report(J, out, P, S, B, end, ribbon, fixfree, fail, cyc, need):
    stored = lambda p: len(p['packed']) if p['kind'] == 'stream' else p['raw']; free = {n: 0xC000 - end[n] for n in B}; whole = [n for n in B if free[n] == K]; ff = sum(z for z, _ in fixfree); pad = sum(p.get('pad', 0) for p in P); C = {}; real = sum(stored(p) for p in P if p['label'] == 'real'); form = sum(stored(p) for p in P if p['label'] == 'form'); guess = sum(stored(p) for p in P if p['label'] == 'forecast'); spare = sum(free.values())
    for p in P: c = C.setdefault(p['class'], collections.Counter()); c['parts'] += 1; c['plain'] += p['raw']; c['stored'] += stored(p); c[p['label']] += stored(p)
    inwalls = lambda m: sum(c['bytes'] for c in J['chr'] if c.get('half') == 'walls' and m in c.get('maps', J['walls'])); figs = 262144 - sum(c['bytes'] for c in J['chr'] if c.get('half') != 'walls')
    gaps = {m: 262144 - w * 160 - inwalls(m) for m, w in J['walls'].items()}                 # bytes of the walls' half that nothing uses
    ram = [dict(map=r['map'], room=r['banks'] * r['size'], used=sum(i['bytes'] for i in r['items']), items=r['items']) for r in J['work_ram']]
    R = dict(name=J['name'], fits=not fail, evidence='linked with ld65 and read back' if not fail else 'not linked', not_placed=fail, program=dict(size=0x80000, real=real, form=form, forecast=guess, padding=pad, ribbon_joints=3 * len(ribbon), free_switched=spare, free_fixed=ff, whole_free_banks=whole, free_by_bank=free), classes={k: dict(v) for k, v in C.items()},
        parts=[{k: v for k, v in dict(name=p['name'], **{'class': p['class']}, kind=p['kind'], owner=p['owner'], label=p['label'], maps=p.get('maps', ['all']), plain=p['raw'], stored=stored(p), bank=p.get('bank'), address=p.get('addr'), padding=p.get('pad', 0), unpack_cycles=p.get('cycles'), note=p.get('note', '')).items()} for p in P], ribbon=ribbon, picture_memory=dict(size=0x80000, items=J['chr'], free_beside_walls=gaps, free_with_figures=figs), work_ram=ram, unpack_cycles=cyc, twins=[dict(a=a, b=b, bytes=n) for (a, b), n in twins(P)])
    json.dump(R, open(out + '/report.json', 'w'), indent=1); W = csv.writer(open(out + '/report.csv', 'w', newline='')); W.writerow(['part', 'class', 'kind', 'owner', 'label', 'used by', 'plain bytes', 'stored bytes', 'bank', 'address', 'padding before', 'unpack cycles', 'note'])
    for p in R['parts']: W.writerow([p['name'], p['class'], p['kind'], p['owner'], p['label'], ' '.join(p['maps']), p['plain'], p['stored'], p['bank'], '' if p['address'] is None else '$%04X' % p['address'], p['padding'], p['unpack_cycles'] or '', p['note']])
    t = ['# %s: where everything lies' % J['name'], '', 'Written by `tools/fit.py`. ' + ('**Every part has a place in a linked file** (ld65), which was read back and compared byte by byte.' if not fail else '**It does not fit.** Without a place: ' + '; '.join('%s (%s bytes, %s)' % (a, format(b, ','), c) for a, b, c in fail)), '',
        'Labels: *real* = the bytes exist in their final form; *form* = the content is real, its form may change; *forecast* = noise of the expected size stands in for it.', '', '## Program memory, 524,288 bytes', '', '| | Bytes |', '|---|---:|'] + ['| %s | %s |' % (a, format(b, ',')) for a, b in (('real', real), ('form', form), ('forecast', guess), ('padding for alignment', pad), ('joints of the ribbon', 3 * len(ribbon)), ('free in the fixed bank (in %d pieces)' % len(fixfree), ff), ('free in the other banks', spare), ('of it in whole free banks', len(whole) * K))]
    t += ['', 'Spare: %.1f %% of the program memory, %.1f %% of the whole file.' % ((spare + ff) / 5242.88, (spare + ff) / 10485.76), '', '## By kind of content', '', '| Class | Parts | Plain | Stored | of it forecast |', '|---|---:|---:|---:|---:|'] + ['| %s | %d | %s | %s | %s |' % (k, v['parts'], format(v['plain'], ','), format(v['stored'], ','), format(v['forecast'], ',')) for k, v in sorted(C.items(), key=lambda q: -q[1]['stored'])]
    if not fail:
        t += ['', '## Bank by bank', '', '| Bank | Content | Padding | Free |', '|---:|---|---:|---:|']
        for n in range(32):
            if n == J['fixed_bank']: L = sorted((p for p in P if p.get('bank') == n and p['kind'] == 'fixed'), key=lambda p: p['addr']); t.append('| %d, fixed | %s | | %s |' % (n, '; '.join('%s %s' % (p['name'], format(p['raw'], ',')) for p in L), format(ff, ','))); continue
            L = [p for p in B[n] if p['kind'] == 'plain']; x = [p for p in B[n] if p['kind'] == 'piece']; r = next((r for r in ribbon if r['bank'] == n), None); o = ['%s %s' % (p['name'], format(p['raw'], ',')) for p in L] + (['%d textures %s' % (len(x), format(sum(p['raw'] for p in x), ','))] if x else [])
            if r: g = [p['maps'][0] for p in S if p['bank'] == n]; o.append('ribbon %s (%s)' % (format(r['len'], ','), ', '.join(dict.fromkeys(g)) or 'middle of a stream'))
            t.append('| %d | %s | %d | %s |' % (n, '; '.join(o) or 'free', sum(p.get('pad', 0) for p in B[n]), format(free[n], ',')))
    t += ['', '## Work memory in play, banks 3 to 7', '', '| Map | ' + ' | '.join(i['name'] for i in max(ram, key=lambda r: len(r['items']))['items']) + ' | Used | Left of %s |' % format(ram[0]['room'], ','), '|---|' + '---:|' * (len(max(ram, key=lambda r: len(r['items']))['items']) + 2)]
    for r in ram: I = {i['name']: i['bytes'] for i in r['items']}; t.append('| %s | ' % r['map'] + ' | '.join(format(I[i['name']], ',') if i['name'] in I else 'in program memory' for i in max(ram, key=lambda r: len(r['items']))['items']) + ' | %s | %s |' % (format(r['used'], ','), format(r['room'] - r['used'], ',')))
    t += ['', 'Sums, not yet a placement by address: the form of the map in play is not final.', '', '## Picture memory, 524,288 bytes', '', '| | Bytes |', '|---|---:|'] + ['| %s | %s |' % (c['name'], format(c['bytes'], ',')) for c in J['chr']] + ['', '| Map | Walls | Free in the walls\' half |', '|---|---:|---:|'] + ['| %s | %s | %s |' % (m, format(w, ','), format(gaps[m], ',')) for m, w in J['walls'].items()]
    low = lambda d: (lambda m: '%s (%s)' % (format(d[m], ','), m))(min(d, key=d.get)); left = {r['map']: r['room'] - r['used'] for r in ram}
    t += ['', '## Spare in every region', '', 'Each region is full by itself: room in one does not help another.', '', '| Region | Size | Free | Share |', '|---|---:|---:|---:|'] + ['| %s | %s | %s | %.1f %% |' % (a, format(z, ','), f, v * 100 / z) for a, z, f, v in (('program memory, switched banks', 31 * K, format(spare, ','), spare), ('program memory, fixed bank', K, format(ff, ','), ff), ('picture memory, half of the figures', 262144, format(figs, ','), figs), ('picture memory, half of the walls, tightest map', 262144, low(gaps), min(gaps.values())), ('work memory in play, tightest map', ram[0]['room'], low(left), min(left.values())))] + ['', 'Console RAM is not measured here.']
    if cyc: t += ['', '## Unpacking (Simulated, the 6502 program on this file, without the music)', '', '| Group | Cycles | Seconds |', '|---|---:|---:|'] + ['| %s | %s | %.2f |' % (g, format(c, ','), c / 1789773) for g, c in cyc.items()]
    t += ['', '## The same bytes in two parts', '', '| | | Bytes |', '|---|---|---:|'] + ['| %s | %s | %s |' % (q['a'], q['b'], format(q['bytes'], ',')) for q in R['twins']]; open(out + '/REPORT.md', 'w').write('\n'.join(t) + '\n')
    print('real %d, form %d, forecast %d, padding %d, ribbon %d in %d pieces; free: switched %d (%d whole banks), fixed %d' % (real, form, guess, pad, need, len(ribbon), spare, len(whole), ff))
if __name__ == '__main__': main()
