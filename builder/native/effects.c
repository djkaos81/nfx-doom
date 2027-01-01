/* effects.c : the slow sums of the sound effects.  SPDX-License-Identifier: GPL-2.0-or-later */
typedef long long I;
/* the chip's arithmetic, as _chip() of a5/fx/stream.py: T (n, K, 32), vol (n, K), nz (n, m, 2) -> S values */
void chip(I n, I K, I m, const I *T, const I *vol, const I *nz, double first, I S, I once, I same, double *out) {
  I ph[16] = {0}, lf = 1, u = 0; double nxt = first;
  for (int k = 0; k < K; k++) ph[k] = same ? 0 : (I)k << 16;
  for (I i = 0; i < S; i++) {
    while (u + 1 < n && i >= nxt) { u++; nxt += first; for (int k = 0; k < K; k++) ph[k] = same ? 0 : (I)k << 16; }
    I s = 0;
    for (int k = 0; k < K; k++) { I q = (ph[k] + once) & 0x3FFFFF; s += T[(u * K + k) * 32 + (q >> 17)] * vol[u * K + k]; ph[k] = q; }
    for (int j = 0; j < m; j++) { I p = ph[K + j], q = (p + nz[(u * m + j) * 2 + 1]) & 0x3FFFFF; if ((p ^ q) >> 17 & 1) lf = lf >> 1 | ((lf ^ lf >> 1) & 1) << 14; s += (lf & 1 ? 127 : -128) * nz[(u * m + j) * 2]; ph[K + j] = q; }
    out[i] = s / (128. * 63); } }
/* x with up - 1 zeros between its values, filter h, every down-th value from skip on */
void steps(I n, const double *x, I nh, const double *h, I up, I down, I skip, I no, double *out) {
  for (I i = 0; i < no; i++) { I t = (i + skip) * down, k = t / up; double s = 0; I j = k >= n ? n - 1 : k; for (; j >= 0; j--) { I q = t - j * up; if (q >= nh) break; s += x[j] * h[q]; } out[i] = s; } }
/* second-order sections (b0 b1 b2 1 a1 a2), z: state at the start */
void sections(I m, const double *c, I n, double *x, double *z) {
  for (I k = 0; k < m; k++) { const double *q = c + 6 * k; double a = z[2 * k], b = z[2 * k + 1]; for (I i = 0; i < n; i++) { double v = x[i], y = q[0] * v + a; a = q[1] * v - q[4] * y + b; b = q[2] * v - q[5] * y; x[i] = y; } } }
/* icm() of a5/fx/smooth.py: one value after another is put to the level that suits best.  A (n, n), b (n), l: m levels, x: numbers of the levels, z: the values */
void icm(I n, I m, const double *A, const double *b, const double *l, I *x, double *z) {
  double r[64]; for (I i = 0; i < n; i++) z[i] = l[x[i]];
  for (I i = 0; i < n; i++) { double s = 0; for (I k = 0; k < n; k++) s += A[i * n + k] * z[k]; r[i] = b[i] - s; }
  for (int it = 0; it < 12; it++) { int ch = 0;
    for (I i = 0; i < n; i++) { double w = z[i] + r[i] / A[i * n + i], best = 1e300; I j = 0; for (I k = 0; k < m; k++) { double d = l[k] - w; if (d < 0) d = -d; if (d < best) best = d, j = k; }
      if (j != x[i]) { double d = l[j] - z[i]; z[i] += d; x[i] = j; for (I k = 0; k < n; k++) r[k] -= A[k * n + i] * d; ch = 1; } }
    if (!ch) break; } }
