// SPDX-License-Identifier: GPL-3.0-or-later   NX-AUDIO
// Two-port memory in the form that Quartus 13 places in a Cyclone II M4K block.
`timescale 1ns/1ps
module snd_ram #(parameter W = 8, A = 9) (input wire clk, we_a, input wire [A-1:0] addr_a, input wire [W-1:0] d_a, output reg [W-1:0] q_a,
    input wire we_b, input wire [A-1:0] addr_b, input wire [W-1:0] d_b, output reg [W-1:0] q_b);
    reg [W-1:0] ram [0:(1<<A)-1]; integer i;
    initial begin for (i = 0; i < (1 << A); i = i + 1) ram[i] = 0; q_a = 0; q_b = 0; end
    always @(posedge clk) if (we_a) begin ram[addr_a] <= d_a; q_a <= d_a; end else q_a <= ram[addr_a];
    always @(posedge clk) if (we_b) begin ram[addr_b] <= d_b; q_b <= d_b; end else q_b <= ram[addr_b];
endmodule
