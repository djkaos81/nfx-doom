; SPDX-License-Identifier: GPL-2.0-or-later
; near.s: what may be seen from where the player is, found anew when it comes into another square or area: sleepers and barrels, nearest first, then what lies about, nearest first; the sleepers that may wake;
; what is near enough to be picked up soon.  Which things can be seen from an area at all is a row of bits from the compiler (nrow, read by img_row).  A part in every call.  Beside the questions to the map (q.s).  GPL-2.0-or-later
NEARN   = 10                    ; things a call
FARB    = 21                    ; 128 units each: farther a figure is 3 dots high
WAKEB   = 12                    ; nobody looks farther than 1,500 units
.export near, touching
; begin when the square or the area has changed and nothing is under way; nkall: all at once
near:   lda     strain                  ; dear work in this view already, or a choice that has waited: later, but not for ever
        bne     @wait
        lda     swait
        cmp     #2
        bcc     @now
@wait:  lda     nkall
        bne     @now
        inc     nwait
        lda     nwait
        cmp     #3
        bcs     @now
        rts
@now:   lda     #0
        sta     nwait
        lda     nphase
        beq     :+
        jmp     @go
:
        lda     lastsq
        cmp     nkey
        bne     @new
        lda     lastsq+1
        cmp     nkey+1
        bne     @new
        lda     lastsec
        cmp     nkey+2
        bne     @new
        jmp     sweep
@new:   lda     lastsec
        cmp     nkey+2
        beq     :+
        jsr     risen
:       lda     lastsq
        sta     nkey
        lda     lastsq+1
        sta     nkey+1
        lda     lastsec
        sta     nkey+2
        lda     #$FF
        .repeat 2*FARB, I
        sta     nhead+I
        .endrepeat
        inc     nphase
        lda     #0
        sta     nscan
@go:    lda     strain
        bmi     :+
        inc     strain
:
        lda     #NEARN
        sta     t5
@byte:  lda     nscan                   ; eight things: first the living by their numbers in the map, then 128 places of what lies about
        cmp     wlen
        bcs     @lie
        inc     nscan
        tax
        WIN     #LIVB
        ldy     nrow,x
        WIN     #GRAM
        cpy     #0
        beq     @byte
        sty     t4
        txa
        asl
        asl
        asl
        tax
@l:     lsr     t4
        bcc     @ln
        stx     cn
        WIN     #LIVB
        ldy     mslot,x
        WIN     #GRAM
        cpy     #GONE
        beq     @lr
        tya
        bpl     :+
        jsr     callin                  ; sleeps, and has no place yet
        bcc     @lr
        dec     t5
        jmp     @lb
:       tax
        lda     mflag,x                 ; only who is still where the map put it
        bpl     @lr
        lda     tkind,x
        beq     @lr
@lb:    jsr     bucket
        bcs     @lr
        lda     nhead,y
        sta     nlink,x
        txa
        sta     nhead,y
        dec     t5
@lr:    ldx     cn
@ln:    inx
        lda     t4
        bne     @l
        jmp     @some
@lie:   sbc     wlen                    ; (carry set)
        cmp     #16
        bcc     :++
        lda     t5                      ; the list itself in a view of its own
        cmp     #NEARN
        beq     :+
        lda     nkall
        beq     @rts
:       jmp     @emit
@rts:   rts
:
        inc     nscan
        tax
        ldy     ngrp                    ; two groups for each quarter: the row holds both
        beq     @row
        txa
        lsr
        lsr
        and     #3
        tay
        lda     have
        and     nbit,y
        beq     :+
        lda     #4
:       sta     t4
        txa
        and     #3
        ora     t4
        sta     t4
        txa
        and     #$0C
        asl
        adc     t4                      ; (carry clear)
        adc     wlen
        tay
        jmp     :+
@row:   txa
        clc
        adc     wlen
        tay
:       WIN     #LIVB
        lda     nrow,y
        sta     t4
        WIN     #GRAM
        lda     t4
        beq     @some
        txa
        ora     #16                     ; places 128 on
        asl
        asl
        asl
        tax
@d:     lsr     t4
        bcc     @dn
        lda     tkind,x
        beq     @dn
        jsr     bucket
        bcs     @dn
        lda     nhead+FARB,y
        sta     nlink,x
        txa
        sta     nhead+FARB,y
        dec     t5
@dn:    inx
        lda     t4
        bne     @d
@some:  lda     t5
        beq     @pause
        jpl     @byte
@pause: lda     nkall
        jne     @go
        rts
@emit:  ldy     #0
        sty     t0                      ; how many
        sty     t1                      ; sleepers
        sty     t2                      ; distance
        sty     t3                      ; 0 who lives, FARB what lies about
        sty     nit
@b:     lda     t3                      ; nearest first, of the same distance those that live
        clc
        adc     t2
        tay
        ldx     nhead,y
        cpx     #$FF
        beq     @bn
@c:     ldy     t0
        cpy     #NVIS
        bcs     @full
        txa
        sta     visl,y
        inc     t0
        ldy     t2                      ; may it wake?
        txa
        bmi     @thing
        cpy     #WAKEB
        bcs     @cn
        lda     mflag,x
        and     #F_LIVE
        beq     @cn
        lda     tkind,x
        cmp     #7
        beq     @cn
        ldy     t1
        cpy     #32
        bcs     @cn
        txa
        sta     wakes,y
        inc     t1
@cn:    lda     nlink,x
        tax
        cpx     #$FF
        bne     @c
        beq     @bn
@thing: cpy     #3                      ; a thing to take, less than 384 units away?
        bcs     @cn
        lda     tkind,x
        cmp     #64
        bcs     @cn
        ldy     nit
        cpy     #NIT
        bcs     @cn
        txa
        sta     items,y
        inc     nit
        bne     @cn
@bn:    lda     t3
        eor     #FARB
        sta     t3
        bne     @b
        inc     t2
        lda     t2
        cmp     #FARB
        bcc     @b
@full:  lda     t0
        sta     nvis
        lda     t1
        sta     nwake
        lda     #0
        sta     nphase
        sta     nkall
        inc     sview
        inc     nasks                   ; what does it touch?
        rts
nbit:   .byte   1, 2, 4, 8
; thing X: Y = its distance from the player's square, 128 units each; carry set: too far
bucket: lda     txh,x
        clc                             ; (the middle of the square)
        sbc     nkey
        bcs     :+
        eor     #$FF
        adc     #1
:       sta     t3
        lda     tyh,x
        clc
        sbc     nkey+1
        bcs     :+
        eor     #$FF
        adc     #1
:       cmp     t3
        bcs     :+
        ldy     t3                      ; the longer one
        sta     t3
        tya
:       lsr     t3
        clc
        adc     t3
        lsr
        lsr
        tay
        cpy     #FARB
        rts
; what of the near things does the player touch?  -> touch, ntouch
touching:
        lda     #0
        sta     ntouch
        ldy     nit
        beq     @r
@l:     ldx     items-1,y
        lda     tkind,x
        beq     @n
        lda     txh,x                   ; most are not near at all
        sec
        sbc     px+2
        clc
        adc     #3
        cmp     #6
        bcs     @n
        sec
        lda     txl,x
        sbc     px+1
        sta     t0
        lda     txh,x
        sbc     px+2
        beq     @xp
        cmp     #1
        beq     @x1
        cmp     #$FF
        beq     @xm
        cmp     #$FE
        bne     @n
        lda     t0                      ; -512 + t0 > -288
        cmp     #225
        bcc     @n
        bcs     @xm
@x1:    lda     t0                      ; 256 + t0 < 288
        cmp     #32
        bcs     @n
@xp:
@xm:    sec
        lda     tyl,x
        sbc     py+1
        sta     t0
        lda     tyh,x
        sbc     py+2
        beq     @hit
        cmp     #$FF
        beq     @hit
        cmp     #1
        beq     @y1
        cmp     #$FE
        bne     @n
        lda     t0
        cmp     #225
        bcc     @n
        bcs     @hit
@y1:    lda     t0
        cmp     #32
        bcs     @n
@hit:   sty     t1
        ldy     ntouch
        cpy     #4
        bcs     @r
        txa
        sta     touch,y
        inc     ntouch
        ldy     t1
@n:     dey
        bne     @l
@r:     rts
