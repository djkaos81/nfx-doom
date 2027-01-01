#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""authors_native.py SOURCES OUT : the two C files of the tools, changed so that several threads can use them at once and equal numbers are sorted alike everywhere.  Stops if a file no longer has the expected text."""
import os, sys
def change(t, *q):
    for a, b in q: assert t.count(a) == 1, ('text not found once', a); t = t.replace(a, b)
    return t
def rz(t): return change(t, ('static N *spare;', 'static _Thread_local N *spare;'), ('static int afterrun;', 'static _Thread_local int afterrun;'))
def sees(t):
    T = 'static _Thread_local '
    return change(t, ('#include <math.h>\n', '#include <math.h>\n#ifndef M_PI\n#define M_PI 3.14159265358979323846\n#endif\n'), ('static const int *V; static const Line *L; static int NV,', T + 'const int *V; ' + T + 'const Line *L; ' + T + 'int NV,'), ('static const int *Q; static unsigned char *AA, *AT; static int WS, WQ;', T + 'const int *Q; ' + T + 'unsigned char *AA, *AT; ' + T + 'int WS, WQ;'),
        ('static const Region *R; static const int *first; static double *from_, *to_;', T + 'const Region *R; ' + T + 'const int *first; ' + T + 'double *from_, *to_;'), ('static int hot;', T + 'int hot;'), ('static int *reg; static int room;', T + 'int *reg; ' + T + 'int room;'),
        ('qsort(T, nt, sizeof *T, later);', 'for (int i = 1; i < nt; i++) { Touch x = T[i]; int j = i; while (j && later(T + j - 1, &x) > 0) T[j] = T[j - 1], j--; T[j] = x; }'),
        ('static void line(int px,', FAST + 'static void line(int px,'), (OLD, 'if (blocked(px, py, (int)dx, (int)dy)) return;\n'), ('  first = f; from_', '  walls(); first = f; from_'), ('free(deg); free(inc);', 'free(PX); free(deg); free(inc);'))
OLD = """for (int k = -1; k < NL; k++) { int i = k < 0 ? hot : k; const Line *l = L + i; if (!l->wall) continue;       /* the wall that was in the way last is asked first */
    I ax = V[2 * l->a] - px, ay = V[2 * l->a + 1] - py, bx = V[2 * l->b] - px, by = V[2 * l->b + 1] - py, a = cross(dx, dy, ax, ay), b = cross(dx, dy, bx, by);
    if (!(a > 0 && b < 0 || a < 0 && b > 0)) continue;
    I c = cross(bx - ax, by - ay, -ax, -ay), d = cross(bx - ax, by - ay, dx - ax, dy - ay); if (c > 0 && d < 0 || c < 0 && d > 0) { hot = i; return; } }
"""
FAST = """/* is any wall in the way?  Asked for every pair of corners: 32 walls at a time; all numbers stay below 2^31 (a map is less than 16,384 units wide) */
static _Thread_local int *PX, *PY, *QX, *QY, NW;
static void walls(void) { PX = calloc(4 * (NL + 32), sizeof(int)); PY = PX + NL + 32; QX = PY + NL + 32; QY = QX + NL + 32; NW = 0; for (int i = 0; i < NL; i++) if (L[i].wall) { PX[NW] = V[2 * L[i].a]; PY[NW] = V[2 * L[i].a + 1]; QX[NW] = V[2 * L[i].b]; QY[NW++] = V[2 * L[i].b + 1]; } }
static int some(int from, int px, int py, int dx, int dy) {
  const int *x0 = PX + from, *y0 = PY + from, *x1 = QX + from, *y1 = QY + from; int r = 0;
  for (int i = 0; i < 32; i++) { int ax = x0[i] - px, ay = y0[i] - py, bx = x1[i] - px, by = y1[i] - py, a = dx * ay - dy * ax, b = dx * by - dy * bx, ex = bx - ax, ey = by - ay, c = ey * ax - ex * ay, d = c + ex * dy - ey * dx;
    r |= (((a > 0) & (b < 0)) | ((a < 0) & (b > 0))) & (((c > 0) & (d < 0)) | ((c < 0) & (d > 0))); }
  return r; }
static int blocked(int px, int py, int dx, int dy) { if (hot < NW && some(hot, px, py, dx, dy)) return 1; for (int i = 0; i < NW; i += 32) if (some(i, px, py, dx, dy)) { hot = i; return 1; } return 0; }
"""
def unit(t):
    """the picture unit without the last step, the shade of a dot: the builder only counts which texture is seen where, and no wall has holes then"""
    return change(t, ('i32 s = dot(x, y, d2, k, t, v, w); if (s < 0) { from[x] = z; continue; }', 'i32 s = 0;'))
if __name__ == '__main__':
    src, out = sys.argv[1:3]; os.makedirs(out, exist_ok=True)
    for n, f, w in (('rz', 'storage/pack/rz.c', rz), ('sees', 'rules/comp/sees.c', sees), ('unit', 'game/engine/unit.c', unit)): open(out + '/' + n + '.c', 'w').write(w(open(src + '/' + f).read()))
