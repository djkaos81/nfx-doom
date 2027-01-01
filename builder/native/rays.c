/* rays.c : which of nq points can be seen from a point p past nw walls (corner, way to the other corner).  The same sum as in seen() of the rules' level.py, with an end at the first wall in the way.  SPDX-License-Identifier: GPL-2.0-or-later */
#define N 16
void clear_ways(double px, double py, int nq, const double *q, int nw, const double *w, unsigned char *out) {
  static _Thread_local int last; const double *ax = w, *ay = w + nw, *ex = w + 2 * nw, *ey = w + 3 * nw;
  for (int k = 0; k < nq; k++) { double dx = q[2 * k] - px, dy = q[2 * k + 1] - py; int hit = 0;
    for (int b = -N; b < nw && !hit; b += N) { int from = b < 0 ? last : b; if (from + N > nw) from = nw - N;
      for (int i = from; i < from + N; i++) { double den = dx * ey[i] - dy * ex[i]; den = den == 0 ? 1e-9 : den; double x = ax[i] - px, y = ay[i] - py, t = (x * ey[i] - y * ex[i]) / den, u = (x * dy - y * dx) / den; hit |= (t > 0) & (t < 1) & (u >= 0) & (u <= 1); }
      if (hit) last = from; }
    out[k] = !hit; } }
