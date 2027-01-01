// SPDX-License-Identifier: GPL-3.0-or-later   NX-AUDIO
// Wavetable voices with everything in ONE M4K block: 14 waveforms of 32 signed bytes and the state of 8 voices.
// Memory map (CPU writes any byte at any time through the second port):
//   000-1BF  waveforms 0-13        1C0 + 8v: increment low, increment high, phase (3 bytes), {fm, -, -, -, waveform[3:0]}, volume[5:0], free
// With VB = 4 there are up to 16 voices: records from 180, waveforms 0-11.  INTERP (needs MUL) draws straight lines between the steps.
// EXT adds the level of a VRC6 core (0-61) in the idle half of the period with the same adder, before the limiter (voices <= 8):
// one VRC6 step = 672 units = 168 of 16384 converter steps, OpenFirmware's calibrated level within 0.1 dB.
// Waveform 15 = noise clocked by the phase when NOISE is set.  fm: this voice is not heard but bends the phase of the next one
// (needs MUL; full volume shifts it by one whole cycle).
`timescale 1ns/1ps
module snd_wt #(parameter V = 8, MUL = 0, NOISE = 0, FM = 0, SAT = 1, INTERP = 0, VB = 3, EXT = 0) (
    input wire clk, rst, we, input wire [8:0] a, input wire [7:0] d, input wire [5:0] ext, output reg [13:0] out, output reg strobe
);
    wire [7:0] q, wd; reg [8:0] ra; reg rw;
    snd_ram #(8, 9) mem (.clk(clk), .we_a(rw), .addr_a(ra), .d_a(wd), .q_a(q), .we_b(we), .addr_b(a), .d_b(d), .q_b());

    reg [7:0] cyc; wire [3:0] st = cyc[3:0]; wire [VB-1:0] v = cyc[4 +: VB]; wire on = (VB == 4 || !cyc[7]) && v <= V - 1; wire [5:0] rec = VB == 4 ? {2'b11, cyc[7:4]} : {3'b111, cyc[6:4]};
    reg [7:0] x; reg c; reg [5:0] idx; wire [5:0] pos; reg [14:0] lf; reg nz, tog;
    wire [8:0] sum = {1'b0, q} + {1'b0, x} + {8'd0, c}; assign wd = st == 4'd7 ? {2'b00, sum[5:0]} : sum[7:0];
    always @* begin
        rw = 1'b0;
        case (st)
            4'd0: ra = {rec, 3'd0};                    // increment low
            4'd1: ra = {rec, 3'd2};
            4'd2: begin ra = {rec, 3'd2}; rw = on; end
            4'd3: ra = {rec, 3'd1};                    // increment high
            4'd4: ra = {rec, 3'd3};
            4'd5: begin ra = {rec, 3'd3}; rw = on; end
            4'd6: ra = {rec, 3'd4};
            4'd7: begin ra = {rec, 3'd4}; rw = on; end
            4'd8: ra = {rec, 3'd5};                    // waveform number
            4'd9: ra = {q[3:0], pos[5:1]};                   // sample
            4'd10: ra = INTERP ? {wn, pos[5:1] + 5'd1} : {rec, 3'd6};
            default: ra = {rec, 3'd6};                 // volume
        endcase
    end
    reg [3:0] wn; reg [4:0] fr;                              // for INTERP: waveform number and the phase below one step
    reg signed [7:0] y; reg signed [17:0] acc;
    wire [7:0] smp = NOISE && nz ? {~lf[0], {7{lf[0]}}} : q;
    // the three set bits of 672 = 512 + 128 + 32; silence of the VRC6 is centred once, by a start value
    wire xs = EXT && cyc[7:2] == 6'b111000; wire signed [17:0] xv = cyc[1:0] == 2'd0 ? {3'd0, ext, 9'd0} : cyc[1:0] == 2'd1 ? {5'd0, ext, 7'd0} : {7'd0, ext, 5'd0}; localparam signed [17:0] ZERO = EXT ? -18'sd20480 : 18'sd0;
    wire signed [7:0] g_y; localparam [7:0] LAST = VB == 4 && !MUL ? 8'h03 : 8'hFF;
    generate if (MUL) begin : mul
        reg signed [13:0] pr; reg cur, bend; localparam S = INTERP ? 13 : 11;          // clock at which the volume is there
        wire signed [8:0] ma = INTERP && st == 4'd11 ? $signed(q) - y : y; wire [5:0] mb = INTERP && st == 4'd11 ? {pos0, fr} : q[5:0];
        reg pos0; wire signed [15:0] pf = ma * $signed({1'b0, mb}); reg signed [15:0] lin;
        always @(posedge clk) begin if (st == 4'd9) pos0 <= pos[0]; lin <= pf; end
        wire signed [7:0] yi = y + lin[13:6];
        assign pos = FM && bend ? idx + pr[12:7] : idx;
        always @(posedge clk) begin
            if (st == S) pr <= pf[13:0];
            if (st == 4'd9) cur <= FM && q[7];
            if (cyc == 8'hFF) bend <= 1'b0; else if (st == 4'd15) bend <= cur;
            if (cyc == 8'hFF || rst) acc <= ZERO; else if ((xs && cyc[1:0] != 2'd3) || (on && st == S + 1 && !cur)) acc <= acc + (xs ? xv : {{4{pr[13]}}, pr});
        end
        initial begin cur = 0; bend = 0; pr = 0; pos0 = 0; lin = 0; end
        assign g_y = yi;
    end else begin : ser
        assign g_y = y;
        reg [12:0] ys; reg [5:0] vs; reg run; reg [2:0] n; assign pos = idx;
        always @(posedge clk) begin
            if (st == 4'd11) begin ys <= {{5{y[7]}}, y}; vs <= q[5:0]; run <= on; n <= 3'd6; end
            else begin ys <= ys << 1; vs <= vs >> 1; if (n != 0) n <= n - 1'b1; end
            if (cyc == LAST || rst) acc <= ZERO; else if ((xs && cyc[1:0] != 2'd3) || (run && n != 0 && vs[0])) acc <= acc + (xs ? xv : {{5{ys[12]}}, ys});
        end
    end endgenerate
    // the bit-by-bit volume of the sixteenth voice ends two clocks into the next period, so that sum is taken a little later
    wire over = SAT && (acc[17] != acc[16] || acc[16] != acc[15]);
    initial begin cyc = 0; x = 0; c = 0; idx = 0; lf = 1; nz = 0; tog = 0; wn = 0; fr = 0; y = 0; acc = 0; out = 14'h2000; strobe = 0; end
    always @(posedge clk) begin
        cyc <= cyc + 1'b1; strobe <= cyc == 8'hFE;
        case (st)
            4'd0: begin c <= 1'b0; x <= 0; end
            4'd1: x <= q;
            4'd2: c <= sum[8];
            4'd5: begin c <= sum[8]; fr <= sum[7:3]; end
            4'd4: x <= q;
            4'd6: begin x <= 0; end
            4'd7: begin idx <= sum[5:0]; if (NOISE) tog <= q[1] ^ sum[1]; end
            4'd9: begin wn <= q[3:0]; if (NOISE) begin nz <= &q[3:0]; if (on && &q[3:0] && tog) lf <= {lf[0] ^ lf[1], lf[14:1]}; end end
            4'd10: y <= smp;
            4'd12: if (INTERP && !nz) y <= g_y;
            default: ;
        endcase
        if (cyc == LAST) out <= {~acc[17], over ? {13{~acc[17]}} : acc[14:2]};
        if (rst) out <= 14'h2000;
    end
endmodule
