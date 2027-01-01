; light.s: the window of light from strips of four squares, one under the other (made by the compression track, phase3/c1/light; wad2nes/ram.py packs them).  SPDX-License-Identifier: GPL-2.0-or-later
; strips: one byte a strip, row of strips after row of strips.  L_D0 to L_D3: light of its 1st to 4th square for each pattern.  stlo, sthi: address of each row of strips
; The level's bank has to be in the window.
lrow:   cmp     lv_h                ; row A of the map
        bcs     lrno
        pha
        asl
        asl
        asl
        asl
        asl
        sta     t4                      ; place of the row in the chip: 32 * (A & 31)
        pla
        pha
        lsr
        lsr
        tax
        lda     stlo,x
        sta     ptr
        lda     sthi,x
        sta     ptr+1
        txa
        lsr
        and     #3
        sta     t5
        lda     #1
        sta     R_TAB
        lda     wx
        ldx     lv_w
        jsr     clip
        pla                             ; which of the four squares of the strips
        cpy     t3
        bcs     lrno
        lsr
        bcs     lrodd
        lsr
        bcs     lr2
        bcc     lr0
lrodd:   lsr
        bcs     lr3
        bcc     lr1
lrno:    rts
.macro ROW tab
        .local  run, one, out
run:    tya
        and     #31
        ora     t4
        sta     R_IX
        lda     t5                      ; again after the wrap
        sta     R_IXH
one:    lda     (ptr),y
        tax
        lda     tab,x
        sta     R_DW
        iny
        cpy     t3
        bcs     out
        tya
        and     #31
        bne     one
        beq     run
out:    rts
.endmacro
lr0:    ROW     L_D0
lr1:    ROW     L_D1
lr2:    ROW     L_D2
lr3:    ROW     L_D3

lcol:   cmp     lv_w
        bcs     lcno
        pha
        and     #31
        sta     t4
        lda     #1
        sta     R_TAB
        lda     wz
        ldx     lv_h
        jsr     clip                    ; rows Y to t3 - 1
        pla
        cpy     t3
        bcs     lcno
        sty     t5
        tay                             ; column, for (ptr),y
        lda     t3                      ; squares to go
        sec
        sbc     t5
        sta     t3
        lda     t5
        lsr
        lsr
        tax
        lda     stlo,x
        sta     ptr
        lda     sthi,x
        sta     ptr+1
        txa
        lsr
        and     #3
        sta     R_IXH
        lda     t5                      ; place in the chip: t4 low byte, t5 its row / 8
        asl
        asl
        asl
        asl
        asl
        ora     t4
        sta     t4
        lda     (ptr),y
        tax
        lda     t5
        pha
        lsr
        lsr
        lsr
        sta     t5
        pla
        lsr
        bcs     lcodd
        lsr
        bcs     lc2
        bcc     lc0
lcodd:  lsr
        bcs     lc3
        bcc     lc1
lcno:   rts
.macro COL tab                          ; the place can pass 256 only between two strips
        .local  on
        lda     t4
        sta     R_IX
        clc
        adc     #32
        sta     t4
        lda     tab,x
        sta     R_DW
        dec     t3
        bne     on
        rts
on:
.endmacro
lc0:    COL     L_D0
lc1:    COL     L_D1
lc2:    COL     L_D2
lc3:    COL     L_D3
        bcc     :+                      ; C from the last addition
        inc     t5
        lda     t5
        and     #3
        sta     R_IXH
:       lda     ptr                     ; the strip below
        clc
        adc     lv_w
        sta     ptr
        bcc     :+
        inc     ptr+1
:       lda     (ptr),y
        tax
        jmp     lc0
