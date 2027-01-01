/* SPDX-License-Identifier: GPL-2.0-or-later */
// The line-walked sector engine as the chip would do it: whole numbers only, the same widths and roundings as hdl/.  This file is the reference of the
// Verilog tests and, compiled to WebAssembly, the engine of the laboratory page.  C99, no library.
//
// Once a picture   front(): walk the BSP of the level from near to far, project every wall by its line equation, drop what closed columns hide -> list of walls
// Once a line      line():  walk that list; a dot that is not covered yet is floor, ceiling, wall or still open.  No list per column, no frame buffer.
// Once a dot       dot():   1/distance -> distance -> place in the world -> texture, light, fog -> shade
#include <stdint.h>
#ifdef SECTOR                                                             // inside interface/sector.c: levels, pictures and colours come from the chip's own memories, see there
#define API(n) static
#define ONLY(chip, page) chip
#else
#define API(n) __attribute__((visibility("default")))
#define ONLY(chip, page) page
#endif
typedef int32_t i32; typedef int64_t i64; typedef uint32_t u32; typedef uint64_t u64; typedef uint8_t u8; typedef int16_t i16; typedef uint16_t u16;
#ifndef NH
#define NH 64            // heights the chip has; the study of larger levels compiles more
#endif
enum { KX = 160, KY = 183, NEAR = 24, H0 = 208, INF = 63, SKY = ONLY(31, 255), MAXN = 4096, MAXV = 512, MAXF = 512, MAXP = 64 };
typedef struct { i32 ax, az, bx, bz; i32 h[6]; i32 t[ONLY(8, 6)]; i32 solid, mid, f, n, sec, vert, off, oct; } Node;                              // corners in 1/256 m
typedef struct { i32 x0, x1, y0, y1, iz, st, dir, lift; i32 ff, fc, fr, bf, bc, br, ft, ct, lt, ut, solid, mid, sec, vert, off, oct, k, obj, slab; } Wall;          // obj: 0 the building, n a front side of thing n, -n a back side
typedef struct { i32 ax, az, bx, bz, lo, hi, t, top, sec, vert, off, oct, obj; } Face;                                                 // side of a turning thing: two heights
static Node node[MAXN]; static Wall vis[MAXV]; static Face face[MAXF];
static i32 H[NH]; static u8 dyn[NH], grid[4096], tex[256][4096], flow[256]; static u16 mat[1024], shade[61440], cols[16][16]; static i16 id[61440]; static i32 izb[61440]; static u8 kind[61440], out[61440]; static i16 own[61440]; static u8 side[1024];          // own: twice the wall that drew the dot, + 1 from behind (wad2nes/deal.py)
static u16 shtab[512]; static u8 pair[64][4][3], pal[13]; static u8 texel[512 * 1024]; static i32 runl[64]; static u8 spal[12], oamp[16 * 32];                                                // pictures: rows of eight runs; list of 12 and 16 words with the columns of sprites; palettes of the sprites, palette of each column in each row
static i32 hd[NH], hk[NH], rh[NH], rs[NH], T[NH], top[256], bot[256], under[256], from[256], tag[256]; static i32 clk[240], left_[240];
// what the page sets and reads
static i32 P[64]; enum { NN, EX, EZ, EY, Y0, FX, FZ, RX, RZ, YAW, ROOF, SKYH, FOG0, FOG1, FLASH, ANIM, PULSE, CAP, GUARD, LIGHT, FOG, TEXON, TB, NF, NP, SMALL, LAMP, HOLE, WINDOW, FARL, OX, OZ, /* results */ VISN = 32, LOST, DROP, VISITED, CLOCKS, OPEN, DEEP, LINE, MISSING, MOST, PLOST, PLINE, LATE, SLOPE, FETCH, SEEN };
enum { JIT = 52, FGATE = 53, FSH = 54 };
static i32 DX, DZ, SX, SZ, vn;
static inline i32 cla(i32 v, i32 a, i32 b) { return v < a ? a : v > b ? b : v; }
static inline i64 fdiv(i64 a, i64 b) { i64 q = a / b; return a % b && (a < 0) != (b < 0) ? q - 1 : q; }
static i32 RB[128], RS[128];
#ifdef SECTOR
static const Node *fetch(i32 p); static const u8 *runs_of(i32 place, i32 row);
#endif
API(init) void init(void) { for (int i = 0; i < 128; i++) { i64 a = (((i64)1 << 38) / (524288 + (i64)i * 4096) + 1) >> 1, b = (((i64)1 << 38) / (524288 + (i64)(i + 1) * 4096) + 1) >> 1; if (a > 262143) a = 262143; RB[i] = (i32)a; RS[i] = (i32)(a - b); } }
// 1/distance and everything compared with it: 16 bits, 4 of exponent, 12 of mantissa; the value counts 2^-22 1/m.  Order is kept, so numbers compare as they are.
static inline i32 enc(i64 v) { if (v < 4096) return v < 0 ? 0 : (i32)v; if (v > 67108863) v = 67108863; int e = 63 - __builtin_clzll((u64)v) - 11; return e << 12 | ((i32)(v >> (e - 1)) & 4095); }
static inline i32 dec(i32 f) { i32 e = f >> 12, m = f & 4095; return e ? (4096 + m) << (e - 1) : m; }
static inline i32 enst(i64 v) { if (v < 16384) return (i32)v; if (v > 536870911) v = 536870911; int e = 63 - __builtin_clzll((u64)v) - 13; return e << 14 | ((i32)(v >> (e - 1)) & 16383); }             // step a column, 2^-26 1/m: 4 and 14 bits
static inline i32 dest(i32 f) { i32 e = f >> 14, m = f & 16383; return e ? (16384 + m) << (e - 1) : m; }
static inline i32 recip(i32 f) { i32 e = f >> 12, m = f & 4095, i = m >> 5; if (e < 5) return 65535; i32 r = RB[i] - (RS[i] * (m & 31) >> 5), z = r >> (e - 3); return z > 65535 ? 65535 : z; }      // -> 1/1024 m
static u8 mark[4096];                                                    // walls read in this picture, for the maps of the films
#ifdef TRACE
static u16 texa[61440];
#else
#define texa 0
#endif
API(ptr) void *ptr(i32 n) { void *t[] = {node, vis, face, runl, H, dyn, grid, tex, flow, mat, shade, cols, id, izb, kind, out, shtab, pair, pal, texel, clk, P, left_, top, bot, hd, rh, rs, runl, spal, oamp, mark, texa, own}; return t[n]; }
static void camera(void) {
  if (ONLY(0, 1)) { SX = (P[RX] * 64 + (P[RX] >= 0 ? KX / 2 : -KX / 2)) / KX; SZ = (P[RZ] * 64 + (P[RZ] >= 0 ? KX / 2 : -KX / 2)) / KX; DX = P[FX] * 64 - SX * 128 + (SX >> 1); DZ = P[FZ] * 64 - SZ * 128 + (SZ >> 1); }
  for (int i = 0; i < NH; i++) { i32 h = i == INF ? 4095 : H[i] - P[EY]; if (i != INF) h += h < 0 ? -3 : 3; hd[i] = h; hk[i] = h * KY >> 4; i32 a = hk[i] < 0 ? -hk[i] : hk[i], r = 67108864 / a; if (r > 65535) { rh[i] = r >> 5; rs[i] = 1; } else { rh[i] = r; rs[i] = 0; } }
}
static int col(i32 x, i32 z, int side) { if (z <= NEAR) return side; i64 n = (i64)2 * KX * x + (i64)257 * z; if (n <= 0) return 0; i64 q = n / (2 * z); return q > 256 ? 256 : (int)q; }
// first and last column of a wall seen with its first corner on the left; 1/distance at its far end and the step a column towards the near end; C is twice the area between the wall and the eye
static inline i32 invz(i32 dx, i32 dz, i64 C, i32 c) { i32 D0x = ((DX & ~31) + c * SX) >> 6, D0z = ((DZ & ~31) + c * SZ) >> 6; i64 N = (i64)dz * D0x - (i64)dx * D0z; int sh = 0; while (C >> sh >= 131072) sh++; i64 d = C >> sh; if (d < 1) d = 1; if (N < 0) N = 0; N = (N << 16 >> sh) / d; while (N >> 26) N >>= 1; return enc(N); }          // an exponent beyond the last one keeps its digits
static int span(i32 x1, i32 z1, i32 x2, i32 z2, i64 C, i32 *l, i32 *h, i32 *iz, i32 *st, int *dir) {
  i32 ax = x1 - P[EX], az = z1 - P[EZ], bx = x2 - P[EX], bz = z2 - P[EZ], za = (i32)(((i64)ax * P[FX] + (i64)az * P[FZ]) >> 12), zb = (i32)(((i64)bx * P[FX] + (i64)bz * P[FZ]) >> 12), xa = (i32)(((i64)ax * P[RX] + (i64)az * P[RZ]) >> 12), xb = (i32)(((i64)bx * P[RX] + (i64)bz * P[RZ]) >> 12);
  if (za <= NEAR && (zb <= NEAR || (xa >= 0 && xb >= 0)) || zb <= NEAR && xa < 0 && xb < 0) return 0; *l = col(xa, za, 0); *h = col(xb, zb, 256); if (*l >= *h) return 0;
  i32 dx = x2 - x1, dz = z2 - z1; i64 M = (i64)dz * SX - (i64)dx * SZ; *dir = M < 0; if (M < 0) M = -M; int sh = 0; while (C >> sh >= 131072) sh++; i64 d = C >> sh; if (d < 1) d = 1; *iz = invz(dx, dz, C, *dir ? *h - 1 : *l); M = (M << 14 >> sh) / d; while (M >> 29) M >>= 1; *st = enst(M); return 1;
}
static inline i32 row(i32 h, i32 z) { if (h == INF) return -1; int n = z >= 131072; i64 v = ((i64)hk[h] * (n ? z >> 3 : z) + (n ? 32768 : 262144)) >> (n ? 16 : 19); i64 y = P[Y0] - v; return y < -1 ? -1 : y > H0 + 1 ? H0 + 1 : (i32)y; }          // first line whose middle is below height h, at 1/distance z
static i32 plo, phi, gave;                                                // after the first wall given up the lines are no longer started afresh: the walls behind reach over it, else it would stay empty
static void wall(const Node *r, int F, i64 cr, int k) {
  if (r->solid && !F) return; i32 l, h, iz, st; int dir; P[CLOCKS] += 40; if (!(F ? span(r->ax, r->az, r->bx, r->bz, cr, &l, &h, &iz, &st, &dir) : span(r->bx, r->bz, r->ax, r->az, -cr, &l, &h, &iz, &st, &dir))) return; P[CLOCKS] += 130;
  const i32 *f = r->h + (F ? 0 : 3), *b = r->h + (F ? 3 : 0); i32 a = dec(iz) * 16, step = dest(st), lo = gave ? plo : 999, hi = gave ? phi : -1, x0 = -1, x1 = -1, area = 0, shuts = 0; const int sf = f[0] == b[0], sc = f[1] == b[1] && f[2] == b[2];      // the same floor, ceiling and roof go on behind it (the compiler gives another number to an equal height with another texture): a later wall draws them
  const int sky = ONLY(r->t[F ? 3 : 1] == SKY, b[1] == P[SKYH]);
  for (i32 q = h - l, x = dir ? h - 1 : l; q > 0; q--, x += dir ? -1 : 1, a += step) {
    if (a > 1073741823) a = 1073741823; P[CLOCKS] += 2; if (top[x] >= bot[x]) continue; P[CLOCKS] += r->solid ? 1 : 8; i32 z = a >> 10, t0 = top[x], b0 = bot[x], fl = 0, t = t0, e = b0, draws = r->mid & 1;
    if (r->solid) { draws = 1; t = 99; e = 0; area += b0 - t0; }
    else {
      i32 y = row(f[0], z), y2 = row(b[0], z); if (y2 < y) y = y2; if (y < e && !sf) { draws = 1; e = y; }
      i32 c = row(f[1], z), o = row(f[2], z); if (under[x] == 2 ? hd[f[2]] > 0 : under[x]) { if (c > t && !sc) { draws = 1; t = c; } } else if (!sc && c > t && o < e && c > o) { draws = 1; if (e <= c) e = o; else fl = 1; }     // under a roof its ceiling closes the column from above, over it the roof from below
      if (!sc) { c = row(b[1], z); o = row(b[2], z); if (c > t && o < e && c > o) { draws = 1; if (t < o && e > c) fl = 1; } if (t >= o) { if (c > t) t = c; } else if (e <= c && o < e) e = o; under[x] = b[2] == INF || t >= c; if (b[2] != INF && o > t && t < e) fl = 1; } area += (t > t0 ? t - t0 : 0) + (b0 > e ? b0 - e : 0);
    }
    if (draws) { if (x0 < 0) x0 = x; x1 = x; if (!(r->mid & 1) && !fl && t < e) { i32 u0 = t > t0 ? t0 : e, u1 = e < b0 ? b0 : t; if (u0 < lo) lo = u0; if (u1 > hi) hi = u1; } else { if (t0 < lo) lo = t0; if (b0 > hi) hi = b0; } }
    if (t >= e) { shuts = 1; P[OPEN]--; t = 99; e = 0; } top[x] = t; bot[x] = e;
  }
  plo = lo; phi = hi; if (x1 < 0) return; if (area < P[SMALL] + (!P[GUARD] ? 0 : vn >= 120 ? 448 : vn >= 104 ? 64 : vn >= 80 ? 32 : 0) && !(r->mid & 1) && !shuts) {      // a wall that closes a column for good is never given up: nothing behind could fill it
      P[DROP]++; gave = 1; return; } if (vn >= P[CAP]) { P[LOST]++; return; }
  Wall *w = &vis[vn++]; w->x0 = x0; w->x1 = x1; w->dir = dir; w->y0 = lo > 0 ? lo - 1 & ~3 : 0; w->y1 = hi | 3;  w->iz = F ? invz(r->bx - r->ax, r->bz - r->az, cr, x0) : invz(r->ax - r->bx, r->az - r->bz, -cr, x0); w->st = st; w->ff = f[0]; w->fc = f[1]; w->fr = f[2]; w->bf = b[0]; w->bc = b[1]; w->br = b[2];
  w->ft = r->t[F ? 0 : 2]; w->ct = r->t[F ? 1 : 3]; w->lt = r->t[4]; w->slab = 0; w->ut = sky ? SKY : w->slab ? r->t[F ? 3 : 1] : r->t[5]; w->solid = r->solid; w->mid = r->mid & 1; w->sec = r->sec; w->vert = r->vert; w->lift = ONLY(r->t[6], r->mid >> 1); w->off = r->off; w->oct = F ? r->oct : (r->oct + 4) & 7; w->k = k; side[w - vis] = !F; w->obj = 0;
}
API(front) void front(void) {
  static i32 st[256]; static i64 crs[64]; int sp = 0; i32 press = P[VISN] + P[LOST]; vn = 0; gave = 0; for (int k = 0; k < P[NN]; k++) mark[k] = 0; camera();
  if (ONLY(1, 0)) ; else if (!P[GUARD]) P[SMALL] = 0; else if (P[LOST]) P[SMALL] = P[SMALL] * 3 / 2 + 8 + P[LOST] / 4; else if (press * 100 > 90 * P[CAP] || P[LINE] > 2950) P[SMALL] += 2 + P[SMALL] / 8; else if (press * 100 < 80 * P[CAP] && P[LINE] < 2600) P[SMALL] -= (P[SMALL] + 15) / 16;       // walls of few dots give way when the list is nearly full
  P[FETCH] = P[LOST] = P[DROP] = P[VISITED] = P[DEEP] = 0; P[CLOCKS] = 2700; P[OPEN] = 256; P[OX] = ((P[EX] + (P[FX] * 13 >> 6)) >> 8) - 16; P[OZ] = ((P[EZ] + (P[FZ] * 13 >> 6)) >> 8) - 16; for (int x = 0; x < 256; x++) { top[x] = 0; bot[x] = H0; under[x] = 2; }
  if (P[NN]) st[sp++] = 0; (void)crs;
  while (sp && P[OPEN]) {
    i32 q = st[--sp], back = q & 1, p = q >> 1; const Node *r = ONLY(fetch(p), &node[p]); i64 cr = (i64)(r->bx - r->ax) * (P[EZ] - r->az) - (i64)(r->bz - r->az) * (P[EX] - r->ax); int F = cr >= 0; P[CLOCKS] += 3;
    if (back) { if (F ? r->f : r->n - 1 - r->f) { P[FETCH]++; P[CLOCKS] += 24; } wall(r, F, cr, p); continue; }
    mark[p] = 1; P[VISITED]++; P[FETCH]++; P[CLOCKS] += 24; i32 f = r->f ? p + 1 : -1, b = r->n - 1 - r->f ? p + 1 + r->f : -1, nr = F ? f : b, fa = F ? b : f; if (fa >= 0) st[sp++] = fa << 1; st[sp++] = p << 1 | 1; if (nr >= 0) st[sp++] = nr << 1; if (sp > P[DEEP]) P[DEEP] = sp;
  }
  // sides of turning things come behind the walls; the depth of every dot decides.  Three rounds a prism: its lines, its front sides, its back sides
  for (int g = 0, e2 = 0; g < P[NF]; g = e2) { e2 = g; while (e2 < P[NF] && face[e2].obj == face[g].obj) e2++; i32 lo = 999, hi = -1; for (int ps = 0; ps < 3; ps++) for (int i = g; i < e2; i++) { const Face *f = &face[i]; i64 cr = (i64)(f->bx - f->ax) * (P[EZ] - f->az) - (i64)(f->bz - f->az) * (P[EX] - f->ax); int F = cr >= 0; i32 l, h, iz, s; int dir; P[CLOCKS] += 20; if (ps && F == ps - 1) continue; if (!F && !(hd[f->hi] < 0 || hd[f->lo] > 0)) continue; if (!(F ? span(f->ax, f->az, f->bx, f->bz, cr, &l, &h, &iz, &s, &dir) : span(f->bx, f->bz, f->ax, f->az, -cr, &l, &h, &iz, &s, &dir))) continue; P[CLOCKS] += 150;
    if (ps && vn >= P[CAP]) { P[LOST]++; continue; } Wall *w = &vis[vn]; *w = (Wall){0}; w->x0 = dir ? h - 1 : l; w->x1 = dir ? l : h - 1; w->dir = dir; i32 z1 = dec(iz) >> 6; i64 e = dec(iz) + ((i64)dest(s) * (h - 1 - l) >> 4); i32 z2 = e > 67108863 ? 1048575 : (i32)(e >> 6), a = row(f->hi, z1), b = row(f->hi, z2), c = row(f->lo, z1), d = row(f->lo, z2);
    if (!ps) { if (a > b) a = b; if (c < d) c = d; if (a < lo) lo = a; if (c > hi) hi = c; continue; } vn++; w->y0 = lo & ~3; w->y1 = hi | 3; w->iz = iz; w->st = s; w->bf = f->lo; w->bc = f->hi; w->lt = f->t; w->ct = f->top; w->sec = f->sec; w->vert = f->vert; w->lift = 2; w->off = f->off; w->oct = f->oct; w->k = 5000 + f->obj; w->obj = F ? f->obj : -f->obj; } }
  P[VISN] = vn;
}
static const u8 BAYER[16] = {0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5}; static const i16 NX[8] = {0, 72, 102, 72, 0, -72, -102, -72}, NZ[8] = {102, 72, 0, -72, -102, -72, 0, 72}; static const signed char BIAS[8] = {1, 0, -2, -1, 1, 0, -2, -1};
static inline i32 lit(i32 m, i32 d, i32 tint, i32 b, i32 x, i32 y, i32 lx, i32 lz, i32 z, i32 t) {
  i32 ramp = m >> 8; if (ramp >= 12) return ramp << 5 | cla(16 + d + (ONLY(ramp == 12, flow[t] & 2) ? P[PULSE] : 0), 0, 31); if (tint) ramp ^= 1; if (!P[LIGHT]) return ramp << 5 | cla(18 + d + b, 0, 31);
  i32 j = ONLY(0, P[JIT]) ? (BAYER[(y & 3) << 2 | (x & 3)] << 4) - 120 : 0; if ((x ^ y) & 1) lx += j; else lz += j;
  i32 gx = lx >> 8, gz = lz >> 8, g = P[WINDOW] && ((gx - P[OX] & 63) > 31 || (gz - P[OZ] & 63) > 31) ? P[FARL] : grid[(gz & 31) << 5 | (gx & 31)] * 2 + 1, f = P[FOG] && g < ONLY(15, P[FGATE]) ? cla((z >> 10) - P[FOG0] >> ONLY(1, P[FSH]), 0, 31) : 0; if (P[LAMP]) { i32 q = P[LAMP] - (z >> 9); if (q > g) g = q; }
  return ramp << 5 | cla(g + b + P[FLASH] + (P[51] && z > P[51] ? d >> 2 : z > P[48] ? d >> 1 : d) - f, 0, 31);
}
static inline i32 sky(i32 x, i32 y) {                                    // 256 columns of sky, four times a turn, as 64 x 32 texels of 4 x 4 dots in two textures; its lowest line is the horizon
  i32 c = (x + P[YAW]) & 1023, v = cla(P[Y0] - 1 - y, 0, 127), t = ONLY(14, 253) + (c >> 7 & 1), m = mat[t << 2 | tex[t][(31 - (v >> 2)) << 5 | (c >> 2 & 31)]];
  return (m >> 8) << 5 | cla(21 + (m & 255) - 128, 0, 31);
}
static inline i32 dot(i32 x, i32 y, i32 d2, i32 k, i32 t, i32 iz, const Wall *w) {
  if (t == SKY) return sky(x, y); i32 z = recip(iz), dx = (DX + x * SX) >> 6, dz = (DZ + x * SZ) >> 6, px = P[EX] + (i32)(((i64)dx * z) >> 16), pz = P[EZ] + (i32)(((i64)dz * z) >> 16), u, v, b = 0, lx = px, lz = pz, tx = t, tb = P[TB], sh = 9 - tb, M = (1 << tb) - 1;
  if (k > 2) { i32 h = 2 * P[EY] - (i32)(((i64)d2 * 179 * z) >> 18), g = w->lift == 2 ? (H[w->bf] >> 3 & 31) << 4 : (H[k == 3 ? (w->lift ? w->ff : w->fc) : k == 6 ? w->fc : w->lift ? w->fc : k == 4 ? w->bc : w->bf] >> 3 & 31) << 4; u = ((w->vert ? pz : px) * w->sec) >> 8; if ((w->vert ? 0x0E : 0x38) >> w->oct & 1) u = ~u; u += w->off << 4; v = -(h - g); lx += NX[w->oct]; lz += NZ[w->oct]; b = BIAS[w->oct]; } else { u = px; v = pz; if (flow[tx] & 1) { u += P[ANIM] << 1; v += P[ANIM]; } if (k == 1) b = -2; }
#ifdef TRACE
  texa[y << 8 | x] = 1 << 15 | tx << 10 | (v >> 4 & 31) << 5 | (u >> 4 & 31);          // place read in the texture, for tools/samples.js
#endif
  i32 q = P[TEXON] ? tex[tx][(v >> sh & M) << tb | (u >> sh & M)] : 2; if (k == 6 && !q) return -1; i32 m = mat[tx << 2 | q]; return lit(m, (m & 255) - 128, 0, b, x, y, lx, lz, z, tx);
}
API(line) void line(i32 y) {
  i32 base = y * 256, d2 = 2 * y + 1 - 2 * P[Y0], ad = d2 < 0 ? -d2 : d2, left = 256, c = 140, used = 0; u16 *sh = shade + base; u8 *kd = kind + base; i16 *ids = id + base; i32 *zb = izb + base;
  for (int i = 0; i < NH; i++) T[i] = i != INF && hd[i] && (hd[i] > 0) == (d2 < 0) ? enc(rs[i] ? (i64)ad * rh[i] << 3 : (i64)ad * rh[i] >> 2) : 0;          // where the ray of this line meets each height
  for (int x = 0; x < 256; x++) { kd[x] = 0; from[x] = 65535; zb[x] = 0; }
  int n = 0; for (; n < vn && !vis[n].obj; n++) {
    const Wall *w = &vis[n]; if (!left) break; if (y < w->y0 || y > w->y1 ) { c++; continue; } used++; const i32 wide = (w->dir ? w->x0 - w->x1 : w->x1 - w->x0) + 1, sg = w->dir ? -1 : 1; c += (wide < 8 ? 8 : wide) + 2 + (w->mid ? wide + 14 : 0);
    const i32 tff = T[w->ff], tfc = T[w->fc], tfr = T[w->fr], tbf = T[w->bf], tbc = T[w->bc], tbr = T[w->br], pff = hd[w->ff] > 0, pfc = hd[w->fc] > 0, pfr = hd[w->fr] > 0, pbf = hd[w->bf] > 0, pbc = hd[w->bc] > 0, pbr = hd[w->br] > 0, st = dest(w->st); i32 a = dec(w->iz) * 16;
    for (i32 i = 0, x = w->x0; i < wide; i++, x += sg, a += st) {
      if (a > 1073741823) a = 1073741823; if (kd[x]) continue; i32 z = enc(a >> 4), k, t, v = z;        // the ray is above height h where it meets the wall if (T > z) == (h above the eye); T > z means it has crossed h before
      if ((tff > z) != pff) { k = 2; t = w->ft; v = tff; } else if (pfc && tfc > z && tfc <= from[x]) { k = 1; t = w->ct; v = tfc; } else if (!pfr && tfr > z && tfr <= from[x]) { k = 2; t = P[ROOF]; v = tfr; }
      else if (w->solid) { k = 3; t = w->lt; } else if ((tbf > z) != pbf) { k = 5; t = w->lt; } else if ((tbc > z) == pbc && (tbr > z) != pbr) { k = 4; t = w->ut; if (w->slab) { k = 1; v = tbc; } }   // over a slab: the ceiling of the room beyond goes on above it
      else if (w->mid && (tfr > z) != pfr) { k = 6; t = w->lt; } else { from[x] = z; continue; }
      i32 s = dot(x, y, d2, k, t, v, w); if (s < 0) { from[x] = z; continue; } sh[x] = s; kd[x] = k; ids[x] = k < 3 ? 10000 + (k == 1 ? w->slab && v == tbc ? w->bc : w->fc : w->ff) * 128 + t : w->k; own[base + x] = w->k << 1 | side[n]; zb[x] = v; left--;
    }
  }
  while (n < vn && !vis[n].obj) n++;
  if (left) { c += 260; for (int x = 0; x < 256; x++) if (!kd[x]) { ids[x] = -1; sh[x] = P[HOLE] == 1 ? 0 : P[HOLE] == 2 && !(P[SKYH] >= 0 && d2 < 0) && x ? sh[x - 1] : sky(x, y);        // hills go on below the horizon; 2: colour of the dot on the left, for comparison
 zb[x] = 0; } }
  for (int x = 0; x < 256; x++) tag[x] = 0;                                 // the chip uses the bit "covered" for this: front sides open it where the ray passes above or below them, back sides close it
  for (; n < vn; n++) {
    const Wall *w = &vis[n]; if (y < w->y0 || y > w->y1) { c++; continue; } used++; const i32 wide = (w->dir ? w->x0 - w->x1 : w->x1 - w->x0) + 1, sg = w->dir ? -1 : 1; c += (wide < 8 ? 8 : wide) + 2; i32 a = dec(w->iz) * 16; const i32 st = dest(w->st), th = T[w->bc], tl = T[w->bf], ph = hd[w->bc] > 0, pl = hd[w->bf] > 0;
    for (i32 i = 0, x = w->x0; i < wide; i++, x += sg, a += st) {
      if (a > 1073741823) a = 1073741823; i32 z = enc(a >> 4), v = z, k, t; int above = (th > z) == ph, below = (tl > z) != pl;
      if (w->obj > 0) { tag[x] = (above && !ph) || (below && pl); if (above || below) continue; k = 7; t = w->lt; }
      else { if (!tag[x]) continue; tag[x] = 0; if (!ph && !above) v = th; else if (pl && !below) v = tl; else continue; k = 2; t = w->ct; if (v <= z) continue; }
      if (v <= zb[x]) continue; i32 s = dot(x, y, d2, k, t, v, w); sh[x] = s; kd[x] = 7; ids[x] = w->k; zb[x] = v;
    }
  }
  // scaled pictures from rows of runs, far ones first (hdl/pl_runs.v): four words each, see there; what the line has no time for is left out
  int on = 0; const int ready = c + 24; c = ready + 49; if (y > 8) for (int i = 0; i < 12; i++) {
    const i32 *p = runl + i * 4, first = (p[2] >> 8 & 511) - (p[2] >> 16 & 1) * 512, last = p[2] & 255; if (y < first || y > last) continue; on++; c += 6;
    i32 x = (p[0] >> 8 & 1023) - (p[0] >> 17) * 1024, z8 = p[0] & 255, mir = p[1] >> 17, set = p[1] >> 9 >> 1 & 15, place = (p[1] >> 9 & 1) << 12 | (p[2] >> 17) << 11 | p[3] >> 7, r = (y - first) * (p[3] & 127) >> 7 & 511, du = p[1] & 511; const u8 *s = ONLY(runs_of(place + (r >> 3) & 8191, r & 7), texel + (place + (r >> 3) & 8191) * 64 + (r & 7) * 8);
    for (int u = 0, run = 0, e = 0, col = 0; u < 4096;) {
      if (mir ? x < 0 : x > 255) break; if (c++ > 3150) { P[PLOST]++; break; }
      if (u >> 7 >= e) { if (run == 8) break; col = s[run] & 15; e += (s[run] >> 4) + 1; if (run++ & 1) c++; continue; }
      if (x >= 0 && x < 256 && col && z8 > zb[x] >> 8) { sh[x] = cols[set][col]; ids[x] = 6000 + i; kd[x] = 8; } x += mir ? -1 : 1; u += du; } }
  if (!on) c = ready;
  if (on > P[PLINE]) P[PLINE] = on; for (int x = 0; x < 256; x++) zb[x] = dec(zb[x]) >> 6; clk[y] = c; left_[y] = left; P[MISSING] += left; if (used > P[MOST]) P[MOST] = used; if (c > P[LINE]) P[LINE] = c; if (c > 3175) P[LATE]++;
}
API(frame) void frame(void) { front(); P[MISSING] = P[MOST] = P[LINE] = P[PLOST] = P[PLINE] = P[LATE] = 0; for (int y = 0; y < H0; y++) line(y); }
static const u8 B8[16] = {0, 4, 1, 5, 6, 2, 7, 3, 1, 5, 0, 4, 7, 3, 6, 2};
API(pixels) void pixels(void) {                                          // milestone 6's pixel stage: one of four palettes for eight dots, then two bits a dot
  // where the program put sprites (two runs of columns in every 16 lines, from line 1 on) the dots of pictures, shades 320-383, do not count and come as sprites
  for (int y = 0; y < H0; y++) for (int q = y * 256, e = q + 256; q < e; q += 8) { i32 c[4] = {0}, w = runl[48 + ((y - 1) >> 4 & 15)], X = q >> 3 & 31, in = (u32)(X - (w & 31)) < (u32)(w >> 5 & 15) || (u32)(X - (w >> 9 & 31)) < (u32)(w >> 14 & 15); for (int i = 0; i < 8; i++) if (!in || shade[q + i] >> 6 != 5) for (int p = 0; p < 4; p++) c[p] += pair[shtab[shade[q + i]] & 63][p][0]; int a = c[1] < c[0], b = 2 + (c[3] < c[2]), k = c[b] < c[a] ? b : a; for (int i = 0; i < 8; i++) { i32 s = shtab[shade[q + i]]; const u8 *t = pair[s & 63][k]; u8 v = B8[(y & 3) * 4 + (i & 3)] < s >> 6 ? t[2] : t[1]; out[q + i] = v ? pal[k * 3 + v] : pal[0]; if (in && shade[q + i] >> 6 == 5) { int a = (q + i + y & 1) ? shade[q + i] >> 2 & 3 : shade[q + i] & 3; out[q + i] = a ? spal[oamp[((y - 1) >> 4) * 32 + X] * 3 + a - 1] : pal[0]; } } }
}
// ---- the reference: every column asks every wall, floating point, smooth light, nothing limited.  Also stands in for renderers that cast rays:
// `cols` columns, `most` entries in all column lists (0: no limit; milestone 8's rule: two columns share a list when they run out).
static double sq(double x) { return __builtin_sqrt(x); }
static double li(double x, double z) { x -= .5; z -= .5; int i = (int)x, j = (int)z; double f = x - i, g = z - j; if (i < 0 || j < 0 || i > 62 || j > 62) return grid[((j < 0 ? 0 : j > 63 ? 63 : j)) * 64 + (i < 0 ? 0 : i > 63 ? 63 : i)]; const u8 *p = grid + j * 64 + i; return (p[0] * (1 - f) + p[1] * f) * (1 - g) + (p[64] * (1 - f) + p[65] * f) * g; }
API(rays) i32 rays(i32 ncol, i32 most, i32 smooth) {
  static struct { double z; int k; } hit[1024]; double fx = P[FX] / 16384., fz = P[FZ] / 16384., rx = P[RX] / 16384., rz = P[RZ] / 16384., ex = P[EX] / 256., ez = P[EZ] / 256., ey = P[EY] / 128.; i32 entries = 0, maxhit = 0; static int coarse; int step = 256 / ncol, prev = coarse; coarse = 0; if (step < 1) step = 1; camera(); P[MISSING] = 0; P[SLOPE] = 0; P[SEEN] = 0; static u8 seen[4096]; for (int k = 0; k < 4096; k++) seen[k] = 0;
  for (int x = 0; x < 256; x++) {
    int s = step; if (most && prev && s < 2) s = 2; const int odd = 256 % ncol && !(most && prev); if (odd ? x && x * ncol / 256 == (x - 1) * ncol / 256 : x % s) {      // 96, 160 and 192 columns: one or two dots wide, two or three with 96
      for (int y = 0; y < H0; y++) { int q = y * 256 + x; shade[q] = shade[q - 1]; id[q] = id[q - 1]; izb[q] = izb[q - 1]; kind[q] = kind[q - 1]; } continue; }
    int wide = s; if (odd) for (wide = 1; x + wide < 256 && (x + wide) * ncol / 256 == x * ncol / 256;) wide++; double c = (x + wide * .5 - 128) / KX, dx = fx + rx * c, dz = fz + rz * c; int n = 0;
    for (int k = 0; k < P[NN]; k++) { const Node *r = &node[k]; double ax = r->ax / 256. - ex, az = r->az / 256. - ez, bx = (r->bx - r->ax) / 256., bz = (r->bz - r->az) / 256., D = dx * bz - dz * bx; if (D == 0) continue; double t = (ax * bz - az * bx) / D, u = (ax * dz - az * dx) / D; if (t > .001 && u >= 0 && u < 1 && n < 1023) { int i = n++; while (i && hit[i - 1].z > t) { hit[i] = hit[i - 1]; i--; } hit[i].z = t; hit[i].k = k; } }
    double entry = 0; for (int y = 0; y < H0; y++) kind[y * 256 + x] = 0; int left = H0, looked = 0;
    for (int i = 0; i < n && left; i++) {
      const Node *r = &node[hit[i].k]; double z = hit[i].z; int F = (double)(r->bx - r->ax) * (P[EZ] - r->az) - (double)(r->bz - r->az) * (P[EX] - r->ax) >= 0; const i32 *f = r->h + (F ? 0 : 3), *b = r->h + (F ? 3 : 0); double hh[6]; for (int j = 0; j < 3; j++) { hh[j] = f[j] == INF ? 1e9 : H[f[j]] / 128. - ey; hh[3 + j] = b[j] == INF ? 1e9 : H[b[j]] / 128. - ey; } int lastk = 0; looked++; if (!seen[hit[i].k]) { seen[hit[i].k] = 1; P[SEEN]++; }
      for (int y = 0; y < H0; y++) {
        int q = y * 256 + x; if (kind[q]) continue; double m = (P[Y0] - y - .5) / KY, h = m * z; int k, t, wh = r->t[4]; double v = z;
        if (h < hh[0]) { k = 2; t = r->t[F ? 0 : 2]; v = hh[0] / m; } else if (m > 0 && h > hh[1] && hh[1] / m >= entry) { k = 1; t = r->t[F ? 1 : 3]; v = hh[1] / m; } else if (m < 0 && h < hh[2] && hh[2] < 0 && hh[2] / m >= entry) { k = 2; t = P[ROOF]; v = hh[2] / m; }
        else if (r->solid) { k = 3; t = wh; } else if (h < hh[3]) { k = 5; t = wh; } else if (h > hh[4] && h < hh[5]) { k = 4; t = b[1] == P[SKYH] ? SKY : r->t[5]; if (f[2] != INF && b[2] == INF && t != SKY && hh[4] > hh[2]) { k = 1; t = r->t[F ? 3 : 1]; v = hh[4] / m; } } else if (r->mid && h < hh[2]) { k = 6; t = wh; } else continue;
        i32 g; if (t == SKY) g = sky(x, y); else {
          double wx = ex + dx * v, wz = ez + dz * v, u, w, lx = wx, lz = wz; int tx = t, bi = 0, tb = P[TB], sh = 9 - tb, M = (1 << tb) - 1, oct = F ? r->oct : (r->oct + 4) & 7;
          if (k > 2) { double hw = ey + m * v, gg = k == 4 && dyn[b[1]] ? H[b[1]] / 128. : k == 5 && dyn[b[0]] ? H[b[0]] / 128. : 0; u = (r->vert ? wz : wx) * r->sec + (r->off << 4); w = -(hw - gg) * 256; lx += NX[oct] / 256.; lz += NZ[oct] / 256.; bi = BIAS[oct]; } else { u = wx * 256; w = wz * 256; if (flow[tx] & 1) { u += P[ANIM] * 2; w += P[ANIM]; } if (k == 1) bi = -2; }
          i32 iu = (i32)(u + 65536) - 65536, iw = (i32)(w + 65536) - 65536, e = tex[tx][(iw >> sh & M) << tb | (iu >> sh & M)]; if (k == 6 && !e) continue; i32 ma = mat[tx << 2 | e], d = (ma & 255) - 128, zi = (i32)(v * 1024); if (zi > 65535) zi = 65535;
          if (smooth) { i32 ramp = ma >> 8; if (ramp >= 12) g = ramp << 5 | cla(16 + d, 0, 31); else { i32 ff = P[FOG] && (zi >> 10) > P[FOG0] ? (zi >> 10) - P[FOG0] : 0; g = ramp << 5 | cla((i32)(li(lx, lz) * 2 + 1.5) + bi + P[FLASH] + d - ff, 0, 31); } }
          else g = lit(ma, d, 0, bi, x, y, (i32)(lx * 256), (i32)(lz * 256), zi, tx);
        }
        shade[q] = g; kind[q] = k; id[q] = k < 3 ? 10000 + (k == 1 ? f[1] : f[0]) * 128 + t : hit[i].k; double iv = 65536 / v; izb[q] = iv > 1048575 ? 1048575 : (i32)iv; left--; if (k != lastk && k != 6) { entries++; lastk = k; }
      }
      entry = z;
    }
    if (looked > maxhit) maxhit = looked; P[SLOPE] += looked; P[MISSING] += left; if (left) for (int y = 0; y < H0; y++) if (!kind[y * 256 + x]) { shade[y * 256 + x] = 0; id[y * 256 + x] = -1; izb[y * 256 + x] = 0; }
    if (most && s == 1 && entries > most * (x + 1) / 256 + 120) coarse = 1;
  }
  if (most && prev && entries * 2 > most * 85 / 100) coarse = 1; P[DEEP] = maxhit; (void)sq; return entries;
}
