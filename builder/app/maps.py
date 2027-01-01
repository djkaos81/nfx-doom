# SPDX-License-Identifier: GPL-2.0-or-later
"""maps.py WAD SIGHT OUT CHOICES [keep] : the nine maps of the episode, with one set of figures for all (as tools/nine.py of the game does it)"""
import json, multiprocessing, os, pickle, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
H = os.path.dirname(os.path.abspath(__file__)); MAPS = ['E1M%d' % k for k in range(1, 10)]
def ready(sight, keeping):
    os.environ.update(WIDE='1', TIGHT='1', OMP_NUM_THREADS='1', SIGHT=sight); sys.path[:0] = [H, H + '/parts/game']; import choose; choose.keep() if keeping else choose.use(); return choose
def finish(B, wad, out, m, choose, d, keeping):
    from wad2nes import convert, walls
    if keeping: choose.save(d, m)
    o = out + '/' + m; convert.write(B, o); L = B.map
    pickle.dump(dict(s=walls.streams(B), verts=[(int(v.x), int(v.y)) for v in L.verts], lines=[(int(l.a), int(l.b), L.sides[l.right].sector, 255 if l.left == 65535 else L.sides[l.left].sector) for l in L.lines], x0=int(B.x0), y0=int(B.y0), words=B.words), open(o + '/walls.pkl', 'wb'))
def one(q):
    wad, sight, out, d, keeping, m = q; c = ready(sight, keeping); from wad2nes import convert; t = time.time(); c.start(d, m, keeping)
    if m == 'E1M1': B = convert.make(wad, m, others=MAPS[1:]); pickle.dump(B.figs, open(out + '/figs.tmp', 'wb')); os.replace(out + '/figs.tmp', out + '/figs.pkl')
    else:
        def recolour(f, chroma):
            """the figures are ready when E1M1 is: until then a map gets on with its walls"""
            while not os.path.exists(f):
                if os.path.exists(out + '/failed') or os.getppid() == 1: raise SystemExit('the first map failed')
                time.sleep(.2)
            return again(pickle.load(open(f, 'rb')), chroma)
        again = convert.figs.recolour; convert.figs.recolour = recolour; B = convert.make(wad, m, figures=out + '/figs.pkl')
    finish(B, wad, out, m, c, d, keeping); return m, round(time.time() - t, 1)
def make(wad, sight, out, d, keeping=False, note=print, workers=4):
    os.makedirs(out, exist_ok=True); [os.path.exists(out + f) and os.remove(out + f) for f in ('/figs.pkl', '/failed')]; q = [(wad, sight, out, d, keeping, m) for m in MAPS]; os.environ['PYTHONHASHSEED'] = '0'
    with ProcessPoolExecutor(workers, multiprocessing.get_context('spawn'), max_tasks_per_child=1) as p:
        a = [p.submit(one, q[i - 1]) for i in (1, 8, 6, 2, 7, 3, 4, 5, 9)]                        # the longest first
        a[0].add_done_callback(lambda f: (f.cancelled() or f.exception()) and open(out + '/failed', 'w').close())
        for r in as_completed(a): note(*r.result())
if __name__ == '__main__': make(*map(os.path.abspath, sys.argv[1:5]), 'keep' in sys.argv, lambda m, t: print('@ Map %s (%.0f seconds)' % (m, t), flush=True), next((int(a) for a in sys.argv[5:] if a.isdigit()), 4))
