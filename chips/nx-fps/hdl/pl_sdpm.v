// SPDX-License-Identifier: GPL-3.0-or-later
// One write port, one read port, always in M4K blocks.
`timescale 1ns/1ps
module pl_sdpm #(parameter W = 18, A = 8, N = 1 << A) (input wire clk, we, input wire [A-1:0] wa, input wire [W-1:0] wd, input wire [A-1:0] ra, output reg [W-1:0] rd);
    (* ramstyle = "M4K, no_rw_check" *) reg [W-1:0] m [0:N-1];
    always @(posedge clk) begin if (we) m[wa] <= wd; rd <= m[ra]; end
endmodule
