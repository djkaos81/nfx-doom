// SPDX-License-Identifier: GPL-3.0-or-later   NX-AUDIO
// Carries a CPU register write (M2 domain) to the 50 MHz domain.  The data stay still until the next write, at least 1.1 us later.
`timescale 1ns/1ps
module snd_bus #(parameter AW = 9) (input wire clk, m2, sel, input wire [AW-1:0] cpu_a, input wire [7:0] cpu_d, output reg [AW-1:0] a, output reg [7:0] d, output wire we);
    reg tgl = 0; reg [2:0] s = 0; initial begin a = 0; d = 0; end
    always @(negedge m2) if (sel) begin a <= cpu_a; d <= cpu_d; tgl <= !tgl; end
    always @(posedge clk) s <= {s[1:0], tgl};
    assign we = s[2] != s[1];
endmodule
// First-order one-bit converter; 14-bit offset binary level.  Low = sound, as OpenFirmware's audio_dac.v.
module snd_dac (input wire clk, input wire [13:0] level, output wire pwm);
    reg [14:0] acc = 0; always @(posedge clk) acc <= {1'b0, acc[13:0]} + {1'b0, level}; assign pwm = !acc[14];
endmodule
