/* SPDX-License-Identifier: GPL-2.0-or-later */
/* wad2nes/deal.py: which place of the chip every piece of wall and every floor uses, and the rules that say what is loaded there.  Whole numbers but for the moment of chance (exp), so every processor finds the same. */
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
enum { P = 16, SKY = 14, MOST = 64 };
typedef struct { int C, N, T, A; const int *vs, *vu, *vw, *us, *uc, *tx, *D, *areaof, *as, *aa; const uint8_t *low, *high, *sky; long long rule; } Job;       /* views with their units and weights, units with their views, texture, error of a texture in the place of another, area of a view, areas of a unit */
static uint64_t S; static inline uint32_t rnd(void) { S ^= S << 13; S ^= S >> 7; S ^= S << 17; return S >> 16; }
/* what lies in place p of view c, by the view's own list of textures, and what it costs: the texture that does least harm is the one that is loaded */
typedef struct { int n, at; int t[MOST]; uint64_t in[P]; } View;       /* textures, where its weights begin, their numbers, which of them lie in a place */
static int cost(const Job *j, const View *V, const int *W, int c, int p) {
  uint64_t m = V->in[p]; if (!m) return 0; const int *w = W + V->at + p * V->n; int r = 0;
  if (p >= SKY && j->sky[c]) { for (; m; m &= m - 1) r += w[__builtin_ctzll(m)] * 230; return r; }
  if (!(m & (m - 1))) return 0;
  r = 0x7FFFFFFF; for (uint64_t g = m; g; g &= g - 1) { int s = 0; const int *d = j->D + V->t[__builtin_ctzll(g)]; for (uint64_t k = m; k; k &= k - 1) { int q = __builtin_ctzll(k); s += w[q] * d[V->t[q] * j->T]; } if (s < r) r = s; } return r; }
/* annealing.  a: place of every unit, before and after -> cost */
long long deal(const Job *j, int *a, int its, double heat, uint64_t seed) {
  const int C = j->C, N = j->N, T = j->T; S = seed * 0x9E3779B97F4A7C15ull | 1; int *cc = malloc(sizeof(int) * C * P), *best = malloc(4 * N), *grp = malloc(4 * N), *old = malloc(4 * N), *to = malloc(4 * N), *ls = malloc(4 * C), *lf = malloc(sizeof(int) * C * P); uint16_t *mk = calloc(C, 2); uint8_t *mu = calloc(N, 1); uint16_t *cn = calloc((size_t)j->A * P * T, 2);
  long long cur = 0, top; View *V = calloc(C, sizeof(View)); uint8_t *lt = malloc(j->vs[C]); int all = 0;
  for (int c = 0; c < C; c++) { View *v = V + c; for (int i = j->vs[c]; i < j->vs[c + 1]; i++) { int x = j->tx[j->vu[i]], k = 0; while (k < v->n && v->t[k] != x) k++; if (k == MOST) return -1; if (k == v->n) v->t[v->n++] = x; lt[i] = k; } v->at = all; all += v->n * P; }
  int *W = calloc(all, 4), *num = calloc(all, 4), *ui = malloc(4 * j->us[N]), *fill = malloc(4 * N);                 /* weights; how many pieces; every piece's place in the views' lists */
  memcpy(fill, j->us, 4 * N); for (int c = 0; c < C; c++) for (int i = j->vs[c]; i < j->vs[c + 1]; i++) ui[fill[j->vu[i]]++] = i;
  #define PUT(c, i, p, s) do { View *v_ = V + (c); int q_ = v_->at + (p) * v_->n + lt[i]; W[q_] += s j->vw[i]; if (!(num[q_] += s 1)) v_->in[p] &= ~(1ull << lt[i]); else v_->in[p] |= 1ull << lt[i]; } while (0)
  for (int c = 0; c < C; c++) { for (int i = j->vs[c]; i < j->vs[c + 1]; i++) PUT(c, i, a[j->vu[i]], +); for (int p = 0; p < P; p++) cur += cc[c * P + p] = cost(j, V + c, W, c, p); }
  int have = 0;
  #define COUNT(u, p, d) for (int i_ = j->as[u]; i_ < j->as[(u) + 1]; i_++) { uint16_t *q_ = cn + ((size_t)j->aa[i_] * P + (p)) * T + j->tx[u]; if (d > 0) have += !(*q_)++; else have -= !--(*q_); }
  for (int u = 0; u < N; u++) COUNT(u, a[u], 1)
  cur += j->rule * have; top = cur; memcpy(best, a, 4 * N);
  for (int it = 0; it < its; it++) {
    double left = 1 - (double)it / its, Te = heat * left * left * left + 1; int ng = 0, kind = rnd() & 7;
    #define ADD(v, p) do { if (!mu[v] && (p) >= j->low[v] && (p) < j->high[v]) { mu[v] = 1; grp[ng] = v; old[ng] = a[v]; to[ng++] = p; } } while (0)
    if (kind < 2) { int u = rnd() % N; ADD(u, j->low[u] + (int)(rnd() % (j->high[u] - j->low[u]))); }
    else {                                                                 /* a view with an error: one of the textures in that place goes elsewhere, perhaps in exchange, there or in the whole square, area, map */
      int c = -1, pl = 0; for (int k = 0; k < 400 && c < 0; k++) { int x = rnd() % C, y = rnd() & 15; for (int z = 0; z < P; z++) { int w = y + z & 15; if (cc[x * P + w] > 10000) { c = x; pl = w; break; } } }
      if (c < 0) continue; int q[MOST], n = 0, len = j->vs[c + 1] - j->vs[c]; const int *v0 = j->vu + j->vs[c]; for (int i = 0; i < len; i++) if (a[v0[i]] == pl) { int t = j->tx[v0[i]], k = 0; while (k < n && q[k] != t) k++; if (k == n && n < MOST) q[n++] = t; }
      if (!n) continue; int t = q[rnd() % n], t2 = -1, p = -1; for (int i = 0, k = rnd() % len; i < len; i++) { int v = v0[(i + k) % len]; if (j->tx[v] == t && a[v] == pl) { p = j->low[v] + rnd() % (j->high[v] - j->low[v]); break; } }
      if (p < 0 || p == pl) continue; if (kind >= 5) { n = 0; for (int i = 0; i < len; i++) if (a[v0[i]] == p) { int s = j->tx[v0[i]], k = 0; while (k < n && q[k] != s) k++; if (k == n && n < MOST) q[n++] = s; } if (n) t2 = q[rnd() % n]; }
      int wide = rnd() & 3, f = c, l = c + 1; if (wide == 3) { for (int v = 0; v < N; v++) if (j->tx[v] == t && a[v] == pl) ADD(v, p); else if (j->tx[v] == t2 && a[v] == p) ADD(v, pl); }
      else { if (wide == 1) f = c & ~15, l = f + 16; if (wide == 2) { while (f > 0 && j->areaof[f - 1] == j->areaof[c]) f--; while (l < C && j->areaof[l] == j->areaof[c]) l++; }
        for (int i = j->vs[f]; i < j->vs[l]; i++) { int v = j->vu[i]; if (j->tx[v] == t && a[v] == pl) ADD(v, p); else if (j->tx[v] == t2 && a[v] == p) ADD(v, pl); } } }
    if (!ng) continue; int k = 0, was = have; for (int g = 0; g < ng; g++) { int v = grp[g]; mu[v] = 0; if (a[v] == to[g]) continue; COUNT(v, a[v], -1) COUNT(v, to[g], 1) a[v] = to[g]; }
    long long d = j->rule * (have - was); for (int g = 0; g < ng; g++) if (old[g] != to[g]) for (int i = j->us[grp[g]]; i < j->us[grp[g] + 1]; i++) { int c = j->uc[i]; if (!mk[c]) ls[k++] = c; mk[c] |= 1 << old[g] | 1 << to[g]; PUT(c, ui[i], old[g], -); PUT(c, ui[i], to[g], +); }
    for (int i = 0; i < k; i++) { int c = ls[i], *o = lf + i * P; for (int p = 0; p < P; p++) if (mk[c] >> p & 1) d += (o[p] = cost(j, V + c, W, c, p)) - cc[c * P + p]; }
    int ok = d <= 0 || rnd() / 4294967296. < exp(-(double)d / Te); for (int i = 0; i < k; i++) { int c = ls[i]; if (ok) for (int p = 0; p < P; p++) if (mk[c] >> p & 1) cc[c * P + p] = lf[i * P + p]; mk[c] = 0; }
    if (ok) cur += d; else for (int g = ng - 1; g >= 0; g--) { int v = grp[g]; if (old[g] == to[g]) continue; COUNT(v, to[g], -1) COUNT(v, old[g], 1) a[v] = old[g]; for (int i = j->us[v]; i < j->us[v + 1]; i++) { int c = j->uc[i]; PUT(c, ui[i], to[g], -); PUT(c, ui[i], old[g], +); } }
    if (cur < top) { top = cur; memcpy(best, a, 4 * N); } }
  memcpy(a, best, 4 * N); free(cc); free(best); free(grp); free(old); free(to); free(ls); free(lf); free(mk); free(mu); free(cn); free(V); free(lt); free(W); free(num); free(ui); free(fill); return top; }
/* the best box of h rows, w columns, 16 directions in a circle (an arc of them): most gain -> gain; o: first and last row, column, first direction, how many */
long long box(const int *g, int h, int w, int *o) {
  long long best = 0; int *col = malloc(sizeof(int) * w * 16); o[0] = -1;
  for (int y0 = 0; y0 < h; y0++) { memset(col, 0, sizeof(int) * w * 16);
    for (int y1 = y0; y1 < h && y1 < y0 + 16; y1++) { for (int i = 0; i < w * 16; i++) col[i] += g[y1 * w * 16 + i];
      for (int x0 = 0; x0 < w; x0++) { int s[16] = {0}; for (int x1 = x0; x1 < w && x1 < x0 + 16; x1++) { long long all = 0, mx = -1, c = 0, mn = 1, e = 0; int st = 0, b0 = 0, b1 = 0, ns = 0, n0 = 0, n1 = 0;
        for (int d = 0; d < 16; d++) { int v = s[d] += col[x1 * 16 + d]; all += v; if (c <= 0) c = v, st = d; else c += v; if (c > mx) mx = c, b0 = st, b1 = d; if (e >= 0) e = v, ns = d; else e += v; if (e < mn) mn = e, n0 = ns, n1 = d; }
        if (mx > best) { best = mx; o[0] = y0; o[1] = y1; o[2] = x0; o[3] = x1; o[4] = b0; o[5] = b1 - b0 + 1; }
        if (all - mn > best && n1 - n0 < 15) { best = all - mn; o[0] = y0; o[1] = y1; o[2] = x0; o[3] = x1; o[4] = n1 + 1 & 15; o[5] = 15 - (n1 - n0); } } } } }
  free(col); return best; }
