; SPDX-License-Identifier: GPL-2.0-or-later
; lev.s: what is read in place from the program ROM for a level: one file, anywhere in one bank (tbank, tbase): for every region (an area, or some cells of 256 units of it) a row of bits for the areas in sight and one for the things that can be seen; lying things in groups.
; Beside the questions (q.s); the bytes come through `fetch` in the fixed bank.  GPL-2.0-or-later
; The file: 0 bytes in a row of areas, 1 bytes in a row of things, 2 table of the areas (0: every area is a region), 4 of the regions, 6 needs of the rows of squares (0: no groups), 8 groups, a page each.  All places count from the beginning of the file.
; An area, 2 bytes: number of its region, or bit 15 set and the place of its cells: first cell x, y, cells in a row, first region (2 bytes), then a byte for each cell, to be added
; A region, 4 bytes: row of areas, row of things: bits 0..12 place, 13..15 length / 8 - 1, rounded up.  A row of squares likewise, 2 bytes
.export lev_row, lev_need
; fetch bytes X.. : macro for a constant count
.macro  FETCH count                     ; pp = place in the file
        ldy     #count-1
        jsr     fetch
.endmacro
; a level begins: no lists yet, the head of its file
.export lev_start
lev_start:
        jsr     sq_reset
        lda     #0
        sta     pp
        sta     pp+1
        FETCH   10
        ldx     #9
:       lda     tbuf,x
        sta     lhead,x
        dex
        bpl     :-
        lda     #0                      ; (srow says what secvis holds)
        ldx     #31
:       sta     srow,x
        dex
        bpl     :-
        inx
:       sta     secvis,x
        inx
        bne     :-
        ldx     #NMIS-1
:       sta     iskind,x
        sta     fxk,x
        dex
        bpl     :-
        ldx     #63
:       sta     zheard,x
        dex
        bpl     :-
                                        ; (all other variables are 0: the tables of the start fill the whole bank)
        ldx     #39                     ; (no height is 255 units of 2)
        lda     #255
:       sta     vmold,x
        dex
        bpl     :-
        sta     hlate
        lda     #0
        sta     have
        sta     need
        ldx     #$FF                    ; no region yet
        stx     preg+1
        ldx     #31
:       sta     gone,x
        dex
        bpl     :-
        sta     mdbl
        ldx     #3
:       sta     powt,x
        dex
        bpl     :-
        ldx     #5
:       sta     pvx,x
        dex
        bpl     :-
        jmp     crowd_start
; entry A of the table whose place stands at X of the head -> A, tbuf+1 (flags are A's)
entry:  sta     t0
        lda     lhead,x
        asl     t0                      ; (at most 255 entries)
        bcs     @hi
        adc     t0
        sta     pp
        lda     lhead+1,x
        adc     #0
        sta     pp+1
        bcc     :+
@hi:    clc
        adc     t0
        sta     pp
        lda     lhead+1,x
        adc     #1
        sta     pp+1
:       FETCH   2
        lda     tbuf+1
        rts
; the player in another area or cell: when that is another region: secvis = areas in sight, nrow = things that can be seen from there.  Carry clear: the same region
lev_row:lda     lhead+2                 ; (no table: every area is a region)
        bne     :+
        ldx     psec
        stx     tbuf
        jmp     @one
:       lda     psec
        ldx     #2
        jsr     entry
        bpl     @one
        and     #$1F
        sta     pp+1
        lda     tbuf
        sta     pp
        pha                             ; (fetch adds the place of the file)
        lda     pp+1
        pha
        FETCH   5
        lda     py+2                    ; row of cells
        lsr
        lsr
        lsr
        sec
        sbc     tbuf+1
        tay
        lda     px+2
        lsr
        lsr
        lsr
        sec
        sbc     tbuf
        dey                             ; + y * cells in a row (few)
        bmi     :++
        clc
:       adc     tbuf+2
        dey
        bpl     :-
:       clc
        adc     #5
        tay
        pla
        sta     pp+1
        pla
        sta     pp
        tya
        clc
        adc     pp
        sta     pp
        bcc     :+
        inc     pp+1
:       lda     tbuf+3
        pha
        lda     tbuf+4
        sta     t1
        FETCH   1
        pla
        clc
        adc     tbuf
        sta     tbuf
        lda     t1
        adc     #0
@one:   sta     tbuf+1
        lda     tbuf
        cmp     preg
        bne     @new
        lda     tbuf+1
        cmp     preg+1
        bne     @new
        clc
        rts
@new:   lda     tbuf
        sta     preg
        asl
        sta     pp
        lda     tbuf+1
        sta     preg+1
        rol
        asl     pp
        rol
        sta     pp+1
        lda     pp
        adc     lhead+4                 ; (carry clear: fewer than 16,384)
        sta     pp
        lda     pp+1
        adc     lhead+5
        sta     pp+1
        FETCH   4
        lda     tbuf
        pha
        lda     tbuf+1
        pha
        ldy     tbuf+2
        lda     tbuf+3
        ldx     #1
        jsr     lrow
        ldy     lhead+1
        WIN     #LIVB
        ldx     #0
:       lda     srow2,x
        sta     nrow,x
        inx
        dey
        bne     :-
        WIN     #GRAM
        pla
        tax
        pla
        tay
        txa
        ldx     #0
        jsr     lrow
        ldy     #0
@b:     lda     srow2,y                 ; only what differs from the last one
        cmp     srow,y
        beq     @same
        sta     srow,y
        sta     pq
        tya
        asl
        asl
        asl
        tax
        .repeat 8, I
        lda     #0
        lsr     pq
        rol
        sta     secvis+I,x
        .endrepeat
@same:  iny
        cpy     lhead
        bne     @b
        sec
        rts
; row at Y, A (as in the table), X = 0 areas, 1 things -> srow2.  A row: the word of the row it is like, high byte first ($FF alone: an empty one), then steps: 0 end, else 5 bits: bytes that are the same, 3 bits: how many follow that differ (after the form of C1, phase3/c1/sight)
lrow:   sty     pp
        ldy     lhead,x
        pha
        lda     #0
:       sta     srow2-1,y
        dey
        bne     :-
        pla
@like:  pha
        and     #$1F
        sta     pp+1
        pla
        ora     #$1F                    ; length - 1 = (n >> 5) * 8 + 7
        lsr
        lsr
        tay
        jsr     fetch
        ldy     #0
        ldx     #0
        lda     tbuf
        cmp     #$FF
        beq     @step
        iny
@step:  iny
        lda     tbuf,y
        beq     @end
        sta     t0
        lsr
        lsr
        lsr
        sta     t2
        txa
        clc
        adc     t2
        tax
        lda     t0
        and     #7
        sta     t0
:       iny
        lda     tbuf,y
        eor     srow2,x
        sta     srow2,x
        inx
        dec     t0
        bne     :-
        beq     @step
@end:   ldy     tbuf+1
        sty     pp
        lda     tbuf
        cmp     #$FF
        bne     @like
        rts
; the player in another square: do other things lie about there than where it came from?
lev_need:
        lda     lastsq
        cmp     needsq
        bne     :+
        lda     lastsq+1
        cmp     needsq+1
        bne     :+
        rts
:       lda     lastsq
        sta     needsq
        lda     lastsq+1
        sta     needsq+1
        lda     lhead+6
        ora     lhead+7
        beq     @r
        ldx     #6
        lda     lastsq+1                ; row of squares
        lsr
        lsr
        jsr     entry
        and     #$1F
        sta     pp+1
        lda     tbuf
        sta     pp
        FETCH   64                      ; first square behind the run, need, ...
        ldy     #0
        lda     lastsq
        lsr
        lsr
@l:     cmp     tbuf,y
        iny
        bcc     @f
        iny
        bne     @l
@f:     lda     tbuf,y
        sta     need                    ; bits 4..7: which quarters matter, 0..3: which of the two
        lsr
        lsr
        lsr
        lsr
        beq     @r
        tax
        and     need
        sta     m0
        txa
        eor     #15
        and     have
        ora     m0
        cmp     have
        beq     @r
        jsr     page
        dec     strain
        lda     #0                      ; (what is under way is about others)
        sta     nphase
        lda     #$FF
        sta     nkey
@r:     rts
; lying things in groups: A = groups wanted (bits 0..3).  A group is a page: txl, txh, tyl, tyh, tz, tkind, tsec, difficulty, 32 bytes each
page:
        sta     t0
        eor     have
        sta     t1                      ; quarters that change
        lda     #128
        sta     t2                      ; first place
        lda     #0
        sta     t3                      ; group, even one of the pair
@f:     lsr     t1
        jcc     @next
        ldx     t2                      ; what has been taken there
        lda     have
        jsr     @odd
        asl
        asl
        tay
@s:     lda     tkind,x
        cmp     #1                      ; carry clear: gone
        ror     s0
        inx
        beq     @s3                     ; (the last places of all belong to what is dropped)
        txa
        and     #7
        bne     @s
        lda     s0
        eor     #$FF
        sta     gone,y
        iny
        cpx     #256-8
        beq     @s3
        txa
        and     #31
        bne     @s
@s3:    lda     t0                      ; the new one
        jsr     @odd
        sta     s1
        ldx     #6                      ; seven tables
@t:     lda     tabl,x
        clc
        adc     t2
        sta     pq
        lda     tabh,x
        adc     #0
        sta     pq+1
        jsr     @from
        ldy     #31
        lda     t3
        cmp     #6
        bne     @c
        ldy     #23
@c:     lda     tbuf,y
        sta     (pq),y
        dey
        bpl     @c
        dex
        bpl     @t
        ldx     #7
        jsr     @from
        lda     s1                      ; without what is gone, and what belongs to another difficulty
        asl
        asl
        sta     s1
        ldx     t2
        ldy     #0
@g:     tya
        and     #7
        bne     :+
        sty     s0
        ldy     s1
        lda     gone,y
        sta     s0+1
        inc     s1
        ldy     s0
:       lsr     s0+1
        bcs     @no
        lda     tbuf,y
        and     skill
        bne     :+
@no:    lda     #0
        sta     tkind,x
:       inx
        cpx     #256-8
        beq     @next
        iny
        cpy     #32
        bne     @g
@next:  lda     t2
        clc
        adc     #32
        sta     t2
        clc
        lda     t3
        adc     #2
        sta     t3
        cmp     #8
        jne     @f
        lda     t0
        sta     have
        rts
@from:  txa                             ; table X of group s1 -> tbuf.  Keeps X
        .repeat 5
        asl
        .endrepeat
        clc
        adc     lhead+8
        sta     pp
        lda     lhead+9
        adc     s1
        sta     pp+1
        FETCH   32
        rts
@odd:   ldy     t3                      ; group t3, or the next one when A has the bit of the pair
        and     bit2,y
        cmp     #1
        tya
        adc     #0
        rts
bit2:   .byte   1, 0, 2, 0, 4, 0, 8
tabl:   .lobytes txl, txh, tyl, tyh, tz, tkind, tsec
tabh:   .hibytes txl, txh, tyl, tyh, tz, tkind, tsec
