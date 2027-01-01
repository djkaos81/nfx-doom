"""join.py FIXED DATADIR CHR OUT GAMEDIR|walk MUSICDIR : the 32 program banks and the picture memory as an NES 2.0 file for mapper 759.  SPDX-License-Identifier: GPL-2.0-or-later"""
import glob, json, os, sys
fix, data, chr_, out, game, music = sys.argv[1:7]; prg = bytearray(b'\xFF' * 0x80000); own = {}
def put(bank, at, b, who):
    a = bank * 0x4000 + (at & 0x3FFF); assert (at & 0x3FFF) + len(b) <= 0x4000, (who, bank)
    for q in range(a, a + len(b)): assert q not in own, 'both %s and %s want bank %d $%04X' % (own[q], who, bank, q & 0x3FFF); own[q] = who
    prg[a:a + len(b)] = b
F = open(fix, 'rb').read(); g = json.load(open(os.path.join(game, 'manifest.json'))) if game not in ('walk', 'parts') else None
for a, b in ((0xC000, 0xE200), (0xE200, 0xFA00), (0xFA00, 0xFE00), (0xFFFA, 0x10000)): put(7, a, F[a - 0xC000:b - 0xC000], 'kernel')
if game == 'parts':                                                                 # tools/episode.py has already said what lies where
    for n, at, f, _ in json.load(open(os.path.join(data, 'parts.json'))): put(n, at, open(f, 'rb').read(), f)
else:
  for n in (n for n in (1, 2, 4, 5, 24) if os.path.exists(os.path.join(data, 'bank%d.bin' % n))): put(n, 0x8000, open(os.path.join(data, 'bank%d.bin' % n), 'rb').read(), 'data')
if game == 'parts': pass
elif g is None:
    put(7, 0xFE00, F[0x3E00:0x3FFA], 'walk'); put(11, 0x8000, open(fix + '.g', 'rb').read(), 'walk')
    for i, f in enumerate(sorted(glob.glob(os.path.join(data, 'path*.bin')))): put(12 + i, 0x8000, open(f, 'rb').read(), 'path')
else:
    for n, f in g['program_banks'].items(): put(int(n), 0x8000, open(os.path.join(game, f), 'rb').read(), 'game')
    put(7, g['fixed']['address'], open(os.path.join(game, g['fixed']['file']), 'rb').read(), 'game')
if music and game != 'parts':
    for n, f in ((8, 'music.bin'), (9, 'voices.bin'), (10, 'page.bin'), (17, 'effects.bin')):
        if os.path.exists(os.path.join(music, f)): put(n, 0x8000, open(os.path.join(music, f), 'rb').read(), 'music')
ch = bytearray(open(chr_, 'rb').read()); sh = os.environ.get('MENUS')
if sh: put(3, 0x8000, open(fix + '.s', 'rb').read(), 'menus'); t = open(os.path.join(sh, 'shell.chr'), 'rb').read(); o = 56 << 13
if os.environ.get('LOADS'): put(6, 0x8000, open(fix + '.l', 'rb').read(), 'loader'); [put(18 + i, 0x8000, open(os.path.join(os.environ['LOADS'], 'loads%d.bin' % i), 'rb').read(), 'packed level') for i in (0, 1)]; s = os.environ.get('SPOIL'); ch[1 << 18:] = b''.join((b'\xAA' if s else bytes(1)) * 80 + ch[a + 80:a + 128] for a in range(1 << 18, 1 << 19, 128))    # the walls are made by the loader (SPOIL: a test that it does)
if sh:                                                                              # what the pause needs: the sixth of every eight tiles
    for i in range(5, 512, 8): a = o + i * 16; assert not any(ch[a:a + 16]), 'tiles of the pause'; ch[a:a + 16] = t[i * 16:i * 16 + 16]
m = int(os.environ.get('MAPPER', 759)); h = b'NES\x1a' + bytes([32, 64, (m & 15) << 4 | 1, m & 0xF0 | 8, m >> 8]) + bytes(7); open(out, 'wb').write(h + prg + ch); print(out, len(h + prg + ch), 'bytes; kernel ends at', hex(0xE200 + len(F[0x2200:0x3A00].rstrip(b'\xff'))))
