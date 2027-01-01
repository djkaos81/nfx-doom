; math.inc: products and logarithms.  SPDX-License-Identifier: GPL-2.0-or-later
; vh:vl without sign times the byte of the pointers, divided by 256 -> Y (high), t0 (low)
.macro  PRODUCT q1, q2, q3, q4
        ldy     vl
        lda     (q1),y
        sec
        sbc     (q3),y                   ; only its carry counts
        lda     (q2),y
        sbc     (q4),y
        sta     t0
        ldy     vh
        lda     (q1),y
        sec
        sbc     (q3),y
        tax
        lda     (q2),y
        sbc     (q4),y
        tay
        txa
        clc
        adc     t0
        sta     t0
        bcc     :+
        iny
:
.endmacro
.macro  ABS16   lo_, hi_, sign          ; lo_ and hi_ without sign, sign = 0 or $FF
        .local  @p
        ldy     #0
        lda     hi_
        bpl     @p
        dey
        lda     #0
        sec
        sbc     lo_
        sta     lo_
        lda     #0
        sbc     hi_
        sta     hi_
@p:     sty     sign
.endmacro
; plus or minus Y:t0 into lo_, hi_; the sign is the flag N
.macro  ADDP    lo_, hi_
        .local  @m, @e
        bmi     @m
        lda     lo_
        clc
        adc     t0
        sta     lo_
        tya
        adc     hi_
        sta     hi_
        jmp     @e
@m:     sty     t1
        lda     lo_
        sec
        sbc     t0
        sta     lo_
        lda     hi_
        sbc     t1
        sta     hi_
@e:
.endmacro
