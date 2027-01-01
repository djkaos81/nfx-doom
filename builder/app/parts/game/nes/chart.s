; chart.s: draws the map of a level into picture memory while the level is loaded, before the walls.  SPDX-License-Identifier: GPL-2.0-or-later
; The corners, lines and areas are still there, as nes/walls.s has them.  Walls are whole lines, steps dotted, lines between equal heights are left out.
; Step 10: origin (4 bytes), a filler (2), lines (2), dots for a unit * 65,536 (2), place of the corner (2): draws into work memory, the screen may be on.  Step 14: from there into picture memory.
.include "chart.inc"
CH_RAM  = $A6                   ; a free bank for the picture: page = row of squares, in it square * 8 + line
ch_n    = $66                   ; lines left
ch_k    = $68
ch_ox   = $6A
ch_oy   = $6B
ch_i    = $6C                   ; line
ch_p    = $6E
ch_a    = $70                   ; its corners' numbers
ch_b    = $72
ch_dot  = $74                   ; 1: dotted
ch_x    = $75                   ; dots: from, to
ch_y    = $76
ch_x2   = $77
ch_y2   = $78
ch_dx   = $79
ch_dy   = $7A
ch_sx   = $7B
ch_sy   = $7C
ch_e    = $7D
ch_c    = $7E
.segment "LOADER"
chart:  ldx     #0
:       jsr     get
        sta     wo_x,x                  ; wo_x, wo_z, wo_n, then ch_n on
        inx
        cpx     #ch_oy + 1 - wo_x
        bne     :-
        lda     #COLOURS
        SETW
        ldx     #103
        lda     #0
:       sta     CH_VIS,x
        dex
        bpl     :-
        ldx     #3
:       lda     ch_k,x
        sta     CH_K,x
        dex
        bpl     :-
        stx     CH_AT
        lda     #CH_RAM
        SETW
        lda     #0
        sta     ch_i
        sta     ch_i+1
        sta     ch_p
        sta     CALC+4
        sta     CALC+5
        sta     CALC+6
        sta     CALC+7
        tay
        ldx     #$60
:       stx     ch_p+1
:       sta     (ch_p),y
        iny
        bne     :-
        inx
        cpx     #$60 + CH_ROWS + 1
        bne     :--
@line:  lda     ch_n
        bne     :+
        lda     ch_n+1
        jeq     @out
        dec     ch_n+1
:       dec     ch_n
        lda     #W_BANKB
        SETW
        lda     ch_i+1
        clc
        adc     #>LN_A
        sta     ch_p+1
        ldy     ch_i
        lda     (ch_p),y
        sta     ch_a
        lda     ch_p+1
        adc     #>(LN_B - LN_A)
        sta     ch_p+1
        lda     (ch_p),y
        sta     ch_b
        lda     ch_p+1
        adc     #>(LN_H - LN_B)
        sta     ch_p+1
        lda     (ch_p),y
        tax
        and     #15
        sta     ch_a+1
        txa
        lsr
        lsr
        lsr
        lsr
        sta     ch_b+1
        lda     ch_p+1
        clc
        adc     #>(LN_F - LN_H)
        sta     ch_p+1
        lda     (ch_p),y
        tax
        lda     ch_p+1
        adc     #>(LN_G - LN_F)
        sta     ch_p+1
        lda     (ch_p),y
        inc     ch_i
        bne     :+
        inc     ch_i+1
:       ldy     #0
        sty     ch_dot
        cmp     #255
        beq     @seen
        inc     ch_dot
        tay
        lda     #W_BANKC
        SETW
        lda     AR,x
        cmp     AR,y
        bne     @seen
        lda     AR+256,x
        cmp     AR+256,y
        jeq     @line
@seen:  lda     #W_BANKA
        SETW
        ldx     #0
        jsr     spot
        ldx     #2
        jsr     spot
        lda     #CH_RAM
        SETW
        jsr     draw
        jmp     @line
@out:   ldy     #0
        jmp     step
; into picture memory: 16 bytes for each square, the second eight empty.  A filler byte says where the map's arrangement begins (tools/chartmap.py)
chshow: jsr     get
        sta     ch_k
        asl
        asl
        sta     ch_k+1                  ; place in the masks
        lda     #CH_RAM
        SETW
        lda     #0
        sta     ch_i                    ; row
@row:   ldx     ch_k
        lda     ct_blk,x
        ora     #$80
        sta     R_CHRW
        lda     ct_half,x
        and     #$10
        sta     ch_i+1
        lda     ct_shift,x
        sta     ch_a                    ; tile
        lda     ch_i
        ora     #$60
        sta     ch_p+1
        lda     #0
        sta     ch_p
@four:  ldx     ch_k+1
        lda     ct_mask,x
        sta     ch_b
        inc     ch_k+1
@sq:    lsr     ch_b
        bcc     @next                   ; not a square of the map: another row may have the tile
        lda     ch_a
        jsr     chtile
        ldy     #0
:       lda     (ch_p),y
        sta     $2007
        iny
        cpy     #8
        bne     :-
        jsr     chnone
@next:  inc     ch_a
        lda     ch_a
        cmp     #31
        bne     :+
        lda     #0
        sta     ch_a
:       lda     ch_p
        clc
        adc     #8
        sta     ch_p
        beq     @last
        and     #$3F
        bne     @sq
        beq     @four
@last:  lda     #31                     ; the empty tile
        jsr     chtile
        ldy     #8
        jsr     chnone
        ldy     #8
        jsr     chnone
        inc     ch_k
        inc     ch_i
        lda     ch_i
        cmp     #CH_ROWS
        bne     @row
        lda     #0
        sta     R_CHRW
        tay
        jmp     step
; address of tile 8 A + 5, at 128 A + 80
chtile: lsr
        php
        ora     ch_i+1
        sta     $2006
        plp
        lda     #$50
        bcc     :+
        lda     #$D0
:       sta     $2006
        rts
chnone: lda     #0                      ; Y empty bytes
:       sta     $2007
        nop
        dey
        bne     :-
        rts
; corner ch_a+X -> its dot in ch_x+X, ch_y+X
spot:   ldy     ch_a,x
        lda     ch_a+1,x
        clc
        adc     #>CX_L
        sta     ch_p+1
        lda     (ch_p),y
        sec
        sbc     wo_x
        sta     CALC
        lda     ch_p+1
        php
        clc
        adc     #>(CX_H - CX_L)
        sta     ch_p+1
        plp
        lda     (ch_p),y
        sbc     wo_x+1
        sta     CALC+1
        lda     ch_k
        sta     CALC+2
        lda     ch_k+1
        sta     CALC+3
        lda     CALC+14
        clc
        adc     ch_ox
        sta     ch_x,x
        lda     ch_p+1
        clc
        adc     #>(CY_L - CX_H)
        sta     ch_p+1
        lda     wo_z
        sec
        sbc     (ch_p),y
        sta     CALC
        lda     ch_p+1
        php
        clc
        adc     #>(CY_H - CY_L)
        sta     ch_p+1
        plp
        lda     wo_z+1
        sbc     (ch_p),y
        sta     CALC+1
        lda     CALC+14
        clc
        adc     ch_oy
        sta     ch_y,x
        rts
; the line from ch_x, ch_y to ch_x2, ch_y2
draw:   ldy     #1
        lda     ch_x2
        sec
        sbc     ch_x
        bcs     :+
        eor     #$FF
        adc     #1
        ldy     #$FF
:       sta     ch_dx
        sty     ch_sx
        ldy     #1
        lda     ch_y2
        sec
        sbc     ch_y
        bcs     :+
        eor     #$FF
        adc     #1
        ldy     #$FF
:       sta     ch_dy
        sty     ch_sy
        cmp     ch_dx
        bcs     @steep
        lda     ch_dx
        sta     ch_c
        lsr
        sta     ch_e
@x:     jsr     plot
        lda     ch_c
        beq     @r
        dec     ch_c
        lda     ch_x
        clc
        adc     ch_sx
        sta     ch_x
        lda     ch_e
        sec
        sbc     ch_dy
        bcs     :+
        adc     ch_dx
        sta     ch_e
        lda     ch_y
        clc
        adc     ch_sy
        sta     ch_y
        jmp     @x
:       sta     ch_e
        jmp     @x
@steep: sta     ch_c
        lsr
        sta     ch_e
@y:     jsr     plot
        lda     ch_c
        beq     @r
        dec     ch_c
        lda     ch_y
        clc
        adc     ch_sy
        sta     ch_y
        lda     ch_e
        sec
        sbc     ch_dx
        bcs     :+
        adc     ch_dy
        sta     ch_e
        lda     ch_x
        clc
        adc     ch_sx
        sta     ch_x
        jmp     @y
:       sta     ch_e
        jmp     @y
@r:     rts
plot:   lda     ch_dot
        and     ch_c
        bne     @no
        lda     ch_y
        lsr
        lsr
        lsr
        ora     #$60
        sta     ch_p+1
        lda     ch_x
        and     #$F8
        sta     ch_p
        lda     ch_x
        and     #7
        tax
        lda     ch_y
        and     #7
        tay
        lda     ch_bit,x
        ora     (ch_p),y
        sta     (ch_p),y
        lda     #0
        sta     ch_p
@no:    rts
        CHARTMAP
ch_bit: .byte   $80, $40, $20, $10, 8, 4, 2, 1
