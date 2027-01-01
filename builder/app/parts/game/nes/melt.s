; melt.s: Doom's melt in black: ragged drips run down over the old picture, then off the new one.  Part of the bank of the menus.  SPDX-License-Identifier: GPL-2.0-or-later
; Pages of tiles (title, results) and the status bar: empty tiles, a square of 8 dots a step, through the interrupt's list.  The view of the chip: two black figures in front of all others, one solid, one with the
; ragged edge (wad2nes/tight.py); figures do not reach the first nine lines, there the interrupt keeps the background off.  Place of the drips MP in steps of two lines, column c is MD(c) * 8 lines behind.
.segment "SHELL2"
MSV     = $0182                 ; lines of the status bar's nine sprites
MDN     = $0190                 ; per column: rows that are done
MP      = $01B0
MV      = $01B1                 ; speed
MX      = $01B2                 ; tables of the picture: 0 title, 4 episode, 8: status bar
MUN     = $01B3                 ; 0: cover, 1: uncover
MC      = $01B4
mfirst  = $01B5
mdot    = $01B7                   ; the square with the dot has been changed
MSP     = $0600                 ; lines of the 64 sprites of a page (free between levels only)
; MHUD: the status bar's names while it is hidden, in the bank of the level (wad2nes/ram.py)
MEND    = 142
.export mrec, viewout, viewpre, viewin, meltout
mlow:   .byte   M_LOW                   ; names of the rows below the status bar
md:     .byte   M_EDGE                  ; how far a column is behind, in steps of two lines


mstart: sta     MX                      ; A: tables, Y: 0 cover, 1 uncover
        sty     MUN
        lda     #0
        sta     MP
        sta     mdot
        lda     #1
        sta     MV
        ldx     #31
        lda     #0
        ldy     MX
        cpy     #8
        bne     :+
        lda     W_ROWS
:       sta     MDN,x
        dex
        bpl     :-
        rts
; the next position; carry set: all is done
mnext:  lda     MP
        cmp     #MEND
        bcs     @r
        adc     MV
        cmp     #MEND
        bcc     :+
        lda     #MEND
:       sta     MP
        lda     MV
        cmp     #7
        bcs     :+
        inc     MV
:       clc
@r:     rts
; as many squares as the interrupt takes in one picture: one a column at most
mlist:  ldy     #0                      ; entries
        ldx     #31
@col:   lda     MP
        sec
        sbc     md,x
        jcc     @no
        lsr
        lsr
        cmp     #30
        bcc     :+
        lda     #30
:       cmp     MDN,x
        jeq     @no
        jcc     @no
        lda     MDN,x
        inc     MDN,x
        sta     t1                      ; row
        ldy     MC
        lsr
        lsr
        lsr
        sta     t2
        ora     #$20
        sta     MQ_H,y
        txa
        sta     t0
        lda     t1
        asl
        asl
        asl
        asl
        asl
        ora     t0
        sta     MQ_L,y
        sta     t3
        lda     MX
        cmp     #8
        beq     @bar
        cpx     #30                     ; the square with the dot for sprite 0 stays: its picture is empty
        bne     :+
        lda     t1
        cmp     #7
        beq     @no
:       lda     t2
        clc
        adc     MX
        sty     t0
        tay
        lda     tl_empty,y
        pha
        lda     MUN
        beq     @old
        pla
        cmp     t3
        bne     :+
        lda     tl_like,y               ; the place of the empty tile
        jmp     @have
:       lda     t3
        jmp     @have
@old:   pla
@have:  ldy     t0
        jmp     @put
@bar:
        lda     MUN
        beq     @put
        stx     t0
        ldx     MQ_L,y
.ifdef HIGHBAR
        txa
        sec
        sbc     v_hudl
        tax
.endif
        lda     MHUD - HUDL,x
.if VL < 208
        cpx     #HUDL + $80             ; below the bar: its ground
        bcc     :+
        ldx     t0
        lda     mlow,x
:
.endif
        ldx     t0
@put:   sta     MQ_V,y
        inc     MC
@no:    dex
        jpl     @col
        rts
; sprites: gone when the drips have reached them, back when they are off.  Y: how many times four, lines kept at (ptr), from sprite X / 4 on
msprit:
@l:     dey
        lda     (ptr),y
        cmp     #$F0                    ; it was not there at all
        bcs     @next
        sta     t1
        clc
        adc     #8
        ldx     MUN
        beq     :+
        adc     #8
:       lsr
        lsr
        lsr
        sta     t0
        tya
        asl
        asl
        sta     t2
        tax
        lda     oam+3,x
        lsr
        lsr
        lsr
        tax
        lda     t0
        cmp     MDN,x                   ; carry clear: reached
        lda     #0
        rol
        eor     MUN
        bne     :+                      ; to be seen
        lda     #$F0
        bne     :++
:       lda     t1
:       ldx     t2
        sta     oam,x
@next:  cpy     mfirst
        bne     @l
        rts
; ---- pages.  A: tables (0 title, 4 episode)
meltout:ldy     #0
        jsr     mstart
        lda     #0
        sta     mfirst
        ldx     #0
        ldy     #0
:       lda     oam,x
        sta     MSP,y
        inx
        inx
        inx
        inx
        iny
        cpy     #64
        bne     :-
        lda     #C_PAGE | $80
        sta     R_CHRW
mpage:  jsr     mstill
        bcc     mpage
        lda     #0
        sta     R_CHRW
        rts
; three pictures of the console, one position: two with squares, one with sprites.  What stands between two calls of stframe has less than 48 lines of time
mstill: lda     #2
        sta     t4
@f:     jsr     stframe
        lda     #0
        sta     MC
        jsr     mlist
        lda     MC
        sta     mln
        dec     t4
        bne     @f
        jsr     stframe
        lda     mdot                    ; the drips are over the square with sprite 0's dot: its picture goes, but for the dot, or comes
        bne     @there
        lda     MDN+30
        cmp     #8
        bcc     @there
        inc     mdot
        lda     #$A3
        jsr     setram
        ldx     #15
:       lda     #$0F
        sta     MQ_H,x
        txa
        ora     #$E0
        sta     MQ_L,x
        lda     MUN
        beq     @dot
        lda     $6FE0,x
        jmp     @set
@dot:   cpx     #6
        bne     @set
        lda     #$20
@set:   sta     MQ_V,x
        dex
        bpl     :-
        lda     #16
        sta     mln
        lda     #PAGERAM
        jsr     setram
@there: lda     #<MSP
        sta     ptr
        lda     #>MSP
        sta     ptr+1
        lda     #1
        sta     mfirst
        ldy     #64
        jsr     msprit
        jmp     mnext
; a page that is to come out of the black: screen off, everything is in place.  A: tables
meltpre:ldy     #1
        jsr     mstart
        ldx     #0
        ldy     #0
:       lda     oam,x
        sta     MSP,y
        cpx     #0
        beq     :+
        lda     #$F0
        sta     oam,x
:       inx
        inx
        inx
        inx
        iny
        cpy     #64
        bne     :--
        lda     #$20
        sta     $2006
        lda     #0
        sta     $2006
        sta     t0                      ; row
@row:   lda     t0
        lsr
        lsr
        lsr
        clc
        adc     MX
        tay
        lda     tl_empty,y
        ldx     #31
@c:     ldy     $2002                   ; (time)
        sta     $2007
        dex
        bpl     @c
        inc     t0
        lda     t0
        cmp     #30
        bne     @row
        lda     #$20                    ; the square with the dot keeps its name
        sta     $2006
        lda     #$FE
        sta     $2006
        sta     $2007
        lda     #C_PAGE | $80
        sta     R_CHRW
        lda     #$0F
        sta     $2006
        lda     #$E0
        sta     $2006
        ldx     #15
:       lda     #0
        cpx     #9
        bne     :+
        lda     #$20
:       sta     $2007
        dex
        bpl     :--
        lda     #0
        sta     R_CHRW
        rts
; and here it comes
meltin: lda     #C_PAGE | $80
        sta     R_CHRW
:       jsr     mstill
        bcc     :-
        jsr     stframe
        lda     #0
        sta     R_CHRW
        lda     #PAGERAM
        jmp     setram
; ---- the view of a level and its status bar.  The game stands still
viewout:lda     #8
        ldy     #0
        jsr     mstart
        jsr     mbegin
        ldx     #1
        stx     mlt
:       jsr     mview
        bcc     :-
        lda     #$A2
        jsr     setram
        lda     #0
        sta     mlt
        sta     mtop
        rts
; the lines of the bar's sprites, and nine sprites on line 8 that tell the interrupt when the figures begin
mbegin: ldx     #32
        ldy     #8
:       lda     oam,x
        sta     MSV,y
        dex
        dex
        dex
        dex
        dey
        bpl     :-
        ldx     #36
:       lda     #8
        sta     oam,x
        lda     #$20
        sta     oam+2,x
        lda     #$FF
        sta     oam+3,x
        inx
        inx
        inx
        inx
        cpx     #72
        bne     :-
        lda     #$16
        sta     mtop
        rts
; one position: a new picture of the chip, up to three pictures of the console
mview:  jsr     mlstep
        lda     #LEVB
        jsr     setram
        lda     #3
        sta     t4
@f:     lda     #0
        sta     MC
        jsr     mlist
        lda     MC
        sta     mln
        lda     #<MSV
        sta     ptr
        lda     #>MSV
        sta     ptr+1
        lda     #0
        sta     mfirst
        ldy     #9
        jsr     msprit
        jsr     vsync
        dec     t4
        bne     @f
        lda     MUN                     ; the first lines show themselves when the drips have left them
        beq     :+
        lda     MP
        cmp     #25
        bcc     :+
        lda     #0
        sta     mtop
:       lda     #$A2
        jsr     setram
        jmp     mnext
; a level is to come out of the black: the screen is on, all its colours are still black.  The status bar is finished, then hidden
viewpre:lda     #8
        ldy     #1
        jsr     mstart
        ldx     #12
        stx     mfirst
:       jsr     mbar                    ; one field at a time
        jsr     vsync
        dec     mfirst
        bne     :-
        jsr     mbegin
        ldx     #32
        lda     #$F0
:       sta     oam,x
        dex
        dex
        dex
        dex
        bpl     :-
        lda     #LEVB
        jsr     setram
        jsr     vsync
        lda     #0
        sta     live
        sta     $2001
        ldx     #0
        jsr     @at
        lda     $2007
        nop
:       lda     $2007
        sta     MHUD,x
        inx
        bpl     :-
        jsr     @at
        lda     #0
.ifdef HIGHBAR
        lda     v_hudl
        clc
        adc     #64
        tax
        lda     #0
.else
        ldx     #128
.endif
:       sta     $2007
        nop
        inx
        bne     :-
        stx     $2006
        stx     $2006
        lda     #$A2
        jsr     setram
        jsr     vsync
        lda     #1
        sta     live
        lda     #2
        sta     mlt
        jsr     mlstep
        jmp     mlstep
@at:    lda     #$23
        sta     $2006
.ifdef HIGHBAR
        lda     v_hudl
.else
        lda     #HUDL
.endif
        sta     $2006
        rts
viewin: jsr     mview
        bcc     viewin
        lda     #0
        sta     mlt
        sta     mtop
        lda     #$F0                    ; the nine again
        ldx     #36
:       sta     oam,x
        inx
        inx
        inx
        inx
        cpx     #72
        bne     :-
        rts
; the two black figures, in front of all others: called by `figures`
mrec:   lda     #0
        sta     xa
        sta     xa+1
        sta     du
        sta     dv
        lda     #$C0
        sta     z0
        lda     #$3F
        sta     z1
        lda     #M_SET
        sta     sm
        lda     #4                      ; an eighth of a texel a dot
        sta     du+1
        sta     dv+1
        lda     MP                      ; the ragged one: 48 lines above the drips' lowest place
        sec
        sbc     #24
        php
        lsr
        tay
        lda     #0
        ror
        sta     first
        tya
        plp
        bcs     :+
        ora     #$80                    ; it begins above the picture
:       sta     first+1
        lda     MP
        beq     @solid
        jsr     @till
        lda     first+1
        bmi     :+
        cmp     #52
        bcs     @solid
:       lda     #M_OUT0
        ldy     #M_OUT1
        ldx     MUN
        beq     :+
        lda     #M_IN0
        ldy     #M_IN1
:       sta     p0
        sty     p1
        jsr     emit
@solid: lda     #M_OUT0                 ; its first row is black from side to side
        sta     p0
        lda     #M_OUT1
        sta     p1
        lda     #0
        sta     dv+1
        lda     MUN
        bne     @below
        sta     first
        sta     first+1
        lda     MP
        sec
        sbc     #24
        beq     @r
        bcc     @r
        jsr     @till
        jmp     emit
@below: lda     MP
        lsr
        cmp     #52
        bcs     @r
        sta     first+1
        lda     #0
        ror
        sta     first
        lda     #255
        jsr     @till
        jmp     emit
@r:     rts
; last line = 2 A - 1, at most 207
@till:  sec
        sbc     #1
        lsr
        sta     last+1
        lda     #$40
        bcc     :+
        lda     #$C0
:       sta     last
        lda     last+1
        cmp     #52
        bcc     :+
        lda     #$C0
        sta     last
        lda     #51
        sta     last+1
:       ora     first
        sta     b7
        rts
