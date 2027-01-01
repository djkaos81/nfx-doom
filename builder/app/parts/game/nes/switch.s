; switch.s: the picture of a pressed switch.  In the bank of the menus.  SPDX-License-Identifier: GPL-2.0-or-later
; Every switch has a texture number of its own.  Its place, colours and dots stand in the level's tables in work memory (wad2nes/ram.py); they are written anew here, and `needs` in the kernel
; then sees that the place is out of date, as when the player comes to another area.  switches.inc, by tools/flag_link.py: for each level entries of 21 bytes, 0 ends:
; rule, 1 it springs back, texture, place, 0, then texlo texhi texbk mat0 mat1 mat2 mat3 matlo as it hangs there and the same pressed
; Which one was pressed: the rules take a rule away that works once (rtrig 0); one that works again has set its area going
.include "switches.inc"                 ; sw_lo, sw_hi, RTRIG, RFROM, DSEC, VSEC, NMV
.import swq, swp, swa, swt, now, texok, levin, levout
SWN     = 21
SPRING  = 60                            ; pictures until it springs back: 35 tics
swe     = $02                           ; entry
swb     = $04                           ; its bit
swi     = $05
switch: lda     swa+1                   ; back again?
        beq     @new
        lda     nmis
        sec
        sbc     swt
        bmi     @new
        jsr     @back
@new:   lda     swq
        bne     :+
@r:     rts
:
        lda     #0
        sta     swq
        ldx     level
        lda     sw_lo,x
        sta     swe
        lda     sw_hi,x
        sta     swe+1
        lda     #1
        sta     swb
@l:     ldy     #0
        lda     (swe),y
        beq     @r
        tax
        iny
        lda     (swe),y
        bne     @again
        lda     RTRIG,x
        bne     @next
        lda     swp
        and     swb
        bne     @next
        lda     swp
        ora     swb
        sta     swp
        ldy     #13
        jsr     @put
@next:  asl     swb
        lda     swe
        clc
        adc     #SWN
        sta     swe
        bcc     @l
        inc     swe+1
        bne     @l
@again: ldy     RFROM,x                 ; does its area move?
        lda     DSEC,y
        ldy     #NMV - 1
:       cmp     VSEC,y
        beq     @moves
        dey
        bpl     :-
        bmi     @next
@moves: lda     swa+1                   ; only one springs back at a time
        beq     :+
        lda     swe
        pha
        lda     swe+1
        pha
        jsr     @back
        pla
        sta     swe+1
        pla
        sta     swe
:       lda     swe
        sta     swa
        lda     swe+1
        sta     swa+1
        lda     nmis
        clc
        adc     #SPRING
        sta     swt
        ldy     #13
        jsr     @put
        jmp     @next
@back:  lda     swa
        sta     swe
        lda     swa+1
        sta     swe+1
        lda     #0
        sta     swa+1
        ldy     #5
; eight bytes of the entry from Y on into the level's tables
@put:   sty     swi
        ldy     #2
        ldx     #15                     ; wherever it stands it is out of date
:       lda     (swe),y
        cmp     now,x
        bne     :+
        lda     #0
        sta     now,x
:       dex
        bpl     :--
        lda     (swe),y
        tax
        jsr     levin
        ldy     swi
        lda     (swe),y
        sta     k_texlo,x
        iny
        lda     (swe),y
        sta     k_texhi,x
        iny
        lda     (swe),y
        sta     k_texbk,x
        iny
        lda     (swe),y
        sta     k_mat0,x
        iny
        lda     (swe),y
        sta     k_mat1,x
        iny
        lda     (swe),y
        sta     k_mat2,x
        iny
        lda     (swe),y
        sta     k_mat3,x
        iny
        lda     (swe),y
        sta     k_matlo,x
        lda     #$FF
        sta     texok
        jmp     levout
