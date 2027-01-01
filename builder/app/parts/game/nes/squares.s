; squares.s: makes the lists of lines that the rules keep for every square of the map, from the corners and lines the walls were made of.  SPDX-License-Identifier: GPL-2.0-or-later
; Runs after `walls`, while corners and lines are still in W_BANKA and W_BANKB.  The tables of the rules (first bank of their map) are unpacked before, without the lines; wad2nes/squares.py makes
; what no corner tells: a kind for each line, numbers of directions and rules, and records that are given ready (lines cut in pieces, things that stand in the way).
; Call `squares` with sq_x, sq_y = what is added to a corner, sq_n = number of lines, sq_w = squares of the map from west to east.  Zero page: W, 64 bytes, free again afterwards.
W_MAP   = W_BANKC               ; the tables of the rules; the lines lie in this bank and the ones behind it
SQ_KIND = $7400                 ; W_BANKA: kinds, up to 1,536: 0 to 7, 128 + number of given records to take now, 255 none
SQ_DIR  = $7A00                 ; numbers of directions and rules, up to 512
SQ_REC  = $7C00                 ; given: row, square in it, 8 or 9 bytes; row 255 ends
SQ_BANK = $6000                 ; W_MAP, by row of squares, 128 each: bank (0 empty), address, address of the list "lines before each square"
SQ_LO   = $6080
SQ_HI   = $6100
SQ_CLO  = $6180
SQ_CHI  = $6200
SQ_BASE = $6342                 ; first row of each of the four sizes of squares
SQ_R    = 20                    ; half width of the widest body
sq_x  = W                       ; what is added to the corners
sq_y  = W+2
sq_n  = W+4                     ; lines still to come
sq_w  = W+6
sq_pk = W+8                     ; pointers with low byte 0: kinds, then the columns of the lines
sq_pl = W+10
sq_pd = W+12                    ; next number, next given record
sq_pr = W+14
sq_p  = W+16
sq_i  = W+18                    ; line, low byte
sq_ki = W+19
sq_h  = W+20                    ; high parts of the corners' numbers
sq_a  = W+21
sq_b  = W+22
sq_cx = W+23                    ; square, row
sq_r  = W+24
sq_k  = W+25                    ; size of the squares
sq_s  = W+26                    ; bit 0: x falls from corner to corner, after it the shape
sq_c  = W+27                    ; number given records
sq_1  = W+28                    ; ax ay bx by
sq_2  = W+32
sq_o  = W+36                    ; the record: x in the square, width, y, height, kind, front, back, number, high bits
sq_bs = W+46                    ; copy of SQ_BASE
sq_m  = W+50                    ; larger side

.segment "WALLS"
squares:lda     #0
        sta     sq_pk
        sta     sq_pl
        sta     sq_pd
        sta     sq_pr
        sta     sq_i
        lda     #>SQ_KIND
        sta     sq_pk+1
        lda     #>LN_A
        sta     sq_pl+1
        lda     #>SQ_DIR
        sta     sq_pd+1
        lda     #>SQ_REC
        sta     sq_pr+1
        lda     #W_MAP
        SETW
        ldx     #3
:       lda     SQ_BASE,x
        sta     sq_bs,x
        dex
        bpl     :-
@line:  lda     sq_n
        ora     sq_n+1
        jeq     @rest
        lda     sq_n
        bne     :+
        dec     sq_n+1
:       dec     sq_n
        lda     #W_BANKA
        SETW
        ldy     sq_i
        lda     (sq_pk),y
        bpl     @real
        cmp     #255
        beq     @next
        and     #$7F
        sta     sq_c
:       jsr     sq_given
        dec     sq_c
        bne     :-
@next:  inc     sq_i
        bne     @line
        inc     sq_pk+1
        inc     sq_pl+1
        jmp     @line
@real:  sta     sq_ki
        lda     #W_BANKB
        SETW
        lda     (sq_pl),y               ; the five columns stand six pages apart
        sta     sq_a
        lda     sq_pl+1
        tax
        clc
        adc     #>(LN_B-LN_A)
        sta     sq_pl+1
        lda     (sq_pl),y
        sta     sq_b
        lda     sq_pl+1
        adc     #>(LN_H-LN_B)
        sta     sq_pl+1
        lda     (sq_pl),y
        sta     sq_h
        lda     sq_pl+1
        adc     #>(LN_F-LN_H)
        sta     sq_pl+1
        lda     (sq_pl),y
        sta     sq_o+5
        lda     sq_pl+1
        adc     #>(LN_G-LN_F)
        sta     sq_pl+1
        lda     (sq_pl),y
        cmp     #255
        bne     :+
        lda     #0
:       sta     sq_o+6
        stx     sq_pl+1
        lda     #W_BANKA
        SETW
        ldx     #0
        lda     sq_h
        and     #$0F
        ldy     sq_a
        jsr     sq_corner
        ldx     #4
        lda     sq_h
        lsr
        lsr
        lsr
        lsr
        ldy     sq_b
        jsr     sq_corner
        ; the smaller corner into sq_1, the lengths into sq_2
        lda     #0
        sta     sq_s
        ldx     #2                      ; y, then x
@side:  sec
        lda     sq_2,x
        sbc     sq_1,x
        tay
        lda     sq_2+1,x
        sbc     sq_1+1,x
        bpl     @up
        pha                             ; falls: the other corner is the smaller one
        lda     sq_2,x
        sta     sq_1,x
        lda     sq_2+1,x
        sta     sq_1+1,x
        inc     sq_s
        tya
        eor     #$FF
        clc
        adc     #1
        tay
        pla
        eor     #$FF
        adc     #0
@up:    sta     sq_2+1,x
        sty     sq_2,x
        dex
        dex
        bpl     @side
        ; shape: 0 upright, 1 falling, 2 rising
        ldy     #0
        lda     sq_2
        ora     sq_2+1
        beq     :+
        lda     sq_2+2
        ora     sq_2+3
        beq     :+
        iny
        lda     sq_s                    ; both fall or none: rising
        lsr
        bcs     :+
        iny
:       tya
        ldy     sq_ki
        sta     sq_s
        clc
        adc     sq_ki
        adc     sq_ki
        adc     sq_ki
        adc     #1
        sta     sq_o+4
        lda     sq_s
        bne     @num
        lda     sq_nums,y
        beq     :+
@num:   ldy     #0
        lda     (sq_pd),y
        inc     sq_pd
        bne     :+
        inc     sq_pd+1
:       sta     sq_o+7
        ; size of the squares: the smallest in which the line and a body at each end have room
        ldx     #0
        lda     sq_2
        cmp     sq_2+2
        lda     sq_2+1
        sbc     sq_2+3
        bcs     :+
        ldx     #2
:       lda     sq_2,x
        sta     sq_m
        lda     sq_2+1,x
        sta     sq_m+1
        ldx     #0
:       lda     sq_max,x
        cmp     sq_m
        lda     sq_maxh,x
        sbc     sq_m+1
        bcs     :+
        inx
        bne     :-
:       stx     sq_k
        ; the square, the place in it
        ldy     #2
        jsr     sq_split                ; y: A = square
        clc
        adc     sq_bs,x
        sta     sq_r
        ldy     #0
        jsr     sq_split
        sta     sq_cx
        lda     sq_2
        sta     sq_o+1
        lda     sq_2+2
        sta     sq_o+3
        cpx     #2
        bcc     :+
        lda     sq_2+3                  ; high bits: x, width, y, height from bit 0 on
        asl
        asl
        ora     sq_1+3
        asl
        asl
        ora     sq_2+1
        asl
        asl
        ora     sq_1+1
        sta     sq_o+8
:       jsr     sq_place
        jmp     @next
@rest:  lda     #W_BANKA
        SETW
        jsr     sq_given
        bcs     @rest
        ; every list has moved on by one square: back
        lda     #W_MAP
        SETW
        ldx     #0
        stx     sq_k
@row:   lda     SQ_BANK,x
        beq     @no
        lda     SQ_CLO,x
        sta     sq_p
        lda     SQ_CHI,x
        sta     sq_p+1
        lda     sq_w                    ; squares in the row: width / size + 1
        ldy     sq_k
        beq     :++
:       lsr
        dey
        bne     :-
:       tay
@b:     lda     (sq_p),y
        iny
        sta     (sq_p),y
        dey
        dey
        bpl     @b
        lda     #0
        tay
        sta     (sq_p),y
@no:    inx
        bmi     @done
        ldy     sq_k
        cpy     #3
        beq     @row
        txa
        cmp     sq_bs+1,y
        bne     @row
        inc     sq_k
        bne     @row
@done:  rts
; a corner: A = high part, Y = low part of its number, X = 0 or 4: where to
sq_corner:
        clc
        adc     #>CX_L
        sta     sq_p+1
        lda     #0
        sta     sq_p
        lda     (sq_p),y
        clc
        adc     sq_x
        sta     sq_1,x
        php
        jsr     @on
        plp
        adc     sq_x+1
        sta     sq_1+1,x
        jsr     @on
        clc
        adc     sq_y
        sta     sq_1+2,x
        php
        jsr     @on
        plp
        adc     sq_y+1
        sta     sq_1+3,x
        rts
@on:    lda     sq_p+1                  ; the next column, five pages on
        clc
        adc     #>(CX_H-CX_L)
        sta     sq_p+1
        lda     (sq_p),y
        rts
; Y = 0: x, 2: y.  Half a body less, then A = square, sq_o,y = place in it, its high bits stay in sq_1+1,y.  X = size
sq_split:
        lda     sq_1,y
        sec
        sbc     #SQ_R
        sta     sq_1,y
        bcs     :+
        lda     sq_1+1,y
        sbc     #0
        sta     sq_1+1,y
:       lda     sq_1,y
        cpx     #1
        bcs     :+
        and     #$7F
:       sta     sq_o,y
        lda     sq_1,y
        asl
        lda     sq_1+1,y
        pha
        rol
        sta     sq_m
        pla
        and     sq_mask,x
        sta     sq_1+1,y
        lda     sq_m
        cpx     #0
        beq     @x
        lsr
        cpx     #1
        beq     @x
        lsr
        cpx     #2
        beq     @x
        lsr
@x:     rts
; the next given record; carry clear: there is none.  W_BANKA is in the window, before and after
sq_given:
        ldy     #0
        lda     (sq_pr),y
        cmp     #255
        clc
        beq     @x
        sta     sq_r
        iny
        lda     (sq_pr),y
        sta     sq_cx
        iny
        ldx     #0
:       lda     (sq_pr),y
        sta     sq_o,x
        iny
        inx
        cpx     #9
        bne     :-
        ldx     #0
        lda     sq_r
        cmp     sq_bs+2
        bcc     :+
        ldx     #2
        clc
        iny
:       stx     sq_k
        dey
        tya
        adc     sq_pr
        sta     sq_pr
        bcc     :+
        inc     sq_pr+1
:       jsr     sq_place
        lda     #W_BANKA
        SETW
        sec
@x:     rts
; the record into row sq_r, square sq_cx
sq_place:
        lda     #W_MAP
        SETW
        ldx     sq_r
        lda     SQ_CLO,x
        sta     sq_p
        lda     SQ_CHI,x
        sta     sq_p+1
        ldy     sq_cx
        lda     (sq_p),y                ; its number in the row
        pha
        clc
        adc     #1
        sta     (sq_p),y
        lda     #0
        sta     sq_p+1
        pla
        sta     sq_p
        tay
        asl
        rol     sq_p+1
        asl
        rol     sq_p+1
        asl
        rol     sq_p+1
        ldy     sq_k
        cpy     #2
        bcc     :+
        clc
        adc     sq_p
        bcc     :+
        inc     sq_p+1
        clc
:       clc
        adc     SQ_LO,x
        sta     sq_p
        lda     sq_p+1
        adc     SQ_HI,x
        sta     sq_p+1
        lda     SQ_BANK,x
        SETW
        ldx     #7
        cpy     #2
        bcc     :+
        inx
:       txa
        tay
:       lda     sq_o,y
        sta     (sq_p),y
        dey
        bpl     :-
        rts
sq_max: .byte   <(128-2*SQ_R), <(256-2*SQ_R), <(512-2*SQ_R), <(1024-2*SQ_R)
sq_maxh:.byte   >(128-2*SQ_R), >(256-2*SQ_R), >(512-2*SQ_R), >(1024-2*SQ_R)
sq_mask:.byte   0, 0, 1, 3
sq_nums:.byte   0, 1, 0, 0, 0, 1, 1, 1  ; kinds that need a number even if the line stands upright: those with a rule
