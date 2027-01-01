# SPDX-License-Identifier: GPL-2.0-or-later
"""testmap.py: our own small level for tests and for the public package: every rule once.  Made of polygons; the output has the neutral form of wad.py.  Nothing of any game's data is in it. GPL-2.0-or-later
python3 comp/testmap.py OUT.json"""
import json, sys
def edges(loop): return list(zip(loop, loop[1:] + loop[:1]))
class Draft:
    def __init__(s): s.S, s.T, s.sp, s.names = [], [], [], {}
    def room(s, name, loop, floor, ceil, light=160, special=0, tag=0, holes=()):
        """loop in the order of the clock, holes against it"""
        a = sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in edges(loop)); loop = loop if a < 0 else loop[::-1]; hs = [h if sum(x1 * y2 - x2 * y1 for (x1, y1), (x2, y2) in edges(h)) > 0 else h[::-1] for h in holes]
        s.names[name] = len(s.S); s.S.append(dict(loops=[loop] + hs, floor=floor, ceil=ceil, ft='FLAT', ct='FLAT', light=light, special=special, tag=tag))
    def line(s, special, tag, *between):
        """between two rooms, or (room, point on the wall)"""
        s.sp.append((special, tag, between))
    def thing(s, type, x, y, angle=0, flags=7): s.T.append(dict(x=x, y=y, angle=angle, type=type, flags=flags))
    def done(s):
        P = sorted({p for q in s.S for l in q['loops'] for p in l}); E = {}
        for i, q in enumerate(s.S):
            for l in q['loops']:
                for a, b in edges(l):
                    d = (b[0] - a[0], b[1] - a[1]); on = [p for p in P if (p[0] - a[0]) * d[1] == (p[1] - a[1]) * d[0] and 0 <= (p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1] <= d[0] ** 2 + d[1] ** 2]; on.sort(key=lambda p: (p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1])
                    for u, v in zip(on, on[1:]): assert (u, v) not in E, (u, v, i, E.get((u, v))); E[u, v] = i
        V = {p: i for i, p in enumerate(P)}; L = []; sides = []
        for (u, v), i in E.items():
            j = E.get((v, u), -1)
            if j >= 0 and j < i: continue
            L.append(dict(v1=V[u], v2=V[v], flags=4 if j >= 0 else 1, special=0, tag=0, front=i, back=j, side=len(sides), side2=-1)); sides.append(dict(sector=i))
            if j >= 0: L[-1]['side2'] = len(sides); sides.append(dict(sector=j))
        for sp, tag, bt in s.sp:
            n = 0
            for l in L:
                a, b = P[l['v1']], P[l['v2']]; r = {l['front'], l['back']}
                if isinstance(bt[1], str): ok = r == {s.names[bt[0]], s.names[bt[1]]}
                else: x, y = bt[1]; ok = s.names[bt[0]] in r and l['back'] < 0 and (x - a[0]) * (b[1] - a[1]) == (y - a[1]) * (b[0] - a[0]) and min(a[0], b[0]) <= x <= max(a[0], b[0]) and min(a[1], b[1]) <= y <= max(a[1], b[1])
                if ok:
                    n += 1; l['special'], l['tag'] = sp, tag
                    if isinstance(bt[1], str) and l['back'] != s.names[bt[1]]: l['v1'], l['v2'], l['front'], l['back'], l['side'], l['side2'] = l['v2'], l['v1'], l['back'], l['front'], l['side2'], l['side']
            assert n, bt
        return dict(name='TEST', vertices=[list(p) for p in P], lines=L, sides=sides, sectors=[{k: v for k, v in q.items() if k != 'loops'} for q in s.S], things=s.T)
def box(x0, y0, x1, y1): return [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
def make():
    d = Draft()
    d.room('start', [(64, 0), (0, 64), (0, 448), (64, 512), (448, 512), (512, 448), (512, 64), (448, 0)], 0, 128)
    d.room('door1', box(192, 512, 320, 528), 0, 0); d.line(1, 0, 'start', 'door1')
    for i in range(3): d.room(f'step{i}', box(192, 528 + 48 * i, 320, 576 + 48 * i), 8 * i, 128 + 8 * i, 144)
    d.line(1, 0, 'step0', 'door1')
    d.room('hall', [(192, 672), (0, 736), (0, 1200), (128, 1344), (640, 1344), (768, 1216), (768, 672)], 24, 184, 176, holes=[[(256, 960), (320, 896), (384, 960), (320, 1024)], box(480, 800, 704, 992)])
    d.room('pool', box(480, 800, 704, 992), 0, 184, 176, special=7)
    # east: lift up to the red key
    d.room('lift', box(768, 736, 896, 864), 128, 256, 160, tag=2); d.line(62, 2, 'hall', 'lift')
    d.room('high', [(896, 672), (896, 928), (1152, 992), (1216, 800), (1152, 672)], 128, 256, 120)
    d.line(88, 2, 'high', 'lift')
    # north: red door, corridor at an angle, exit
    d.room('door2', box(320, 1344, 448, 1360), 24, 24); d.line(28, 0, 'hall', 'door2')
    d.room('bend', [(320, 1360), (448, 1360), (704, 1616), (704, 1744), (640, 1744), (320, 1424)], 24, 152, 112); d.line(1, 0, 'bend', 'door2')
    d.room('arena', [(704, 1552), (704, 1808), (832, 1936), (1216, 1936), (1344, 1808), (1344, 1552), (1216, 1424), (832, 1424)], 24, 216, 192)
    d.room('wall', box(1344, 1616, 1376, 1744), 120, 216, 192, tag=1)              # comes down when a line in the arena is crossed: a secret behind it
    d.room('secret', box(1376, 1616, 1504, 1744), 24, 152, 128, special=9)
    d.room('sill', box(960, 1936, 1088, 1944), 24, 152); d.line(36, 1, 'arena', 'sill')
    d.room('out', box(960, 1944, 1088, 2200), 24, 152, 144)
    d.line(11, 0, 'out', (1024, 2200))
    T = d.thing
    T(1, 160, 128, 90)
    T(2007, 96, 256); T(2011, 416, 256); T(2014, 256, 256); T(2015, 288, 256); T(2018, 416, 160); T(2001, 256, 400); T(2035, 80, 420); T(2035, 440, 400)
    T(3004, 256, 800, 270, 15); T(3004, 640, 720, 180); T(9, 100, 1150, 270); T(3001, 600, 1200, 225); T(2008, 700, 1200); T(2012, 700, 1100); T(2048, 60, 1100)
    T(13, 1120, 832); T(3001, 1100, 760, 180, 15); T(2035, 600, 890)
    T(3004, 1000, 1700, 180); T(3004, 1100, 1800, 180); T(9, 1200, 1700, 180); T(3001, 1250, 1650, 180); T(3002, 1250, 1850, 200); T(2049, 800, 1700); T(2019, 1440, 1680); T(35, 900, 1500); T(35, 900, 1850); T(48, 1300, 1560); T(15, 1024, 2080); T(2014, 1024, 2000); T(2012, 480, 1400); T(2019, 200, 1300)
    return d.done()
if __name__ == '__main__': json.dump(make(), open(sys.argv[1], 'w')); print('written')
