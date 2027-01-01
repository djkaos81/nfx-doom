#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""audio_parts.py SETS OUT : A5's finished music (SETS/driver, SETS/pieces) as parts for tools/flag.py.
Sizes come from a first link at any address; fit.py links again for the right places.  The output is made from the WAD: private."""
import json, os, shutil, sys; H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); import audio_link
def main():
    sets, out = map(os.path.abspath, sys.argv[1:3]); os.makedirs(out); [shutil.copytree(sets + '/' + d, out + '/audio/' + d) for d in ('driver', 'pieces')]; J = dict(name='Doom, episode 1, nine maps', mapper=753, fixed_bank=7, ribbon_order=[], work_ram=[dict(map=m, banks=5, size=8192, items=[dict(name='not counted here', bytes=0, split=1)]) for m in ('E1M%d' % i for i in range(1, 10))], chr=[], parts=[])
    at = {'sound driver': (7, 0xC000), 'sound driver, voices': (0, 0x8000), 'sound effects': (0, 0x8000), **{'sound effect ' + n: (0, 0x8000) for n in audio_link.effects(out + '/audio')}, **{m + ' music': (0, 0x8000) for m in audio_link.PIECES.values()}}
    for name, b in audio_link.link(out + '/audio', at, out + '/first')[0].items():
        if not b: continue
        t = name.endswith('tables'); m = name.split(' music')[0]; group = {'intermission': 'page', 'title': 'title', 'ending': 'ending'}.get(m, m)
        p = dict(name=name, file='A5_' + ''.join(c if c.isalnum() else '_' for c in name) + '.bin', owner='A5', label='real', kind='stream' if t else 'plain'); p['class'] = 'sound effects' if name.startswith('sound effect') else 'sound' if 'voices' in name else 'game code' if name == 'sound driver' else 'music'
        if t: p.update(maps=[group], ram=1, at_ram=0x6000)
        elif name == 'sound driver': p.update(kind='fixed', at=0xC000)
        elif ' music' in name: p['maps'] = [group]
        J['parts'].append(p); open(out + '/' + p['file'], 'wb').write(b)
    shutil.rmtree(out + '/first'); json.dump(J, open(out + '/parts.json', 'w'), indent=1); print(len(J['parts']), 'parts')
if __name__ == '__main__': main()
