// SPDX-License-Identifier: GPL-3.0-or-later   Finds the visible walls of the next picture.  The C model of the games (unit.c: front(), wall(), span()) does the same.
// A small machine runs the program front.py; program, numbers, stack and the record under way
// share one memory block (256 x 18).  Only the walk along the columns of a wall is fixed logic.  One multiplier, one serial divider.
// Record of a node, ten words of 16 bits at 208, the last four only for walls inside the picture:  0-3 x, z of a, x, z of b in 1/256 m | 4 nodes in front 10, something behind, way it looks 3, along z, solid
//   5 floor, floor behind, offset 3-0 | 6 ceiling, ceiling behind, offset 4, masked, length 6-5 | 7 roof, roof behind, length 4-1 | 8 floor, ceiling texture, lower, slab | 9 the same behind, upper
// Wall in the list, eight words of 18 bits: 0 {to the left, moves, last 8, first 8} 1 {slab, solid, masked, offset 2-0, last / 4, first / 4} 2 {offset 4-3, 1/distance} 3 step
//   4 {ceiling, floor behind, floor} 5 {roof behind, ceiling behind, roof} 6 {way 3, floor, ceiling texture, lower} 7 {along z, length 6-1, front side, ceiling texture behind, upper}   (seen from behind: lower and upper change places)
// Heights memory, this port: 64-127 {above, shift, 1/height}, 128-191 {height 13, 0000, moves}, 192-255 height above the eye times 183 / 16.
`timescale 1ns/1ps
module pl_front2 #(parameter NB = 10) (                                    // NB: bits of the number of a node, 10 or 11
    input  wire clk, rst, go, output reg busy, output reg taken,                // go: the last picture is finished; taken: its walls have their heights
    input  wire signed [9:0] y0, input wire [9:0] tiny, input wire rows,                    // walls of fewer dots than this are left out
    output reg  ask, output reg [NB-1:0] p, output reg more, input wire got, input wire ldw, input wire [7:0] lda, input wire [17:0] ldd,          // the loader writes records and, between pictures, the camera
    output wire [7:0] ha, output wire hw, output wire [17:0] hd, input wire [17:0] hq,
    output wire [7:0] ca, output wire cw, output wire [17:0] cd, input wire [17:0] cq,          // columns {under 2, bottom 8, top 8}
    output wire [7:0] lw, output wire [6:0] lwa, output wire [143:0] lwd, output reg [7:0] vn, output reg [7:0] lost);
    `include "front.vh"
    // ---- program
    reg [7:0] pc; reg fresh, run; reg [4:0] c; wire [17:0] ir, q; wire [4:0] op = ir[17:13]; wire is_do = run && fresh && op == O_DO; wire [4:0] ord = ir[12:8]; reg adv, hit; wire [7:0] nxt = !run ? 8'd0 : !adv ? pc : op == O_BR && hit ? ir[7:0] : pc + 8'd1;
    reg back, side, sec, again, big, neg, near2, neg2, near1, neg1; reg hasf, hasb, vert, solid, mid; reg [2:0] oct; reg [4:0] sp; reg [5:0] i; reg [8:0] open; reg none;        // side: the front is seen
    // ---- memory: port a numbers, port b program
    reg signed [35:0] a; wire keep = run && fresh && (op == O_STL || op == O_STH || op == O_STX) || is_do && ord == D_PUSH; wire mine = !run || ask; wire popping = op == O_DO && ord == D_POP, pushing = op == O_DO && ord == D_PUSH; reg [7:0] x0, xl; wire [4:0] spm = sp - 5'd1;
    wire f1 = op != O_DO && op != O_BR; wire [7:0] ad = popping ? {3'b111, spm} : pushing ? {3'b111, sp} : {ir[7:2], ir[1] ^ (f1 && (ir[10:9] == 2'd3 && sec || ir[10:9] == 2'd1 && ir[8] && !side)), ir[0] ^ (f1 && (ir[10:9] == 2'd1 && sec || ir[10:9] == 2'd2 && !side))};
    wire [17:0] st = op == O_STH ? a[29:12] : op == O_STX ? {10'd0, x0} : a[17:0];
    pl_code mem (clk, mine ? ldw : keep, mine ? lda : ad, mine ? ldd : st, q, nxt, ir);
    // ---- multiplier and sum
    reg [4:0] o1, o2; reg m1; reg signed [17:0] m; wire signed [17:0] mb; wire signed [35:0] pr; reg rows1; wire hm = rows1 || o1 == O_MULH || o1 == O_MULH2; pl_mul mult (clk, hm ? hq : m, mb, pr);
    wire p1 = o1 == O_LD || o1 == O_ADD || o1 == O_SUB, p2 = o2 == O_MUL || o2 == O_MAC || o2 == O_MACS || o2 == O_MULS || o2 == O_MULH || o2 == O_MULH2; reg [5:0] ex; reg [3:0] sh; wire here = run && op == O_NEG;
    wire dbl = run && (op == O_DBL || op == O_DBLE && {1'b0, c} + 6'd1 < ex || op == O_NORM && !fresh && !a[28] && sh != 0); wire minus = p1 && o1 == O_SUB || p2 && (o2 == O_MACS || o2 == O_MULS) || here, clr = p1 && o1 == O_LD || p2 && o2 != O_MAC && o2 != O_MACS || here;
    wire [35:0] opb = p2 ? pr : p1 ? {{18{q[17]}}, q[17:6], q[5:0] & {6{!m1}}} : a, sum = (clr ? 36'd0 : a) + (opb ^ {36{minus}}) + minus;
    // ---- divider: whole quotient, or its first 13 or 15 digits and an exponent
    reg [17:0] rm; reg [5:0] dc; reg [3:0] dn; wire dv = op == O_DIVI || op == O_DIVS || op == O_DIVZ, enough = op == O_DIVS ? dn == 4'd15 : op == O_DIVZ && dn == 4'd13, dgo = run && dv && !fresh && dc != 0 && !enough; wire [18:0] rt = {rm, a[35]}, rs = rt - {1'b0, q}; wire ge = !rs[18];
    wire fin = run && dv && !fresh && !(dc != 0 && !enough); wire [3:0] top_e = op == O_DIVS ? 4'd15 : 4'd14; wire [5:0] e1 = dc + 6'd1; wire [5:0] ec = !enough ? 6'd0 : e1 > {2'd0, top_e} ? {2'd0, top_e} : e1;
    // ---- columns
    localparam [1:0] C0 = 0, C1 = 1, ROWS = 2, CW = 3; reg [1:0] cs; reg cols; reg [7:0] x, cnt; reg dir; reg [30:0] ac; reg [29:0] step; reg [35:0] hid; reg [11:0] nib; reg lift, slab; reg [7:0] t; reg signed [8:0] e; reg [1:0] und; reg drew, any; reg [7:0] lo, hi; reg [15:0] area;
    wire clearing = is_do && ord == D_CLEAR || run && op == O_DO && ord == D_CLEAR; wire [7:0] top = cq[7:0], bot = cq[15:8]; wire signed [8:0] ts = {1'b0, t}; wire shut = ts >= e; assign ca = x, cw = clearing || cols && cs == CW && top < bot, cd = clearing ? {2'd2, 8'd208, 8'd0} : shut ? {und, 8'd0, 8'd99} : {und, e[7:0], t};
    wire [19:0] zf = ac[29:10]; wire zn = |zf[19:17] || ac[30]; wire issue = cols && (cs == C1 && top < bot && !solid || cs == ROWS && c < 6); assign mb = rows1 ? {1'b0, (zn ? zf[19:3] : zf[16:0]) | {17{ac[30]}}} : q;
    reg v1, v2, v3, i1, i2, u2, u3; reg [2:0] j1, j2, j3; wire [2:0] j0 = cs == C1 ? 3'd0 : c[2:0]; wire signed [20:0] rw = zn ? {pr[35], pr[35:16]} : {{4{pr[35]}}, pr[35:19]}; wire rb = zn ? pr[15] : pr[18]; wire signed [20:0] yy = $signed({{11{y0[9]}}, y0}) + ~rw + $signed({20'd0, !rb});
    reg i3x, ended; reg fl, sf, sc, gave, tell, shuts, over; wire give = area < lim && !mid && !shuts;      // a wall that closes a column for good is never given up
     reg [7:0] u0, u1; wire tight = !shut && !mid && !fl;            // sf, sc: floor, ceiling and roof go on with the same numbers behind the wall, so a later wall draws them; fl: something hangs free or a roof begins, so every line counts
     reg signed [8:0] y, cc, ym; wire signed [8:0] ymin = y < ym ? y : ym; wire roofed = und[1] ? u3 && !und[0] : und[0], slit = cc > ts && cc > y;
    wire [15:0] lim = {6'd0, tiny} + (vn[7:3] >= 5'd15 ? 16'd448 : vn[7:3] >= 5'd13 ? 16'd64 : vn[7:3] >= 5'd10 ? 16'd32 : 16'd0);
    // ---- heights
    wire lq = op == O_DO && ord == D_LIFT; assign ha = cols ? {2'b11, hid[5:0]} : lq ? {2'b10, hid[5:0]} : {op == O_MULH || op == O_MULH2 || op == O_HST && ir[1], op == O_MULH || op == O_HST, i}; assign hw = run && fresh && op == O_HST; assign hd = {ir[1] ? a[29:28] : {!neg1, big}, a[27:12]};
    // ---- the list: every word is its own memory, so nothing has to be chosen
    wire em = run && fresh && op == O_EMIT, last = em && !ir[12] && ir[1:0] == 0; reg w6, w7; assign lw = {w7, w6, last, last, em && !ir[12] && ir[1:0] == 3, em && !ir[12] && ir[1:0] == 2, last, last}, lwa = vn[6:0];
    assign lwd = {vert, nib[5:0], side, q[10:1], oct[2] ^ !side, oct[1:0], q[15:1], hid[35:18], hid[17:12] | {6{over}}, hid[11:0], ex[3:0], a[13:0], nib[7], nib[11], ex[3:0], a[11:0], nib[10:8], slab, mid, solid, hi[7:2], lo == 0 ? 6'd0 : lo[7:2] - {5'd0, lo[1:0] == 0}, dir, lift, xl, x0};
    wire hidin = o1 == O_DO; reg [4:0] r1; reg s1; wire [5:0] fld = s1 ^ !side ? q[9:4] : q[15:10];
    always @* begin
        case (ir[12:8]) C_ALWAYS: hit = 1; C_NEG: hit = a[35]; C_POS: hit = !a[35]; C_BACK: hit = back; C_NOTNEAR: hit = side ? !hasf : !hasb; C_SKIP: hit = solid && !side; C_MORE: hit = !(&i); C_NEARC: hit = near1; C_SECOND: hit = sec;
            C_REJECT: hit = near2 && (near1 || !neg2 && !neg1) || near1 && neg2 && neg1; C_DIR: hit = dir; C_AGAIN: hit = again; C_NONE: hit = none; C_LAST: hit = open == 0; C_FRONT: hit = side; C_NOTFRONT: hit = !side; C_NOTFAR: hit = side ? !hasb : !hasf; C_EMPTY: hit = sp == 0; default: hit = |a[20:16]; endcase
        case (op) O_DBL, O_ROT: adv = c == ir[4:0]; O_DBLE: adv = {1'b0, c} + 6'd1 >= ex; O_NORM: adv = !fresh && (a[28] || sh == 0); O_DIVI, O_DIVS, O_DIVZ: adv = fin; O_BR, O_EMIT: adv = 1;
            O_DO: adv = ord == D_FETCH || ord == D_FETCHB || ord == D_REST ? !fresh && !ask : ord == D_COLS ? !fresh && !cols : ord == D_CLEAR ? !fresh && cnt == 0 : ord != D_POP || !fresh; default: adv = c[1:0] == ir[12:11]; endcase end
    initial begin x = 0; sp = 0; run = 0; busy = 0; ask = 0; taken = 0; fresh = 0; cols = 0; vn = 0; lost = 0; pc = 0; c = 0; o1 = 0; o2 = 0; v1 = 0; v2 = 0; v3 = 0; w6 = 0; w7 = 0; gave = 0; tell = 0; shuts = 0; end
    always @(posedge clk) begin
        pc <= nxt; fresh <= run ? adv : go; if (go && !run) begin run <= 1; busy <= 1; end c <= adv || !run ? 5'd0 : cols ? c : c + 5'd1; taken <= is_do && ord == D_TAKEN;
        o1 <= run && fresh ? op : O_ROT; m1 <= ir[8] && ir[10:9] == 0; o2 <= o1; r1 <= ord; w6 <= em && ir[12] && !ir[11]; w7 <= em && ir[12] && ir[11]; if (w6) slab <= q[0];
        if (o1 == O_LDM) m <= q;
        if (dgo || fin && op != O_DIVI) begin if (dgo) a <= {a[34:0], ge}; else a[35:18] <= 0; end else if (o1 == O_DO && r1 == D_POP) a <= {18'd0, q}; else if (p1 || p2 || dbl || here) a <= sum;
        if (run && dv && fresh) begin dc <= op == O_DIVI ? 6'd27 : (op == O_DIVS ? 6'd50 : 6'd52) - {2'd0, sh}; rm <= 0; dn <= 0; end else if (dgo) begin rm <= ge ? rs[17:0] : rt[17:0]; dc <= dc - 6'd1; if (dn != 0 || ge) dn <= dn + 4'd1; end if (fin) ex <= ec;
        if (run && op == O_NORM) begin if (fresh) sh <= 4'd12; else if (dbl) sh <= sh - 4'd1; end
        if (run && op == O_BR && ir[12:8] == C_BIG) big <= |a[20:16];
        // orders
        if (is_do) case (ord)
            D_FLAG: begin near2 <= neg2; neg2 <= near1; near1 <= neg1; neg1 <= a[35]; end
            D_SIDE: side <= 0; D_WAY: dir <= a[35]; D_FETCH, D_FETCHB: begin ask <= 1; p <= a[NB+5:6]; more <= 0; back <= ord == D_FETCHB; side <= 1; again <= 0; end
            D_REST: begin ask <= 1; more <= 1; end
            D_PUSH: sp <= sp + 5'd1; D_POP: sp <= spm; D_SEC1: sec <= 1; D_SEC0: sec <= 0; D_COUNT: cnt <= a[7:0]; D_START: x <= a[7:0]; D_STEP: step <= a[29:0]; D_LDA: ac <= a[30:0];
            D_COLS: begin cols <= 1; cs <= C0; any <= 0; over <= 1; area <= 0; shuts <= 0; if (!gave) begin lo <= 8'd255; hi <= 0; end end
            D_CLEAR: begin cnt <= 8'd255; open <= 9'd256; vn <= 0; lost <= 0; dir <= 0; sp <= 0; gave <= 0; lo <= 8'd255; hi <= 0; end
            D_ZEROH: i <= 0; D_NEXTH: i <= i + 6'd1; D_DONE: begin run <= 0; busy <= 0; end
            default: ; endcase
        if (ask && got) ask <= 0; if (run && fresh && op == O_STX) again <= 1; if (last) vn <= vn + 8'd1;
        if (clearing) begin x <= x + 8'd1; if (!fresh) cnt <= cnt - 8'd1; end
        if (hidin && r1 == D_FLAGS) begin hasf <= |q[NB+5:6]; hasb <= q[5]; oct <= q[4:2]; vert <= q[1]; solid <= q[0]; lift <= 0; end
        s1 <= r1 == D_LIFT; if (hidin && (r1 == D_HIDH || r1 == D_HIDL)) hid <= {(r1 == D_HIDL) ^ !side ? q[9:4] : q[15:10], hid[35:6]}; else if (issue || run && op == O_ROT) hid <= {hid[5:0], hid[35:6]};
        if (hidin && r1 == D_HIDL) begin nib <= {nib[7:0], q[3:0]}; mid <= nib[2]; end else if (hidin && r1 == D_LIFT && hq[0] && !lift && !rows) begin lift <= 1; {nib[7], nib[11:8]} <= hq[12:8]; end
        // columns: six heights asked for one after the other, their lines are used three clocks later
        rows1 <= issue; v1 <= issue; j1 <= j0; i1 <= &hid[5:0]; v2 <= v1; j2 <= j1; i2 <= i1; u2 <= !hq[17]; v3 <= v2; j3 <= j2; u3 <= u2; y <= i2 || yy < 0 ? -9'sd1 : yy > 209 ? 9'sd209 : yy[8:0];
        if (v3) case (j3)
            0: ym <= y;
            1: if (ymin < e && !sf) begin e <= ymin; drew <= 1; end
            3: if (sc) ; else if (roofed) begin if (cc > ts) begin t <= cc[7:0]; drew <= 1; end end else if (slit) begin drew <= 1; fl <= 1; if (e <= cc && y < e) e <= y; end
            5: if (!sc) begin if (slit && y < e) drew <= 1; if (!i3x && ts < y) begin fl <= 1; if (e > cc || vn[7:5] < 3'd3) begin drew <= 1; shuts <= 1; end end if (ts >= y) begin if (cc > ts) t <= cc[7:0]; end else if (e <= cc && y < e) e <= y; und <= i3x || ts >= y || ts >= cc ? 2'd1 : {2{e > cc}};      // 0 in over the roof, 1 under the ceiling, 2 the room of the eye, 3 both
                end
            default: cc <= y;
        endcase i3x <= i2;
        if (cols) case (cs)
            C0: begin cs <= C1; sf <= hid[5:0] == hid[11:6]; sc <= hid[17:12] == hid[29:24] && hid[23:18] == hid[35:30]; end
            C1: begin fl <= 0; t <= solid ? bot : top; e <= {1'b0, bot}; und <= cq[17:16]; drew <= top < bot && (mid || solid); c <= 5'd1; cs <= top >= bot || solid ? CW : ROWS; end
            ROWS: begin if (c < 6) c <= c + 5'd1; if (v3 && j3 == 5) cs <= CW; end
            CW: begin
                if (top < bot) begin area <= area + (ts - $signed({1'b0, top})) + ($signed({1'b0, bot}) - e); if (shut) begin open <= open - 9'd1; shuts <= 1; end end
                if (drew) begin if (cq[17:16] != 0) over <= 0; if (!any) x0 <= x; any <= 1; xl <= x; end tell <= drew; u0 <= tight && ts == $signed({1'b0, top}) ? e[7:0] : top; u1 <= tight && e == $signed({1'b0, bot}) ? t : bot;
                x <= dir ? x - 8'd1 : x + 8'd1; if (!ac[30]) ac <= ac + {1'b0, step}; cnt <= cnt - 8'd1; cs <= C0; if (cnt == 0) begin cs <= C1; end end
            endcase
        if (!(cols && cs == CW)) tell <= 0; if (tell) begin if (u0 < lo) lo <= u0; if (u1 > hi) hi <= u1; end      // the lines the wall itself draws
        // the wall is over: worth a place in the list?
        ended <= cols && cs == CW && cnt == 0; if (cols && cs == CW && cnt == 0) cols <= 0;
        if (ended) begin if (any && give) gave <= 1; none <= !any || give || vn[7]; if (any && !give && vn[7]) lost <= lost + 8'd1; end
        if (rst) begin run <= 0; busy <= 0; ask <= 0; cols <= 0; end
    end
endmodule
// program and numbers in one block
module pl_code (input wire clk, input wire we, input wire [7:0] a, input wire [17:0] d, output reg [17:0] q, input wire [7:0] pa, output reg [17:0] pq);
    reg [17:0] m [0:255]; initial $readmemh("front.hex", m);
    always @(posedge clk) if (we) begin m[a] <= d; q <= d; end else q <= m[a];
    always @(posedge clk) pq <= m[pa];
endmodule
