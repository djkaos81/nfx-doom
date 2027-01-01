; turn.s: direction v_a (0 to 1,023) -> dirb, the 32 bytes that `turnto` of M21's kernel makes from its 8 KB table, calculated instead.   SPDX-License-Identifier: GPL-2.0-or-later
; Needs `sinq`: round(16384 * sin(i * pi / 512)) for i = 0 to 255, low bytes, then high bytes (512 bytes, page aligned, its bank in place), and the chip's calculator (main program only, like `figures`).
;   sx = cos * 2 / 5, sz = -sin * 2 / 5, both rounded;  dx = -64 sin - 128 sx + floor(sx / 2);  dz = -64 cos - 128 sz + floor(sz / 2)
; dirb: dx, dz (low 18 bits), dz >> 18 and dx >> 18, sx, sz (15 bits), sin, cos, sx, sz, dx >> 5, dz >> 5, all shifted left by 6, low byte first.
; Uses t0 to t7, ten more bytes of the zero page, A, X, Y.
CALC = $5F20
; Stands in a bank of its own behind the sines (tools/flag_link.py).  Zero page: t0 to t7 and s0 to s4 of the figures, which are done by then.
        .export turnn
        .import v_a, dirb
        .importzp t0, t1, t2, t3, t4, t5, t6, t7, s0
v0 = t0                         ; a 24-bit number: v0, v1, v2, and a byte below it
v1 = t1
v2 = t2
v_ = t3
qu = t4                         ; quarter of the turn, 1 more for the cosine
si = s0                         ; sine, one byte of nothing, cosine
co = si + 3
sx = s0 + 5                     ; sx and sz the same way
.segment "TURN"
sinq:   .incbin "sinq.bin"
turnn:  lda     v_a+1
        sta     qu
        ldx     #14                     ; sine
        jsr     sine
        inc     qu
        ldx     #17                     ; cosine
        jsr     sine
        ldx     #0                      ; sx from the cosine
        lda     co
        ldy     co+1
        jsr     fifth
        ldx     #3                      ; sz from the opposite of the sine
        lda     #0
        sec
        sbc     si
        pha
        lda     #0
        sbc     si+1
        tay
        pla
        jsr     fifth
        ldx     #0
        jsr     step                    ; dx
        ldx     #3
        jsr     step                    ; dz
        lda     t7                      ; dz >> 18 five bits, dx >> 18 five bits, six empty
        asl
        asl
        asl
        sta     dirb+7
        lda     t6
        lsr
        ror
        ror
        and     #$C0
        sta     dirb+6
        lda     t6
        and     #$1C
        lsr
        lsr
        ora     dirb+7
        sta     dirb+7
        lda     #0                      ; the figures leave these at 0 (whole pages)
        .repeat 5, i
        sta     s0+2*i
        .endrepeat
        rts
; place X: sine of the turn `qu`:v_a, as a number of the chip in dirb+X, plain in si+X-14 (+0, +1)
sine:   ldy     v_a
        lda     qu
        lsr
        bcc     @up                     ; the second and fourth quarter run backwards
        tya
        beq     @top
        eor     #$FF
        tay
        iny
@up:    lda     sinq,y
        sta     v0
        lda     sinq+256,y
@have:  sta     v1
        lda     qu
        and     #2
        beq     @plus
        lda     #0
        sec
        sbc     v0
        sta     v0
        lda     #0
        sbc     v1
        sta     v1
@plus:  lda     v0
        sta     si-14,x
        lda     v1
        sta     si-13,x
        jmp     out16
@top:   sta     v0                      ; 16,384
        lda     #$40
        bne     @have
; place X = 0 or 3: A, Y = number, low and high -> times 2 / 5, in sx+X, and as a number of the chip in dirb+20+X and, 15 bits, dirb+8+X
fifth:  sta     CALC
        sty     CALC+1
        lda     #<26214
        sta     CALC+2
        lda     #>26214
        sta     CALC+3
        cpy     #$80                    ; and a half: less 16,384 times -2, for numbers below 0 a little less, because 26,214 is a little less than 2 / 5
        lda     #0
        ldy     #$40
        bcc     :+
        lda     #$FF
        dey
:       sta     CALC+4
        sty     CALC+5
        lda     #<-2
        sta     CALC+6
        lda     #>-2
        sta     CALC+7
        lda     CALC+14
        sta     v0
        sta     sx,x
        lda     CALC+15
        sta     v1
        sta     sx+1,x
        txa
        pha
        clc
        adc     #20
        tax
        jsr     out16
        pla
        tax
        lda     dirb+20,x
        sta     dirb+8,x
        lda     dirb+21,x
        sta     dirb+9,x
        lda     dirb+22,x
        and     #$1F
        sta     dirb+10,x
        rts
; v1:v0 with its sign -> 18 bits shifted left by 6 in dirb+X
out16:  lda     #0
        sta     dirb,x
        lda     v1
        cmp     #$80
        ror
        ror     v0
        ror     dirb,x
        cmp     #$80
        ror
        ror     v0
        ror     dirb,x
        sta     dirb+2,x
        lda     v0
        sta     dirb+1,x
        rts
; place X = 0 (dx) or 3 (dz)
step:   lda     si,x                    ; sine or cosine times -64, less sx or sz times 128
        sta     CALC
        lda     si+1,x
        sta     CALC+1
        lda     #<-64
        sta     CALC+2
        lda     #>-64
        sta     CALC+3
        lda     sx,x
        sta     CALC+4
        lda     sx+1,x
        sta     CALC+5
        lda     #128
        sta     CALC+6
        lda     #0
        sta     CALC+7
        sta     v_
        ldy     #0                      ; and half of sx or sz
        lda     sx+1,x
        cmp     #$80
        bcc     :+
        dey
:       ror
        sta     v1
        lda     sx,x
        ror
        clc
        adc     CALC+12
        sta     v0
        lda     v1
        adc     CALC+13
        sta     v1
        tya
        adc     CALC+14
        sta     v2
        pha
        lda     v0                      ; >> 5 << 6: times two, six empty bits
        asl
        sta     dirb+26,x
        lda     v1
        rol
        sta     dirb+27,x
        pla
        rol
        sta     dirb+28,x
        lda     dirb+26,x
        and     #$C0
        sta     dirb+26,x
        lda     v2                      ; low 18 bits << 6
        lsr
        ror     v1
        ror     v0
        ror     v_
        lsr
        ror     v1
        ror     v0
        ror     v_
        cpx     #1                      ; bits 18 to 22, for the end
        bcs     :+
        sta     t6
        bcc     :++
:       sta     t7
:       lda     v_
        sta     dirb,x
        lda     v0
        sta     dirb+1,x
        lda     v1
        sta     dirb+2,x
        rts
