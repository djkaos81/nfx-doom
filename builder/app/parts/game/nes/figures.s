; figures.s: things near the eye, nearest first, placed with the chip's calculator and written straight into its twelve records; weapon and status bar.  SPDX-License-Identifier: GPL-2.0-or-later
; Sixteen-bit factors of the calculator: A at CALC, B at + 2, C at + 4, D at + 6, low byte first; A * B - C * D at + 12 to + 15.
; Places on the screen are kept times 64 all the way: the high byte is then a number of four dots or lines, as the chip's words want it.
FA      = CALC
FB      = CALC + 2
FC      = CALC + 4
FD      = CALC + 6
PR      = CALC + 12
RECORDS = 12
CLASSES = 7             ; tables over the distance: 7 parts of 256 places, one for every doubling from 32 units on (wad2nes/rom.py, reach)

; sine of the direction t1:t0 (1,024 a turn) times 32,767 -> A (low), X (high)
sin:    ldy     t0
        lda     t1
        lsr
        bcc     @look
        tya                             ; second and fourth quarter backwards
        eor     #$FF
        tay
        iny
        bne     @look
        lda     #$FF                    ; exactly 1
        ldx     #$7F
        bne     @sign
@look:  ldx     sinehi,y
        lda     sinelo,y
@sign:  tay
        lda     t1
        and     #2
        beq     @plus
        tya
        eor     #$FF
        clc
        adc     #1
        tay
        txa
        eor     #$FF
        adc     #0
        tax
@plus:  tya
        rts

figures:lda     PICSB
        jsr     setbank
        lda     #0
        sta     nnear
        sta     used
        sta     R_TAB
        sta     R_IXH
.ifdef SEEN
        lda     whb
        eor     #12
        sta     whb
        lda     #$FF                    ; the weapon is not reported
        sta     whoid
.endif
        lda     pa
        sta     t0
        lda     pa+1
        sta     t1
        jsr     sin
        sta     FD                      ; D = sine, B = cosine as long as things are turned
        stx     FD+1
        lda     pa
        sta     t0
        lda     pa+1
        clc
        adc     #1
        and     #3
        sta     t1
        jsr     sin
        sta     FB
        stx     FB+1
        ldx     v_n
        beq     @turned
        dex
@one:   ldy     t_pic,x                 ; without a picture: the rules found it out of sight, or it is not among the nearest
        iny
        beq     :+
        jsr     sight
:       dex
        bpl     @one
@turned:lda     #0                      ; from here on only A * B
        sta     FC
        sta     FC+1
        lda     #RECORDS - 1
        sta     rec
.ifdef NINE
        lda     mlt
        beq     :+
        jsr     shellb
        jsr     $8015                   ; the melt's two in front of everything
        lda     PICSB
        jsr     setbank
:
.endif
        jsr     weapon
        ldy     nnear                   ; by distance alone, the records' order says what covers what
        dey
        beq     @sorted
        bmi     @sorted
        ldy     #1
@next:  ldx     near,y
        lda     near-1,y
        sty     t0
        tay
        lda     tdl,x                   ; mostly it lies farther than the one before it already
        cmp     tdl,y
        lda     tdh,x
        sbc     tdh,y
        ldy     t0
        bcs     @stay
        stx     t1
        lda     tdl,x
        sta     t2
        lda     tdh,x
        sta     t3
        bcc     @move
@back:  ldx     near-1,y
        lda     t2
        cmp     tdl,x
        lda     t3
        sbc     tdh,x
        bcs     @put
@move:  lda     near-1,y
        sta     near,y
        dey
        bne     @back
@put:   lda     t1
        sta     near,y
        ldy     t0
@stay:  iny
        cpy     nnear
        bcc     @next
@sorted:lda     #0
        sta     nth
@draw:  ldx     nth
        cpx     nnear
        beq     @done
        lda     rec
        bmi     @done
        lda     near,x
        cpx     #10                     ; what lies behind ten others is drawn if it lives, or if there is time
        tax
        bcc     :+
        ldy     nmis
        cpy     lastn
        beq     :+
        lda     t_flag,x
        and     #2
        bne     @skip
:       jsr     project
@skip:  inc     nth
        bne     @draw
@done:  ldx     rec                     ; records that were used in one of the last two pictures and are not now
        inx
        ldy     left1
        cpy     left2
        bcc     :+
        ldy     left2
:       lda     left1
        sta     left2
        stx     left1
        sty     t0
        dex
        bmi     @r
        cpx     t0
        bcs     empty
@r:     rts
; records Y to X without lines: the first is 255, the last 0
empty:  stx     t0
:       tya
        asl
        asl
        ora     #2
        sta     R_IX
        lda     #0
        sta     R_D
        lda     #$C0
        sta     R_D
        lda     #$3F
        sta     R_DW
        cpy     t0
        iny
        bcc     :-
        rts

far:    rts
; thing X: how far ahead and to the side; what can be seen goes into the sorted list.  Keeps X
sight:  lda     t_yl,x
        sec
        sbc     by_
        tay
        lda     t_yh,x
        sbc     by_+1
        sta     t1
        clc
        adc     #$40                    ; 2,048 units
        bmi     far
        tya
        asl
        sta     t0
        sta     FA                      ; A = dy, C = dx in 1/16 unit
        rol     t1
        lda     t1
        sta     FA+1
        lda     t_xl,x
        sec
        sbc     bx_
        tay
        lda     t_xh,x
        sbc     bx_+1
        sta     t3
        clc
        adc     #$40
        bmi     far
        tya
        asl
        sta     t2
        sta     FC
        rol     t3
        lda     t3
        sta     FC+1
        ldy     PR+3                    ; ahead = dy * cos - dx * sin, in 1/8 unit
        cpy     #$40                    ; behind the eye or too far
        bcs     far
        lda     PR+2
        sta     tdl,x
        sty     t4
        cpy     #0
        bne     :+
        cmp     #96                     ; nearer than 12 units
        bcc     far
:       lda     t2                      ; to the right = dx * cos - (-dy) * sin
        sta     FA
        lda     t3
        sta     FA+1
        lda     #0
        sec
        sbc     t0
        sta     FC
        lda     #0
        sbc     t1
        sta     FC+1
        lda     PR+3
        sta     tsh,x
        bpl     :+
        eor     #$FF
:       cmp     reach,y                 ; outside the picture
        jcs     far
        lda     PR+2
        sta     tsl,x
        tya
        sta     tdh,x
        lda     tdl,x                   ; key: the distance in 8 units.  Items, decorations and bodies count as half as far again, what was hidden when it was drawn last as 512 units farther (t_flag bits 1 and 2)
        asl
        rol     t4
        asl
        rol     t4
        lda     t_flag,x
        and     #6
        beq     @plain
        lsr
        lsr
        tay
        lda     t4
        bcc     :+
        lsr
        adc     t4
        bcs     @most
        adc     #FARTHER                ; and 512 units: what lives comes first
        bcs     @most
:       dey
        bne     @key
        adc     #64                     ; (carry clear)
        bcc     @key
@most:  lda     #$FF
        bne     @key
@plain: lda     t4
@key:   ldy     nnear                   ; into its place in the list, the farthest falls out
        cpy     #MOST
        bcc     @room
        dey
        cmp     key,y
        bcs     @no
        sta     t0
        bcc     @in
@room:  inc     nnear
        sta     t0
        bcc     @in
@l:     lda     key-1,y                 ; Y = the free place
        cmp     t0
        bcc     @put
        sta     key,y
        lda     near-1,y
        sta     near,y
        dey
@in:    cpy     #0
        bne     @l
@put:   lda     t0
        sta     key,y
        txa
        sta     near,y
@no:    rts

.macro  ROUND   to, middle, out              ; the product over 256 as a place * 64 on the screen; branches out if it does not fit into 16 bits
        lda     PR+2
        asl
        lda     PR+3
        adc     #0
        jne     out
        lda     PR+1
        clc
        adc     #<(middle * 64 + 32)
        sta     to
        lda     PR+2
        adc     #>(middle * 64 + 32)
        sta     to+1
        jvs     out
.endmacro
; thing X into the chip's records
project:stx     cur
        ldy     t_pic,x
        cpy     #$FF                    ; no picture
        bne     :+
        rts
:
.ifdef NINE                             ; pshape: which row of the size tables; the first pictures (lv_other of them) are others in E1M8, 256 places on
        sty     pict
        cpy     lv_other
        lda     pshape,y
        bcs     :+
        lda     pshape+256,y
:       tay
.endif
        lda     tdl,x                   ; A = distance in 1/8 unit
        sta     FA
        sta     t2
        lda     tdh,x
        sta     FA+1
        sta     t3
        lda     pdvlo,y                 ; rows a line of the near copy * 16
        sta     FB
        lda     pdvhi,y
        sta     FB+1
        lda     PR+2                    ; the largest copy whose rows are at most 112/128 of the lines
        cmp     #7
        bcc     @k0
        cmp     #14
        bcc     @k1
        cmp     #28
        bcc     @k2
        lda     pcopies,y
        cmp     #3
        bne     @less
        ldx     #3
        lda     PR+2
        cmp     #56
        bcs     @much
        lsr
        sta     dv+1
        lda     PR+1
        ror
        sta     dv
        jmp     @rows
@k2:    ldx     #2
        lda     pcopies,y
        cmp     #2
        bcc     @less
        lda     PR+2
        sta     dv+1
        lda     PR+1
        sta     dv
        jmp     @rows
@k0:    ldx     #0
        lda     used                    ; the two halves of the near copy take two of the chip's eight places on a line: when these run short the copy of half the size, better than nothing
        cmp     #SHORT
        bcc     @kk
@k1:    ldx     #1
@kk:    lda     PR+1
        asl
        sta     dv
        lda     PR+2
        rol
        cpx     #1
        bcs     :+
        asl     dv
        rol
:       sta     dv+1
        jmp     @rows
@less:  tax                             ; no smaller copy: the most the chip can do
@much:  lda     #28
        sta     dv+1
        lda     #0
        sta     dv
@rows:  lda     c10lo,x                 ; the copy's place
        sta     ptr
        lda     c10hi,x
        sta     ptr+1
        lda     c11lo,x
        sta     qtr
        lda     c11hi,x
        sta     qtr+1
        lda     pkind,y                 ; two halves, only of the near copy
        cpx     #0
        beq     :+
        and     #$7F
:       sta     halves
        bit     halves
        bpl     :+
        lda     #<1638                  ; texels a dot of a half, 32 units wide
        sta     FB
        lda     #>1638
        bne     :++
:       lda     pdulo,y
        sta     FB
        lda     pduhi,y
:       sta     FB+1
        lda     PR+3
        bne     @wide
        ldx     PR+1
        lda     PR+2
        cmp     #$7E
        bcc     :+
@wide:  ldx     #$40                    ; at most 505/128
        lda     #$7E
:       stx     du
        sta     du+1
        ldx     t3                      ; part of the tables and place in it
        lda     part,x
        tax
        clc
        adc     #>rlo
        sta     s0+1
        adc     #CLASSES
        sta     s1+1
        adc     #CLASSES
        sta     s2+1
        adc     #CLASSES
        sta     s3+1
        adc     #CLASSES
        sta     s4+1
        lda     shlo,x                  ; the place: the distance (still factor A) shifted right by part - 1
        sta     FB
        lda     shhi,x
        sta     FB+1
        sty     pc_
        ldy     PR+1
        lda     (s0),y                  ; dots for 1/8 unit * 64 * 256
        sta     FB
        lda     (s1),y
        sta     FB+1
        lda     (s2),y                  ; the same for lines
        sta     vb
        lda     (s3),y
        sta     vb+1
        lda     (s4),y                  ; 1/distance
        lsr
        ror
        ror
        sta     z0                      ; its bits 0, 1 at the top; the chip drops the rest
        lda     (s4),y
        lsr
        lsr
        sta     z1
        ldy     pc_
        ldx     cur
.ifdef SEEN
        lda     SID,x
        sta     whoid
.endif
        lda     t_flag,x                ; bit 7 mirrored, bit 0 darker colours
        bpl     @plain
        sec                             ; mirrored: from the right edge, the last dot
        lda     tsl,x
        adc     pwlo,y
        sta     FA
        lda     tsh,x
        adc     pwhi,y
        sta     FA+1
        ROUND   xa, 127, @bad
        jmp     @x2
@bad:   lda     halves                     ; this half begins too far outside
        bpl     @no
        inc     halves
        bmi     @x2
@no:    rts
@plain: lda     tsl,x
        sec
        sbc     pwlo,y
        sta     FA
        lda     tsh,x
        sbc     pwhi,y
        sta     FA+1
        ROUND   xa, 128, @bad
@x2:    lda     halves
.ifdef NINE
        bmi     @two
        lda     xa+1                    ; its first edge is in the picture
        cmp     #$40
        bcc     @lines
        lda     tsl,x                   ; the other edge = two times the middle - the first, in four dots: if it lies beside the picture too, on the same side, nothing can be seen, and the record goes to somebody else
        sta     FA
        lda     tsh,x
        sta     FA+1
        lda     PR+2
        asl                             ; carry: the middle is left of the picture's
        bit     xa+1
        bmi     @left
        bcs     @lines
        sbc     #2                      ; 3 to spare for what was cut off
        bcc     @lines
        cmp     xa+1
        bcc     @lines
        rts
@left:  bcc     @lines
        adc     #$42                    ; $40 and 3 to spare
        bpl     @lines
        cmp     xa+1
        bcs     @lines
        rts
@two:
.else
        bpl     @lines
.endif
        lda     tsl,x                   ; the halves meet in the middle
        sta     FA
        lda     tsh,x
        sta     FA+1
        lda     PR+1                    ; always fits: what can be seen is at most 7/8 of the distance and 33 units aside
        clc
        adc     #<(128 * 64 + 32)
        sta     xb
        lda     PR+2
        adc     #>(128 * 64 + 32)
        sta     xb+1
@lines: lda     vb
        sta     FB
        lda     vb+1
        sta     FB+1
        lda     bz_                     ; upper edge: 104 - (foot + top - eye) * 183 / distance
        sec
        sbc     t_zl,x
        sta     t0
        lda     bz_+1
        sbc     t_zh,x
        sta     t1
        lda     t0
        sec
        sbc     ptop,y
        bcs     :+
        dec     t1
:       asl
        rol     t1
        asl
        rol     t1
        asl
        rol     t1
        sta     FA
        lda     t1
        sta     FA+1
        ROUND   first, 104, @no
        cmp     #208 / 4
        bcc     :+
        cmp     #$C0                    ; above line -256
        jcc     @no
:       lda     phlo,y
        sta     FA
        lda     phhi,y
        sta     FA+1
        lda     PR+3
        bne     @floor
        lda     PR+1                    ; the last line is one before first + height
        clc
        adc     first
        sta     last
        lda     PR+2
        adc     first+1
        ldx     first+1
        bmi     :+
        bcs     @floor
        bcc     :++
:       jcc     @no                     ; all of it is above the picture
:       sta     last+1
        lda     last
        sec
        sbc     #64
        sta     last
        lda     last+1
        sbc     #0
        jcc     @no
        cmp     #208 / 4
        bcc     :+
@floor: lda     #$C0                    ; line 207
        sta     last
        lda     #207 / 4
:       sta     last+1
        lda     first
        and     #$C0
        ora     last+1
        sta     b7
        ldx     cur
        lda     pkind,y                 ; colours: the darker set follows the bright one
        and     #15
        sta     sm
        lda     pkind,y
        and     #$40
        beq     :+
        lda     t_flag,x
        and     #1
        clc
        adc     sm
        sta     sm
:       lda     t_flag,x
        and     #$80
        ora     sm
        sta     sm
        lda     halves
        bpl     @only
        lda     xb+1                    ; which halves are in the picture
        bmi     @b
        cmp     #$40
        bcs     @a
        lsr     halves
        bcs     :+
        jsr     @only
.ifndef NINE
        ldy     pc_
.endif
:       jmp     @second
; the middle is left of the picture: only the half on the right; or right of it: only the half on the left
@b:     bit     sm
        bmi     @only
        bpl     @second
@a:     bit     sm
        bpl     @only
@second:lda     xb                      ; second half of the texels
        sta     xa
        lda     xb+1
        sta     xa+1
        bit     sm                      ; mirrored it ends one dot before the middle
        bpl     :+
        lda     xa
        sec
        sbc     #64
        sta     xa
        bcs     :+
        dec     xa+1
:       lda     #<c10b
        sta     ptr
        lda     #>c10b
        sta     ptr+1
        lda     #<c11b
        sta     qtr
        lda     #>c11b
        sta     qtr+1
@only:  lda     xa+1                    ; begins right of the picture
        bmi     :+
        cmp     #$40
        bcc     :+
        bit     sm
        bmi     :+
        rts
:
.ifdef NINE                             ; the places are by picture, not by size
        ldy     pict
        cpy     lv_other
        bcs     :+
        inc     ptr+1
        inc     qtr+1
:
.endif
        lda     (ptr),y
        sta     p0
        lda     (qtr),y
        sta     p1
; one record: xa first dot (mirrored: last), du, dv, first, b7, last, z0, z1, sm (mirrored, colours), p0, p1
emit:   ldx     used                    ; a slot of its own for the first eight, then one whose lines are 10 lines away
        cpx     #8
        jcs     @share
        inc     used
        lda     last+1
        sta     shi,x
        lda     first+1
        bpl     :+
        lda     #0
:       sta     slo,x
@have:  lda     rec
        bmi     @no
        asl
        asl
        sta     R_IX
        lda     z0
        sta     R_D
        lda     xa
        and     #$C0
        ora     z1
        sta     R_D
        lda     xa+1
        sta     R_DW
        lda     du
        sta     R_D
        lda     p0                      ; bit 0: place bit 12, bit 1: bit 11
        lsr
        lda     du+1
        bcc     :+
        ora     #$80
:       sta     R_D
        txa
        asl
        asl
        asl
        asl
        ora     sm
        sta     R_DW
        lda     last
        sta     R_D
        lda     b7
        sta     R_D
        lda     first+1
        and     #$7F
        sta     t0
        lda     p0
        and     #2
        beq     :+
        lda     #$80
:       ora     t0
        sta     R_DW
        lda     dv
        sta     R_D
        lda     p0
        and     #$E0
        ora     dv+1
        sta     R_D
        lda     p1
        sta     R_DW
.ifdef SEEN
        ldy     whoid
        lda     xa+1                    ; its edge lies beside the picture: perhaps all of it, so it is no use to the rules
        cmp     #$40
        bcc     :+
        ldy     #$FF
:       lda     rec
        clc
        adc     whb
        tax
        tya
        sta     who,x
.endif
        dec     rec
@no:    rts
@share: lda     last+1
        clc
        adc     #4
        sta     t0
        lda     first+1
        sec
        sbc     #4
        bcs     :+
        lda     #0
:       sta     t1
        ldx     #7
@l:     lda     shi,x
        cmp     t1
        bcc     @yes                    ; everything in it is above
        lda     slo,x
        cmp     t0
        bcs     @yes                    ; or below
        dex
        bpl     @l
        rts
@yes:   lda     first+1
        bpl     :+
        lda     #0
:       cmp     slo,x
        bcs     :+
        sta     slo,x
:       lda     last+1
        cmp     shi,x
        jcc     @have
        sta     shi,x
        jcs     @have

; the weapon in front: up to three pieces, always at the same size.  wrec: 0 pieces * 16 + colours, 1 first line, 2 and 3 dv * 64, 4 and 5 du * 64, 6 and 7 width * 64, 8 and 9 x * 64, 10 to 12 and 13 to 15 the places
weapon: lda     v_weapon
        jmi     @no
        lda     wrec+1
        clc
.ifdef HIGHBAR
        adc     v_low
.endif
        adc     v_wy
        jcs     @no
        cmp     W_LAST
        jcs     @no
        sta     first+1
        lda     #0
        lsr     first+1
        ror
        lsr     first+1
        ror
        sta     first
        ora     W_WORD
        sta     b7
        lda     #$C0                    ; down to the last line, 1/distance 255
        sta     last
        sta     z0
        lda     W_WORD
        sta     last+1
        lda     #$3F
        sta     z1
        lda     wrec
        and     #15
        sta     sm
        ldx     #3
:       lda     wrec+2,x
        sta     dv,x                    ; dv and du
        dex
        bpl     :-
        stx     t7                      ; -1
        lda     #0
        sta     t0
        lda     v_wx                    ; signed, * 64
        cmp     #$80
        ror
        ror     t0
        cmp     #$80
        ror
        ror     t0
        tay
        lda     t0
        clc
        adc     wrec+8
        sta     xa
        tya
        adc     wrec+9
        sta     xa+1
        lda     wrec
        lsr
        lsr
        lsr
        lsr
        sta     t6
@l:     inc     t7
        ldy     t7
        lda     wrec+10,y
        sta     p0
        lda     wrec+13,y
        sta     p1
        jsr     emit
        lda     xa
        clc
        adc     wrec+6
        sta     xa
        lda     xa+1
        adc     wrec+7
        sta     xa+1
        dec     t6
        bne     @l
@no:    rts
shlo:   .byte   0, 0, 128, 64, 32, 16, 8, 4                ; 256 >> (part - 1), parts 0 and 1 alike
shhi:   .byte   1, 1, 0, 0, 0, 0, 0, 0
c10lo:  .byte   <c10_0, <c10_1, <c10_2, <c10_3
c10hi:  .byte   >c10_0, >c10_1, >c10_2, >c10_3
c11lo:  .byte   <c11_0, <c11_1, <c11_2, <c11_3
c11hi:  .byte   >c11_0, >c11_1, >c11_2, >c11_3

; ------------------------------------------------------------------ status bar
hudall: ldx     #5                      ; everything is new: the screen has been drawn afresh
        lda     #$FF
:       sta     cwas,x
        dex
        bpl     :-
        sta     nums+3
        sta     nums+2
hud:    lda     STARTB
        jsr     setbank
        lda     v_weapon
        bmi     @tint
        cmp     wnow
        beq     @tint
        sta     wnow
        ldx     #0
        stx     ptr+1
        asl
        asl
        asl
        rol     ptr+1
        asl
        rol     ptr+1
        clc
        adc     #<t_weapon
        sta     ptr
        lda     ptr+1
        adc     #>t_weapon
        sta     ptr+1
        ldy     #15
:       lda     (ptr),y
        sta     wrec,y
        dey
        bpl     :-
@tint:  lda     v_tint
        sta     tint
        lda     v_face
        cmp     nums+3
        beq     :+
        sta     nums+3
        asl                             ; the colours of the skin are sprites, two rows of three: 6 pictures of 8 x 16 a face
        asl
        sta     t0
        asl
        adc     t0
        adc     #2 * S_FACE + 1 + 10
        sta     t0
        ldx     #20
        ldy     #5
@skin:  lda     t0
        sta     oam+1,x
        dec     t0
        dec     t0
        lda     hudsy,y
.ifdef HIGHBAR
        clc
        adc     v_low
.endif
        sta     oam,x
        lda     hudsx,y
        sta     oam+3,x
        lda     #0
        sta     oam+2,x
        dex
        dex
        dex
        dex
        dey
        bpl     @skin
        ldx     #8                      ; the keys
        ldy     #2
@key:   lda     #2 * S_KEY + 1
        sta     oam+25,x
        lda     hudkx,y
        sta     oam+27,x
        tya
        clc
        adc     #1
        sta     oam+26,x
        dex
        dex
        dex
        dex
        dey
        bpl     @key
        lda     v_face
        sta     facen
:       lda     R_KEYS
        cmp     nums+2                  ; the same keys as before
        beq     @keep
        sta     nums+2
        ldx     #0
@have:  lsr
        tay
        lda     #$F0
        bcc     :+
        lda     W_KEY
:       sta     oam+24,x
        tya
        inx
        inx
        inx
        inx
        cpx     #12
        bne     @have
@keep:  rts
hudsy:  .byte   VL - 1, VL - 1, VL - 1, VL + 15, VL + 15, VL + 15
hudsx:  .byte   8 * HUD_FACE, 8 * HUD_FACE + 8, 8 * HUD_FACE + 16, 8 * HUD_FACE, 8 * HUD_FACE + 8, 8 * HUD_FACE + 16
hudkx:  .byte   HUD_KEY0, HUD_KEY1, HUD_KEY2
