; still.s: still pictures of the size of the screen: the title with its menus, and the two pages between levels.  SPDX-License-Identifier: GPL-2.0-or-later
; A picture has a tile of its own for each of its 960 places, in the lower tables of four 8 KB blocks of picture memory that are changed while the beam runs down; its sprites lie in the upper tables of all four.
; The loader (lists N_LEVELS to N_LEVELS + 2) leaves the same tiles in banks $A3 and $A4 of the work memory, and in $A5 the attributes, colours, lettering (wad2nes/still.py).
; Lettering and dark plates are put together from those, square by square, and written while the screen is off.
.include "still.inc"            ; numbers
.segment "SHELL2"
.include "stilld.inc"           ; tables
C_PAGE  = 32
PAGERAM = $A5
ST_LB   = $7C10                 ; lettering of a pair of rows: 32 columns of 16 lines, one bit a dot, an empty column on both sides
ST_LF   = $7E21                 ; a flag for each column: something is there.  On both sides empty ones
st_x    = $7F00                 ; map that is over, map that comes
stage   = $7F02                 ; 0 to 3 which number counts, 4 all there
tic     = $7F03
val     = $7F04                 ; shown so far (percent, percent, percent, seconds)
goal    = $7F0C
st_beat = $7F14
; the bottom of the stack, which nothing reaches (nes/slots.s has it at another time)
st_m    = $0100                 ; 16 lines of a column: letters
st_h    = $0110                 ; and what stays of the picture around them
st_k0   = $0120                 ; what stays of its two planes: dark plates
st_k1   = $0130
st_hor  = $0140                 ; 18
; free as long as nothing is drawn
lp      = s1
bp      = s2
sb_r    = s3                    ; row, column, columns, pairs of rows, kind of plate: 0 none, 1 every other dot black, 2 the bright half in colour 2, every other dot
sb_c    = s3+1
sb_n    = s4
sb_p    = s4+1
sb_m    = xa
sb_c0   = xa+1
sb_n0   = xb
st_was  = xb+1                  ; the buffers hold an empty column
.export stclear, stput, stburn, sttext, stnames, stattr, stframe, stlight, stdry, stwet, tl_empty, tl_skull
.exportzp sb_r, sb_c, sb_n, sb_p, sb_m
; no lettering
stclear:lda     #PAGERAM
        jsr     setram
        lda     #0
        tax
:       sta     $7C00,x
        sta     $7D00,x
        inx
        bne     :-
        ldx     #$42
:       sta     $7E00,x
        dex
        bpl     :-
        rts
; strip X into the lettering; stputat: at column A
stput:  lda     st_col,x
stputat:tay
        lsr
        lsr
        lsr
        lsr
        clc
        adc     #>ST_LB
        sta     bp+1
        tya
        asl
        asl
        asl
        asl
        clc
        adc     #<ST_LB
        sta     bp
        bcc     :+
        inc     bp+1
:        lda     st_lo,x
        sta     lp
        lda     st_hi,x
        sta     lp+1
        lda     st_n,x
        sta     t0
        tya
        tax
@col:   lda     #1
        sta     ST_LF,x
        inx
        ldy     #15
:       lda     (lp),y
        ora     (bp),y
        sta     (bp),y
        dey
        bpl     :-
        lda     lp
        clc
        adc     #16
        sta     lp
        bcc     :+
        inc     lp+1
        clc
:       lda     bp
        adc     #16
        sta     bp
        bcc     :+
        inc     bp+1
:       dec     t0
        bne     @col
        rts
; the letters at (ptr), from place Y on, up to a 0, at column X: on the middle eight of the sixteen lines.  X, Y: behind them
sttext: lda     (ptr),y
        beq     @r
        iny
        sty     t0
        sec
        sbc     #32
        sta     lp                      ; 8 bytes a letter
        lda     #0
        asl     lp
        asl     lp
        rol
        asl     lp
        rol
        sta     lp+1
        lda     lp
        clc
        adc     #<TL_FONT
        sta     lp
        lda     lp+1
        adc     #>TL_FONT
        sta     lp+1
        lda     #1
        sta     ST_LF,x
        txa
        lsr
        lsr
        lsr
        lsr
        clc
        adc     #>ST_LB
        sta     bp+1
        txa
        asl
        asl
        asl
        asl
        clc
        adc     #<(ST_LB + 4)
        sta     bp
        bcc     :+
        inc     bp+1
:        ldy     #7
:       lda     (lp),y
        sta     (bp),y
        dey
        bpl     :-
        inx
        ldy     t0
        bne     sttext
@r:     rts
; the lettering and the picture under it into picture memory: rows sb_r on, sb_p pairs of rows, sb_n columns from sb_c on, plate sb_m
stburn: ldx     #15
@k:     txa
        lsr
        lda     #$AA
        bcc     :+
        lda     #$55
:       ldy     sb_m
        bne     :+
        lda     #$FF
:       sta     st_k1,x
        cpy     #2
        bne     :+
        lda     #0
:       sta     st_k0,x
        dex
        bpl     @k
        lda     sb_c
        sta     sb_c0
        lda     sb_n
        sta     sb_n0
        lda     #0
        sta     st_was
        bit     $2002
@row:   jsr     stcalc
        lda     sb_r
        ldx     #0
        jsr     sttile
        ldy     sb_r
        iny
        tya
        ldx     #8
        jsr     sttile
        lda     #PAGERAM
        jsr     setram
        inc     sb_c
        dec     sb_n
        bne     @row
        lda     sb_c0
        sta     sb_c
        lda     sb_n0
        sta     sb_n
        inc     sb_r
        inc     sb_r
        dec     sb_p
        bne     @row
        lda     #0
        sta     R_CHRW
        rts
; column sb_c of the lettering -> st_m, st_h
stcalc: ldy     sb_c
        lda     ST_LF-1,y
        ora     ST_LF,y
        ora     ST_LF+1,y
        bne     @some
        lda     st_was
        bne     @r
        ldx     #15
:       lda     #0
        sta     st_m,x
        lda     #$FF
        sta     st_h,x
        dex
        bpl     :-
        stx     st_was
@r:     rts
@some:  lda     #0
        sta     st_was
        sta     st_hor
        sta     st_hor+17
        tya
        asl
        asl
        asl
        asl
        sta     lp                      ; the column before it: the row of columns begins at a multiple of 256, plus 16
        tya
        lsr
        lsr
        lsr
        lsr
        clc
        adc     #>ST_LB
        sta     lp+1
        ldx     #0
@l:     txa
        ora     #16
        tay
        lda     (lp),y
        sta     st_m,x
        sta     t0
        lsr
        ora     t0
        asl     t0
        ora     t0
        sta     t1
        txa
        tay
        lda     (lp),y
        lsr
        bcc     :+
        lda     t1
        ora     #$80
        sta     t1
:       txa
        ora     #32
        tay
        lda     (lp),y
        asl
        lda     t1
        bcc     :+
        ora     #1
:       sta     st_hor+1,x
        inx
        cpx     #16
        bne     @l
        ldx     #15
:       lda     st_hor,x
        ora     st_hor+1,x
        ora     st_hor+2,x
        eor     #$FF
        sta     st_h,x
        dex
        bpl     :-
        rts
.assert <ST_LB = 16, error, "ST_LB"
; row A, column sb_c: the tile with lines X to X + 7 of the lettering
sttile: tay
        lsr
        lsr
        lsr
        ora     #$80 | C_PAGE
        sta     R_CHRW
        lda     sb_c
        lsr
        lsr
        lsr
        lsr
        sta     t0
        tya
        and     #7
        asl
        ora     t0
        sta     $2006
        lda     sb_c
        asl
        asl
        asl
        asl
        sta     $2006
        sta     bp
        tya
        and     #15
        asl
        ora     t0
        ora     #$60
        sta     bp+1
        lda     #$A3
        cpy     #16
        adc     #0
        jsr     setram
        ldy     #0
:       lda     (bp),y
        and     st_k0,x
        and     st_h,x
        ora     st_m,x
        sta     $2007
        inx
        iny
        cpy     #8
        bne     :-
        txa
        sbc     #8
        tax
:       lda     (bp),y
        and     st_k1,x
        and     st_h,x
        ora     st_m,x
        sta     $2007
        inx
        iny
        cpy     #16
        bne     :-
        rts
; every place its own tile, but the empty one of each block shows the one most like it.  X: 0 title, 4 map of the episode
stnames:lda     #$20
        sta     $2006
        ldy     #0
        sty     $2006
        lda     #4
        sta     t0
:       sty     $2007
        iny
        bne     :-
        dec     t0
        bne     :-
        lda     #$20
        sta     t0
:       lda     t0
        sta     $2006
        lda     tl_empty,x
        sta     $2006
        lda     tl_like,x
        sta     $2007
        inx
        inc     t0
        lda     t0
        cmp     #$24
        bne     :-
        rts
; 64 attributes at (ptr)
stattr: lda     #PAGERAM
        jsr     setram
        lda     #$23
        sta     $2006
        lda     #$C0
        sta     $2006
        ldy     #0
:       lda     (ptr),y
        sta     $2007
        iny
        cpy     #64
        bne     :-
        rts
; the drums without the sample channel, or with it: it would steal cycles from the counted picture
stdry:
        lda     #$0F
        sta     $4015
        lda     #1
        jsr     kit
        lda     #PAGERAM
        jmp     setram
stwet:  lda     #0
        jsr     kit
        lda     #$A2
        jmp     setram
kit:    tax
        lda     #$A1
        jsr     setram
        lda     v_sound
        bne     :+
.ifdef kitdry
        stx     kitdry
.endif
        rts
:       stx     $7E20
        rts
.export kit
; the picture on, 32 colours at (ptr) in bank $A5
stlight:lda     #PAGERAM
        jsr     setram
        lda     #CTRL
        sta     ctrl
        sta     $2000
        lda     #C_PAGE
        sta     block
        lda     #0
        sta     tint
        sta     cntat
        sta     v_flash
        lda     #$FF
        sta     facen
        jsr     vsync                   ; first one picture all in black: the chip shows the first lines of the last view until a picture has ended
        lda     #$3F
        sta     $2006
        ldy     #0
        sty     $2006
        lda     #$0F
        ldy     #32
:       sta     $2007
        dey
        bne     :-
        sty     $2006
        sty     $2006
        inc     live
        jsr     vsync
        jsr     vsync
        jsr     stoff
        jsr     vsync
        lda     #$3F
        sta     $2006
        ldy     #0
        sty     $2006
:       lda     (ptr),y
        sta     $2007
        iny
        cpy     #32
        bne     :-
        lda     #0
        sta     $2006
        sta     $2006
        lda     #$80                    ; the line interrupt exchanges the blocks of tiles
        sta     live
        cli
        jsr     vsync
        rts
; one picture of the console
stframe = vsync                         ; (the line interrupt of the kernel exchanges the four blocks of tiles)
; sprite 0: one dot behind the picture, tells when line 62 is there; all others away
stzero: ldx     #0
        lda     #$F0
:       sta     oam,x
        inx
        bne     :-
        lda     #61
        sta     oam
        lda     #1
        sta     oam+1
        lda     #$20
        sta     oam+2
        lda     #240
        sta     oam+3
        rts
.export stzero

; ------------------------------------------------------------------ between two levels.  X = map that is over, Y = the next one, N_LEVELS or more: none.  Screen off
page:   lda     #PAGERAM
        jsr     setram
        stx     st_x
        sty     st_x+1
        cpx     #8                      ; the secret map leaves its mark on the map of the episode
        bne     :+
        sta     secret
:       ldx     #4                      ; what to count up to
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
        sta     st_beat
; the first page: name, finished, four lines of numbers on dark plates
        sta     sb_m
        ldx     st_x
        ldy     #WI_ROW1
        jsr     onname
        ldx     #WI_FIN
        ldy     #WI_ROW2
        jsr     onname
        inc     sb_m
        jsr     plates
        ldx     #0
@tally: stx     t7
        jsr     stclear
        lda     t7
        clc
        adc     #WI_TALLY
        tax
        jsr     stput
        ldx     t7
        lda     wi_tally,x
        ldx     #4
        ldy     #24
        jsr     onepair
        ldx     t7
        inx
        cpx     #3
        bne     @tally
        jsr     stclear
        ldx     #WI_TIMES
        jsr     stput
        ldy     st_x
        ldx     wi_par,y
        jsr     stput
        lda     #WI_ROWT
        ldx     #1
        ldy     #30
        jsr     onepair
        jsr     paper
.ifdef MUSIC
        lda     #B_PAGEM                ; the driver with the page's own piece
        ldy     st_x+1
        cpy     #N_LEVELS
        bcc     :+
        lda     #B_ENDM
:       sta     lv_music
        jsr     song
        jsr     stdry
.endif
        jsr     numbers
        lda     #4
        jsr     meltpre
        jsr     lighton
        jsr     meltin
@loop:  jsr     stframe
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
        bcs     @second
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
; the second page: where the way leads
@second:ldx     st_x+1
        cpx     #N_LEVELS
        bcs     @done
        jsr     stoff
        lda     #0
        sta     sb_m
        jsr     stclear
        jsr     plates                  ; the picture itself again
        lda     #WI_ROWT
        ldx     #1
        ldy     #30
        jsr     onepair
        ldx     #WI_ENTER
        ldy     #WI_ROW1
        jsr     onname
        ldx     st_x+1
        ldy     #WI_ROW2
        jsr     onname
        jsr     stclear
        ldy     st_x+1
        ldx     hr_strip,y
        lda     hr_col,y
        jsr     stputat
        ldy     st_x+1
        lda     hr_row,y
        ldx     #0
        ldy     #32
        jsr     onepair
        jsr     paper
        jsr     marks
        jsr     lighton
@wait:  jsr     stframe
        jsr     arrow
        jsr     readpad
        inc     st_beat
        lda     new
        and     #$D0
        beq     @wait
@done:  lda     #4
        jsr     meltout
        jsr     stoff
        lda     #0
        sta     block
        jsr     quiet
        ldx     #0                      ; its numbers leave the list of sprites
        lda     #$F0
:       sta     oam,x
        inx
        bne     :-
        rts
; strip X alone on rows Y and Y + 1
onname: sty     t7
        stx     t6
        jsr     stclear
        ldx     t6
        jsr     stput
        lda     t7
        ldx     #0
        ldy     #32
; row A, column X, Y columns, one pair of rows
onepair:sta     sb_r
        stx     sb_c
        sty     sb_n
        lda     #1
        sta     sb_p
        jmp     stburn
paper: ldx     #4
        jsr     stnames
        lda     #<WI_AT
        sta     ptr
        lda     #>WI_AT
        sta     ptr+1
        jsr     stattr
        jmp     stzero
lighton:    lda     #<(WI_AT + 64)
        sta     ptr
        lda     #>(WI_AT + 64)
        sta     ptr+1
        jmp     stlight
; the plate behind the first three lines, without letters
plates: jsr     stclear
        lda     #7
        sta     sb_r
        lda     #4
        sta     sb_c
        lda     #24
        sta     sb_n
        lda     #5
        sta     sb_p
        jmp     stburn
stoff:  jsr     vsync
        lda     #0
        sta     $5F3C
        sta     live
        sta     $2001
        rts
.export stoff, onepair
; blood on the maps that are finished; "you are here"
marks:  ldx     #12                     ; sprites 1 and 2: the arrow
        ldy     #0
@map:   cpy     st_x+1                  ; all before the one that comes
        bcc     @is
        cpy     st_x                    ; (the secret one comes before the fourth)
        beq     @is
        cpy     #8
        bne     @no
        lda     secret
        beq     @no
@is:    lda     nd_x,y
        sta     t0
        lda     nd_y,y
        sta     t1
        tya
        pha
        ldy     #SPL_N - 1
@p:     lda     sp_y,y
        clc
        adc     t1
        sta     oam,x
        lda     sp_t,y
        sta     oam+1,x
        lda     #1
        sta     oam+2,x
        lda     sp_x,y
        clc
        adc     t0
        sta     oam+3,x
        inx
        inx
        inx
        inx
        dey
        bpl     @p
        pla
        tay
@no:    iny
        cpy     #N_LEVELS
        bne     @map
        rts
arrow:  ldy     st_x+1
        lda     hr_x,y
        sta     oam+7
        clc
        adc     #8
        sta     oam+11
        lda     hr_t,y
        sta     oam+5
        clc
        adc     #2
        sta     oam+9
        lda     #2
        sta     oam+6
        sta     oam+10
        lda     hr_y,y
        sec
        sbc     #1
        tax
        lda     st_beat
        and     #16
        beq     :+
        ldx     #$F0
:       stx     oam+4
        stx     oam+8
        rts
fx      = sound                         ; into the queue: only the interrupt has the player's bank and work memory in place
; t1 t0 / t3 t2 -> Y, t4, rest in t0
.export divide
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
        sta     oam+4,x
        bne     @next
@show:  sta     t7                      ; (not 0, or it was the last digit)
        tya                             ; two sprites of 8 x 16 a digit, from number 1 on
        asl
        asl
        adc     #3
        sta     oam+1,x
        adc     #2
        sta     oam+5,x
        lda     #0
        sta     oam+2,x
        sta     oam+6,x
        txa
        lsr
        lsr
        lsr
        tay
        lda     numy,y
        sta     oam,x
        sta     oam+4,x
        lda     numx,y
        sta     oam+3,x
        clc
        adc     #8
        sta     oam+7,x
@next:  txa
        clc
        adc     #8
        tax
        rts
numx:   .byte   NUM_X
numy:   .byte   NUM_Y
wait:   dey                             ; 5 * Y + 11 cycles with the call
        bne     wait
        rts
.assert >wait = >(wait + 3), error, "the waiting loop crosses a page"
