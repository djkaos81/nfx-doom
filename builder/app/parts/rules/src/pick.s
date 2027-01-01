; SPDX-License-Identifier: GPL-2.0-or-later
; pick.s: which of the things that stand still belong into the list of things to draw: the nearest that may be in the picture until the next time (scene.s, statics).  Beside the questions (q.s).  GPL-2.0-or-later
; The borders are asked in turns: the one that kept a thing is not set again for the next.
; in: edge = borders of the picture, for the calculator.  out: marks: places of the list whose things stay, adds, nadd: things that are new
.export choose, report
pfar    = srow2                         ; dead ones far away: come last (free here, like tbuf)
where   = srow2                         ; place of the thing with these 6 low bits in the list; once pfar has been read
P0      = t0                            ; place of the player, bytes 1 and 2: x, y
P1      = t1
P2      = t2
P3      = t3
.macro  BORDER  e
        lda     edge+e
        sta     CB+1
        lda     edge+e+1
        sta     CD+1
.endmacro
; thing X before the border that is set?  High bytes only: steps of 32 units, the low bytes of A and C are half a step: not more than 22 units
; of error.  room = $FF: up to 64 units beside it count as in it, $FE: 128.  50 cycles
.macro  BEFORE  out, room
        lda     txl,x
        cmp     P0
        lda     txh,x
        eor     #$80
        sbc     P1
        bvs     out
        sta     CA+1
        lda     tyl,x
        cmp     P2
        lda     tyh,x
        eor     #$80
        sbc     P3
        bvs     out
        sta     CC+1
        lda     CR+3
        bpl     :+
        cmp     #room
        bcc     out
:
.endmacro
; the same thing before the other border?
.macro  INSIDE  out, room
        lda     CR+3
        bpl     :+
        cmp     #room
        bcc     out
:
.endmacro
; what lies from place Y of visl on, border e is set, f is the other: a thing that is beside e leaves e set, one that passes leaves f
.macro  FROM    e, f, me, other, full, end
        .local  no, wt, ok
me:     cpy     nvis
        jcs     end
        ldx     visl,y
        iny
        BEFORE  no, $FE
        BORDER  f
        INSIDE  ok, $FE
        lda     tkind,x                 ; taken meanwhile
        beq     ok
        txa
        bmi     wt
        lda     mflag,x                 ; woken meanwhile
        and     #F_AWAKE
        bne     ok
wt:     txa
        ldx     s0
        sta     cand,x
        inx
        stx     s0
        cpx     #NS
        jcs     full
ok:     jmp     other
no:     jmp     me
.endmacro
choose: lda     px+1
        sta     P0
        lda     px+2                    ; (top bit turned over, here and in BEFORE: V is then set by more than 4,096 units, not by the middle line of the map)
        eor     #$80
        sta     P1
        lda     py+1
        sta     P2
        lda     py+2
        eor     #$80
        sta     P3
        lda     #0
        sta     sall
        sta     s0                      ; how many in cand
        sta     s1                      ; dead ones in areas in sight, in pfar: those that fell last first
        sta     s1+1                    ; and later in pfar: those of them that are far away
        ldy     nloose
        beq     @cd
@c:     dey
        bmi     @cd
        ldx     loose,y
        lda     mflag,x
        and     #F_LIVE | F_AWAKE
        bne     @c
        lda     tkind,x                 ; a barrel that has burst: nothing is left of it
        cmp     #7
        beq     @c
        sty     m1
        ldy     tsec,x
        lda     secvis,y
        beq     @cn
        ldy     s1
        cpy     #64
        bcs     @cd
        txa
        sta     pfar,y
        inc     s1
@cn:    ldy     m1
        bpl     @c
@cd:    lda     nvis                    ; room for all that can be seen from here?  Then nobody need ask again when the player turns
        clc
        adc     s1
        bcs     @many
        cmp     #NS + 1
        jcc     @every
@many:  BORDER  0
        ldy     #0
        sty     m1
@e:     ldy     m1
        cpy     s1
        jcs     @lying
        inc     m1
        ldx     pfar,y
        BEFORE  @e, $FE
        BORDER  2
        INSIDE  @c0, $FE
        BORDER  0
        lda     txh,x                   ; roughly how far, 32 units
        sec
        sbc     px+2
        bcs     :+
        eor     #$FF
:       sta     m0
        lda     tyh,x
        sec
        sbc     py+2
        bcs     :+
        eor     #$FF
:       clc
        adc     m0
        cmp     #2*NEARB
        bcs     @cf
        ldy     s0
        cpy     #NS
        jcs     @e
        inc     s0
        txa
        sta     cand,y
        jmp     @e
@c0:    BORDER  0
        jmp     @e
@cf:    ldy     s1+1                    ; (never past what is read)
        cpy     #NS
        jcs     @e
        inc     s1+1
        txa
        sta     pfar,y
        jmp     @e
@every: inc     sall
        ldx     #0
        ldy     s1
        beq     @el
@ed:    lda     pfar-1,y
        sta     cand,x
        inx
        dey
        bne     @ed
@el:    stx     s0
        ldx     #0
        beq     @en
@ev:    lda     visl,x
        inx
        tay
        lda     tkind,y                 ; taken meanwhile
        beq     @en
        tya
        bmi     @et
        lda     mflag,y                 ; woken meanwhile
        and     #F_AWAKE
        bne     @en
        tya
@et:    ldy     s0
        sta     cand,y
        inc     s0
@en:    cpx     nvis
        bcc     @ev
        jmp     pk_wr
@lying: ldy     #0                      ; the others, near ones first (near.s)
        FROM    0, 2, pk_a, pk_b, pk_wr, pk_far
        FROM    2, 0, pk_b, pk_a, pk_wr, pk_far
pk_far: ldy     #0                      ; the dead that are far away
        ldx     s0
@x:     cpy     s1+1
        bcs     pk_wr
        cpx     #NS
        bcs     pk_wr
        lda     pfar,y
        sta     cand,x
        iny
        inx
        stx     s0
        bne     @x
pk_wr:    lda     #0                      ; which of them are in the list?
        sta     nadd
        .repeat NS, I
        sta     marks+I
        .endrepeat
        ldx     s0
        bne     :+
        rts
:       lda     #0
        sta     m1                      ; not 0: two in the list have the same low bits
        lda     #$FF
        .repeat 64, I
        sta     where+I
        .endrepeat
        ldy     nstat                   ; where is thing A?
        beq     @i
        dey
@h:     lda     sid,y
        and     #63
        tax
        lda     where,x
        bmi     :+
        inc     m1
:       tya
        sta     where,x
        dey
        bpl     @h
        ldx     s0
@i:     lda     cand-1,x
        sta     m0
        and     #63
        tay
        lda     where,y
        tay
        lda     m0
        cpy     nstat
        bcs     @no
        cmp     sid,y
        beq     @has
@no:    ldy     m1                      ; two with the same low bits, or it is new
        beq     @add
        ldy     nstat
@j:     dey
        bmi     @add
        cmp     sid,y
        bne     @j
@has:   lda     #1
        sta     marks,y
        bne     @n
@add:   ldy     nadd
        sta     adds,y
        inc     nadd
@n:     dex
        bne     @i
        rts
; what the drawing found out: which of its figures were hidden altogether
report: ldy     repn
        beq     @r
        lda     #0
        sta     repn
@l:     sty     m1
        lda     repwho-1,y
        sta     m2
        and     #$7F
        tax
        lda     repdot-1,y              ; carry clear: no dot
        cmp     #1
        WIN     #LIVB
        lda     #0
        bcs     :++
        lda     hcnt,x
        cmp     #OUT
        bcs     :+
        adc     #1
        bne     :++
:       lda     #OUT
:       sta     hcnt,x
        tax
        WIN     #GRAM
        lda     m2
        ldy     nstat
        beq     @mv
@s:     cmp     sid-1,y
        beq     @st
        dey
        bne     @s
@mv:    tay
        bmi     @n                      ; dropped things: always shown
        cpy     #NOBODY
        beq     @n
        lda     mflag,y
        and     #<~F_HID
        cpx     #OUT
        bcc     :+
        ora     #F_HID
:       sta     mflag,y
@n:     ldy     m1
        dey
        bne     @l
@r:     rts
@st:    lda     t_flag-1,y
        and     #<~HID
        cpx     #OUT
        bcc     :+
        ora     #HID
:       sta     t_flag-1,y
        jmp     @n
