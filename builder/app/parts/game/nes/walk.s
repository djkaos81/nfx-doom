; walk.s: a stand-in for the game: plays a recorded walk (wad2nes/path.py), 96 bytes a view, banks 12 to 15.  Select stops, A and B step on.  SPDX-License-Identifier: GPL-2.0-or-later
.include "zp.inc"
.include "data.inc"
.importzp cb, cr, pad, new, frames
.import setbank
.segment "ZEROPAGE"
.segment "GAME"
at      = $60
view    = $62
bank    = $64
        jmp     init
        jmp     step
init:   lda     #0
        sta     view
        sta     view+1
        jsr     copyheights
        jmp     show
step:   lda     view
        clc
        adc     #1
        sta     view
        bcc     :+
        inc     view+1
:       lda     view
        cmp     #<N_VIEWS
        lda     view+1
        sbc     #>N_VIEWS
        bcc     show
        lda     #0
        sta     view
        sta     view+1
show:   lda     view                    ; 170 views a bank
        sta     $00
        lda     view+1
        sta     $01
        ldx     #12
:       lda     $00
        sec
        sbc     #170
        tay
        lda     $01
        sbc     #0
        bcc     :+
        sta     $01
        sty     $00
        inx
        bne     :-
:       stx     bank
        lda     #0                      ; $8000 + n * 96
        sta     $01
        lda     $00
        asl
        rol     $01
        clc
        adc     $00
        bcc     :+
        inc     $01
:       ldx     #5
:       asl
        rol     $01
        dex
        bne     :-
        sta     at
        lda     $01
        ora     #$80
        sta     at+1
        jmp     fetch
copyheights:
        ldx     #N_MOVERS - 1
:       lda     opl,x
        sta     v_hl,x
        lda     oph,x
        sta     v_hh,x
        dex
        bpl     :-
        rts
opl:    .incbin "open.bin", 0, N_MOVERS
oph:    .incbin "open.bin", 16, N_MOVERS
.ifdef CHECK
.export sums
        .align 256
sums:   .incbin "sums.bin"              ; checksum of every view, made by emu/record.py
.endif
.segment "GAMEFIX"                      ; runs while another bank is selected
fetch:  lda     bank
        jsr     setbank
        ldy     #8
:       lda     (at),y
        sta     v_x,y
        dey
        bpl     :-
        ldy     #9
        lda     (at),y
        sta     v_n
        iny
        lda     (at),y
        sta     v_weapon
        ldy     #15
        ldx     #0
:       lda     (at),y
        sta     v_face,x
        iny
        inx
        cpx     #4
        bne     :-
        ldy     #24
        ldx     #0
@t:     cpx     v_n
        beq     @r
        lda     (at),y
        sta     t_xl,x
        iny
        lda     (at),y
        sta     t_xh,x
        iny
        lda     (at),y
        sta     t_yl,x
        iny
        lda     (at),y
        sta     t_yh,x
        iny
        lda     (at),y
        sta     t_zl,x
        iny
        lda     (at),y
        sta     t_zh,x
        iny
        lda     (at),y
        sta     t_pic,x
        iny
        lda     (at),y
        sta     t_flag,x
        iny
        inx
        bne     @t
@r:     rts
