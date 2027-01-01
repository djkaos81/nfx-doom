// SPDX-License-Identifier: GPL-3.0-or-later   Draws one line from the list of visible walls.  The C model of the games (unit.c, line() and dot()) does the same dot for dot.
// Rows of a wall's texture count from one of its heights (bit 32 of the list: from the other end), columns run the other way on walls
// that are seen from the far side of their axis, no dither of the light map, fog in steps of 2 m and only where it is dark, the sky is a picture of 64 x 32 dots in textures 14 and 15.
// First the place where the ray of this line meets every height (two clocks a height).  Then the walls from near to far, a dot a clock: what is not covered
// yet is floor, ceiling, wall or stays open.  Then the sides of turning things, against the distance of every dot.  No list per column.
// Heights memory, 256 x 18: 0-63 {above the eye, 0, 1/distance}, 64-127 {above the eye, shift, 5867445 / height}.  Entry 63 is the open sky: {1, 0}.
// Wall, eight words of 18 bits, written by pl_front2.v: 0 {to the left, moves, last 8, first 8} 1 {offset 2-0, other end, masked, solid, last / 4, first / 4} 2 {offset 4-3, 1/distance 16} 3 step
//   4 {ceiling, floor behind, floor} 5 {roof behind, ceiling behind, roof} 6 {way 3, floor, ceiling texture, lower} 7 {along z, length 6, front side, ceiling texture behind, upper}; seen from behind lower and upper change places.
// What no wall covers is sky; below the horizon the foot of the hills goes on.
// FACES = 1 keeps the sides of turning things: floor and ceiling texture 0; heights 1 and 2 are top and bottom, 3 the start of the texture; "solid" marks a front side.
`timescale 1ns/1ps
module pl_walk #(parameter FACES = 0) (         // turning things are not used here
    input  wire clk, rst, start, input wire [7:0] y, output reg busy, output reg [8:0] left,
    input  wire [13:0] ex, ez, input wire signed [12:0] ey, input wire signed [9:0] y0, input wire signed [22:0] dx0, dz0, input wire signed [14:0] sx, sz,
    input  wire [5:0] ox, oz, input wire [9:0] yaw, input wire [4:0] roof, input wire [7:0] nw, nv, input wire [5:0] fog0, input wire [4:0] farl, input wire signed [5:0] flash, input wire [8:0] anim, input wire signed [3:0] pulse, input wire [3:0] flowt, input wire [6:0] style,          // flowt: the one texture that flows (0 none); colours of ramp 12 pulse
    output wire [6:0] la, input wire [143:0] lq,                               // list of walls
    output wire [7:0] ha, output wire hw, output wire [17:0] hd, input wire [17:0] hq,           // heights
    output wire [6:0] ra, input wire [28:0] rq,                                // reciprocal table {step 11, value 18}
    output wire [13:0] xa, input wire [1:0] xq, output wire [9:0] ga, input wire [3:0] gq, output wire [5:0] ma, input wire [8:0] mq,          // textures, light, materials {ramp 4, change 5}
    output wire [7:0] ca, input wire [17:0] cq, output reg cw, output reg [7:0] cwa, output reg [17:0] cwd,                                  // state of a dot {line, covered, 1/distance}
    output wire sw, output wire [7:0] sa, output wire [8:0] sd);              // the line being made
    localparam [2:0] IDLE = 0, HGT = 1, WALK = 2, DRAIN = 3, FILL = 4, FACE = 5, DRAIN2 = 6; reg [2:0] st; wire par = y[0], going = st == WALK || st == FACE || st == FILL; integer i;
    // ---- one normaliser: 26 bits -> 4 of exponent, 12 of mantissa
    function [15:0] enc(input [25:0] v); reg [25:0] a; reg [3:0] e; begin
        a = v; e = 4'd14; if (a[25:18] == 0) begin a = {a[17:0], 8'd0}; e = e - 4'd8; end if (a[25:22] == 0) begin a = {a[21:0], 4'd0}; e = e - 4'd4; end if (a[25:24] == 0) begin a = {a[23:0], 2'd0}; e = e - 4'd2; end if (!a[25]) begin a = {a[24:0], 1'b0}; e = e - 4'd1; end
        enc = |v[25:12] ? {e, a[24:13]} : {4'd0, v[11:0]}; end endfunction
    reg [29:0] acc; reg [15:0] zf; wire signed [35:0] pt; reg big; wire [28:0] prod = big ? {pt[25:0], 3'd0} : {5'd0, pt[25:2]}; wire [25:0] tn = |prod[28:26] ? 26'h3FFFFFF : prod[25:0];
    always @(posedge clk) zf <= enc(st == HGT ? tn : acc[29:4]);
    // ---- heights: read at even clocks, written three clocks later
    wire signed [10:0] dy = $signed({2'b0, y, 1'b1}) - $signed({y0, 1'b0}); wire [9:0] ady = dy[10] ? -dy[9:0] : dy[9:0]; reg [7:0] hc; reg signed [17:0] d2k; reg ab1, ab2; reg [15:0] zz;
    pl_mul mt (clk, st == HGT ? {8'd0, ady} : d2k, st == HGT ? {2'b0, hq[15:0]} : {2'b0, zz}, pt); wire [7:0] back = hc - 8'd3;
    always @(posedge clk) begin big <= hq[16]; ab1 <= hq[17]; ab2 <= ab1; d2k <= dy * 18'sd179; end
    // ---- next wall: found, then its six thresholds are fetched
    reg [7:0] qi; reg [1:0] ps; localparam [1:0] PRIME = 0, SCAN = 1, TH = 2, READY = 3; reg [3:0] tc; reg [5:0] n5, n4, n6; reg [16:0] tn0, tn1, tn2, tn3, tn4; reg swapd; wire [7:0] lim = st == FACE ? nv : nw;
    wire hit = y[7:2] >= lq[23:18] && y[7:2] <= lq[29:24], more = qi < lim, skip = ps == SCAN && more && !hit; assign la = skip || swapd ? qi[6:0] + 7'd1 : qi[6:0];
    wire rows = style[0], mirror = style[1], still = style[2], fog2 = style[3], fogdark = style[4], onesky = style[5], edges = style[6];
    // edges: black lines where a wall meets a nearer one, and along the height its texture hangs from.  A covered dot keeps no distance; its three lowest bits say 2 a wall, 1 it goes on flat to the right, 0 to the left.
    // Before its first dot a wall reads the state of the dot beside it (gap counts 2, 1), behind the last one x stands beside it anyway.
    wire [5:0] nrow = rows ? hq[13:8] : {1'b0, {5{lq[16]}} & {lq[53:52], lq[35:33]}};       // without `rows` a moving wall carries its height in place of the shift, all others count from 0
    wire oth = lq[32]; reg [5:0] hn; always @* case (tc) 0: hn = lq[77:72]; 1: hn = lq[89:84]; 2: hn = lq[95:90]; 3: hn = lq[83:78]; 4: hn = lq[101:96];
        5: hn = lq[30] ? (oth ? lq[77:72] : lq[89:84]) : oth ? lq[89:84] : lq[83:78]; 6: hn = oth ? lq[89:84] : lq[101:96]; 7: hn = lq[89:84]; default: hn = lq[107:102]; endcase       // 5 to 7: the heights the texture's rows count from, whole or lower, upper, masked wall; the last one stays on the memory's output until the wall begins
    assign ha = st == HGT ? (hc[0] ? {2'b00, back[6:1]} : {2'b01, hc[6:1]}) : {tc[2] && tc[1:0] != 0, 1'b0, hn}; assign hw = st == HGT && hc[0] && hc > 8'd2; assign hd = {ab2, 1'b0, ab2 == dy[10] ? zf : 16'd0};
    // ---- wall under way
    reg [8:0] x; reg [7:0] xe; reg ms, me, us; reg dir, on, first; reg [29:0] step; reg [16:0] c0, c1, c2, c3, c4, c5; reg [4:0] ft, ct, lt, ut; reg solid, mid, vert, half, slab; reg [6:0] sec; reg [4:0] off; reg [2:0] oct; wire face = FACES != 0 && ft == 0; wire fside = lq[136], skyb = &lq[135:131]; reg [3:0] gap;
    wire step1 = on && !half, issue = step1 && gap == 0, swap = ps == READY && !on && gap == 0 && going;
    wire [3:0] fe = swap ? lq[51:48] : lq[71:68]; wire [14:0] fm = swap ? {1'b0, |fe, lq[47:36], 1'b0} : {|fe, lq[67:54]}; wire [29:0] fx = {15'd0, fm} << (fe == 0 ? 4'd0 : fe - 4'd1);        // 1/distance (counts 2) and step written out
    wire [29:0] add = swapd ? fx : step; wire [30:0] nxt = acc + add;
    // ---- first half: state of the dot against the thresholds
    reg v1, late; reg [7:0] x1; reg fe1, le1, le2, off1, pw, pn, e2, wq2; wire known = cq[17] == par, cov = known && cq[16]; wire [15:0] from = known ? cq[15:0] : 16'hFFFF;
    wire g0 = c0[15:0] > zf, g1 = c1[15:0] > zf, g2 = c2[15:0] > zf, g3 = c3[15:0] > zf, g4 = c4[15:0] > zf, g5 = c5[15:0] > zf, w1 = c1[15:0] <= from, w2 = c2[15:0] <= from, near = zf > from;
    wire above = g1 == c1[16], below = g2 != c2[16], opn = above && !c1[16] || below && c2[16];                                                  // of a thing: 1 its top, 2 its bottom
    reg dr; reg [2:0] k; reg [4:0] t; reg [15:0] v; reg cset, cwr; reg [15:0] cval;
    always @* begin dr = !cov; k = 3'd3; t = lt; v = zf; cwr = !cov; cset = 1; cval = zf;
        if (face) begin
            if (solid) begin dr = !above && !below && near; cset = !opn; cwr = 1; cval = dr ? zf : cq[15:0]; end
            else begin k = 3'd2; t = ct; dr = 0; if (!c1[16] && !above) begin v = c1[15:0]; dr = g1 && !w1 && !cov; end else if (c2[16] && !below) begin v = c2[15:0]; dr = g2 && !w2 && !cov; end cval = dr ? v : cq[15:0]; end
        end else begin
            if (g0 != c0[16]) begin k = 3'd2; t = ft; v = c0[15:0]; end
            else if (c1[16] && g1 && w1) begin k = 3'd1; t = ct; v = c1[15:0]; end
            else if (!c2[16] && g2 && w2) begin k = 3'd2; t = roof; v = c2[15:0]; end
            else if (solid || g3 != c3[16]) ;
            else if (g4 == c4[16] && g5 != c5[16]) begin t = ut; k = slab ? 3'd1 : 3'd4; if (slab) v = c4[15:0]; end
            else if (mid && g2 != c2[16]) k = 3'd6;
            else begin dr = 0; cset = 0; end
            if (k == 3'd6) cset = 0; cval = v;
        end end
    wire isw = k == 3'd3 || k == 3'd4 && !us, was = cov && cq[2] && !off1, seen2 = was && !((dir ? cq[1] : cq[0]) && le2), blk = edges && wq2 && (e2 || seen2); reg [15:0] keep;
    always @* begin keep = cval; if (cset && edges) keep[2:0] = {isw, dir ? fe1 : le1, dir ? le1 : fe1}; end
    // ---- second half, one register a step
    reg [10:2] vd; reg [7:0] xd [2:11]; reg [4:0] td [2:9]; reg [8:2] wl, cl, fd; reg [9:2] mk; reg [15:0] v2; reg [3:0] e3, e4; reg [4:0] r3; reg [17:0] r4; reg [4:0] f6, f7, f8, f9; reg far6, far7, far8, far9, far10;
    assign ra = v2[11:5]; wire [15:0] rm = rq[28:18] * r3; wire [17:0] zs = r4 >> (e4 - 4'd3);
    wire signed [35:0] pxs, pzs, p1, p2, p3; reg signed [17:0] dx, dz; pl_mul mxs (clk, {10'd0, xd[3]}, {{3{sx[14]}}, sx}, pxs); pl_mul mzs (clk, {10'd0, xd[3]}, {{3{sz[14]}}, sz}, pzs);
    wire signed [22:0] ddx = dx0 + pxs[22:0], ddz = dz0 + pzs[22:0]; pl_mul m1_ (clk, dx, {2'b0, zz}, p1); pl_mul m2_ (clk, dz, {2'b0, zz}, p2);
    wire [6:0] fd_ = {1'b0, zz[15:10]} - {1'b0, fog0};           // fog: metres beyond where it starts
    reg signed [15:0] px, pz, h, px8, pz8, h8; reg [6:0] bsec; reg bvert, bmir; reg [4:0] boff; reg [2:0] boct; reg [5:0] b5, b4, b6; wire [5:0] base_h = mk[8] ? b6 : cl[8] ? b4 : b5;
    wire signed [15:0] along = bvert ? pz : px; pl_mul m3_ (clk, {{2{along[15]}}, along}, {10'd1, 1'b0, bsec}, p3);
    reg signed [7:0] nx, nz; reg signed [2:0] bias; always @* begin case (boct) 0: begin nx = 0; nz = 102; bias = 1; end 1: begin nx = 72; nz = 72; bias = 0; end 2: begin nx = 102; nz = 0; bias = -2; end 3: begin nx = 72; nz = -72; bias = -1; end 4: begin nx = 0; nz = -102; bias = 1; end 5: begin nx = -72; nz = -72; bias = 0; end 6: begin nx = -102; nz = 0; bias = -2; end default: begin nx = -72; nz = 72; bias = -1; end endcase if (!wl[8]) begin nx = 0; nz = 0; bias = cl[8] ? -3'sd2 : 3'sd0; end end
    reg [3:0] bay; always @* case ({y[1:0], xd[8][1:0]}) 0: bay = 0; 1: bay = 8; 2: bay = 2; 3: bay = 10; 4: bay = 12; 5: bay = 4; 6: bay = 14; 7: bay = 6; 8: bay = 3; 9: bay = 11; 10: bay = 1; 11: bay = 9; 12: bay = 15; 13: bay = 7; 14: bay = 13; default: bay = 5; endcase
    wire signed [8:0] jit = $signed({1'b0, bay, 4'd0}) - 9'sd120; wire odd = xd[8][0] ^ y[0]; wire signed [8:0] ax = odd && !still ? jit : 9'sd0, az = odd || still ? 9'sd0 : jit;
    wire signed [15:0] lx = px8 + nx + ax, lz = pz8 + nz + az; assign ga = {lz[12:8], lx[12:8]}; wire [5:0] wx = lx[13:8] - ox, wz = lz[13:8] - oz;            // the memory holds 32 x 32 m of light, most of it ahead of the eye
    wire [9:0] wh8 = {base_h, 4'd0} - h8[9:0]; reg bk9, bk10;           // 8 counts up, 7 down: 2 units of the map
    wire flow = flowt != 0 && td[8][3:0] == flowt && !wl[8]; wire [8:0] u8 = wl[8] ? (p3[16:8] ^ {9{bmir}}) + {boff, 4'd0} : px8[8:0] + (flow ? {anim[7:0], 1'b0} : 9'd0), w8 = wl[8] ? wh8[8:0] : pz8[8:0] + (flow ? anim : 9'd0);
    // the sky.  onesky: one picture of 64 x 32 texels in 14 and 15, four times a turn, its lowest line on the horizon.  Otherwise clouds in texture 15, over the lowest 64 lines hills in 14
    wire signed [10:0] sv = {y0[9], y0} + {3'b111, ~y} + {10'd0, !onesky}; wire below0 = sv[10], hills = below0 || sv[9:6] == 0; wire [9:0] sc = {2'd0, xd[8]} + yaw; wire sky8 = &td[8], sky9 = &td[9]; reg sky10, half9, tint10, tex10;
    wire [4:0] su = sc[6:2] ^ {5{sc[7] && !onesky}}, sr = below0 ? 5'd31 : onesky ? ~sv[6:2] : hills ? ~sv[5:1] : sv[6:2]; wire [6:0] sl = below0 ? 7'd28 : 7'd28 - {1'b0, sv[7:2]};
    assign xa = sky8 ? {3'b111, onesky ? sc[7] : !hills, sr, su} : {td[8][3:0], w8[8:4], u8[8:4]}; assign ma = {sky9 ? {3'b111, onesky ? half9 : !hills} : td[9][3:0], xq};
    reg signed [6:0] gb10; reg in9; reg signed [5:0] b9; wire signed [4:0] d = mq[4:0]; wire own = &mq[8:7] && !sky10;
    wire signed [7:0] lo = mq[6:5] == 0 ? 8'sd16 + pulse : 8'sd16, ll = gb10, ls = onesky ? 8'sd21 : hills && tex10 ? 8'sd8 : $signed({sl[6], sl}), base = sky10 ? ls : own ? lo : ll; wire signed [4:0] dd = far10 && !sky10 && !own ? {d[4], d[4:1]} : d; wire signed [7:0] lv = base + dd;
    wire kill = lv[7] || bk10 && !own; wire dark = !fogdark || (in9 ? !(gq[3] || &gq[2:0]) : farl < 5'd15);          // fog only where the light is below 15
    reg we; reg [8:0] shade; wire hole = mk[9] && xq == 0;
    // ---- the line
    reg [3:0] wt; assign ca = late ? xd[9] : x[7:0], sw = we, sa = xd[11], sd = shade;
    always @* late = mk[9] && vd[9] && !hole; reg late10;
    initial begin st = IDLE; busy = 0; on = 0; cw = 0; we = 0; vd = 0; v1 = 0; gap = 0; half = 0; swapd = 0; ps = PRIME; late10 = 0; end
    always @(posedge clk) begin
        // the wall's dots
        swapd <= swap; v1 <= issue; x1 <= x; fe1 <= issue && first && ms; le1 <= issue && x[7:0] == xe && me; pw <= was; pn <= dir ? cq[0] : cq[1]; e2 <= pw && !(pn && fe1); wq2 <= isw; if (gap != 0) gap <= gap - 4'd1; half <= on && mid && !half && gap == 0; le2 <= le1; off1 <= x[8];
        if (issue) begin acc <= nxt[30] ? 30'h3FFFFFFF : nxt[29:0]; first <= 0; if (x[7:0] == xe) begin on <= 0; gap <= mid ? 4'd14 : 4'd1; end end
        if (swapd) step <= fx; if (step1) x <= dir ^ gap[1] ? x - 9'd1 : x + 9'd1;
        if (swap) begin
            gap <= {2'b0, edges, 1'b0}; ms <= fside ^ lq[17] ? lq[137] : lq[138]; me <= fside ^ lq[17] ? lq[138] : lq[137]; us <= skyb; x <= {1'b0, lq[7:0]}; xe <= lq[15:8]; dir <= lq[17]; acc <= {fx[28:0], 1'b0} << 2; on <= 1; first <= 1; half <= 0; c0 <= tn0; c1 <= tn1; c2 <= tn2; c3 <= tn3; c4 <= tn4; c5 <= {hq[17], hq[15:0]}; ft <= lq[122:118]; ct <= lq[117:113]; lt <= fside ? lq[112:108] : lq[130:126]; slab <= lq[32] && !rows; ut <= skyb || lq[32] && !rows ? lq[135:131] : fside ? lq[130:126] : lq[112:108];
            solid <= lq[30]; mid <= lq[31]; sec <= {lq[142:137], 1'b0}; vert <= lq[143]; off <= {5{!lq[16]}} & {lq[53:52], lq[35:33]}; oct <= lq[125:123]; end
        // the next wall
        case (ps)
        PRIME: if (going && st != FILL) ps <= SCAN;
        SCAN: if (skip) qi <= qi + 8'd1; else if (more) begin tc <= 1; ps <= TH; end
        TH: begin tc <= tc + 4'd1; case (tc) 1: tn0 <= {hq[17], hq[15:0]}; 2: tn1 <= {hq[17], hq[15:0]}; 3: tn2 <= {hq[17], hq[15:0]}; 4: tn3 <= {hq[17], hq[15:0]}; 5: tn4 <= {hq[17], hq[15:0]}; 
            6: n5 <= nrow; 7: n4 <= nrow; 8: n6 <= nrow; default: ; endcase if (tc == 9) ps <= READY; end
        READY: if (swapd) begin qi <= qi + 8'd1; ps <= SCAN; tc <= 0; end
        endcase
        // first half -> state, second half
        cw <= v1 && cwr && going || late10; cwa <= late10 ? xd[10] : x1; cwd <= late10 ? {par, 1'b1, cq[15:3], cq[2] && !edges, cq[1:0]} : {par, cset, keep};
        if (st != FACE && (v1 && dr && k != 3'd6 || late10)) left <= left - 9'd1;
        vd <= {vd[9] && !hole, vd[8:2], v1 && dr}; late10 <= late; xd[2] <= x1; for (i = 3; i < 12; i = i + 1) xd[i] <= xd[i-1]; td[2] <= t; for (i = 3; i < 10; i = i + 1) td[i] <= td[i-1]; if (blk) td[3] <= 5'd31;           // a black dot goes on as texture 31 of a whole wall, which no other dot has
        wl <= {wl[7:2], k > 3'd2}; cl <= {cl[7:3], cl[2] && !blk, k == 3'd1 || k == 3'd4}; bk9 <= edges && wl[8] && (sky8 ? !cl[8] : &wh8[9:3] || ~|wh8[9:3]); bk10 <= bk9; fd <= {fd[7:2], swapd}; mk <= {mk[8:2], k == 3'd6};
        v2 <= v; r3 <= v2[4:0]; e3 <= v2[15:12]; r4 <= rq[17:0] - {7'd0, rm[15:5]}; e4 <= e3; zz <= e4 < 4'd5 || |zs[17:16] ? 16'hFFFF : zs[15:0]; dx <= {ddx[22], ddx[22:6]}; dz <= {ddz[22], ddz[22:6]};
        f6 <= {5{!fd_[6]}} & (fog2 ? fd_[5:1] : fd_[4:0] | {5{fd_[5]}}); far6 <= zz > 16'd28672; f7 <= f6; f8 <= f7; f9 <= f8; far7 <= far6; far8 <= far7; far9 <= far8; far10 <= far9;
        px <= {2'b0, ex} + p1[31:16]; pz <= {2'b0, ez} + p2[31:16]; h <= {{2{ey[12]}}, ey, 1'b0} - pt[33:18]; px8 <= px; pz8 <= pz; h8 <= h;
        if (fd[6]) begin bsec <= {sec[6:3], sec[2:1] & {2{!edges}}, sec[0]}; bvert <= vert; boff <= off; boct <= oct; bmir <= mirror && (vert ? oct == 3'd1 || oct[2:1] == 2'd1 : oct == 3'd3 || oct[2:1] == 2'd2); b5 <= n5; b4 <= n4; b6 <= n6; end
        in9 <= !wx[5] && !wz[5]; b9 <= bias + flash; sky10 <= sky9; half9 <= sc[7]; tint10 <= td[9][4]; tex10 <= xq != 0; gb10 <= $signed({2'b0, in9 ? {gq, 1'b1} : farl}) + b9 - $signed({2'b0, f9 & {5{dark}}});
        we <= vd[10]; shade <= {mq[8:6], mq[5] ^ (tint10 && !own && !sky10), kill ? 5'd0 : lv > 31 ? 5'd31 : lv[4:0]};
        // order of the line
        wt <= wt + 4'd1;
        case (st)
        IDLE: if (start) begin busy <= 1; left <= 9'd256; mid <= 0; hc <= 0; st <= HGT; end
        HGT: begin hc <= hc + 8'd1; if (hc == 8'd128) begin st <= WALK; qi <= 0; ps <= PRIME; tc <= 0; end end
        WALK: begin wt <= 0; if (left == 0 || ps == SCAN && !more && !on && gap == 0) begin st <= left == 0 ? DRAIN : FILL; on <= left != 0; gap <= 0; ps <= PRIME; x <= 0; xe <= 8'd255; dir <= 0; half <= 0; mid <= 0; c0 <= 17'h10000; ft <= 5'd31; end end           // sky where no wall is
        FILL: begin wt <= 0; if (!on && gap == 0 || left == 0) begin st <= DRAIN; on <= 0; end end
        DRAIN: if (wt == 4'd12) begin qi <= nw; ps <= PRIME; tc <= 0; if (FACES == 0 || nv == nw) begin st <= IDLE; busy <= 0; end else st <= FACE; end
        FACE: begin wt <= 0; if (ps == SCAN && !more && !on && gap == 0) st <= DRAIN2; end
        DRAIN2: if (wt == 4'd12) begin st <= IDLE; busy <= 0; end
        endcase
        if (rst) begin st <= IDLE; busy <= 0; on <= 0; ps <= PRIME; gap <= 0; end
    end
endmodule
