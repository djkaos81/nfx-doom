/* SPDX-License-Identifier: GPL-2.0-or-later */
/* walk.c: the picture unit of the game (parts/game/engine/unit.c) and, for the builder, one turn on the spot with the dots of every piece of wall, floor and ceiling counted: what wad2nes/deal.py look() does with NumPy, in one call.
   Whole numbers only. */
#include <stdlib.h>
#include "unit.c"
static i32 sines[16][2];
API(turns) void turns(const i32 *s) { for (int w = 0; w < 16; w++) { sines[w][0] = s[2 * w]; sines[w][1] = s[2 * w + 1]; } }                     /* sine and cosine of the 16 directions, times 16,384 */
static int less(const void *a, const void *b) { return *(const i32 *)a - *(const i32 *)b; }
/* o: pairs (number of a piece as deal.py makes it, dots), sorted for each direction; room: how many fit; many: pairs of each direction; seen: a byte for every wall; worst: VISN FETCH LINE LATE MISSING LOST */
API(spot) void spot(i32 x, i32 z, i32 y, i32 *o, i32 room, i32 *many, u8 *seen, i32 *worst) {
  static const int W[6] = {VISN, FETCH, LINE, LATE, MISSING, LOST}; static i32 t[1 << 22], list[61440]; int at = 0;
  for (int w = 0; w < 16; w++) {
    i32 s = sines[w][0], c = sines[w][1]; P[EX] = x; P[EZ] = z; P[EY] = y; P[Y0] = 104; P[FX] = -s; P[FZ] = -c; P[RX] = c; P[RZ] = -s; P[YAW] = (1024 - w * 64) & 1023;
    front(); P[MISSING] = P[MOST] = P[LINE] = P[PLOST] = P[PLINE] = P[LATE] = 0; for (int q = 0; q < H0; q++) line(q);
    if (!(w & 1)) { for (int i = 0; i < P[VISN]; i++) seen[vis[i].k] = 1; for (int i = 0; i < 6; i++) if (P[W[i]] > worst[i]) worst[i] = P[W[i]]; }
    int n = 0; for (int q = 0; q < 256 * H0;) { int k = kind[q], d = id[q], u = own[q], p = q++; while (q < 256 * H0 && kind[q] == k && id[q] == d && (own[q] == u || k > 2)) q++; if (!k) continue; i32 e = (k < 3 ? u * 128 + ((d - 10000) & 127) : d) * 8 + k; if (e < 0 || e >= 1 << 22) continue; if (!t[e]) list[n++] = e; t[e] += q - p; }
    qsort(list, n, 4, less); many[w] = 0; for (int i = 0; i < n; i++) { if (at < room) { o[2 * at] = list[i]; o[2 * at + 1] = t[list[i]]; at++; many[w]++; } t[list[i]] = 0; } } }
