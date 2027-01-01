; SPDX-License-Identifier: GPL-2.0-or-later
; crowd.s: more living things than places for them.  The map's records of all of them lie in the last bank of the map (LIVB); a full place (0..126) has only who matters:
; who can be seen from the player's area, who has woken, was hurt, or died and still lies in sight.  Who sleeps unseen has none and is as the map says; the dead out of sight have eight bytes.
; mslot: number in the map -> its place, PARKED: sleeps and has none, GONE: not there (any more).  A place's own flags say whether its owner still stands where the map put it.  GPL-2.0-or-later
PARKED  = $80
GONE    = $FF
NCORP   = 128
.export flood, near_blast, heard
mbit:   .byte   1, 2, 4, 8, 16, 32, 64, 128
.include "hp.inc"                       ; hpq: points of each kind at the start
; a level begins: who belongs to this difficulty; all of them have places if there are enough
crowd_start:
        lda     #0
        sta     ncorp
        sta     slotp
        sta     loosep
        lda     nliv
        clc
        adc     #7
        lsr
        lsr
        lsr
        sta     wlen
        lda     skill
        sta     t0
        lda     nliv
        sta     t1
        WIN     #LIVB
        ldx     #0
@n:     cpx     t1
        bcs     @done
        lda     r_flag,x
        and     t0
        beq     :+
        lda     #GONE ^ PARKED
:       eor     #GONE
        sta     mslot,x
        inx
        bne     @n
@done:  WIN     #GRAM
        lda     nliv
        bmi     @r                      ; (more than 127)
        ldx     #0
@f:     cpx     nliv
        bcs     @r
        WIN     #LIVB
        lda     mslot,x
        tay
        WIN     #GRAM
        cpy     #GONE
        beq     :+
        txa
        tay
        jsr     fill
        ldx     cn
:       inx
        bne     @f
@r:     rts
; number X of the map gets the place Y.  Uses t0..t3, s0, s1, pq; X = place
fill:   stx     cn
        sty     t1
        WIN     #LIVB
        tya
        sta     mslot,x
        lda     r_xl,x
        sta     s0
        lda     r_xh,x
        sta     s0+1
        lda     r_yl,x
        sta     s1
        lda     r_yh,x
        sta     s1+1
        lda     r_flag,x
        sta     t2
        lda     r_ang,x
        sta     pq
        lda     r_sec,x
        sta     pq+1
        WIN     #GRAM
        txa
        ldx     t1
        sta     mnum,x
        lda     s0
        sta     txl,x
        lda     s0+1
        sta     txh,x
        lda     s1
        sta     tyl,x
        lda     s1+1
        sta     tyh,x
        ldy     pq+1
        tya
        sta     tsec,x
        lda     secf,y                  ; (a floor that moved took it along)
        sta     tz,x
        lda     #0
        sta     mst,x
        sta     mtic,x
        sta     mcnt,x
        sta     mbear,x
        lda     #8
        sta     mdir,x
        sta     mrea,x
        lda     #$FF
        sta     mtgt,x
        lda     t2
        lsr
        lsr
        lsr
        lsr
        beq     @deco
        sta     tkind,x
        tay
        lda     hpq,y
        sta     mhp,x
        lda     pq
        sta     mang,x
        lda     t2
        and     #8                      ; F_DEAF
        ora     #$C0                    ; F_STILL | F_LIVE
        sta     mflag,x
        rts
@deco:  lda     pq                      ; something that only lies there, for want of a place among its like
        sta     tkind,x
        lda     #$80
        sta     mflag,x
        rts
; number X, which has no place, gets one: X = place, carry set; or none is to be had: carry clear.  Keeps t4, t5
callin: stx     cn
        jsr     freeslot
        bcc     @r
        ldx     cn
        jsr     fill
        sec
@r:     rts
; a place for somebody -> Y, carry set.  Uses t0..t3, s0, s1, pq
freeslot:
        lda     nmo
        sta     t2
        ldx     slotp
@l:     inx
        cpx     nmo
        bcc     :+
        ldx     #0
:       lda     tkind,x
        beq     @got
        lda     mflag,x
        bmi     @sleeps
        and     #F_LIVE | F_AWAKE
        bne     @n
        lda     tkind,x                 ; of a barrel nothing is left
        cmp     #7
        beq     @old
        ldy     tsec,x
        lda     secvis,y
        bne     @n
@old:   jsr     bury
        jmp     @have
@sleeps:ldy     tkind,x                 ; unhurt and not in sight from here: as the map says
        cpy     #8
        bcs     :+
        lda     mhp,x
        cmp     hpq,y
        bne     @n
:       lda     mnum,x
        lsr
        lsr
        lsr
        tay
        WIN     #LIVB
        lda     nrow,y
        sta     t0
        WIN     #GRAM
        lda     mnum,x
        and     #7
        tay
        lda     mbit,y
        and     t0
        beq     @park
@n:     dec     t2
        bne     @l
        clc
        rts
@park:  ldy     mnum,x
        WIN     #LIVB
        lda     #PARKED
        sta     mslot,y
        WIN     #GRAM
        jmp     @have
@got:   jsr     forget
@have:  stx     slotp
        ldy     nact                    ; nobody hunts the new one for the old one
@a:     dey
        bmi     @e
        stx     t0
        ldx     act,y
        lda     mtgt,x
        cmp     t0
        bne     :+
        lda     #$FF
        sta     mtgt,x
:       ldx     t0
        jmp     @a
@e:     txa
        tay
        sec
        rts
; whoever had place X is not in the map any more.  Keeps X
forget: ldy     mnum,x
        WIN     #LIVB
        txa
        cmp     mslot,y
        bne     :+
        lda     #GONE
        sta     mslot,y
:       WIN     #GRAM
        rts
; the dead one at place X goes to the small records; the place is free.  Keeps X.  Uses s0, s1, pq, t3
bury:   ldy     nloose
@s:     dey
        bmi     @out
        txa
        cmp     loose,y
        bne     @s
        dec     nloose                  ; the last of the row takes its place: they stay in the order in which they fell
        sty     t3
:       cpy     nloose
        bcs     @out
        lda     loose+1,y
        sta     loose,y
        iny
        bne     :-
@out:   lda     txl,x
        sta     s0
        lda     txh,x
        sta     s0+1
        lda     tyl,x
        sta     s1
        lda     tyh,x
        sta     s1+1
        lda     mst,x
        sta     pq
        lda     tsec,x
        sta     pq+1
        lda     tkind,x
        sta     t3
        lda     mflag,x
        pha
        jsr     forget
        lda     #0
        sta     tkind,x
        sta     mflag,x
        ldy     t3                      ; of a barrel nothing is left
        cpy     #7
        beq     :+
        ldy     ncorp
        cpy     #NCORP
        bcc     :++
:       pla
        rts
:       inc     ncorp
        WIN     #LIVB
        pla
        sta     c_flag,y
        lda     s0
        sta     c_xl,y
        lda     s0+1
        sta     c_xh,y
        lda     s1
        sta     c_yl,y
        lda     s1+1
        sta     c_yh,y
        lda     pq
        sta     c_st,y
        lda     pq+1
        sta     c_sec,y
        lda     t3
        sta     c_kind,y
        WIN     #GRAM
        rts
; the player is in another area: the dead that lie in sight come back
risen:  ldx     ncorp
@l:     dex
        jmi     @r
        stx     cn
        WIN     #LIVB
        lda     c_sec,x
        tay
        WIN     #GRAM
        lda     secvis,y
        jeq     @n
        lda     nloose
        cmp     #NLOOSE
        jcs     @r
        jsr     freeslot
        jcc     @r
        sty     t1
        ldx     cn
        dec     ncorp
        ldy     ncorp                   ; (freeslot may have put one more behind it)
        WIN     #LIVB
        lda     c_xl,x
        sta     s0
        lda     c_xh,x
        sta     s0+1
        lda     c_yl,x
        sta     s1
        lda     c_yh,x
        sta     s1+1
        lda     c_st,x
        sta     pq
        lda     c_sec,x
        sta     pq+1
        lda     c_kind,x
        sta     t3
        lda     c_flag,x
        sta     t0
        .repeat 8, I                    ; the last one takes its record
        lda     c_xl+I*NCORP,y
        sta     c_xl+I*NCORP,x
        .endrepeat
        WIN     #GRAM
        ldx     t1
        lda     s0
        sta     txl,x
        lda     s0+1
        sta     txh,x
        lda     s1
        sta     tyl,x
        lda     s1+1
        sta     tyh,x
        lda     pq
        sta     mst,x
        ldy     pq+1
        tya
        sta     tsec,x
        lda     secf,y
        sta     tz,x
        lda     t3
        sta     tkind,x
        lda     t0
        sta     mflag,x
        ldy     nloose
        txa
        sta     loose,y
        inc     nloose
        lda     #1
        sta     sdirty
        ldx     cn
@n:     jmp     @l
@r:     rts
; the row of those that have left their place is getting long: one of them a view is asked whether it is dead and out of sight
sweep:  lda     nloose
        cmp     #36
        bcc     @r
        ldy     loosep
        iny
        cpy     nloose
        bcc     :+
        ldy     #0
:       sty     loosep
        ldx     loose,y
        lda     mflag,x
        and     #F_LIVE | F_AWAKE
        bne     @r
        ldy     tsec,x
        lda     secvis,y
        beq     @go
@r:     rts
@go:    lda     #1
        sta     sdirty
        jmp     bury
; noise: the next one without a place that hears it gets one: carry set, X = place.  hrd = 0 the first time
heard:  lda     nmore                   ; the first in this view?
        cmp     #5
        bne     @on
        ldy     #63                     ; parts of the map where it is new
:       ldx     #0
        lda     zmark,y
        beq     @z
        lda     zheard,y
        bne     @z
        inx
@z:     txa
        sta     srow2,y
        dey
        bpl     :-
@on:    lda     nliv
        sta     t0
        ldx     hrd
        WIN     #LIVB
@l:     cpx     t0
        bcs     @no
        lda     mslot,x
        cmp     #PARKED
        bne     @n
        lda     r_flag,x
        cmp     #$70                    ; barrels hear nothing, nor do the deaf and what only lies there
        bcs     @n
        cmp     #$10
        bcc     @n
        and     #8
        bne     @n
        ldy     r_zone,x
        lda     srow2,y
        bne     @yes
@n:     inx
        bne     @l
@no:    WIN     #GRAM
        clc
        rts
@yes:   WIN     #GRAM
        inx
        stx     hrd
        dex
        jmp     callin
; something bursts at s0, s0+1 (high bytes of the place), or the player arrives there: who sleeps near it gets a place
near_blast:
        ldy     s0+1
        tya
        lsr
        lsr
        tay
        WIN     #LBANK                  ; rows of squares from two before to two behind
        lda     mrow+3,y
        sta     t5
        cpy     #2
        bcs     :+
        ldy     #2
:       ldx     mrow-2,y
        WIN     #GRAM
        cpx     t5
        bcs     @r
        lda     s0
        sta     t4
        lda     s0+1
        pha
        WIN     #LIVB
@l:     lda     mslot,x
        cmp     #PARKED
        bne     @n
        lda     r_xh,x
        sec
        sbc     t4
        clc
        adc     #5
        cmp     #11
        bcs     @n
        pla
        pha
        sec
        sbc     r_yh,x
        clc
        adc     #5
        cmp     #11
        bcs     @n
        WIN     #GRAM
        stx     cn                      ; (in the bank of the game)
        jsr     callin
        ldx     cn
        WIN     #LIVB
@n:     inx
        cpx     t5
        bcc     @l
        pla
        WIN     #GRAM
@r:     rts
; the noise of a shot in part Y of the map: zmark = parts that hear it: 2 heard, 1 through a line that dampens.  A = 0: only parts that have heard one before
flood:
        lda     #0
        ldx     #63
:       sta     zmark,x
        dex
        bpl     :-
        lda     #2                      ; 2 heard, 1 heard through a line that dampens: goes through no second one
        sta     zmark,y
@again: lda     #0
        sta     m0
        ldy     ngate
@g:     dey
        bmi     @gend
        ldx     gates,y
        lda     secc,x                  ; shut?
        cmp     secf,x
        beq     @g
        bcc     @g
        lda     gatea,y                 ; bit 7: dampens
        asl
        lda     #0
        rol
        sta     m1
        lda     gatea,y
        and     #$7F
        tax
        lda     zmark,x
        sta     m2
        stx     m3
        ldx     gateb,y
        sec                             ; a -> b
        sbc     m1
        bcc     :+
        cmp     zmark,x
        beq     :+
        bcs     @mark
:       lda     zmark,x                 ; b -> a
        ldx     m3
        sec
        sbc     m1
        bcc     @g
        cmp     m2
        beq     @g
        bcc     @g
@mark:  sta     zmark,x
        inc     m0
        bne     @g
@gend:  lda     m0
        bne     @again
        ldx     #0                      ; new parts only
        stx     m1
:       lda     zmark,x
        beq     :+
        lda     zheard,x
        bne     :+
        inc     m1
:       inx
        cpx     nzone
        bcc     :--
        lda     m1                      ; Z set: none
        rts
