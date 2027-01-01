; SPDX-License-Identifier: GPL-2.0-or-later
; ray.s: a ray through the squares (included by q.s).  Used for: does a monster see the player, where does a shot end, what does the hand reach.  GPL-2.0-or-later
; in: rmode, ax ay bx by (half units), z0, lo, hi (heights of the target against z0, signed; for a shot both the same)
; out: carry clear: nothing in the way.  Carry set: stopped; hitd = way along the long axis, hitl = rule of the line (sight: only the carry counts)
.macro  ABSDIF p, q, res, sg            ; res = |q - p|, sg = 0 when q >= p
        .local  neg, done
        lda     q
        sec
        sbc     p
        sta     res
        lda     q+1
        sbc     p+1
        bcc     neg
        sta     res+1
        lda     #0
        beq     done
neg:    lda     p
        sec
        sbc     q
        sta     res
        lda     p+1
        sbc     q+1
        sta     res+1
        lda     #$FF
done:   sta     sg
.endmacro
ray:    lda     #0
        sta     unk
        lda     #$FF
        sta     hitd+1
        lda     #0
        sta     hitl
        sta     dc
        sta     dc+1
        sta     last
        lda     lo
        sta     aim
        lda     #128
        sta     vfr
        ABSDIF  ax, bx, s0, sgp
        ABSDIF  ay, by, s1, sgv
        lda     s0+1
        cmp     s1+1
        bne     :+
        lda     s0
        cmp     s1
:       bcs     @xm
        lda     sgp                     ; y is longer: exchange
        ldx     sgv
        sta     sgv
        stx     sgp
        lda     s0
        ldx     s1
        sta     s1
        stx     s0
        lda     s0+1
        ldx     s1+1
        sta     s1+1
        stx     s0+1
        lda     #$FF
        .byte   $2C
@xm:    lda     #0
        sta     ymaj
        ldx     #0                      ; both ways below 256, the long one 128..255 where it can be
        lda     s0+1
        beq     @k0
@k:     lsr     s0+1
        ror     s0
        lsr     s1+1
        ror     s1
        inx
        lda     s0+1
        bne     @k
@k0:    stx     kk
        lda     s0
        beq     @same                   ; start = end
        sta     dt8
        lda     s1                      ; slope = short / long
        ldx     s0
        jsr     div8
        sta     slope
        lda     ymaj
        bmi     @ym
        jmp     rayx
@ym:    jmp     rayy
@same:  clc
        rts
; A * 256 / X, 255 at most, A <= X.  uses w0, A, Y
.if CALC
div8:   stx     w0                      ; A * (65,536 / X), 1 of 256 too much at most
        cmp     w0
        bcs     @full
        sta     $5F20
        lda     #0
        sta     $5F21
        sta     $5F24                   ; (nothing taken off)
        sta     $5F25
        lda     rcl,x
        sta     $5F22
        lda     rch,x
        sta     $5F23
        lda     $5F2D
        rts
@full:  lda     #255
        rts
; 65,536 / X rounded up; 0 and 1 are never asked for, 2 as high as a signed number goes
rcl:    .byte   0, 0, $FF
        .repeat 253, i
        .byte   <(65535 / (i + 3) + 1)
        .endrepeat
rch:    .byte   0, 0, $7F
        .repeat 253, i
        .byte   >(65535 / (i + 3) + 1)
        .endrepeat
.else
div8:   stx     w0
        cmp     w0
        bcs     @full
        ldx     #8
@b:     asl
        bcs     @s
        cmp     w0
        bcc     @n
        sbc     w0
@n:     rol     w1
        dex
        bne     @b
        lda     w1
        rts
@s:     sbc     w0
        sec
        bcs     @n
@full:  lda     #255
        rts
.endif

.macro  RAY aa, bb, ea, eb, a0, a1, b0, b1, ca, cb      ; long axis first
        .local  column, whole, inrow, split, on, up, lastc, dn, vup, full, part, spl2
        lda     aa
        sta     a0
        lda     aa+1
        sta     ca
        lda     bb
        sta     b0
        lda     bb+1
        sta     cb
        lda     ea+1
        sta     endc
column: lda     ca
        cmp     endc
        jeq     lastc
        lda     sgp                     ; to the border of the square
        eor     #$FF
        sta     a1
        sec
        sbc     a0
        bcs     :+
        eor     #$FF
        adc     #1
:       sta     du                      ; one less than the way
        cmp     #255
        beq     full
        MUL     slope, du, s0
        lda     s0                      ; one more
        clc
        adc     slope
        sta     s0
        bcc     part
        inc     s0+1
        jmp     part
full:   lda     slope
        sta     s0+1
        lda     #0
        sta     s0
part:   lda     sgv
        bmi     vup
        clc
        lda     vfr
        adc     s0
        sta     vfr
        lda     b0
        adc     s0+1
        sta     vv
        lda     cb
        adc     #0
        jmp     on
vup:    sec
        lda     vfr
        sbc     s0
        sta     vfr
        lda     b0
        sbc     s0+1
        sta     vv
        lda     cb
        sbc     #0
        jmp     on
lastc:  inc     last
        lda     ea
        sta     a1
        sec
        sbc     a0
        bcs     :+
        eor     #$FF
        adc     #1
:       sta     du
        lda     eb
        sta     vv
        lda     eb+1
on:     sta     bn
        cmp     cb
        jeq     inrow
        ; the ray leaves the row inside this column: first part up to the border
        lda     a1
        pha
        lda     sgv
        eor     #$FF
        sta     b1
        sec
        sbc     b0
        bcs     :+
        eor     #$FF
        adc     #1
:       sta     t4                      ; way to the border of the row
        lda     vv
        sec
        sbc     b0
        ldx     sgv
        beq     :+
        eor     #$FF
        clc
        adc     #1
:       tax                             ; way across altogether
        lda     t4
        stx     w0
        cmp     w0
        bcs     spl2
        jsr     div8
        sta     t4
        MUL     t4, du, s0
        lda     s0+1
        jmp     split
spl2:   lda     du
split:  sta     hd                      ; part of du
        ldx     sgp
        bmi     dn
        clc
        adc     a0
        jmp     up
dn:     eor     #$FF
        sec
        adc     a0
up:     sta     a1
        jsr     square
        bcc     :+
        pla
        sec
        rts
:       lda     a1
        sta     a0
        lda     b1
        eor     #$FF
        sta     b0
        lda     bn
        sta     cb
        lda     hd
        clc
        adc     dc
        sta     dc
        bcc     :+
        inc     dc+1
:       lda     du
        sec
        sbc     hd
        sta     du
        pla
        sta     a1
inrow:  lda     vv
        sta     b1
        jsr     square
        bcs     whole
        lda     last
        bne     whole
        lda     du                      ; next column
        sec
        adc     dc
        sta     dc
        bcc     :+
        inc     dc+1
:       lda     vv
        sta     b0
        lda     sgp
        sta     a0
        beq     :+
        dec     ca
        jmp     column
:       inc     ca
        jmp     column
whole:  rts
.endmacro
rayx:   RAY     ax, ay, bx, by, ex0, ex1, ey0, ey1, ccx, ccy
rayy:   RAY     ay, ax, by, bx, ey0, ey1, ex0, ex1, ccy, ccx

.macro  PIECE i
        .local  up, done
        lda     ex0+i
        lsr
        adc     #32
        sta     lu0+i*2
        lda     ex1+i
        lsr
        adc     #32
        sta     lu1+i*2
        cmp     lu0+i*2
        bcs     up
        sta     umin+i*2
        lda     lu0+i*2
        sta     umax+i*2
        bne     done
up:     sta     umax+i*2
        lda     lu0+i*2
        sta     umin+i*2
done:
.endmacro
; the lines of one square against ex0, ey0 - ex1, ey1.  Here in whole units, 32 .. 160: half units count upwards, so 255, the border, is 160 = 32 of the next square
square: ldx     ccx
        ldy     ccy
        jsr     sq_opt
        bcc     :+
        lda     #$FF                    ; not known yet: as if something stood there (unk says so)
        sta     hitd+1
        lda     #0
        sta     hitl
        rts
:       PIECE   0
        PIECE   1
        HEAD
        ldy     #0
        beq     rlook
rmore:  tya                             ; list goes on: new base
        sec
        adc     cp
        sta     cp
        bcc     :+
        inc     cp+1
:       ldy     #0
        beq     rlook
rend:   WIN     #GRAM
        ldx     hitd+1                  ; shot and hand: was the nearest one here?
        inx
        beq     :+
        sec
        rts
:       clc
        rts
snext:  ldy     rec                     ; over the record
        lda     (cp),y
        tax
rnext:  lda     rec
        clc
        adc     reclen,x
        tay
rlook:  lda     (cp),y
        beq     rend
        cmp     #$FF
        beq     rmore
        sty     rec
        tax
        cmp     #BLOCKT                 ; bodies and pillars stop no ray
        bcs     rnext
        iny
        lda     umax                    ; boxes apart?
        cmp     (cp),y
        bcc     rnext
        iny
        lda     (cp),y
        cmp     umin
        bcc     rnext
        iny
        lda     vmax
        cmp     (cp),y
        bcc     rnext
        iny
        lda     (cp),y
        cmp     vmin
        bcc     rnext
        sta     lt
        lda     tshape,x
        jne     sdia
        dey
        lda     (cp),y
        cmp     lt
        bne     sver
        sta     lc                      ; level: y stands still
        dey
        lda     (cp),y
        sta     lt
        dey
        lda     (cp),y
        sta     lf
        jmp     shor
.macro  UPRIGHT p0, p1, q0, q1          ; line at lc, from lf to lt
        .local  in, half, no, yes, below, calc
        lda     p0
        cmp     lc
        lda     p1
        bcs     half
        cmp     lc                      ; p0 below: p1 must be at or above
        bcs     in
no:     jmp     snext
half:   cmp     lc
        bcs     no
in:     lda     q0
        cmp     lf
        bcc     below
        lda     q1
        cmp     lf
        bcc     calc
        lda     lt                      ; both at or above `from`
        cmp     q0
        bcc     :+
        cmp     q1
        bcc     calc
        jmp     yes
:       cmp     q1
        bcc     no
        bcs     calc
below:  lda     q1
        cmp     lf
        bcc     no
calc:   ; it passes an end of the line: where exactly?
        lda     lc
        sec
        sbc     p0
        jsr     absa
        sta     t0
        lda     p1
        sec
        sbc     p0
        jsr     absa
        tax
        lda     t0
        jsr     div8
        sta     frac
        lda     q1
        sec
        sbc     q0
        php
        jsr     absa
        sta     t0
        MUL     frac, t0, s0
        plp
        lda     q0
        bcc     :+
        clc
        adc     s0+1
        jmp     :++
:       sec
        sbc     s0+1
:       cmp     lf
        jcc     no
        sta     t0
        lda     lt
        cmp     t0
        jcc     no
yes:
.endmacro
absa:   bcs     :+
        eor     #$FF
        clc
        adc     #1
        clc
:       rts
sver:   sta     lf                      ; upright: x stands still
        dey
        lda     (cp),y
        sta     lc
        UPRIGHT lu0, lu1, lv0, lv1
        ldx     #ex0
        lda     ymaj
        jpl     along
        ldx     #lu0
        jmp     across
shor:   UPRIGHT lv0, lv1, lu0, lu1
        ldx     #lv0
        lda     ymaj
        jpl     across
        ldx     #ey0
; the line stands across the long axis; X = where the ray begins on it, half units
along:  jsr     solid                   ; a wall stops sight at once
        beq     blocked
        lda     lc                      ; its place in half units, 0 .. 256
        sec
        sbc     #32
        asl
        sta     t0
        lda     #0
        rol
        sta     t1
        lda     sgp
        bmi     @dn
        lda     t0
        sec
        sbc     0,x
        sta     t0
        lda     t1
        sbc     #0
        jmp     :+
@dn:    lda     0,x
        sec
        sbc     t0
        sta     t0
        lda     #0
        sbc     t1
:       tax
        clc                             ; s1 = whole way up to the line
        lda     t0
        adc     dc
        sta     s1
        txa
        adc     dc+1
        sta     s1+1
        jmp     sjudge
blocked:
        WIN     #GRAM
        sec
        rts
; Z set: sight, and a wall.  keeps X
solid:  ldy     rec
        lda     (cp),y
        tay
        lda     tclass,y                ; 0, 1 walls
        lsr
        ora     rmode
        rts
; it runs along the long axis; X = where the ray begins across it: the way needs a division
across: jsr     solid
        beq     blocked
        lda     lc
        sec
        sbc     0,x
        jsr     absa
        sta     t0
        lda     1,x
        sec
        sbc     0,x
        jsr     absa
        tax
        lda     t0
        jsr     div8
        sta     frac
acr2:   jsr     majlen
        sta     t1
        MUL     frac, t1, s0
        clc                             ; s1 = whole way up to the line
        lda     s0+1
        adc     dc
        sta     s1
        lda     dc+1
        adc     #0
        sta     s1+1
        jmp     sjudge
majlen: lda     ymaj                    ; length of this piece along the long axis
        bmi     :+
        lda     ex1
        sec
        sbc     ex0
        jmp     absa
:       lda     ey1
        sec
        sbc     ey0
        jmp     absa

; slanted: a, b, c lo, c hi behind the box
sdia:   iny
        sty     t5
        lda     kindm,x
        sta     t4                      ; mirror
        lda     lv0
        sta     pv
        lda     lu0
        eor     t4
        jsr     strip1
        lda     #0
        rol
        sta     t0
        lda     s0
        sta     pp
        lda     s0+1
        sta     pp+1
        lda     lu1                     ; the other end: the numbers of the line are still in the calculator
        eor     t4
        sta     CA                      ; (a number counts from its high byte on)
        lda     #0
        sta     CA+1
        sec
        sbc     lv1                     ; (32 .. 160: the high byte is $FF)
        sta     CD
        lda     #$FF
        sta     CD+1
        ldy     t5
        iny
        iny
        sec
        lda     CR
        sbc     (cp),y
        sta     s0
        iny
        lda     CR+1
        sbc     (cp),y
        sta     s0+1
        lda     #0
        rol
        tax
        eor     t0
        beq     @no2                    ; both ends on the same side
        txa                             ; make both positive: s0 is the negative one, or pp
        bne     :+
        ldx     #<s0
        .byte   $2C
:       ldx     #<pp
        jsr     negate
        clc                             ; pp / (pp + s0)
        lda     pp
        adc     s0
        sta     pq
        lda     pp+1
        adc     s0+1
        sta     pq+1
        bcc     :+
        ror     pq+1                    ; (17 bits)
        ror     pq
        lsr     pp+1
        ror     pp
:       lda     pq+1
        beq     :+
        lsr     pq+1
        ror     pq
        lsr     pp+1
        ror     pp
        jmp     :-
:       lda     pp
        ldx     pq
        jsr     div8
        sta     frac
        ; the point where it crosses must lie in the box of the line, one unit more allowed
        lda     lu0
        ldx     lu1
        jsr     between
        ldy     rec
        iny
        jsr     inbox
        bcs     @no2
        lda     lv0
        ldx     lv1
        jsr     between
        ldy     rec
        iny
        iny
        iny
        jsr     inbox
        bcs     @no2
        jsr     solid
        bne     :+
        jmp     blocked
:       jmp     acr2
@no2:   jmp     snext
negate: sec
        lda     #0
        sbc     0,x
        sta     0,x
        lda     #0
        sbc     1,x
        sta     1,x
        rts
between:                                ; A + (X - A) * frac
        sta     t0
        stx     t1
        txa
        sec
        sbc     t0
        php
        jsr     absa
        sta     t2
        MUL     frac, t2, s0
        plp
        lda     t0
        bcc     :+
        clc
        adc     s0+1
        rts
:       sec
        sbc     s0+1
        rts
inbox:  sta     t0                      ; one unit more on both sides are allowed
        clc
        adc     #1
        bcs     :+
        cmp     (cp),y
        bcs     :+
        sec
        rts
:       iny
        lda     (cp),y
        adc     #0                      ; (carry set: one more)
        bcs     :+
        cmp     t0
        bcs     :+
        sec
        rts
:       clc
        rts

; a line crosses the ray at the way s1
sjudge: ldy     rec
        lda     (cp),y
        tax
        tya
        clc
        adc     tpay,x
        tay
        lda     tclass,x
        beq     @plain
        cmp     #2
        beq     @open
        bcs     @moving
        lda     (cp),y                  ; a wall with a rule
@plain: jmp     sstop
@open:  bit     rmode
        bmi     @hand
        lda     (cp),y
        sta     t0
        iny
        lda     (cp),y
        sta     t1
        lda     #0
        jmp     window
@hand:  jmp     snext                   ; an opening that never moves lets the hand through (closed ones are walls to the compiler)
@moving:
        jsr     dynpair
        iny
        lda     (cp),y
        bit     rmode
        bpl     window
        cmp     #0                      ; the hand: a line with a rule, or shut
        bne     sstop
        lda     t0
        cmp     t1
        bcc     @hand
        lda     #0
        ; fall into
tpay    = tpay0
; stopped at s1 by rule A: the nearest one counts
sstop:  tax
        lda     rmode
        beq     blockd
        lda     s1
        cmp     hitd
        lda     s1+1
        sbc     hitd+1
        bcs     :+
        lda     s1
        sta     hitd
        lda     s1+1
        sta     hitd+1
        stx     hitl
:       jmp     snext
blockd: jmp     blocked
; opening t0 .. t1 against what is still in sight: A = rule
window: sta     rrule
        lda     t0
        cmp     t1
        bcs     @shut
        sbc     z0                      ; (carry clear: one less; put right below)
        clc
        adc     #1
        jsr     clamp0
        tax
        sta     t2                      ; floor against the eye
        bmi     @neg
        beq     @neg
        bpl     @lo
@neg:   sec                             ; not above the eye and not above `lo`: no matter
        sbc     lo
        bvc     :+
        eor     #$80
:       bmi     @top
        beq     @top
@lo:    lda     t1
        pha
        lda     t2
        jsr     spread                  ; as high at the target
        sta     t2
        sec
        sbc     lo
        bvc     :+
        eor     #$80
:       bmi     :+
        lda     t2
        sta     lo
:       pla
        sta     t1
@top:   lda     t1
        sec
        sbc     z0
        jsr     clamp1
        sta     t2
        tax
        bmi     @hi
        sec
        sbc     hi
        bvc     :+
        eor     #$80
:       bpl     @end
@hi:    lda     t2
        jsr     spread
        sta     t2
        sec
        sbc     hi
        bvc     :+
        eor     #$80
:       bpl     :+
        lda     t2
        sta     hi
:
@end:   lda     hi
        sec
        sbc     lo
        bvc     :+
        eor     #$80
:       bmi     @shut
        jmp     snext
@shut:  lda     aim                     ; a shot stays as it was aimed
        ldx     rmode
        beq     :+
        sta     lo
        sta     hi
:       lda     rrule
        jmp     sstop
; difference of two heights to a signed byte.  clamp0: from A = t0 - z0 (low byte), clamp1: A = t1 - z0
clamp0: ldx     t0
        jmp     :+
clamp1: ldx     t1
:       cpx     z0
        bcs     :+                      ; negative
        cmp     #$80
        bcs     :++
        lda     #$81
        rts
:       cmp     #$80
        bcc     :+
        lda     #$7F
:       rts
; A (signed) * whole way / way up to the line, at most +-127
spread: ldx     #0
        cmp     #$80
        bcc     :+
        eor     #$FF
        clc
        adc     #1
        ldx     #$FF
:       stx     t5
        sta     t4
        lda     s1                      ; the way up to the line, shifted like the whole
        sta     w0
        lda     s1+1
        ldx     kk
        beq     :++
:       lsr
        ror     w0
        dex
        bne     :-
:       lda     w0
        bne     :+
        lda     #1
:       sta     t1
        MUL     t4, dt8, s0
        lda     s0+1                    ; s0 / t1
        ldx     t1
        cmp     t1
        bcs     @big
        cpx     #3                      ; by the calculator: * 65,536 / t1
        bcc     @slow
        sta     CA+1
        lda     s0
        sta     CA
        lda     rcl,x
        sta     CB
        lda     rch,x
        sta     CB+1
        lda     #0
        sta     CC
        sta     CC+1
        lda     CR+2
        bpl     @s
        bmi     @big
@slow:  ldx     #8
:       asl     s0
        rol
        bcs     :+
        cmp     t1
        bcc     :++
:       sbc     t1
        inc     s0
:       dex
        bne     :---
        lda     s0
        bpl     :+
@big:   lda     #127
@s:
:       ldx     t5
        bpl     :+
        eor     #$FF
        clc
        adc     #1
:       rts
