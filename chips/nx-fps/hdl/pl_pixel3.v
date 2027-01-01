// SPDX-License-Identifier: GPL-3.0-or-later   Pixel stage of NX-RAY; the free half of the table of pairs keeps which rows of pictures are wanted (pl_runs.v)
// A dot of a picture under a sprite has no say in the palette, stays colour 0 in the background and comes with the sprite: colours a (bits 1-0) and b (bits 3-2) as a checkerboard.
// Pixel stage: for eight pixels of the finished line choose the palette that fits best, then the two bit planes.  About 26 clocks of the 74 in a tile.
`timescale 1ns/1ps
module pl_pixel3 (
    input wire clk, rst,
    input wire sw, input wire [8:0] swa, input wire [8:0] swd,             // shade table: {dither 3, pair 6}
    input wire pw, input wire [5:0] pwa, input wire [31:0] pwd,            // pair table: four times {cost 4, light 2, dark 2}, palette 0 lowest
    input wire fw, input wire [2:0] fs, input wire [16:0] fd, input wire [2:0] ra, output wire [16:0] rq,              // wanted rows; rq one clock after ra while the stage rests
    input wire go, input wire [4:0] cell_x, input wire [1:0] row, input wire spr, input wire under,                   // under: sprites lie on these eight dots; spr: patterns for a sprite
    output wire [7:0] dot, input wire [8:0] px,
    output reg done, output reg [1:0] att, output reg [7:0] lo, hi);
    reg [3:0] n; reg run, pass; reg [4:0] cx;
    wire [2:0] i = n[2:0]; assign dot = {cx, i};
    // pipeline: n -> line word -> shade table -> pair table -> use
    reg [1:0] i1, i2, i3; reg v1, v2, v3, k2, k3; wire k1 = px[8:6] == 3'b101 && under; wire [1:0] code = i1[0] ^ row[0] ? px[3:2] : px[1:0];      // shades 320-383: dots of pictures
    wire [8:0] sq; wire [31:0] pq; reg [2:0] dith;
    pl_sdpm #(9, 9) shades (clk, sw, swa, swd, px, sq);
    pl_sdpm #(32, 7) pairs (clk, pw || fw, fw ? {4'd8, fs} : {1'b0, pwa}, fw ? {15'd0, fd} : pwd, run ? {1'b0, sq[5:0]} : {4'd8, ra}, pq); assign rq = pq[16:0];
    reg [6:0] c0, c1, c2, c3;
    function [2:0] bayer(input [1:0] r, x); case ({r, x}) 0: bayer = 0; 1: bayer = 4; 2: bayer = 1; 3: bayer = 5; 4: bayer = 6; 5: bayer = 2; 6: bayer = 7; 7: bayer = 3; 8: bayer = 1; 9: bayer = 5; 10: bayer = 0; 11: bayer = 4; 12: bayer = 7; 13: bayer = 3; 14: bayer = 6; default: bayer = 2; endcase endfunction
    wire a01 = c1 < c0, a23 = c3 < c2; wire [6:0] m01 = a01 ? c1 : c0, m23 = a23 ? c3 : c2; wire [1:0] best = m23 < m01 ? {1'b1, a23} : {1'b0, a01};
    wire [7:0] pal = pq >> {att, 3'b000}; wire [1:0] v = (spr ? code : bayer(row, i3) < dith ? pal[3:2] : pal[1:0]) & {2{spr ? k1 : !k3}};
    initial begin run = 0; done = 0; end
    always @(posedge clk) begin
        done <= 1'b0;
        i1 <= i[1:0]; v1 <= run && n < 8; i2 <= i1; v2 <= v1; i3 <= i2; v3 <= v2; dith <= sq[8:6]; k2 <= k1; k3 <= k2;
        if (rst) run <= 1'b0;
        else if (go) begin run <= 1'b1; pass <= spr; n <= 0; cx <= cell_x; c0 <= 0; c1 <= 0; c2 <= 0; c3 <= 0; v1 <= 0; v2 <= 0; v3 <= 0; end
        else if (run) begin
            n <= n + 1'b1;
            if (v3 && !pass && !k3) begin c0 <= c0 + pq[7:4]; c1 <= c1 + pq[15:12]; c2 <= c2 + pq[23:20]; c3 <= c3 + pq[31:28]; end
            if ((spr ? v1 : v3) && pass) begin lo <= {lo[6:0], v[0]}; hi <= {hi[6:0], v[1]}; end
            if (n == 4'd11 && !pass) begin pass <= 1'b1; att <= best; n <= 0; end
            if (n == 4'd13) begin run <= 1'b0; done <= 1'b1; end
        end
    end
endmodule
