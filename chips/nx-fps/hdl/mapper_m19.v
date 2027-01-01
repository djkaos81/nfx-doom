`timescale 1ns/1ps
// mapper_m19.v: NX-FPS, sector engine ("walls walked on every line") for the console. SPDX-License-Identifier: GPL-3.0-or-later.
// Interface: the specification of NX-FPS (mapper 753); in short below. 32 program banks, 8 KB window of cartridge memory, bank for writing picture memory, checks.
// Frame after NX-RAY: position in the picture, side reads, pixel stage and answers to the console are its circuits without the counters for diagnosis.
//
// The wall finder (pl_front2.v) works during picture n on the list of picture n + 1; the line unit (pl_walk.v) draws every line two lines ahead of the beam from the list of picture n.
// The level lies in picture memory: node R, 20 bytes, five tiles of four bytes at {1, R 10, tile 3, plane 1, line 3}, eight times over because the console supplies the line.
// Below line 207 (or 191, $5F10 bit 3) the console shows its own tiles; sprites of the last row reach there, so the program names a tile that is empty in picture memory.  Program memory: $8000 one of 32 banks of 16 KB, $C000 bank 7.
//
// Write: $5F10 bit 0 on, bit 3 the picture ends after line 191 instead of 207   $5F12 table   $5F13/14 place in the table, low byte first   $5F15 a data byte   $5F16 the last data byte: write, place + 1 (low byte first)
//   table 0, 18 bits: 0-47 the pictures (pl_runs.v), 48-60 the columns of 8 dots with sprites in lines 16 r + 1 to 16 r + 16: {columns 4, first 5} twice, the left run lowest; 61-63 zero; 64-79 what the line unit needs for the next picture, 86-94 the camera of the picture after it, 80 lines of the horizon, 81 smallest wall, 96-127 half of the heights
//   1 light, 4 bits   2 colours of the textures (0-63) and of the pictures (256-511), 9 bits   3 shades, 9 bits   4 colour pairs, 4 bytes   5 textures, 1 byte = 4 texels
//   $5F17 table 0 is complete   $5F18 clear the counts   $5F19 program bank, 5 bits   $5F39 bits 5-0: 8 KB of picture memory that $2006/$2007 reach while the screen is off, bit 7: $2007 may write there
//   $5F38 bits 5-0: the 8 KB of picture memory the console itself reads while the screen is on: tiles below the picture and sprites with table 1 (weapon, status bar)
//   $5F3A = $A0 + 1 to 7: 8 KB of cartridge memory at $6000-$7FFF; anything else closes the window (bank 0, saves, and the menu's banks cannot be reached)
// Read: $5F10 bit 7 table 0 still waits, bit 1 the finder works, bit 0 on   $5F20 walls in the last list   $5F21 walls lost   $5F22 number of the picture   $5F23 lines too late   $5F24 pictures shown again
//   last picture: $5F28/29 checksum of the wires, $5F2A lines seen (240); since the clear: $5F25 bus faults, $5F26/27 clocks of the slowest line
`ifdef M19
`ifdef M19_IRQ
`define M19_VER 8'h2F      // revision 2: $5F10 bit 3; arithmetic, line interrupt, $5F38, black edges
`else
`define M19_VER 8'h2D
`endif
module mapper_m19 #(parameter [7:0] KIND = 8'd19, BUILD = 8'd5) (
    input  wire [14:0] cpu_a, input wire [7:0] cpu_d, input wire romsel_n, input wire cpu_rw, input wire m2,
    input  wire [13:0] ppu_a, input wire ppu_rd_n, input wire ppu_wr_n, input wire [7:0] ppu_din,
    input  wire [7:0]  cfg, input wire rst, input wire clk, input wire [7:0] map_id,
    output wire [18:10] prg_a, output wire prg_rom_en, output wire prg_ram_en, output wire prg_wr,
    output wire [18:10] chr_a, output wire chr_en, output wire chr_wr, output wire ciram_en, output wire ciram_a10, output wire irq,
    output reg  [7:0]  cpu_dout, output wire [7:0] cpu_doe, output wire [7:0] ppu_dout, output wire [7:0] ppu_doe,
    output wire side_ex, output wire side_oe
);
    reg irqf = 0; reg [7:0] il = 0; assign irq = irqf; wire [18:10] n_prg_a, n_chr_a, w_chr_a; wire n_ram_en, n_prg_wr; reg [2:0] wb = 0;
    reg open = 0, we = 0;               // $5F3A: $A1-$A7 = 8 KB of work memory at $6000, $A0 = bank 0, the save, for reading, $A8 for writing too; all else shuts the window
    reg [6:0] cb = 0; reg [5:0] vb = 0; wire n_chr_en, n_chr_wr, n_ciram;
    mapper_nrom nrom (
        .cpu_a(cpu_a), .cpu_d(cpu_d), .romsel_n(romsel_n), .cpu_rw(cpu_rw), .m2(m2), .ppu_a(ppu_a),
        .ppu_rd_n(ppu_rd_n), .ppu_wr_n(ppu_wr_n), .cfg(cfg), .rst(rst), .clk(clk), .map_id(map_id),
        .prg_a(n_prg_a), .prg_rom_en(prg_rom_en), .prg_ram_en(n_ram_en), .prg_wr(n_prg_wr), .chr_a(n_chr_a),
        .chr_en(n_chr_en), .chr_wr(n_chr_wr), .ciram_en(n_ciram), .ciram_a10(ciram_a10), .irq() ); 

    // ---------------------------------------------------------------- registers
    wire sel = romsel_n && cpu_a[14:6] == 9'h17C && !rst; // $5F00-$5F3F
    reg on_r = 0, sh_r = 0, dw_t = 0, cm_t = 0; reg clr_t = 0; reg [2:0] tab = 0; reg [4:0] bk = 0; reg [11:0] ix = 0, ia = 0; reg [31:0] sh = 0;
    always @(negedge m2)
        if (rst) begin on_r <= 0; sh_r <= 0; bk <= 0; wb <= 0; cb <= 0; vb <= 0;
            open <= 0; we <= 0;
`ifdef M19_IRQ
            il <= 0;
`endif
        end
        else if (sel && !cpu_rw) case (cpu_a[5:0])
            6'h10: begin on_r <= cpu_d[0]; sh_r <= cpu_d[3]; end
            6'h12: tab <= cpu_d[2:0];
            6'h13: ix[7:0] <= cpu_d;
            6'h14: ix[11:8] <= cpu_d[3:0];
            6'h15: sh <= {cpu_d, sh[31:8]};
            6'h16: begin sh <= {cpu_d, sh[31:8]}; ia <= ix; ix <= ix + 12'd1; dw_t <= ~dw_t; end
            6'h17: cm_t <= ~cm_t;
            6'h18: clr_t <= ~clr_t;
            6'h19: bk <= cpu_d[4:0];
`ifdef M19_IRQ
            6'h3C: il <= cpu_d;
`endif
            6'h38: vb <= cpu_d[5:0];
            6'h39: cb <= {cpu_d[7], cpu_d[5:0]};
            6'h3A: begin wb <= cpu_d[2:0]; open <= cpu_d[7:4] == 4'hA; we <= cpu_d[3:0] != 0; end
            default: ;
        endcase
    assign prg_a = romsel_n ? {n_prg_a[18:16], wb, n_prg_a[12:10]} : {cpu_a[14] ? 5'd7 : bk, cpu_a[13:10]};
    assign prg_ram_en = n_ram_en && open, prg_wr = n_prg_wr && open && we;
    wire [7:0] cq_; pl_calc calc (m2, sel && !cpu_rw && cpu_a[5:3] == 3'b100, cpu_a[2:0], cpu_d, cpu_a[1:0], cq_);     // two products for the program : write $5F20-$5F27, read $5F2C-$5F2F
    reg [2:0] ds = 0, ms = 0, cs = 0; wire clear = cs[2] != cs[1] || rst; reg dw = 0, tw = 0; reg [1:0] tn = 0; reg [7:0] tq = 0;
    always @(posedge clk) begin
        ds <= {ds[1:0], dw_t}; ms <= {ms[1:0], cm_t}; cs <= {cs[1:0], clr_t}; dw <= ds[2] != ds[1];
        if (dw && tab == 3'd5) begin tw <= 1; tn <= 0; tq <= sh[31:24]; end else if (tw) begin tn <= tn + 2'd1; tq <= tq >> 2; if (&tn) tw <= 0; end      // four texels, one a clock
    end

    // ---------------------------------------------------------------- where the picture is
    wire lo_now, sl; wire [3:0] st; wire [1:0] step; pl_rd rdsig (.clk(clk), .rd_n(ppu_rd_n), .lo(lo_now), .sl(sl), .st(st), .on(step), .clear(1'b1), .noise());
    reg low = 0; reg [6:0] idle = 0, p = 0; reg [7:0] line = 8'hFF; reg pat = 0; reg [1:0] nts = 0;
    wire run = p != 0 || line != 8'hFF; reg tile_end = 0; reg [1:0] a13_s = 0, nt_s = 0; wire drive_nt;
    always @(posedge clk) begin
        tile_end <= 0; a13_s <= {a13_s[0], ppu_a[13]}; nt_s <= {nt_s[0], drive_nt};
        if (sl && st == 4'd2) pat <= !a13_s[1];
        if (sl) begin low <= 1; idle <= 0; end
        else begin
            low <= 0;
            if (low) begin
                if (pat) begin nts <= 0; tile_end <= p[0]; if (p == 7'd83) begin p <= 0; line <= line + 8'd1; end else p <= p + 7'd1; end
                else if (!(&nts)) nts <= nts + 2'd1;
            end else if (!(&idle)) idle <= idle + 7'd1;
            else if (run) begin p <= 0; line <= 8'hFF; nts <= 0; end
        end
        if (rst) begin p <= 0; line <= 8'hFF; end
    end
    wire next = p[6] && p[4]; wire bg = !p[6] || next; reg [7:0] y = 0; reg act = 0, on = 0, short = 0;      // short: a picture of 192 lines instead of 208 ($5F10 bit 3), taken over with `on` between two pictures
    function shows(input [7:0] v, input s); shows = !(v[7] && v[6] && (s || v[5] || v[4])); endfunction                                            // v < 208 or 192
    wire lastl = line[7] && line[3:0] == 4'hF && (short ? line[6:4] == 3'b011 : line[6:4] == 3'b100);                                              // line 207 or 191
    always @(posedge clk) begin y <= line + {7'd0, next}; act <= on && run && bg && !rst && shows(y, short); if (!run) begin on <= on_r; short <= sh_r; end end
`ifdef M19_IRQ
    // $5F3C: interrupt when line n = 1 to 239 begins to be prepared, 0 = off.  Every write confirms; what waits is dropped at the end of the picture
    reg ack = 0, lnew = 0;
    always @(posedge clk) begin
        ack <= sel && !cpu_rw && m2 && cpu_a[5:0] == 6'h3C; lnew <= low && !sl && pat && p == 7'd83;
        if (ack || !run || rst) irqf <= 0; else if (lnew && line == il && line != 0) irqf <= 1;
    end
`endif
    wire tail = tile_end && p == 7'd64; reg run1 = 0; always @(posedge clk) run1 <= run; wire ends = run1 && !run;

    // ---------------------------------------------------------------- order of work
    // after the last line: when the list is finished and new numbers are there, show the other list, copy the numbers, start the finder; then line 0.  Line y + 2 starts when the last tile of line y has been read
    reg bank = 0, shown = 0, ready = 0, job = 0, go = 0, pend = 0, start = 0; reg [5:0] lc = 0; reg copy = 0, lw = 0; reg [5:0] la = 0;
    // line 0 is drawn 900 us after the last read of the picture (the finder has its heights long before); until then the program may change light, colours and textures
    localparam [15:0] HOLD = 16'd65535 - 16'd45000; reg zero = 0, quiet = 0; reg [15:0] hush = HOLD; reg [7:0] pline = 0, sline = 0, again = 0, late = 0, id = 0, nw = 0, vis = 0, lostl = 0;
    wire fb, taken, tb, pb; reg tb1 = 0; wire [7:0] vn, lost;
    always @(posedge clk) begin
        go <= 0; start <= 0; lw <= copy; la <= lc;
        if (ms[2] != ms[1]) ready <= 1;
        if (on ? tail && lastl : ends && on_r) job <= 1;
        else if (job && !pend && !tb && !start && !pb && !tb1) begin job <= 0;
            if (ready && !fb) begin ready <= 0; bank <= ~bank; shown <= ~shown; nw <= vn; lostl <= lost; copy <= 1; lc <= 0; end else if (!(&again)) again <= again + 8'd1;
            zero <= 1; end
        if (copy) begin lc <= lc + 6'd1; if (&lc) copy <= 0; end
        if (lw && &la) go <= 1;
        if (ends) quiet <= 1; else if (&hush) quiet <= 0; hush <= quiet ? hush + 16'd1 : HOLD;
        if (zero && &hush) begin pend <= 1; pline <= 0; zero <= 0; end
        else if (tail && on && shows(line + 8'd2, short)) begin pend <= 1; pline <= line + 8'd2; end
        else if (pend && !tb && !start && !pb && !tb1) begin start <= 1; sline <= pline; pend <= 0; end
        if (tile_end && p == 7'd78 && on && shows(y, short) && (pend || (tb || pb) && sline == line + 8'd1)) late <= late + {7'd0, !(&late)};
        if (ends) id <= id + 8'd1;
        if (clear) begin again <= 0; late <= 0; end
        if (rst) begin job <= 0; pend <= 0; ready <= 0; copy <= 0; zero <= 0; quiet <= 0; end
    end

    // ---------------------------------------------------------------- numbers of the picture shown
    wire [17:0] lq; reg [13:0] ex = 0, ez = 0; reg [12:0] ey = 0; reg [4:0] roof = 0, farl = 0; reg [9:0] y0 = 0, yaw = 0; reg [3:0] flowt = 0, pulse = 0; reg [22:0] dx0 = 0, dz0 = 0; reg [14:0] sx_ = 0, sz_ = 0; reg [5:0] ox = 0, oz = 0, fog0 = 0, flash = 0; reg [8:0] anim = 0; reg half = 0; reg [6:0] style = 0;
    reg [9:0] fy0 = 0, tiny = 0;
    wire [5:0] pla; pl_sdpm #(18, 8) eye (clk, dw && tab == 3'd0, {~bank, ia[6:0]}, sh[31:14], {bank, copy, copy ? lc : pla}, lq);
    always @(posedge clk) if (lw) case (la)
        0: ex <= lq[13:0]; 1: ez <= lq[13:0]; 2: {roof, ey} <= lq; 3: {flowt, y0} <= lq[13:0]; 4: dx0[17:0] <= lq; 5: dz0[17:0] <= lq; 6: {dz0[22:18], dx0[22:18]} <= lq[9:0]; 7: sx_ <= lq[14:0]; 8: sz_ <= lq[14:0];
        9: {oz, ox, fog0} <= lq; 10: {farl, yaw} <= lq[14:0]; 11: {flash, anim} <= lq[14:0]; 12: {style, half, pulse} <= lq[11:0] `ifdef M19_EDGES | 12'h800 `endif; 16: fy0 <= lq[9:0]; 17: tiny <= lq[9:0]; default: ; endcase

    // ---------------------------------------------------------------- wall finder, line unit and their memories
    wire pow_, hit1, hit2; wire ask, more, got, hw1, cw1, hw2, dcw, sw; wire [7:0] ha1, ca1, lwe, ha2, dca, dcwa, sa, dot; wire [6:0] lwa, wla, ra; wire [143:0] lwd, lqq; wire [17:0] hd1, hq1, cd1, cq1, hd2, hq2, dq, dcwd; wire [28:0] rq; wire [13:0] xa; wire [1:0] xq; wire [9:0] ga; wire [3:0] gq; wire [5:0] ma; wire [8:0] mq, sd, rd_shade;
    reg rw = 0; reg [3:0] rn = 0; reg [15:0] rd = 0;                                        // a word of a node has been read
    wire hcopy = lw && la[5], fcopy = lw && la[5:4] == 2'b01 && (la[3] || &la[2:1]);          // the program of the finder lies below 195
    reg [2:0] rt = 0;
    // 1,536 walls.  Every wall uses five of eight tiles; walls 1,024 on lie in the three that are left, four in the room of eight:
    // words 0 to 5 in one gap, 6 to 9 in another.  The 11th bit of `nodes in front` is bit 15 of word 3, the z of b, which no map needs.
    localparam NB = 11; wire [NB-1:0] fp; reg f10 = 0; always @(posedge clk) if (rw && rn == 4'd3) f10 <= rd[15]; wire [17:0] fnode = {{2{rd[15] && rn != 4'd3}}, rd[15] && rn != 4'd3, rd[14:0]}, ldn = rn == 4'd4 ? {1'b0, f10, rd} : fnode;
    wire far = fp[10], late3 = rt > 3'd2; wire [6:0] fpage = far ? fp[8:2] : fp[9:3]; wire [5:0] ftile = far ? {late3, fp[1:0], rt == 3'd2 ? 3'd7 : rt == 3'd1 || rt == 3'd4 ? 3'd6 : 3'd5} : {fp[2:0], rt};
    pl_front2 #(.NB(NB)) front (.clk(clk), .rst(rst), .go(go), .busy(fb), .taken(taken), .y0(fy0), .tiny(tiny), .rows(style[0]), .ask(ask),   .p(fp), .more(more), .got(got), .ldw(rw || fcopy), .lda(rw ? {4'hD, rn} : {4'hC, la[3:0]}), .ldd(rw ? ldn : lq),
        .ha(ha1), .hw(hw1), .hd(hd1), .hq(hq1), .ca(ca1), .cw(cw1), .cd(cd1), .cq(cq1), .lw(lwe), .lwa(lwa), .lwd(lwd), .vn(vn), .lost(lost));
    pl_walk walk (.clk(clk), .rst(rst), .start(start), .y(sline), .busy(tb), .left(), .ex(ex), .ez(ez), .ey(ey), .y0(y0), .dx0(dx0), .dz0(dz0), .sx(sx_), .sz(sz_), .ox(ox), .oz(oz), .yaw(yaw), .roof(roof), .nw(nw), .nv(nw),
        .fog0(fog0), .farl(farl), .flash(flash), .anim(anim), .pulse(pulse), .flowt(flowt), .style(style), .la(wla), .lq(lqq), .ha(ha2), .hw(hw2), .hd(hd2), .hq(hq2), .ra(ra), .rq(rq), .xa(xa), .xq(xq), .ga(ga), .gq(gq), .ma(ma), .mq(mq),
        .ca(dca), .cq(dq), .cw(dcw), .cwa(dcwa), .cwd(dcwd), .sw(sw), .sa(sa), .sd(sd));
    genvar g; generate for (g = 0; g < 8; g = g + 1) begin : list pl_sdpm #(18, 8) m (clk, lwe[g], {~shown, lwa}, lwd[g*18 +: 18], {shown, wla}, lqq[g*18 +: 18]); end endgenerate
    pl_heights heights (clk, hw1 || hcopy, hcopy ? {2'b10, half, la[4:0]} : ha1, hcopy ? lq : hd1, hq1, hw2, ha2, hd2, hq2);
    pl_heights columns (clk, cw1, ca1, cd1, cq1, 1'b0, 8'd0, 18'd0, );
    wire [7:0] pdx, pca, pox; wire pow; pl_sdpm #(18, 8) dots (clk, dcw, dcwa, dcwd, pow_ ? pdx : dca, dq);
    pl_recip recips (clk, ra, rq);
    pl_sdpm #(4, 10) light (clk, dw && tab == 3'd1, ia[9:0], sh[27:24], ga, gq);
    pl_sdpm #(9, 9) mats (clk, dw && tab == 3'd2, ia[8:0], sh[31:23], pow_ ? {1'b1, pca} : {3'd0, ma}, mq);
    // textures: 1-7 of 16 x 16 dots, 8-15 of 32 x 32 (14, 15 sky)
    wire big = xa[13];
    wire [1:0] xbq, xsq; reg xb = 0; always @(posedge clk) xb <= big; assign xq = xb ? xbq : xsq;
    pl_sdpm #(2, 13) tex_big (clk, tw && ia[11], {ia[10:0], tn}, tq[1:0], xa[12:0], xbq);
    pl_sdpm #(2, 11) tex_small (clk, tw && ia[11:9] == 0, {ia[8:0], tn}, tq[1:0], {xa[12:10], xa[8:5], xa[3:0]}, xsq);
    reg shalf = 0; pl_sdpm #(9, 9) shades (clk, sw || pow, {sline[0], pow ? pox : sa}, pow ? mq : sd, {shalf, dot}, rd_shade);

    // ---------------------------------------------------------------- side reads: in the pauses before the two pattern reads of a tile, two bytes each: the words of the node the finder waits for
    // or, in the first 16 tiles, the rows of the pictures: two tiles a slot
    wire [11:0] seen; reg [12:0] wn = 0; reg fig = 0, tw1 = 0; wire [2:0] fs; wire [16:0] fd, frq; wire fw; wire [7:0] rra; wire [15:0] rrq; reg cwe = 0; reg [7:0] cwa = 0;
    wire dstart = tb1 && !tb && (pb == 0); 
    pl_runs runs (.clk(clk), .rst(rst), .scan(start), .draw(dstart), .stop(1'b0), .y(sline), .busy(pb), .drawing(pow_), .la(pla), .lq(lq), .fw(fw), .fs(fs), .fd(fd), .ra(rra), .rq(rrq), .dx(pdx), .dz(dq[15:8]), .ca(pca), .ow(pow), .ox(pox), .seen(seen));
    pl_sdpm #(16, 8) rows (clk, cwe, cwa, rd, rra, rrq);
    always @(posedge clk) begin tb1 <= tb; tw1 <= tile_end; if (tw1) begin wn <= frq[12:0]; fig <= act_f && p[6:5] == 0 && frq[16:13] == line[3:0]; end cwe <= hit2 && fig; if (hit2) cwa <= {p[4:2], line[2:0], p[1], pat}; end
    wire act_f = on && shows(line, short);
    reg rec = 0, two = 0; wire tile_ok = act; wire [5:0] naddr = fig ? {wn[4:0], p[1]} : ftile;
    reg raw = 1, hitd = 0, spoilt = 0;      // /RD fell for a moment during a side read: the word may be wrong, and a wrong word of a wall spoils a whole picture, so the next tile reads it again
    reg mine = 0, soon = 0, sx = 0, so = 0, sec = 0; reg [3:0] cnt = 0; reg [7:0] rl = 0; reg last = 0, gotr = 0; assign got = gotr;
    assign hit1 = so && !sec && cnt == 4'd3, hit2 = so && sec && cnt == 4'd5;
    always @(posedge clk) begin
        rw <= 0; gotr <= rw && last;
        if (sl && st == 4'd2 && nt_s[1]) mine <= 1; else if (tile_end || !run) mine <= 0;
        if (tile_end || !run) begin rec <= ask; two <= 0; end if (gotr) rec <= 0; if (!rec) rt <= more ? 3'd3 : 3'd0;        // three tiles for the corners, two more for heights and textures
        if (sl) soon <= mine && (rec || fig) && tile_ok && (pat ? !p[0] : nts == (p == 0 ? 2'd3 : 2'd1));
        if (lo_now) begin cnt <= 0; sx <= 0; so <= 0; sec <= 0; end
        else begin
            if (!(&cnt)) cnt <= cnt + 4'd1;
            if (cnt == 4'd0 && soon) sx <= 1; else if (sx && !so && cnt > 4'd1) sx <= 0;
            if (cnt == 4'd1 && sx) so <= 1; else if (hit2) so <= 0;
            if (hit1) sec <= 1;
        end
        if (hit1) rl <= ppu_din;
        if (hit2) rd <= {ppu_din, rl}; raw <= ppu_rd_n; hitd <= hit2 && !fig; if (lo_now) spoilt <= 0; else if (so && !raw) spoilt <= 1;
        if (hitd && !spoilt && raw) begin rw <= 1; rn <= {rt, pat}; last <= rt == (more ? 3'd4 : 3'd2) && pat && two; two <= !pat; if (pat && two) rt <= rt + 3'd1; end
    end

    // ---------------------------------------------------------------- pixel stage: one tile ahead of the console's reads
    // Sprites of 8 x 16 dots with table 0 get the pictures' dots of the columns the program named, from left to right; those with table 1 (the weapon, unused ones) are the program's own patterns.
    // The first pattern is made after the last tile of a line, the next ones when a sprite has been read; column 0 of the next line 25 clocks after the last sprite but one, when the pattern of the eighth is ready (found by M9).
    reg start1 = 0; reg [17:0] win = 0; reg [4:0] wd = 0; reg [4:0] cur = 0; reg [3:0] left = 0; reg second = 0, spr = 0, under = 0, sgo = 0, act_s = 0, figs = 0, zr = 0; reg [4:0] dly = 0; reg [1:0] a12_s = 0;
    wire stime = p[6] && !p[4], here = pgo && !spr && cx == cur && left != 0, used = tile_end && spr && figs, again0 = dly == 5'd1, first_ = wd[4] || again0;
    always @(posedge clk) begin
        start1 <= start; if (start1) win <= lq; wd <= {wd[3:0], tail}; a12_s <= {a12_s[0], ppu_a[12]}; if (sl && st == 4'd2) figs <= !a12_s[1];
        act_s <= on && run && stime && !rst && shows(line, short) && !lastl;
        if (first_) begin {left, cur} <= win[8:0]; second <= 0; spr <= wd[4]; end
        else if (here || used) begin if (left == 4'd1 && !second) begin {left, cur} <= win[17:9]; second <= 1; end else if (left != 0) begin left <= left - 4'd1; cur <= cur + 5'd1; end end
        sgo <= wd[4] || used; zr <= again0; dly <= tile_end && p == 7'd78 ? 5'd25 : dly != 0 ? dly - 5'd1 : 5'd0;
        if (!run) begin spr <= 0; dly <= 0; end
    end
    reg pgo = 0; reg [4:0] cx = 0; reg [1:0] row = 0; wire [1:0] n_att; wire [7:0] n_lo, n_hi; reg [1:0] att = 0; reg [7:0] lo = 0, hi = 0;
    wire pre = p >= 7'd78, pdone; wire [7:0] ty = line + {7'd0, pre}, ty1 = line + 8'd1;
    pl_pixel3 pixel (.clk(clk), .rst(rst), .sw(dw && tab == 3'd3), .swa(ia[8:0]), .swd(sh[31:23]), .pw(dw && tab == 3'd4), .pwa(ia[5:0]), .pwd(sh), .fw(fw), .fs(fs), .fd(fd), .ra(p[4:2]), .rq(frq), .go(pgo), .cell_x(cx), .row(row), .spr(spr), .under(under),
        .dot(dot), .px(rd_shade), .done(pdone), .att(n_att), .lo(n_lo), .hi(n_hi));
    always @(posedge clk) begin
        pgo <= 0;
        if (pgo) under <= spr ? left != 0 : here;
        if (spr ? pdone : tile_end) begin att <= n_att; lo <= n_lo; hi <= n_hi; end
        if (sgo) begin pgo <= 1; cx <= cur; row <= ty1[1:0]; shalf <= ty1[0]; end
        if (zr || tile_end && p != 7'd78) begin
            if (on && shows(ty, short) && (pre || p <= 7'd56)) begin pgo <= 1; cx <= pre ? {3'd0, zr ? 2'd0 : p[1] ? 2'd2 : 2'd1} : p[5:1] + 5'd3; row <= ty[1:0]; shalf <= ty[0]; end
        end
    end

    // ---------------------------------------------------------------- who answers the console
    wire at_f = &ppu_a[9:6]; wire nt_a = ppu_a[13:12] == 2'b10 && !at_f; wire idle_nt = p == 0 && !nts[1];
    assign drive_nt = act && nt_a && !idle_nt; wire drive_at = act && ppu_a[13:12] == 2'b10 && at_f; wire drive_pt = (act || act_s && !ppu_a[12]) && !ppu_a[13];
    assign ppu_dout = !ppu_a[13] ? (ppu_a[3] ? hi : lo) : at_f ? {4{att}} : {2'b01, naddr};
    assign ppu_doe  = {8{(drive_nt || drive_at || drive_pt) && !ppu_rd_n}} & {{2{step, 1'b1}}, step};   // eight lines in three steps, 20 to 40 ns apart: less disturbance
    assign ciram_en = n_ciram && !drive_nt && !drive_at;
    assign side_ex = sx && ppu_rd_n; assign side_oe = so && ppu_rd_n;
    assign chr_a  = sx ? {fig ? wn[12:5] : {1'b1, fpage}, sec} : w_chr_a;
    assign w_chr_a = ppu_a[13] ? n_chr_a : {run ? vb : cb[5:0], ppu_a[12:10]};
    assign chr_en = (n_chr_en && !drive_pt) || sx;
    assign chr_wr = (n_chr_wr || cb[6] && !ppu_wr_n && !ppu_a[13]) && !run;

    // ---------------------------------------------------------------- checks: what is on the wires in the middle of each read
    reg b_cmp = 0, b_vis = 0; reg [7:0] b_seen = 0, b_want = 0, busf = 0, groups = 0; reg [15:0] sum = 0, l_sum = 0;
`ifndef P4_NOSUM
    always @(posedge clk) begin
        b_seen <= ppu_din & (drive_at ? 8'h03 : 8'hFF); b_vis <= act && !drive_nt && (next || p < 7'd60) || act_s && drive_pt && p[6] && !p[4];
        if (b_cmp && b_vis) sum <= {sum[14:0], sum[15]} + {8'd0, b_seen};
        if (!run) sum <= 0; if (ends) begin l_sum <= sum; end
    end
`endif
`ifndef P4_NOLINES
    always @(posedge clk) if (run) groups <= line;
`endif
`ifndef P4_NOBUS
    always @(posedge clk) begin
        b_want <= ppu_dout & (drive_at ? 8'h03 : 8'hFF);
        if (b_cmp && b_seen != b_want && !(&busf)) busf <= busf + 8'd1; if (clear) busf <= 0;
    end
`endif
    always @(posedge clk) b_cmp <= sl && st == 4'd3 && (drive_nt || drive_at || drive_pt);
`ifdef M19_TIME
    reg [11:0] took = 0, slow = 0; always @(posedge clk) begin if (start) took <= 0; else if ((tb || pb || tb1) && !(&took)) took <= took + 12'd1; if (clear) slow <= 0; else if (took > slow) slow <= took; end
`else
    wire [11:0] slow = 0;
`endif

    always @(*) case (cpu_a[5:0])
        6'h3D: cpu_dout = 8'h08;      // feature: bit 3 of $5F10
        6'h00: cpu_dout = "M";   6'h01: cpu_dout = KIND;  6'h02: cpu_dout = BUILD;  6'h03: cpu_dout = `M19_VER;  6'h10: cpu_dout = {ready, 5'd0, fb, on};
        6'h20: cpu_dout = nw;    6'h21: cpu_dout = lostl; 6'h22: cpu_dout = id; 6'h23: cpu_dout = late; 6'h24: cpu_dout = again;
        6'h25: cpu_dout = busf;  6'h26: cpu_dout = slow[7:0]; 6'h27: cpu_dout = {4'd0, slow[11:8]}; 6'h28: cpu_dout = l_sum[7:0]; 6'h29: cpu_dout = l_sum[15:8]; 6'h2A: cpu_dout = groups;
        6'h2C, 6'h2D, 6'h2E, 6'h2F: cpu_dout = cq_;
`ifdef M19_SEEN
        6'h2B: cpu_dout = seen[7:0];  6'h3B: cpu_dout = {4'd0, seen[11:8]};            // figures that could be seen in this picture
`endif
`ifdef M19_IRQ
        6'h3C: cpu_dout = {irqf, 7'd0};
`endif
        default: cpu_dout = 8'd0;
    endcase
    assign cpu_doe = {8{sel}};
endmodule
// 256 x 18 with two ports, as pl_tdp.  Place 63 is the open sky, which nothing writes: above the eye, never reached
module pl_heights (input wire clk, input wire wea, input wire [7:0] aa, input wire [17:0] da, output reg [17:0] qa, input wire web, input wire [7:0] ab, input wire [17:0] db, output reg [17:0] qb);
    (* ramstyle = "M4K" *) reg [17:0] m [0:255]; integer i; initial for (i = 0; i < 256; i = i + 1) m[i] = i == 63 ? 18'h20000 : 18'd0;
    always @(posedge clk) if (wea) begin m[aa] <= da; qa <= da; end else qa <= m[aa];
    always @(posedge clk) if (web) begin m[ab] <= db; qb <= db; end else qb <= m[ab];
endmodule
// 1 / mantissa: value and step for 128 places, {step 11, value 18}
module pl_recip (input wire clk, input wire [6:0] a, output reg [28:0] q);
    (* ramstyle = "M4K" *) reg [28:0] m [0:127]; initial $readmemh("recip.hex", m); always @(posedge clk) q <= m[a];
endmodule
`endif
