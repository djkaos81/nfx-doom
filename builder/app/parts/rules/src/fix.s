; SPDX-License-Identifier: GPL-2.0-or-later
; fix.s: the rules' part of the fixed bank, $FE00: calls into the bank of questions, and what reads a level's file.  GPL-2.0-or-later
.include "ram.inc"
.include "cfg.inc"
.segment "FIXED"
.export shrink, vfull, fetch
.import walk, mtry, ray, area, view, touching, lev_start, sq_ahead, lev_row, lev_need, near_blast, heard, sq_reset, flood, choose, report, sieve : absolute
.export far_walk, far_mtry, far_ray, far_area, far_row, far_near, far_touch, far_reset, far_ahead, far_need, far_blast, far_heard, far_forget, far_flood, far_pick, far_report, far_sieve
.macro FAR name, to
name:   lda     #QBANK
        jsr     setbank
        jsr     to
        lda     #GBANK
        jmp     setbank                 ; keeps the carry
.endmacro
        FAR     far_walk, walk
        FAR     far_mtry, mtry
        FAR     far_ray, ray
        FAR     far_area, area
        FAR     far_near, view
        FAR     far_touch, touching
        FAR     far_reset, lev_start
        FAR     far_ahead, sq_ahead
        FAR     far_row, lev_row
        FAR     far_need, lev_need
        FAR     far_blast, near_blast
        FAR     far_heard, heard
        FAR     far_flood, flood
        FAR     far_pick, choose
        FAR     far_report, report
        FAR     far_sieve, sieve
        FAR     far_forget, sq_reset
fetch:                                  ; bytes 0 .. Y of the level's file from place pp on -> tbuf.  From the bank of questions only; keeps X
        lda     tbank
        jsr     setbank
        clc
        lda     pp
        adc     tbase
        sta     pp
        lda     pp+1
        adc     tbase+1
        sta     pp+1
:       lda     (pp),y
        sta     tbuf,y
        dey
        bpl     :-
        lda     #QBANK
        jmp     setbank
; ---- list of things to draw (scene.s).  Place Y of those that are kept goes: the last of them takes it, and its own place Y is free; carry set.  Keeps X
shrink: stx     m3
        dec     nstat
        ldx     nstat
        .repeat 8, I
        lda     $0540+I*24,x
        sta     $0540+I*24,y
        .endrepeat
        lda     sid,x
        sta     sid,y
        lda     kpic,x
        sta     kpic,y
        lda     sdist,x
        sta     sdist,y
        txa
        tay
        ldx     m3
        lda     #1
        sta     sless
        sec
        rts
; the list is done: with room again those that were left out come back
vfull:  lda     scn
        sta     $0509
        cmp     #22
        bcs     :+
        lda     sless
        beq     :+
        lda     #0
        sta     sless
        inc     sview
:       rts
