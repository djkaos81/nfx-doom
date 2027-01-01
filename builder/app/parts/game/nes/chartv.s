; chartv.s: the map's screen of the pause, and the squares the player has been near.  Part of the bank of the menus.  SPDX-License-Identifier: GPL-2.0-or-later
; The picture stands in 13 blocks, a table of 256 tiles for each row of squares (nes/chart.s), so the program changes the table every eight lines, by counting cycles from a sprite's hit on.
.include "chart.inc"
.importzp px, pz, pa
cv_x    = $00                   ; the player's dot
cv_y    = $01
cv_c    = $04                   ; square, and scratch
cv_r    = $05
cv_n    = $06
cv_t    = $07
cv_u    = $0D
cv_v    = $0E
cv_w    = $0A
cv_z    = $02
CV_BUF  = $0100                 ; 3 x 3 squares of 8 bytes, at the far end of the stack
CV_EMPTY = 8 * 31 + 5
; the player's dot, window COLOURS
cvdot:  lda     #0
        sta     CALC+4
        sta     CALC+5
        sta     CALC+6
        sta     CALC+7
        lda     CH_K
        sta     CALC+2
        lda     CH_K+1
        sta     CALC+3
        lda     px+1                    ; 1/256 m: four to a unit
        lsr
        sta     cv_t
        lda     px
        ror
        lsr     cv_t
        ror
        sta     CALC
        lda     cv_t
        sta     CALC+1
        lda     CALC+14
        clc
        adc     CH_OX
        sta     cv_x
        lda     pz+1
        lsr
        sta     cv_t
        lda     pz
        ror
        lsr     cv_t
        ror
        sta     CALC
        lda     cv_t
        sta     CALC+1
        lda     CALC+14
        clc
        adc     CH_OY
        sta     cv_y
        rts
; called now and then in play: the 7 x 7 squares around the player are known from now on
explore:lda     #COLOURS
        jsr     setram
        jsr     cvdot
        lda     cv_y
        lsr
        lsr
        lsr
        sta     cv_r
        lda     cv_x
        lsr
        lsr
        lsr
        sta     cv_c
        lda     cv_y                    ; a new square?  its number modulo 256 will do
        and     #$F8
        asl
        asl
        ora     cv_c
        cmp     CH_AT
        beq     @r
        sta     CH_AT
        lda     cv_r
        sec
        sbc     #3
        sta     cv_r
        lda     #7
        sta     cv_n
@row:   lda     cv_r
        cmp     #CH_ROWS                ; below, or above (then it is large)
        bcs     @next
        asl
        asl
        sta     cv_t
        lda     cv_c
        sec
        sbc     #3
        sta     cv_y
        ldx     #7
@sq:    lda     cv_y
        cmp     #31
        bcs     :+
        lsr
        lsr
        lsr
        ora     cv_t
        tay
        lda     cv_y
        and     #7
        stx     cv_x
        tax
        lda     CH_VIS,y
        ora     cvbit,x
        sta     CH_VIS,y
        ldx     cv_x
:       inc     cv_y
        dex
        bne     @sq
@next:  inc     cv_r
        dec     cv_n
        bne     @row
@r:     lda     #$A2
        jmp     setram
cvbit:  .byte   1, 2, 4, 8, 16, 32, 64, 128

.import kit
; the screen itself, until a button is pressed; its counted loop must not cross a page
.align 256
chartv: jsr     off
        lda     #$0F                    ; the drums without the sample channel: it would steal cycles from the counted picture
        sta     $4015
        lda     #1
        jsr     kit
        lda     #COLOURS
        jsr     setram
        jsr     cvdot
        jsr     cvmark
        lda     #$24
        sta     $2006
        lda     #0
        sta     $2006
        lda     m_font
        ldx     #CH_TOP * 32
:       sta     $2007
        nop
        dex
        bne     :-
        ldx     level
        lda     ct_kind,x
        sta     cv_u                    ; row of the arrangement
        asl
        asl
        sta     cv_w                    ; place in the masks
        ldy     #0
        sty     cv_r
@row:   ldx     cv_u
        lda     ct_shift,x
        asl
        asl
        asl
        ora     #5                      ; tile 8 c + 5
        sta     cv_t
        inc     cv_u
@by:    lda     CH_VIS,y
        ldx     cv_w
        and     ct_mask,x               ; only squares of the map: another row may have the other tiles
        sta     cv_n
        inc     cv_w
        iny
        ldx     #8
@sq:    lsr     cv_n
        lda     #CV_EMPTY
        bcc     :+
        lda     cv_t
:       sta     $2007
        lda     cv_t
        clc
        adc     #8
        cmp     #CV_EMPTY
        bne     :+
        lda     #5
:       sta     cv_t
        dex
        bne     @sq
        tya
        and     #3
        bne     @by
        inc     cv_r
        lda     cv_r
        cmp     #CH_ROWS
        bne     @row
        lda     #CV_EMPTY
        ldx     #(30 - CH_TOP - CH_ROWS) * 32
:       sta     $2007
        nop
        dex
        bne     :-
        lda     #0
        ldx     #64
:       sta     $2007
        nop
        dex
        bne     :-
        lda     #$24                    ; E1M1 and what has been found, below it B BACK
        sta     $2006
        lda     #1 * 32 + 2
        sta     $2006
:       lda     cvname,x
        beq     :+
        jsr     cvch
        inx
        bne     :-
:       lda     level
        clc
        adc     #'1'
        jsr     cvch
        ldx     #0                      ; K 12/34 I 1/20 S 0/3: kills, items, secrets, how many of how many
@count: lda     #' '
        jsr     cvch
        txa
        lsr
        tay
        lda     cvkis,y
        jsr     cvch
        lda     #' '
        jsr     cvch
        lda     v_count,x
        jsr     cvnum
        lda     #'/'
        jsr     cvch
        lda     v_count+1,x
        jsr     cvnum
        inx
        inx
        cpx     #6
        bne     @count
        lda     #$24
        sta     $2006
        lda     #2 * 32 + 24
        sta     $2006
        ldx     #0
:       lda     cvback,x
        beq     :+
        jsr     cvch
        inx
        bne     :-
:       lda     #$3F
        sta     $2006
        ldx     #0
        stx     $2006
:       lda     cvpal,x
        sta     $2007
        inx
        cpx     #20
        bne     :-
        lda     #16 + M_HIT - 7 - 1     ; the bar on the K, colours of the letters
        sta     oam
        lda     #M_BAR
        sta     oam+1
        lda     #0
        sta     oam+2
        lda     #29 * 8
        sta     oam+3
        lda     #$91
        sta     ctrl
        lda     #M_BLOCK
        sta     block
        jsr     vsync
        lda     #1
        sta     live
@frame: jsr     vsync
        lda     #0
        sta     cv_r
        ldx     level
        lda     ct_kind,x
        sta     cv_c
        tax
        ldy     ct_half,x               ; the first row's table
        lda     ct_blk,x
        tax
:       bit     $2002                   ; the hit of the picture before
        bvs     :-
:       bit     $2002
        bvc     :-
.if M_HIT < 7
        .repeat (7 - M_HIT) * 114 / 6
        nop
        nop
        nop
        .endrepeat
.endif
        nop                             ; a little later in the line, because the rows below come 1/3 of a cycle early each
        nop
        nop
        stx     R_CHR
        sty     $2000
; 909 1/3 cycles for each row
@rows:  ldx     cv_c                    ; 3    the next row's table
        inx                             ; 2
        stx     cv_c                    ; 3
        ldy     ct_half,x               ; 4
        lda     ct_blk,x                ; 4
        tax                             ; 2
        nop                             ; 8
        nop
        nop
        nop
        lda     cv_r                    ; 3
        cmp     #CH_ROWS - 1            ; 2
        beq     @done                   ; 2
        stx     cv_t                    ; 3
        ldx     #170                    ; 2
:       dex                             ; 170 * 5 - 1
        bne     :-
        ldx     cv_t                    ; 3
        inc     cv_r                    ; 5
        jmp     *+3                     ; 3
        stx     R_CHR                   ; 4
        sty     $2000                   ; 4
        jmp     @rows                   ; 3
@done:
.assert >@rows = >@done, lderror, "the counted loop crosses a page"
.assert >ct_blk = >(ct_half - 1) .and >ct_half = >(ct_shift - 1), lderror, "a counted table crosses a page"
        jsr     readpad
        lda     new
        and     #$F0
        bne     :+
        jmp     @frame
:
        jsr     off
        lda     #COLOURS                ; the player's mark goes away again
        jsr     setram
        jsr     cvdot
        jsr     cvclr
        jsr     cvput
        lda     #0
        jsr     kit
        lda     #$A2
        jmp     setram

.align 256
        CHARTMAP
        CHARTKIND
cvname: .byte   "E1M", 0
cvback: .byte   "B BACK", 0
cvkis:  .byte   "KIS"
; A as a number of one to three digits
cvnum:  ldy     #0
        sty     cv_w                    ; a digit was there: noughts count from now on
        sta     cv_t
        lda     #100
        jsr     @digit
        lda     #10
        jsr     @digit
        lda     cv_t
        ora     #'0'
        jmp     cvch
@digit: sta     cv_n
        ldy     #'0'
        lda     cv_t
        sec
:       sbc     cv_n
        bcc     :+
        iny
        bne     :-
:       adc     cv_n
        sta     cv_t
        tya
        cmp     #'0'
        bne     :+
        bit     cv_w
        bpl     @r
:       ldy     #$80
        sty     cv_w
        jmp     cvch
@r:     rts
cvpal:  .byte   $0F, $16, $30, $30, $0F, $16, $30, $30, $0F, $16, $30, $30, $0F, $16, $30, $30, $0F, $16, $16, $16
cvch:   sec
        sbc     #32
        tay
        lda     m_font,y
        sta     $2007
        rts
; a small arrow at the player's dot in the second plane of the 3 x 3 squares around it
cvclr:  ldx     #71
        lda     #0
:       sta     CV_BUF,x
        dex
        bpl     :-
        rts
cvmark: jsr     cvclr
        lda     pa                      ; eight ways: (direction + 64) / 128
        clc
        adc     #64
        tax
        lda     pa+1
        adc     #0
        sta     cv_n
        txa
        asl
        lda     cv_n
        rol
        and     #7
        tax
        lda     cvdx,x
        sta     cv_c
        lda     cvdy,x
        sta     cv_r
        lda     cv_x
        and     #7
        ora     #8
        sta     cv_u
        lda     cv_y
        and     #7
        ora     #8
        sta     cv_v
        ldx     #8                      ; nine dots around it
:       lda     cv_u
        clc
        adc     cvnx,x
        pha
        lda     cv_v
        clc
        adc     cvny,x
        tay
        pla
        jsr     cvset
        dex
        bpl     :-
        lda     #4                      ; then four on the way ahead, the first of them once more
        sta     cv_n
:       lda     cv_v
        clc
        adc     cv_r
        sta     cv_v
        tay
        lda     cv_u
        clc
        adc     cv_c
        sta     cv_u
        jsr     cvset
        dec     cv_n
        bne     :-
; the nine squares into picture memory
cvput:  lda     cv_y
        lsr
        lsr
        lsr
        sta     cv_r
        dec     cv_r
        ldx     #0
@row:   lda     cv_x
        lsr
        lsr
        lsr
        sta     cv_c
        dec     cv_c
        ldy     #3
@sq:    lda     cv_r
        cmp     #CH_ROWS
        bcs     @skip
        lda     cv_c
        cmp     #31
        bcs     @skip
        stx     cv_v
        sty     cv_u
        ldx     level
        lda     ct_kind,x
        clc
        adc     cv_r
        sta     cv_w                    ; row of the arrangement
        asl
        asl
        sta     cv_t
        lda     cv_c
        lsr
        lsr
        lsr
        ora     cv_t
        tay
        lda     cv_c
        and     #7
        tax
        lda     cvbit,x
        and     ct_mask,y
        php
        ldx     cv_v
        ldy     cv_u
        plp
        beq     @skip                   ; no square of the map
        ldx     cv_w
        lda     ct_blk,x
        ora     #$80
        sta     $5F39
        lda     cv_c
        clc
        adc     ct_shift,x
        cmp     #31
        bcc     :+
        sbc     #31
:       sta     cv_t
        lda     ct_half,x
        and     #$10
        lsr     cv_t
        php
        ora     cv_t
        sta     $2006
        plp
        lda     #$58
        bcc     :+
        lda     #$D8
:       sta     $2006
        ldx     cv_v
        lda     #8
        sta     cv_n
:       lda     CV_BUF,x
        sta     $2007
        inx
        dec     cv_n
        bne     :-
        beq     :+
@skip:  txa
        clc
        adc     #8
        tax
:       inc     cv_c
        dey
        jne     @sq
        inc     cv_r
        cpx     #72
        jne     @row
        lda     #0
        sta     $5F39
        rts
; dot A, Y of the 24 x 24; keeps X
cvset:  sta     cv_t
        stx     cv_w
        tya
        and     #$F8
        sta     cv_z
        asl
        adc     cv_z
        adc     cv_t                    ; and its square's column
        and     #$F8
        sta     cv_z
        tya
        and     #7
        ora     cv_z
        tay
        lda     cv_t
        and     #7
        eor     #7
        tax
        lda     cvbit,x
        ora     CV_BUF,y
        sta     CV_BUF,y
        ldx     cv_w
        rts
cvdx:   .byte   0, <-1, <-1, <-1, 0, 1, 1, 1  ; 0 is north, then against the clock
cvdy:   .byte   <-1, <-1, 0, 1, 1, 1, 0, <-1
cvnx:   .byte   <-1, 0, 1, <-1, 0, 1, <-1, 0, 1
cvny:   .byte   <-1, <-1, <-1, 0, 0, 0, 1, 1, 1

; "LOADING E1M1" in the middle of the second name table, and on.  The loader takes it away and brings it back
loading:jsr     off
        lda     #$24
        sta     $2006
        lda     #0
        sta     $2006
        lda     m_font
        ldx     #4
        ldy     #0
:       sta     $2007
        nop
        iny
        bne     :-
        dex
        bne     :-
        lda     #$27
        sta     $2006
        lda     #$C0
        sta     $2006
        txa
        ldx     #64
:       sta     $2007
        nop
        dex
        bne     :-
        lda     #$25
        sta     $2006
        lda     #$CA
        sta     $2006
:       lda     cvload,x
        beq     :+
        jsr     cvch
        inx
        bne     :-
:       lda     level
        clc
        adc     #'1'
        jsr     cvch
        lda     #$3F
        sta     $2006
        lda     #0
        sta     $2006
        ldx     #0
:       lda     m_pal,x
        sta     $2007
        inx
        cpx     #4
        bne     :-
        jsr     vsync
        lda     #M_BLOCK
        sta     R_CHR
        lda     #$91
        sta     $2000
        lda     #0
        sta     $2005
        sta     $2005
        lda     #$0A
        sta     $2001
        rts
cvload: .byte   "LOADING E1M", 0
