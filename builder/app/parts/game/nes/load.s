; load.s: fills the memories for a level, by a list of steps from wad2nes/loads.py.  Stands in a switched bank and is called with the screen off.  SPDX-License-Identifier: GPL-2.0-or-later
; The interrupt may run and play music: it must put cb and cr back and leave $2006, $2007, $00-$0E, $60-$A4 and $0580-$06FF alone.
.macpack longbranch
.include "music.inc"
.include "loads.inc"            ; N_LISTS, lists: list_lo, list_hi, streams
.importzp cb, cr
.ifdef NINE
.importzp nmis, music
.endif
.importzp rz_src, rz_bank, rz_next, rz_dst, rz_ram
.import rz_unpack, rz_install, rz_show
R_RAM   = $5F3A
R_CHRW  = $5F39
ld_ptr  = $A0                   ; the list; behind the names of walls.s (W to W + $3F)
ld_x    = $A2
ld_y    = $A4
nk_m    = $62                   ; (step 15)
nk_a    = $63
ld_one  = $A5                   ; number of the list; from N_LISTS on: only the first contents of a level, into $A4 (nes/slots.s)
.include "walls.s"
.include "squares.s"
.segment "LOADER"
.assert * = $8000, lderror, "the loader must begin its bank"
        jmp     load                    ; $8000: X = number of the list
load:   stx     ld_one
        lda     list_lo,x
        sta     ld_ptr
        lda     list_hi,x
        sta     ld_ptr+1
        lda     cr
        pha
        jsr     rz_install
step:   jsr     get
        jeq     done
        cmp     #1
        jeq     unpack
        cmp     #2
        jeq     sums
        cmp     #3
        jeq     build
        cmp     #4
        jeq     show
        cmp     #6
        jeq     tiles
        cmp     #7
        jeq     pages
        cmp     #8
        jeq     places
.ifdef NINE
        cmp     #10
        jeq     chart
        cmp     #11
        jeq     hush
        cmp     #14
        jeq     chshow
        cmp     #12
        jeq     dark
        cmp     #13
        jeq     words
        cmp     #15
        jeq     nook
.endif
        cmp     #9
        jeq     lines
; 5: where the next streams lie: address, bank, then the piece of the ribbon behind this one
        ldx     #0
:       jsr     get
        sta     rz_src,x
        inx
        cpx     #6
        bne     :-
        beq     step
done:   pla
        sta     cr
        sta     R_RAM
        rts
; 1: the next stream to an address of a bank of the work memory
unpack: jsr     get
        ldx     ld_one
        cpx     #N_LISTS
        bcc     :+
        lda     #$A4
:       sta     rz_ram
        jsr     get
        sta     rz_dst
        jsr     get
        sta     rz_dst+1
        jsr     rz_unpack
        lda     ld_one
        cmp     #N_LISTS
        bcs     done
        jmp     step
; 2: pages of a bank hold steps: made into sums, each page column by column from its first page on
sums:   jsr     get
        sta     cr
        sta     R_RAM
        jsr     get
        sta     ld_x+1
        jsr     get
        tax
        ldy     #0
        sty     ld_x
        tya
:       clc
        adc     (ld_x),y
        sta     (ld_x),y
        iny
        bne     :-
        inc     ld_x+1
        dex
        bne     :-
        jmp     step
; 3: the walls: origin, number
build:  ldx     #0
:       jsr     get
        sta     wo_x,x
        inx
        cpx     #6
        bne     :-
        jsr     walls
        lda     #0
        sta     R_CHRW
        jmp     step
; 9: the lines of the rules' map: what is added to x and y, number of lines, squares from west to east
lines:  ldx     #0
:       jsr     get
        sta     sq_x,x
        inx
        cpx     #7
        bne     :-
        jsr     squares
        jmp     step
; 4: a bank of work memory into picture memory: bank, pages, upper byte of the address, $80 + block
show:   jsr     get
        sta     rz_ram
        jsr     get
        sta     ld_x
        jsr     get
        tax
        jsr     get
        ldy     ld_x
        jsr     rz_show
        jmp     step
; 6: 4 KB of a bank as tiles, only the first five of every eight: bank, upper byte of the address, $80 + block
tiles:  jsr     get
        sta     cr
        sta     R_RAM
        jsr     get
        sta     ld_y
        jsr     get
        sta     R_CHRW
        lda     #$60
        sta     ld_x+1
        ldy     #0
        sty     ld_x
@g:     lda     ld_y
        sta     $2006
        lda     ld_x
        sta     $2006
        tay
        ldx     #80
        lda     #0
        sta     ld_x                    ; Y counts within the page
:       lda     (ld_x),y
        sta     $2007
        iny
        dex
        bne     :-
        tya
        clc
        adc     #48
        sta     ld_x
        bne     @g
        inc     ld_y
        inc     ld_x+1
        lda     ld_x+1
        cmp     #$70
        bne     @g
        stx     R_CHRW
        jmp     step
; 8: pieces of figures of 64 bytes from a bank to places in picture memory: bank, number, first place (2 bytes), distance of the places
pl_p    = $60                   ; (free between the steps)
pl_m    = $62
pl_a    = $63
pl_n    = $64
places: jsr     get
        sta     cr
        sta     R_RAM
        jsr     get
        sta     ld_y
        jsr     get
        sta     pl_p
        jsr     get
        sta     pl_p+1
        jsr     get
        sta     pl_m
        sty     ld_x
        lda     #$60
        sta     ld_x+1
@p:     lda     pl_p                    ; block: place / 128
        asl
        lda     pl_p+1
        rol
        ora     #$80
        sta     R_CHRW
        lda     pl_p                    ; page in it, place in the page: 32 bytes in each half of 1 KB
        and     #$60
        lsr
        lsr
        sta     pl_a
        lda     pl_p
        and     #$1F
        lsr
        lsr
        lsr
        ora     pl_a
        sta     pl_a
        lda     #2
        sta     pl_n
@h:     lda     pl_a
        sta     $2006
        lda     pl_p
        asl
        asl
        asl
        asl
        asl
        sta     $2006
        ldy     #0
:       lda     (ld_x),y
        sta     $2007
        iny
        cpy     #32
        bne     :-
        tya
        clc
        adc     ld_x
        sta     ld_x
        bcc     :+
        inc     ld_x+1
:       lda     pl_a
        ora     #4
        sta     pl_a
        dec     pl_n
        bne     @h
        lda     pl_m                    ; the next place
        clc
        adc     pl_p
        sta     pl_p
        bcc     :+
        inc     pl_p+1
:       dec     ld_y
        bne     @p
        ldy     #0
        sty     R_CHRW
        jmp     step
; 7: pages of a bank into picture memory: bank, first page, number, upper byte of the address, $80 + block
pages:  jsr     get
        sta     cr
        sta     R_RAM
        jsr     get
        sta     ld_x+1
        sty     ld_x
        jsr     get
        tax
        jsr     get
        pha
        jsr     get
        sta     R_CHRW
        pla
        sta     $2006
        sty     $2006
:       lda     (ld_x),y
        sta     $2007
        iny
        bne     :-
        inc     ld_x+1
        dex
        bne     :-
        stx     R_CHRW
        jmp     step
; next byte of the list; X stays, Y = 0
get:    ldy     #0
        lda     (ld_ptr),y
        inc     ld_ptr
        bne     :+
        inc     ld_ptr+1
:       cmp     #0
        rts
.include "lists.inc"
.ifdef NINE
.import mstop
; 11: the old piece of music ends, its tables make room for the next one
hush:   lda     music
        jeq     step
        lda     #0
        sta     music
        lda     #$A1
        sta     cr
        sta     R_RAM
        jsr     mstop
        ldy     #0
        jmp     step
; 12: screen off, because the next steps write picture memory.  13: on again with the words of the loading screen, second name table, block 56
dark:   lda     nmis
:       cmp     nmis
        beq     :-
        lda     #0
        sta     $2001
        ldy     #0
        jmp     step
words:  lda     nmis
:       cmp     nmis
        beq     :-
        lda     #56
        sta     $5F38
        lda     #$91
        sta     $2000
        lda     #0
        sta     $2005
        sta     $2005
        lda     #$0A
        sta     $2001
        ldy     #0
        jmp     step
; 15: 5,760 bytes that lie in tiles of the picture memory which no wall, map or figure ever uses (tools/flag.py, NOOK), into a bank, from $6000 on: bank.  The screen is off
nook:   jsr     get
        sta     cr
        sta     R_RAM
        sty     ld_x
        lda     #$60
        sta     ld_x+1
        ldx     #NOOKN - 1
@block: lda     nookm,x                 ; which 1 KB
        sta     nk_m
        lda     #4                      ; four rows of 128 bytes of every eight, one tile of each
        sta     ld_y
@kb:    lsr     nk_m
        bcc     @skip
@tile:  lda     nooks,x
        and     #$3F
        sta     R_CHRW                  ; to read only
        lda     nooks,x                 ; bit 6: tile 6, else 7
        and     #$40
        lsr
        lsr
        eor     #$70
        sta     nk_a
        lda     ld_y
        lsr
        sta     $2006
        lda     nk_a
        bcc     :+
        ora     #$80
:       sta     $2006
        lda     $2007
        ldy     #0
:       lda     $2007
        sta     (ld_x),y
        iny
        cpy     #16
        bne     :-
        tya
        clc
        adc     ld_x
        sta     ld_x
        bcc     :+
        inc     ld_x+1
:       inc     ld_y
        lda     ld_y
        and     #4
        bne     @tile
        lda     ld_y
        ora     #4
@set:   sta     ld_y
        cmp     #64
        bcc     @kb
        dex
        bpl     @block
        ldy     #0
        sty     R_CHRW
        jmp     step
@skip:  lda     ld_y                    ; (carry clear)
        adc     #8
        bne     @set
.include "chart.s"
.endif
