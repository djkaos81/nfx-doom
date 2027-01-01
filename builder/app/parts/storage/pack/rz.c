/* rz.c : packer for the project's bit-packed LZ ("rz"), nearly optimal.  SPDX-License-Identifier: GPL-2.0-or-later
   The idea of the format (interleaved Elias-gamma lengths, a cheap copy from the last distance) is that of Einar Saukas' ZX0; format and code here are written for this project and are not compatible.
   Bits come from bytes, highest first; a bit byte is taken when it is needed.  G = gamma number: while a bit is 0, append the next bit to the value that begins with 1.
     run of bytes:  G count, bytes                                                     first thing in a stream
     then a bit     0 after a run: copy from the last distance, G length; after a copy: run of bytes
                    1: new distance: G m (256 ends the stream), byte s << 1 | f, distance = 128 m - s, then the length less 1 as G with f as its first control bit
   The last distance is 1 at the start. */
#include <stdlib.h>
#include <string.h>
typedef unsigned char u8;
typedef struct N { struct N *up; int ref, bits, at, off; } N;           /* everything up to byte `at` is packed; off: distance of the copy that ends here, 0 a run of bytes */
static N *spare; 
static N *make(N *up, int bits, int at, int off) { N *n = spare; if (n) spare = n->up; else { N *b = malloc(4096 * sizeof *b); for (int i = 1; i < 4096; i++) b[i].up = spare, spare = b + i; n = b; } n->up = up; if (up) up->ref++; n->ref = 0; n->bits = bits; n->at = at; n->off = off; return n; }
static void drop(N *n) { while (n && --n->ref == 0) { N *u = n->up; n->up = spare; spare = n; n = u; } }
static void set(N **p, N *n) { n->ref++; if (*p) drop(*p); *p = n; }
static int g(int v) { int b = 1; while (v >>= 1) b += 2; return b; }
static int afterrun;
typedef struct { u8 *d; int o, bp, bm; } W;
static void bit(W *w, int b) { if (!w->bm) { w->bp = w->o++; w->d[w->bp] = 0; w->bm = 128; } if (b) w->d[w->bp] |= w->bm; w->bm >>= 1; }
static void rest(W *w, int v) { int t = 1; while (t << 1 <= v) t <<= 1; while (t >>= 1) { bit(w, (v & t) != 0); bit(w, t == 1); } }      /* all after the first control bit */
static void gam(W *w, int v) { bit(w, v == 1); if (v > 1) rest(w, v); }
int rz_pack(const u8 *s, int n, u8 *d, int max) {
    if (max > 32640) max = 32640;                                       /* 128 * 255 */
    N **run = calloc(max + 1, sizeof *run), **cop = calloc(max + 1, sizeof *cop), **best = calloc(n + 1, sizeof *best); int *ml = calloc(max + 1, sizeof *ml), *bl = malloc((n + 2) * sizeof *bl);
    N *st = make(0, -1, 0, 1); set(&cop[1], st); bl[2] = 2;              /* the first run has no bit before it */
    for (int i = 0; i < n; i++) {
        int e = i + 1, have = 2, lim = i < max ? i : max; N *top = 0;
        for (int o = 1; o <= (lim ? lim : 1); o++) {
            if (o <= i && s[i] == s[i - o]) {
                if (run[o]) { int l = e - run[o]->at, b = run[o]->bits + 1 + g(l); N *q = make(run[o], b, e, o); set(&cop[o], q); if (!top || b < top->bits) set(&top, q); }
                if (++ml[o] > 1) {
                    if (have < ml[o]) { int v = best[e - bl[have]]->bits + g(bl[have] - 1); do { have++; int v2 = best[e - have]->bits + g(have - 1); if (v2 <= v) bl[have] = have, v = v2; else bl[have] = bl[have - 1]; } while (have < ml[o]); }
                    int l = bl[ml[o]], b = best[e - l]->bits + 8 + g((o - 1) / 128 + 1) + g(l - 1);
                    if (!cop[o] || cop[o]->at != e || cop[o]->bits > b) { N *q = make(best[e - l], b, e, o); set(&cop[o], q); if (!top || b < top->bits) set(&top, q); }
                }
            } else {
                ml[o] = 0;
                if (cop[o]) { int l = e - cop[o]->at, b = cop[o]->bits + 1 + g(l) + 8 * l; N *q = make(cop[o], b, e, 0); set(&run[o], q); if (!top || b < top->bits) set(&top, q); }
            }
        }
        best[e] = top;
    }
    N *a = 0; for (N *q = n ? best[n] : 0; q;) { N *u = q->up; q->up = a; a = q; q = u; }                       /* turn the chain round; nothing is freed from here on */
    W w = {d}; afterrun = 0; int at = 0, last = 1, first = 1; a = a ? a->up : 0;
    for (; a; a = a->up) {
        int l = a->at - at;
        if (!a->off) { if (!first) bit(&w, 0); gam(&w, l); memcpy(d + w.o, s + at, l); w.o += l; }

        else {
            /* a copy after a run at the last distance may be the cheap one; after a copy it must name its distance */
            if (afterrun && a->off == last) { bit(&w, 0); gam(&w, l); }
            else { int m = (a->off - 1) / 128 + 1, sv = 128 * m - a->off; bit(&w, 1); gam(&w, m); d[w.o++] = sv << 1 | (l == 2); if (l > 2) rest(&w, l - 1); last = a->off; } }
        afterrun = !a->off; at = a->at; first = 0;
    }
    bit(&w, 1); gam(&w, 256); free(run); free(cop); free(best); free(ml); free(bl); return w.o;
}

static int rb(const u8 *p, int *i, int *b) { *b <<= 1; if (!(*b & 255)) *b = p[(*i)++] << 1 | 1; return *b >> 8 & 1; }
static int rg(const u8 *p, int *i, int *b, int first) { int v = 1; if (first < 0) first = rb(p, i, b); while (!first) { v = v << 1 | rb(p, i, b); first = rb(p, i, b); } return v; }
int rz_unpack(const u8 *p, u8 *d, int *used) {
    int i = 0, b = 128, o = 0, off = 1, l;
run: l = rg(p, &i, &b, -1); while (l--) d[o++] = p[i++];
    if (!rb(p, &i, &b)) { l = rg(p, &i, &b, -1); goto copy; }
new: l = rg(p, &i, &b, -1); if (l == 256) { if (used) *used = i; return o; } { int v = p[i++]; off = 128 * l - (v >> 1); l = rg(p, &i, &b, v & 1) + 1; }
copy: while (l--) { d[o] = d[o - off]; o++; }
    if (rb(p, &i, &b)) goto new; goto run;
}
