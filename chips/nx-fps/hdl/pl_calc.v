// SPDX-License-Identifier: GPL-3.0-or-later   Two multiplications for the program of the game.
// Eight writes at most: A, B, C, D, signed 16 bits, low byte first; the high byte takes the number over, a number stays until it is written again.
// The answer A * B - C * D (or with SUM = 1 also the sum) stands at once in four bytes: which side of a line, a turned point, a height along a sight line.
// The numbers lie in the registers of the multipliers themselves (clock: the console's M2), so the chip pays only for the held low byte, the subtraction and the way out.
// Do not use from an interrupt, or save and restore all numbers.   -32768 is not allowed.   TWO = 0: only A * B, half the multipliers and no subtraction
`timescale 1ns/1ps
module pl_calc #(parameter TWO = 1) (
    input wire m2, wr, input wire [2:0] a, input wire [7:0] d,          // wr: a write to one of the eight places; taken at the falling edge of m2
    input wire [1:0] ra, output wire [7:0] q);                         // byte of the answer
    reg [7:0] lo = 0; reg signed [15:0] A = 0, B = 0, C = 0, D = 0;
    always @(negedge m2) if (wr) begin
        if (!a[0]) lo <= d; else case (a[2:1]) 2'd0: A <= {d, lo}; 2'd1: B <= {d, lo}; 2'd2: C <= {d, lo}; default: D <= {d, lo}; endcase end
    (* multstyle = "dsp" *) wire signed [31:0] p1 = A * B, p2 = C * D; wire [31:0] r = TWO ? p1 - p2 : p1;
    assign q = r[8 * ra +: 8];
endmodule
