// SPDX-License-Identifier: GPL-3.0-or-later
// The console's read signal /RD, cleaned. On the console /RD was seen high for one clock inside a read. A read lasts about
// 8 clocks and the pause between two about 9, so a change that comes sooner than half of that after the last one is a disturbance: ignored and counted.
`timescale 1ns/1ps
module pl_rd (
    input wire clk, rd_n,
    output wire lo,                            // a read is going on (combinational, from the second sample on)
    output reg  sl, output reg [3:0] st,       // the same one clock later, and clocks since it changed (stops at 15)
    output reg  [1:0] on,                      // 1 and 2 clocks into the read: the second and third group of data lines may switch on
    input wire  clear, output reg [15:0] noise);
    reg [1:0] rs = 2'b11; reg bad = 0;
    assign lo = sl ? !(st >= 4'd5 && rs[1]) : !rs[1] && (st >= 4'd7 || st >= 4'd4 && !rs[0]);   // when a change is due, ringing after the first edge does not delay it
    wire odd = sl ? rs[0] && st < 4'd4 : !rs[0] && st < 4'd3;
    initial begin sl = 0; st = 0; on = 0; noise = 0; end
    always @(posedge clk) begin
        rs <= {rs[0], rd_n}; on <= {on[0], !rs[0]}; sl <= lo;
        if (sl != lo) st <= 0; else if (!(&st)) st <= st + 4'd1;
        bad <= odd; if (clear) noise <= 0; else if (odd && !bad && !(&noise)) noise <= noise + 16'd1;
    end
endmodule
