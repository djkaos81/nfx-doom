// SPDX-License-Identifier: GPL-3.0-or-later   Rows of runs, stored once; after NX-RAY's unit, made smaller for pl_walk.v.
// Scaled pictures over the finished line: 12 in the list, 8 on a line, 32 texels wide, any number of rows.  Far pictures have copies with fewer rows, because at most 112/128 rows pass a line.
// A row is 8 bytes, at most 8 runs from left to right: {length - 1, colour}; colour 0 is a hole; what the runs do not reach is a hole.
// Row v stands where the lowest three address bits are v mod 8; the console supplies those bits (its line), so on every line the unit asks for that one of the next eight rows of
// each picture which can be read, and keeps eight rows a slot.  Two pictures may share a slot when 10 lines lie between them.  The first 9 lines show no pictures.
//   list, four words of 18 bits:  {first dot 10 signed (the right one when mirrored), 1/distance 8: exponent 4, mantissa 4}   {mirrored, slot 3, colours 4, place bit 12, texels a dot 9 (1/128)}
//                                 {place bit 11, first line 9 signed, last line 8}   {place bits 10-0, rows a line 7 (1/128, at most 112)}
// Words 48-63 are not pictures: at rest the unit shows the one for line y - 1 (sprites of the console, see mapper_m19.v).
// The list must run from far to near.  A place is 64 bytes, eight rows: address {place 12-5, byte, place 4-0, word, line 2-0}.
`timescale 1ns/1ps
module pl_runs (
    input  wire clk, rst,
    input  wire scan, input wire draw, input wire stop, input wire [7:0] y, output wire busy, drawing,          // scan: which rows to read for line y, while the console shows line y - 1; draw: the walls of line y are finished
    output wire [5:0] la, input wire [17:0] lq,                              // the list
    output wire fw, output wire [2:0] fs, output wire [16:0] fd,             // wanted: {line of the console 4, place 13} for slot fs
    output wire [7:0] ra, input wire [15:0] rq,                              // rows {slot, row 2-0, word}
    output wire [7:0] dx, input wire [7:0] dz,                               // 1/distance of a dot
    output wire [7:0] ca, output reg ow, output reg [7:0] ox, output wire [11:0] seen);               // seen: bit n = a dot of record n stood before the walls in this picture; whole from line 207 until line 0 is drawn               // colour, one clock before the dot is written
    localparam [2:0] IDLE = 0, TOP = 1, STEP = 2, HOW = 3, FROM = 4, ROW = 5, DOTS = 6, NEXT = 7; reg [2:0] st; reg first, look, wait_; reg [3:0] n; reg [1:0] w; wire [7:0] y2 = y - 8'd2; assign la = st == IDLE ? {2'b11, y2[7:4]} : {n, w}, busy = st != IDLE, drawing = busy && !look;
    reg [8:0] dy; reg [12:0] place; reg [8:0] du; reg [3:0] set, c, c1; reg [2:0] slot; reg mir; reg signed [10:0] x; reg [7:0] z, x1; reg [12:0] u; reg [5:0] e; reg [3:0] run; reg v1;
    wire signed [9:0] d = $signed({2'b0, y}) - $signed({lq[16], lq[16:8]}); reg [6:0] dv; wire signed [35:0] p; pl_mul mult (clk, {11'd0, dv}, {9'd0, dy}, p); wire [8:0] r = p[15:7];
    wire [3:0] t = y[3:0] - 4'd1; wire [2:0] ahead = t[2:0] - r[2:0]; wire [9:0] v = {1'b0, r} + {7'd0, ahead}; wire [12:0] at = place + {7'd0, v[8:3]};
    assign fw = st == ROW && look, fs = slot, fd = {t, at};
    assign ra = {slot, r[2:0], run[2:1]}, dx = x[7:0], ca = {set, c1}; wire [7:0] rn = run[0] ? rq[15:8] : rq[7:0]; wire next = u[12:7] >= e, off = x[10] || x[9:8] != 0;
    initial begin st = IDLE; ow = 0; v1 = 0; end
`ifdef M19_SEEN
    // the draw pass goes through all 12 records on every line, so the bits go round in a ring: no decoder, no clearing (lines 0 to 8 have no pictures and drop the old bits)
    reg [11:0] ring = 0; reg won = 0; wire top = y[7:3] == 0; assign seen = ring;
    always @(posedge clk) begin won <= st != NEXT && (won || ow); if (st == NEXT && !look) ring <= {won || ow || ring[0] && !top, ring[11:1]}; end
`else
    assign seen = 0;
`endif
    always @(posedge clk) begin
        v1 <= 0; x1 <= x[7:0]; c1 <= c; ow <= v1 && z > dz; ox <= x1; wait_ <= 0;
        case (st)
        IDLE: if (scan || draw) begin look <= scan; n <= 0; w <= 2; st <= TOP; wait_ <= 1; end
        TOP: if (!wait_) begin dy <= d[8:0]; place[11] <= lq[17]; w <= 3; wait_ <= 1; st <= d < (look ? -10'sd10 : 10'sd0) || y > lq[7:0] || !look && y < 9 ? NEXT : STEP; if (d[9]) dy <= 0; end
        STEP: if (!wait_) begin dv <= lq[6:0]; place[10:0] <= lq[17:7]; w <= 1; wait_ <= 1; st <= HOW; end
        HOW: if (!wait_) begin {mir, slot, set, place[12], du} <= lq; w <= 0; wait_ <= 1; st <= look ? ROW : FROM; end
        FROM: if (!wait_) begin x <= {lq[17], lq[17:8]}; z <= lq[7:0]; u <= 0; run <= 0; e <= 0; wait_ <= 1; st <= DOTS; end
        ROW: st <= NEXT;
        DOTS: if (!wait_) begin                                              // one clock for a dot, one for a run, one more after two runs
            if (u[12] || (mir ? x[10] : !x[10] && x[9:8] != 0) || next && run[3]) st <= NEXT;
            else if (next) begin c <= rn[3:0]; e <= e + {2'd0, rn[7:4]} + 6'd1; run <= run + 4'd1; wait_ <= run[0]; end
            else begin v1 <= !off && c != 0; x <= mir ? x - 11'sd1 : x + 11'sd1; u <= u + {4'd0, du}; end end
        NEXT: begin n <= n + 4'd1; w <= 2; wait_ <= 1; st <= n == 4'd11 ? IDLE : TOP; end
        endcase
        if (rst || stop) begin st <= IDLE; v1 <= 0; end
    end
endmodule
