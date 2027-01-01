# SPDX-License-Identifier: GPL-2.0-or-later
"""The game's rules (their own repository, compact form: docs/COMPACT.md there) as parts for tools/flag.py and tools/flag_link.py"""
import hashlib, json, os, pickle, shutil, subprocess, sys
KEEP, CBANK, LBANK = 0x04E0, 0xA4, 0xA5; own = dict(owner='M20.2')
PROGRAMS = {'rules': ('plain', 'game code', dict(at=0x8000, **own)), 'questions to the map, list maker': ('plain', 'game code', dict(at=0x8000, **own)), 'rules, fixed part': ('fixed', 'game code', dict(at=0xFE00, **own))}
def build(d, g=11, q=12):
    subprocess.run(['sh', 'build.sh'], cwd=d, check=True, stdout=subprocess.DEVNULL, env=dict(os.environ, NAMES='-D GBANK=%d -D QBANK=%d -D KEEP=%d -D CBANK=%d -D LBANK=%d' % (g, q, KEEP, CBANK, LBANK))); r = lambda f: open(d + '/build/' + f, 'rb').read(); return {'rules': r('g.bin').rstrip(b'\xff'), 'questions to the map, list maker': r('q.bin'), 'rules, fixed part': r('fix.bin')}
def files(repo, wad, J, d, nine):
    """repo: the repository, as it is on disk; d: where a copy and the results are kept; nine: output of tools/nine.py, for the lines of the walls"""
    c = d + '/rules'; shutil.copytree(repo, c, ignore=shutil.ignore_patterns('.git', 'build', '__pycache__')); build(c); sys.path.insert(0, c + '/comp'); import level
    lab = level.labels(c + '/build/q.lab'); parts, streams, lines = [], {}, {}; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); src = b''.join(open('%s/%s/%s' % (c, k, f), 'rb').read() for k in ('comp', 'build') for f in sorted(os.listdir(c + '/' + k)) if f.endswith(('.py', '.lab', '.c'))) + open(H + '/wad2nes/squares.py', 'rb').read(); keep = os.path.dirname(os.path.dirname(d)) + '/rules-cache'; os.makedirs(keep, exist_ok=True)
    for m, j in J.items():
        f = '%s/%s-%s' % (keep, m, hashlib.md5(src + json.dumps(j).encode()).hexdigest()[:12])
        if not os.path.exists(f):
            p = d + '/level.json'; json.dump(j, open(p, 'w')); a = subprocess.run([sys.executable, '-c', """import sys, pickle; c, w, m, p, b, f, H, k = sys.argv[1:]; sys.path[:0] = [c + '/comp', H]; import level, wad; from wad2nes import squares
L, x = level.files(wad.load(w, m), w, m, level.labels(c + '/build/q.lab'), level.pics(p), int(b)); x['map'], *x['lines'] = squares.split(L.small, x['map'], pickle.load(open(k, 'rb'))['lines']); pickle.dump((x, L.notes), open(f, 'wb'))""", c, wad, m, p, str(LBANK - 0xA0), f + '.new', H, '%s/%s/walls.pkl' % (nine, m)], check=True); os.replace(f + '.new', f)          # a process for each map
        x, notes = pickle.load(open(f, 'rb')); print(m, 'place', len(x['place']), 'map', {k: len(v) for k, v in x['map'].items()}, notes, flush=True)
        parts.append(dict(name=m + ' tables', kind='plain', b=x['place'], cls='visibility')); streams[m] = [('map %d' % k, v, k, 0x6000) for k, v in x['map'].items()] + [('first contents', x['image'], 2, 0x6000)]; lines[m] = x['lines']
    return dict(parts=parts, streams=streams, lines=lines, m0=lab['m0'])
def numbers(repo, L, wanted):
    """which rule belongs to lines of the map: {(special, tag): number}, counted as comp/level.py does.  L: the map; wanted: pairs that must be there"""
    sys.path.insert(0, repo + '/comp'); import level; seen = {}
    for l in L.lines:
        if l.special and l.special != 48 and l.special in level.T: seen.setdefault((l.special, l.tag, (L.sides[l.left].sector if l.left != 65535 else -1) if level.T[l.special][1] in ('manual', 'tele') else -1), len(seen) + 1)
    return {q: (seen[(*q, -1)], bool(level.T[q[0]][0] & level.AGAIN)) for q in wanted}
def link(src, place, out):
    shutil.copytree(src + '/m21/rules', out, ignore=shutil.ignore_patterns('build')); b = lambda n: place.get(n, [1])[0]; return build(out, b('rules'), b('questions to the map, list maker'))
