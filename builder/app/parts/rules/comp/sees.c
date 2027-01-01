/* SPDX-License-Identifier: GPL-2.0-or-later */
/* sees.c: which areas can be seen from which, and which things from which area, on the plane, calculated and not sampled.  GPL-2.0-or-later
   Whole numbers decide everything on which a sight depends.  The idea: if a straight open way leads from somewhere in area A to somewhere in area B, it can be moved
   and turned until it touches two corners of the map (or one corner and a corner of a thing's square) without ever being cut.  So all lines through two corners are
   looked at, as far as they are open: every area that such a line meets sees every other one on it, and every thing whose square it meets.
   A corner of a wall that is touched lets the line pass on the other side only.  A line through touched corners left, right, left can not be moved free: at most ONE
   change of side is possible in an open stretch, and a stretch ends where a second one would be needed.  The end points themselves count as reached.
   Rows are made for regions: an area, or what of it lies in one cell of a grid; their corners are looked from as well.  For every area on a line the stretch is known in which the line can be in it.
   What this can not lose: areas and things in sight of any point of an area.  What it may give too much: heights are left out, lines that are open only on their very edge. */
#include <stdlib.h>
#include <string.h>
#include <math.h>
typedef long long I;
typedef struct { int a, b, f, k, wall; } Line;                  /* corners, front (right of a -> b), back, blocks */
typedef struct { double t; int v, s; } Touch;                   /* corner v at t, sides on which walls leave it: 1 left, 2 right */
static const int *V; static const Line *L; static int NV, NL, NS, NQ, *deg, *inc;
static const int *Q; static unsigned char *AA, *AT; static int WS, WQ;
typedef struct { int area, x0, y0, x1, y1; } Region;             /* a box, somewhat larger than the cell */
static const Region *R; static const int *first; static double *from_, *to_;      /* regions of area s: first[s] .. first[s + 1] */
static void span(int s, double t) { if (s < 0) return; if (t < from_[s]) from_[s] = t; if (t > to_[s]) to_[s] = t; }
static int hot;                                                 /* the wall that was in the way last */
static I cross(I ax, I ay, I bx, I by) { return ax * by - ay * bx; }
static int sgn(I v) { return (v > 0) - (v < 0); }
static int cut(int px, int py, int qx, int qy) {                 /* is there a wall between two points?  touching is not enough */
  for (int i = 0; i < NL; i++) if (L[i].wall) { int ax = V[2 * L[i].a], ay = V[2 * L[i].a + 1], bx = V[2 * L[i].b], by = V[2 * L[i].b + 1];
    int a = sgn(cross(qx - px, qy - py, ax - px, ay - py)), b = sgn(cross(qx - px, qy - py, bx - px, by - py)); if (a * b >= 0) continue;
    int c = sgn(cross(bx - ax, by - ay, px - ax, py - ay)), d = sgn(cross(bx - ax, by - ay, qx - ax, qy - ay)); if (c * d < 0) return 1; }
  return 0; }
/* areas around corner v that are met by a line that comes from direction (dx, dy): turning to side s until a wall, or (all = 0) as far as the opposite direction */
static double turn(I dx, I dy, I x, I y, int s) { double c = (double)(dx * x + dy * y), k = (double)cross(dx, dy, x, y) * s, a = atan2(k, c); return a < 0 ? a + 2 * M_PI : a; }
static void around(int v, I dx, I dy, int s, int half, double at) {
  int n = deg[v + 1] - deg[v], *e = inc + deg[v]; double last = -1;
  for (int k = 0; k < n; k++) { double best = 1e9; int j = -1;
    for (int i = 0; i < n; i++) { const Line *l = L + e[i]; int o = l->a == v ? l->b : l->a; double a = turn(dx, dy, V[2 * o] - V[2 * v], V[2 * o + 1] - V[2 * v + 1], s); if (a > last && a < best) best = a, j = e[i]; }
    if (j < 0 || half && best > M_PI + 1e-9) return;
    last = best; const Line *l = L + j; int out = l->a == v, near = (s > 0) == out ? l->f : l->k, far = (s > 0) == out ? l->k : l->f;   /* turning to the left the first side of a line that leaves v is its right one */
    span(near, at);
    if (l->wall) return;
    span(far, at); } }
static int later(const void *a, const void *b) { double x = ((const Touch *)a)->t, y = ((const Touch *)b)->t; return (x > y) - (x < y); }
typedef struct { double t; int l; } Cross;
static void line(int px, int py, int rx, int ry, Touch *T, Cross *C) {
  I dx = rx - px, dy = ry - py; double dd = (double)(dx * dx + dy * dy); int nt = 0, nc = 0;
  for (int k = -1; k < NL; k++) { int i = k < 0 ? hot : k; const Line *l = L + i; if (!l->wall) continue;       /* the wall that was in the way last is asked first */
    I ax = V[2 * l->a] - px, ay = V[2 * l->a + 1] - py, bx = V[2 * l->b] - px, by = V[2 * l->b + 1] - py, a = cross(dx, dy, ax, ay), b = cross(dx, dy, bx, by);
    if (!(a > 0 && b < 0 || a < 0 && b > 0)) continue;
    I c = cross(bx - ax, by - ay, -ax, -ay), d = cross(bx - ax, by - ay, dx - ax, dy - ay); if (c > 0 && d < 0 || c < 0 && d > 0) { hot = i; return; } }
  double lo = -1e18, hi = 1e18; int lw = -1, hw = -1;
  for (int i = 0; i < NL; i++) { const Line *l = L + i; I ax = V[2 * l->a] - px, ay = V[2 * l->a + 1] - py, bx = V[2 * l->b] - px, by = V[2 * l->b + 1] - py, a = cross(dx, dy, ax, ay), b = cross(dx, dy, bx, by);
    if (a > 0 && b < 0 || a < 0 && b > 0) { double ta = (ax * dx + ay * dy) / dd, tb = (bx * dx + by * dy) / dd, t = ta + (tb - ta) * ((double)a / (double)(a - b)); if (l->wall) { if (t < .5) { if (t > lo) lo = t, lw = i; } else if (t < hi) hi = t, hw = i; } else C[nc].t = t, C[nc++].l = i; continue; }
    for (int e = 0; e < 2; e++) if (!(e ? b : a)) { int v = e ? l->b : l->a; I o = e ? a : b; int k = 0; while (k < nt && T[k].v != v) k++;
      if (k == nt) T[nt].v = v, T[nt].s = 0, T[nt++].t = ((e ? bx : ax) * dx + (e ? by : ay) * dy) / dd;
      if (l->wall && o) T[k].s |= o > 0 ? 1 : 2; } }
  qsort(T, nt, sizeof *T, later); const double E = 1e-9; int n = 0; for (int k = 0; k < nt; k++) if (T[k].t > lo - E && T[k].t < hi + E) T[n++] = T[k];
  unsigned char both[WS]; static int *reg; static int room; if (room < first[NS]) reg = realloc(reg, (room = first[NS]) * sizeof(int));
  for (int i = -1; i < n; i++) {                                  /* a stretch: from touched corner i (-1: the wall behind) to corner j (n: the wall ahead) */
    if (i >= 0 && !T[i].s) continue;                               /* a corner without walls ends nothing */
    if (i >= 0 && T[i].t > E) break;
    int side = 0, changes = 0, j = i + 1;
    for (; j < n; j++) { if (!T[j].s) continue; if (T[j].s == 3) break; if (side && T[j].s != side) { if (changes) break; changes = 1; } side = T[j].s; }
    if (j < n && T[j].t < 1 - E) continue;
    if (i >= 0) { int first = 0; for (int k = i + 1; k < j && !first; k++) first = T[k].s; int ch = 0, s = 0, more = T[i].s != 3; if (more) { s = T[i].s; for (int k = i + 1; k < j; k++) if (T[k].s && T[k].s != s) ch++, s = T[k].s; if (ch < 2) continue; } }   /* would go on past i: found from an earlier start */
    double a = i < 0 ? lo : T[i].t, b = j < n ? T[j].t : hi; for (int s = 0; s < NS; s++) from_[s] = 1e18, to_[s] = -1e18;
    if (i < 0 && lw >= 0) { const Line *l = L + lw; I c = cross(V[2 * l->b] - V[2 * l->a], V[2 * l->b + 1] - V[2 * l->a + 1], dx, dy); span(c > 0 ? l->k : l->f, lo); }
    if (j == n && hw >= 0) { const Line *l = L + hw; I c = cross(V[2 * l->b] - V[2 * l->a], V[2 * l->b + 1] - V[2 * l->a + 1], dx, dy); span(c > 0 ? l->f : l->k, hi); }
    if (i >= 0) around(T[i].v, dx, dy, 1, 0, a), around(T[i].v, dx, dy, -1, 0, a);
    if (j < n) around(T[j].v, -dx, -dy, 1, 0, b), around(T[j].v, -dx, -dy, -1, 0, b);
    for (int k = i + 1; k < j; k++) { if (!(T[k].s & 2)) around(T[k].v, dx, dy, -1, 1, T[k].t); if (!(T[k].s & 1)) around(T[k].v, dx, dy, 1, 1, T[k].t); }
    for (int k = 0; k < nc; k++) if (C[k].t > a - E && C[k].t < b + E) { const Line *l = L + C[k].l; span(l->f, C[k].t); span(l->k, C[k].t); }
    int nr = 0; memset(both, 0, WS);
    for (int s = 0; s < NS; s++) if (to_[s] >= from_[s]) { both[s >> 3] |= 1 << (s & 7);
      if (first[s + 1] - first[s] == 1) { reg[nr++] = first[s]; continue; }
      for (int g = first[s]; g < first[s + 1]; g++) { const Region *z = R + g; double t0 = from_[s] - 1e-6, t1 = to_[s] + 1e-6; int out = 0;      /* does the line meet the box where it can be in the area? */
        for (int k = 0; k < 2 && !out; k++) { double d = k ? dy : dx, o = k ? py : px, u = (k ? z->y0 : z->x0) - o, w = (k ? z->y1 : z->x1) - o; if (d == 0) { out = u > 0 || w < 0; continue; } u /= d; w /= d; if (u > w) { double y = u; u = w; w = y; } if (u > t0) t0 = u; if (w < t1) t1 = w; }
        if (!out && t0 <= t1 + 1e-9) reg[nr++] = g; } }
    for (int g = 0; g < nr; g++) for (int k = 0; k < WS; k++) AA[reg[g] * WS + k] |= both[k];
    for (int q = 0; q < NQ; q++) { I x = Q[3 * q] - px, y = Q[3 * q + 1] - py, r = Q[3 * q + 2], c = cross(dx, dy, x, y); I w = r * (llabs(dx) + llabs(dy)); if (c > w || c < -w) continue;
      double t0 = a, t1 = b; int out = 0;                        /* the part of the line in the thing's square */
      for (int k = 0; k < 2; k++) { double d = k ? dy : dx, m = k ? y : x; if (d == 0) { if (fabs(m) > r) out = 1; continue; } double u = (m - r) / d, v = (m + r) / d; if (u > v) { double z = u; u = v; v = z; } if (u > t0) t0 = u; if (v < t1) t1 = v; }
      if (out || t0 > t1 + E) continue;
      int seen = 0, new = 0; for (int g = 0; g < nr && !new; g++) new = !(AT[reg[g] * WQ + (q >> 3)] >> (q & 7) & 1); if (!new) continue;
      double mid = (x * dx + y * dy) / dd; mid = mid < t0 ? t0 : mid > t1 ? t1 : mid;
      for (int k = 0; k < 5 && !seen; k++) { double t = k == 0 ? mid : t0 + (t1 - t0) * (k - 1) / 3; int X = (int)floor(px + dx * t + .5), Y = (int)floor(py + dy * t + .5); seen = !cut(Q[3 * q], Q[3 * q + 1], X, Y); }   /* no part of it behind a wall it stands at */
      if (seen) for (int g = 0; g < nr; g++) AT[reg[g] * WQ + (q >> 3)] |= 1 << (q & 7); } } }
/* nv corners (x, y), all different; nl lines (a, b, front, back or -1, blocks); ns areas; nr regions, sorted by areas; nc more corners of regions; nq things (x, y, half width)
   -> aa: nr rows of bits, areas; at: nr rows of bits, things.  Every step-th corner from `from` on: parts of the work for several processors, to be joined by "or" */
void sees(int nv, const int *v, int nl, const Line *l, int ns, int nr, const Region *g, int nc, const int *cor, int nq, const int *q, unsigned char *aa, unsigned char *at, int from, int step) {
  hot = 0; V = v; L = l; NV = nv; NL = nl; NS = ns; NQ = nq; Q = q; R = g; AA = aa; AT = at; WS = (ns + 7) / 8; WQ = (nq + 7) / 8; deg = calloc(nv + 2, sizeof(int)); inc = malloc(2 * nl * sizeof(int)); Touch *T = malloc(2 * nl * sizeof *T); Cross *C = malloc(nl * sizeof *C);
  int *f = calloc(ns + 2, sizeof(int)); for (int i = 0; i < nr; i++) f[g[i].area + 1]++;
  for (int i = 0; i < ns; i++) f[i + 1] += f[i];
  first = f; from_ = malloc(ns * sizeof(double)); to_ = malloc(ns * sizeof(double));
  for (int i = 0; i < nl; i++) deg[l[i].a + 2]++, deg[l[i].b + 2]++;
  for (int i = 0; i <= nv; i++) deg[i + 1] += deg[i];
  for (int i = 0; i < nl; i++) inc[deg[l[i].a + 1]++] = i, inc[deg[l[i].b + 1]++] = i;
  for (int i = from; i < nv + nc; i += step) { const int *p = i < nv ? v + 2 * i : cor + 2 * (i - nv);
    for (int j = i < nv ? i + 1 : 0; j < nv; j++) if (p[0] != v[2 * j] || p[1] != v[2 * j + 1]) line(p[0], p[1], v[2 * j], v[2 * j + 1], T, C);
    for (int k = 0; k < nq; k++) for (int c = 0; c < 4; c++) { int x = q[3 * k] + (c & 1 ? 1 : -1) * q[3 * k + 2], y = q[3 * k + 1] + (c & 2 ? 1 : -1) * q[3 * k + 2]; if (x != p[0] || y != p[1]) line(p[0], p[1], x, y, T, C); } }
  free(deg); free(inc); free(T); free(C); free(f); free(from_); free(to_); }
