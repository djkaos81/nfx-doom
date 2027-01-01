; page.s: the page between two levels: a still picture of the size of the screen, tiles of its own for each of its 960 places, in four 8 KB blocks of picture memory that are changed while the beam runs down.
; The interrupt sends the sprites (the counted numbers) and runs the music.  SPDX-License-Identifier: GPL-2.0-or-later
.ifdef NINE
.include "npage.inc"            ; the same for one file with nine maps: the picture is in place already (list N_LEVELS + 1 of the loader), its other data lie in bank $A5
.segment "SHELL2"
.include "npaged.inc"           ; strips: column, tiles in a row, address; par times
st_x    = $7F00                 ; (free in that bank) map that is over, map that comes
.else
.include "page.inc"             ; from wad2nes/page.py: B_PAGE0 program bank with the attributes and colours, C_PAGE first block, places of the numbers, bank of the music
.endif
.ifdef NINE
C_PAGE  = 32
PAGERAM = $A5
T_AT    = $6300                 ; behind the digits
T_PAL   = $6340
.else
T_AT    = t_pageat
T_PAL   = t_pagepal
.endif
.ifdef NINE
stage   = mv1                   ; (free between two levels)
tic     = mv1 + 1
val     = mv1 + 2
goal    = mv1 + 10
.else
.segment "BSS"
stage:  .res 1          ; 0 to 3 which number counts, 4 all there
tic:    .res 1
val:    .res 2 * 4      ; shown so far (percent, percent, percent, seconds)
goal:   .res 2 * 4
.endif
.ifdef NINE
.segment "SHELL2"
; X = map that is over, Y = the next one, N_LEVELS or more: none.  Screen off
page:   lda     #PAGERAM
        jsr     setram
        stx     st_x
        sty     st_x+1
        txa
        ldy     #P_NAME1
        jsr     strip
        ldx     st_x+1
        cpx     #N_LEVELS
        bcs     :+
        txa
        ldy     #P_NAME2
        jsr     strip
        lda     #9
        ldy     #P_ENTER
        jsr     strip
:
.else
.segment "FIXED"
page:
.endif
        lda     #0
        sta     $2000
        bit     $2002
        lda     #$20                    ; the same 256 tiles in order, for every eight rows
        sta     $2006
        lda     #0
        sta     $2006
        tay
        ldx     #4
:       sty     $2007
        iny
        bne     :-
        dex
        bne     :-
.ifndef NINE
        lda     #B_PAGE0
        jsr     setbank
.endif
        lda     #$23
        sta     $2006
        lda     #$C0
        sta     $2006
        ldx     #0
:       lda     T_AT,x
        sta     $2007
        inx
        cpx     #64
        bne     :-
        ldx     #0
        lda     #$F0
:       sta     oam,x
        inx
        bne     :-
        lda     #61                     ; sprite 0: one dot behind the picture, tells when line 62 is there
        sta     oam
        lda     #41
        sta     oam+1
        lda     #$20
        sta     oam+2
        lda     #240
        sta     oam+3
; what to count up to
        ldx     #4
@goal:  lda     #0
        sta     t0
        sta     t1
        ldy     v_count,x               ; times 100
        beq     @div
:       lda     t0
        clc
        adc     #100
        sta     t0
        bcc     :+
        inc     t1
:       dey
        bne     :--
@div:   lda     v_count+1,x
        bne     :+
        lda     #1
:       sta     t2
        lda     #0
        sta     t3
        jsr     divide
        tya
        sta     goal,x
        lda     #0
        sta     goal+1,x
        sta     val,x
        sta     val+1,x
        dex
        dex
        bpl     @goal
        lda     v_time
        sta     t0
        lda     v_time+1
        sta     t1
        lda     #35
        sta     t2
        jsr     divide
        sty     goal+6
        lda     t4
        sta     goal+7
        lda     #0
        sta     val+6
        sta     val+7
        sta     stage
        sta     tic
        sta     tint
        sta     cntat
        lda     #$FF
        sta     facen
.ifdef MUSIC
        lda     #B_PAGEM                ; the driver with the page's own piece
.ifdef NINE
        ldy     st_x+1
        cpy     #N_LEVELS
        bcc     :+
        lda     #B_ENDM
:
.endif
        sta     lv_music
.ifndef NINE
        lda     #B_PAGEP
        sta     lv_page
        lda     #H_PAGEP
        sta     lv_pageh
.endif
        jsr     song
.ifdef kitdry
        lda     #$A1                    ; the drums without the sample channel: it would steal cycles from the counted picture
        jsr     setram
        lda     #1
        sta     kitdry
        lda     #$0F
        sta     $4015
.endif
.endif
.ifdef NINE
        lda     #PAGERAM
        jsr     setram
.else
        lda     #B_PAGE0
        jsr     setbank
.endif
        lda     #CTRL
        sta     $2000
        jsr     vsync
        lda     #C_PAGE
        sta     block
        lda     #$3F
        sta     $2006
        ldx     #0
        stx     $2006
:       lda     T_PAL,x
        sta     $2007
        inx
        cpx     #32
        bne     :-
        lda     #0
        sta     $2006
        sta     $2006
        lda     #2
        sta     live
; ------------------------------------------------------------------ one picture after the other
@loop:  jsr     vsync                   ; the interrupt is over, the first eight rows are on
:       bit     $2002
        bvs     :-
:       bit     $2002
        bvc     :-
        ldy     #21                     ; into the pause after line 63
        jsr     wait
        lda     #C_PAGE + 1
        sta     R_CHR
        jsr     rows8
        lda     #C_PAGE + 2
        sta     R_CHR
        jsr     rows8
        lda     #C_PAGE + 3
        sta     R_CHR
        jsr     numbers
        jsr     count                   ; 48 lines of time; the interrupt sets the first block again
        jsr     readpad
        lda     tic
        cmp     #30
        bcc     @loop                   ; the button of the level's end is still held
        lda     new
        and     #$D0                    ; A, B, Start
        beq     @loop
        lda     stage
        cmp     #4
        bcs     @done
        ldx     #7                      ; the first press shows all
:       lda     goal,x
        sta     val,x
        dex
        bpl     :-
        lda     #4
        sta     stage
        lda     #1
        jsr     fx
        jmp     @loop
@done:  lda     #0
        sta     block
        jsr     quiet
        ldx     #0                      ; its numbers leave the list of sprites
        lda     #$F0
:       sta     oam,x
        inx
        bne     :-
        rts
.ifdef NINE
; strip A of tiles into the picture, row Y (even) and the next
strip:  tax
        sty     t4
        lda     st_n,x                  ; its squares of 16 dots get the last palette
        lsr
        sta     t2
        lda     st_col,x
        lsr
        sta     t3
@sq:    lda     t4
        lsr
        lsr
        asl
        asl
        asl
        sta     t5                      ; eight bytes for four rows
        lda     t3
        lsr
        php
        ora     t5
        tay
        lda     #$03
        plp
        bcc     :+
        lda     #$0C
:       sta     t5
        lda     t4
        and     #2
        beq     :+
        lda     t5
        asl
        asl
        asl
        asl
        sta     t5
:       lda     T_AT,y
        ora     t5
        sta     T_AT,y
        inc     t3
        dec     t2
        bne     @sq
        ldy     t4
        tya
        lsr
        lsr
        lsr
        ora     #$80 | C_PAGE
        sta     R_CHRW
        tya
        and     #7
        asl
        sta     t1                      ; upper byte of the row
        lda     st_lo,x
        sta     ptr
        lda     st_hi,x
        sta     ptr+1
        lda     st_col,x
        asl
        asl
        asl
        asl
        sta     t0
        bcc     :+
        inc     t1
:       lda     #2
        sta     t3
        bit     $2002
@row:   lda     t1
        sta     $2006
        lda     t0
        sta     $2006
        lda     st_n,x
        sta     t2
@tile:  ldy     #0
:       lda     (ptr),y
        sta     $2007
        iny
        cpy     #16
        bne     :-
        tya
        clc
        adc     ptr
        sta     ptr
        bcc     :+
        inc     ptr+1
:       dec     t2
        bne     @tile
        inc     t1                      ; 32 tiles on
        inc     t1
        dec     t3
        bne     @row
        lda     #0
        sta     R_CHRW
        rts
.endif
rows8:  ldx     #5                      ; 7,275 cycles from one write to the next: 64 lines
:       ldy     #0
        jsr     wait
        dex
        bne     :-
        ldy     #ROWS8
        jmp     wait
fx      = sound                         ; into the queue: only the interrupt has the player's bank and work memory in place
; t1 t0 / t3 t2 -> Y, t4, rest in t0
divide: lda     #0
        sta     t3
        sta     t4
        tay
@l:     lda     t0
        sec
        sbc     t2
        pha
        lda     t1
        sbc     t3
        bcc     @e
        sta     t1
        pla
        sta     t0
        iny
        bne     @l
        inc     t4
        bne     @l
@e:     pla
        rts
; the number that counts: every picture 2 percent or 3 seconds more, a shot every fourth picture, a bang when it is there
count:  inc     tic
        bne     :+
        lda     #128
        sta     tic
:       lda     stage
        cmp     #4
        bcs     @r
        lda     tic
        cmp     #60
        bcc     @r
        lda     stage
        asl
        tax
        lda     #2
        cpx     #6
        bcc     :+
        lda     #3
:       clc
        adc     val,x
        sta     val,x
        bcc     :+
        inc     val+1,x
:       lda     tic
        and     #3
        bne     :+
        jsr     fx                      ; (A = 0)
:       lda     stage
        asl
        tax
        lda     val,x
        cmp     goal,x
        lda     val+1,x
        sbc     goal+1,x
        bcc     @r
        lda     goal,x
        sta     val,x
        lda     goal+1,x
        sta     val+1,x
        inc     stage
        lda     #40                     ; a moment before the next one
        sta     tic
        lda     #1
        jmp     fx
@r:     rts
; numbers as sprites, from sprite 1 on: three times three digits, then minutes and seconds
numbers:ldx     #4
        lda     #0
        sta     t5
@n:     lda     stage
        cmp     t5
        bcs     :+
        rts
:       lda     t5
        asl
        tay
        lda     val,y
        sta     t0
        lda     val+1,y
        sta     t1
        lda     #0
        sta     t7
        cpy     #6
        beq     @time
        lda     #100
        jsr     digit
        jsr     tens
        inc     t5
        bne     @n
@time:  lda     #0                      ; seconds to minutes
        sta     t3
        lda     #60
        sta     t2
        jsr     divide
        lda     t0
        pha
        sty     t0
        jsr     tens
        pla
        sta     t0
        inc     t7
.ifdef NINE
        lda     t5                      ; then the par time in the same way
        cmp     #4
        beq     tens
        jsr     tens
        inc     t5
        ldy     st_x
        lda     parlo,y
        sta     t0
        lda     parhi,y
        sta     t1
        lda     #0
        sta     t7
        beq     @time
.endif
tens:   lda     #10
        jsr     digit
        lda     #1
; the digit for A out of t0; zeros in front are not shown.  X = place of the sprite in the list
digit:  sta     t2
        ldy     #0
:       lda     t0
        sec
        sbc     t2
        bcc     :+
        sta     t0
        iny
        bne     :-
:       tya
        ora     t7
        bne     @show
        lda     t2
        cmp     #1
        beq     @show
        lda     #$F0
        sta     oam,x
        bne     @next
@show:  sta     t7                      ; (not 0, or it was the last digit)
        tya
        asl
        ora     #1
        sta     oam+1,x
        lda     #0
        sta     oam+2,x
        txa
        lsr
        lsr
        tay
        lda     numy-1,y
        sta     oam,x
        lda     numx-1,y
        sta     oam+3,x
@next:  inx
        inx
        inx
        inx
        rts
numx:   .byte   NUM_X
numy:   .byte   NUM_Y
wait:   dey                             ; 5 * Y + 11 cycles with the call
        bne     wait
        rts
.assert >wait = >(wait + 3), error, "the waiting loop crosses a page"
