// tb_page.cpp : the page $5F00-$5F3F of NX-FPS against the common interface of the chip family, 1.0: identification, window $5F3A, line interrupt $5F3C, arithmetic, reset.  SPDX-License-Identifier: GPL-3.0-or-later
#include "Vmapper_m19.h"
#include <cstdio>
#include <cstdlib>
#include <cstdint>
static Vmapper_m19 *d; static double t = 0; static long clocks = 0; static int bad = 0, line_ = -1, dot_ = 0, rose = -1, rosed = 0, falls = 0, was = 0;
static void tick() { d->ppu_din = !d->ppu_rd_n ? (d->ppu_dout & d->ppu_doe) : 0xEE; d->clk = 1; d->eval(); d->clk = 0; d->eval(); clocks++; if (d->irq != was) { was = d->irq; if (was) rose = line_, rosed = dot_; else falls++; } }
static void clk(int n) { while (n--) tick(); }
static void until(double ns) { while (clocks * 20.0 < ns) tick(); }
static void cycle(int a, int rw, int v) { d->m2 = 0; clk(2); d->cpu_a = a & 0x7FFF; d->romsel_n = 1; d->cpu_rw = rw; clk(8); d->romsel_n = !(a & 0x8000); d->cpu_d = v; d->m2 = 1; clk(16); }
static void idle() { d->m2 = 0; clk(3); d->cpu_rw = 1; d->cpu_a = 0; d->romsel_n = 0; clk(2); }
static void put(int a, int v) { cycle(a, 0, v); idle(); }
static int get(int a) { cycle(a, 1, 0); int v = d->cpu_doe == 255 ? d->cpu_dout : -1; idle(); return v; }
static void ok(bool c, const char *s, int a = 0, int b = 0, int e = 0) { if (!c && bad++ < 12) printf("  wrong: %s (%x %x %x)\n", s, a, b, e); }
static void rd(int a) { d->ppu_a = a; t += 186.24; until(t); d->ppu_rd_n = 0; t += 186.24; until(t); d->ppu_rd_n = 1; dot_ += 2; }
static void tile(int c, int y) { rd(0x2000 | (y >> 3 & 31) << 5 | (c & 31)); rd(0x23C0); rd(y & 7); rd(8 | (y & 7)); }
static int at_line = -2, at_a = 0, at_v = 0;      // one write in the middle of a line
static void line(int l) { line_ = l; dot_ = 0; int y = l < 0 ? 0 : l; for (int c = 2; c < 34; c++) { tile(c, y); if (c == 12 && l == at_line) { put(at_a, at_v); t = clocks * 20.0; } } for (int s = 0; s < 8; s++) { rd(0x2000); rd(0x2000); rd(0x1000); rd(0x1008); } for (int c = 0; c < 2; c++) tile(c, y + 1); rd(0x2000); rd(0x2000); t += 186.24; until(t); }
static void picture() { t = clocks * 20.0; for (int l = -1; l < 240; l++) line(l); line_ = 999; t += 20 * 341 * 186.24; until(t); }
int main() {
    d = new Vmapper_m19; d->ppu_rd_n = d->ppu_wr_n = 1; d->cpu_rw = 1; d->rst = 1; for (int i = 0; i < 6; i++) cycle(0x8000, 1, 0); idle(); d->rst = 0; clk(4); int n = 0;
    ok(get(0x5F00) == 'M', "5F00"); ok(get(0x5F01) == 19, "5F01"); ok(get(0x5F03) == VER, "5F03", get(0x5F03)); ok(get(0x5F3D) == 8, "5F3D"); ok(get(0x5F40) < 0, "5F40 must not answer"); ok(get(0x5EFF) < 0, "5EFF must not answer");
    { put(0x5F3A, 0xA8); d->rst = 1; cycle(0x8000, 1, 0); idle(); for (int a = 0x5F00; a < 0x5F40; a++) ok(get(a) < 0, "answers while the menu runs", a);
      put(0x5F3A, 0xA8); put(0x5F10, 1); put(0x5F3C, 5); picture(); ok(!d->irq, "interrupt while the menu runs"); for (int a = 0x5F20; a < 0x5F28; a++) put(a, 3); d->rst = 0; clk(4); cycle(0x7123, 0, 7); ok(!d->prg_ram_en && !d->prg_wr, "window taken from the menu"); idle(); ok(get(0x5F10) == 0, "drawing taken from the menu"); puts("menu: 64 places silent, nothing taken"); }
    // the window: after every value every value; banks 8 to 15 never, the save only by A0 (reading) and A8
    auto look = [&](int y) { int o = (y >> 4) == 10, wr = o && (y & 15); cycle(0x7123, 1, 0); int r1 = d->prg_ram_en, w1 = d->prg_wr, b1 = d->prg_a >> 3 & 63; idle(); cycle(0x7123, 0, 7); int r2 = d->prg_ram_en, w2 = d->prg_wr, b2 = d->prg_a >> 3 & 63; idle();
        n++; ok(r1 == o && !w1 && w2 == wr && r2 == o, "window", y, r1 | w1 << 1 | r2 << 2 | w2 << 3); if (o) ok(b1 == (y & 7) && b2 == b1, "bank", y, b1, b2); };
    look(0); for (int x = 0; x < 256; x++) for (int y = 0; y < 256; y += x == 0 || (x >> 4) == 10 ? 1 : 17) { put(0x5F3A, x); put(0x5F3A, y); look(y); }
    put(0x5F3A, 0xA8); d->rst = 1; cycle(0x8000, 1, 0); idle(); d->rst = 0; clk(4); look(0); printf("window: %d cases\n", n);
    // arithmetic: corners and chance numbers
    srand(1); int c = 0; auto w16 = [&](int a, int v) { put(a, v & 255); put(a + 1, v >> 8 & 255); }; static const int K[] = {0, 1, -1, 32767, -32768, 255, 256, -256};
    for (int i = 0; i < 6000; i++) { int A, B, C, D; if (i < 4096) A = K[i & 7], B = K[i >> 3 & 7], C = K[i >> 6 & 7], D = K[i >> 9 & 7]; else A = (int16_t)rand(), B = (int16_t)rand(), C = (int16_t)rand(), D = (int16_t)rand();
        w16(0x5F20, A); w16(0x5F22, B); w16(0x5F24, C); w16(0x5F26, D); uint32_t r = 0; for (int k = 0; k < 4; k++) r |= (uint32_t)get(0x5F2C + k) << 8 * k; long long e = (long long)A * B - (long long)C * D; c++; ok(e == (int32_t)r, "arithmetic", A, B, r); }
    printf("arithmetic: %d cases\n", c);
    int k = 0;
    for (int on : {0, 1, 9}) { put(0x5F10, on); put(0x5F3C, 0); picture(); rose = -1; picture(); k++; ok(rose == -1, "off, yet it came", rose);
      for (int l : {1, 2, 7, 100, 207, 208, 238, 239}) { put(0x5F3C, l); falls = 0; rose = -1; picture(); k++;
#if VER & 2
        ok(rose == l - 1 && rosed >= 330, "line", l, rose, rosed); ok(!d->irq && falls == 1, "dropped at the end of the picture", l, d->irq, falls); rose = -1; picture(); ok(rose == l - 1, "every picture again", l, rose);
#else
        ok(rose == -1, "chip without the interrupt", l);
#endif
      }
#if VER & 2
      // confirmed in line 120 and set to 150: comes at 100 and at 150; the running line itself waits for the next picture
      put(0x5F3C, 100); at_line = 120; at_a = 0x5F3C; at_v = 150; falls = 0; rose = -1; picture(); k++; ok(rose == 149 && falls == 2, "confirm and next line", rose, falls);
      put(0x5F3C, 0); at_v = 120; rose = -1; picture(); k++; ok(rose == -1, "a line that has begun", rose); at_line = -2; picture(); ok(rose == 119, "and the next picture", rose);
      put(0x5F3C, 50); at_line = 60; at_v = 0; falls = 0; rose = -1; picture(); k++; ok(rose == 49 && falls == 1, "switched off", rose, falls); at_line = -2; rose = -1; picture(); ok(rose == -1, "stays off", rose);
      for (int x = 241; x < 256; x++) { put(0x5F3C, x); rose = -1; picture(); k++; ok(rose == -1, "lines from 241 on", x, rose); }
      put(0x5F3C, 30); for (int l = -1; l < 40; l++) { if (l == -1) t = clocks * 20.0; line(l); } ok(get(0x5F3C) == 128, "waiting can be read"); d->rst = 1; cycle(0x8000, 1, 0); idle(); d->rst = 0; clk(4); ok(!d->irq && get(0x5F3C) == 0, "reset"); clk(60000); rose = -1; picture(); ok(rose == -1, "off after reset", rose);
#endif
    }
    printf("line interrupt: %d cases\n%d wrong\n", k, bad); return bad > 0;
}
