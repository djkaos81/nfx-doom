// SPDX-License-Identifier: GPL-3.0-or-later   shared with NX-3D
// Memories of the polygon unit, written so that each maps to M4K blocks (128 x 36, 256 x 18 or 512 x 9).
`timescale 1ns/1ps
module pl_sdp #(parameter W = 36, A = 7, N = 1 << A) (        // one write port, one read port
    input wire clk, input wire we, input wire [A-1:0] wa, input wire [W-1:0] wd, input wire [A-1:0] ra, output reg [W-1:0] rd);
    reg [W-1:0] m [0:N-1];
    always @(posedge clk) begin if (we) m[wa] <= wd; rd <= m[ra]; end
endmodule

module pl_sdp3 #(parameter W = 36, A = 9) (                   // 384 words from three slices of 128; Quartus on its own takes a block more per column
    input wire clk, input wire we, input wire [A-1:0] wa, input wire [W-1:0] wd, input wire [A-1:0] ra, output wire [W-1:0] rd);
    wire [W-1:0] q0, q1, q2; reg [1:0] s; always @(posedge clk) s <= ra[8:7];
    pl_sdp #(W, 7) m0 (clk, we && wa[8:7] == 2'd0, wa[6:0], wd, ra[6:0], q0);
    pl_sdp #(W, 7) m1 (clk, we && wa[8:7] == 2'd1, wa[6:0], wd, ra[6:0], q1);
    pl_sdp #(W, 7) m2 (clk, we && wa[8:7] == 2'd2, wa[6:0], wd, ra[6:0], q2);
    assign rd = s[1] ? q2 : s[0] ? q1 : q0;
endmodule

module pl_tdp #(parameter W = 18, A = 8) (                    // two ports; a port that writes shows the new value, the only form Cyclone II has
    input wire clk, input wire wea, input wire [A-1:0] aa, input wire [W-1:0] da, output reg [W-1:0] qa,
    input wire web, input wire [A-1:0] ab, input wire [W-1:0] db, output reg [W-1:0] qb);
    reg [W-1:0] m [0:(1<<A)-1];
    always @(posedge clk) if (wea) begin m[aa] <= da; qa <= da; end else qa <= m[aa];
    always @(posedge clk) if (web) begin m[ab] <= db; qb <= db; end else qb <= m[ab];
endmodule

// One embedded 18 x 18 multiplier with a registered product.
module pl_mul (input wire clk, input wire signed [17:0] a, b, output reg signed [35:0] p);
    always @(posedge clk) p <= a * b;
endmodule
