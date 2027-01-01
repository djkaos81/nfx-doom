; shell.s: the menus.  A program bank of its own; the kernel calls it at the start and when Start is pressed in a game.  SPDX-License-Identifier: GPL-2.0-or-later
; A menu is a page of letters in the second name table.  Its tiles lie in block M_BLOCK of picture memory among the walls (wad2nes/shell.py): what the pause needs is always there, so nothing of the
; level has to be loaded again; the kernel has the title's own tiles written before it calls `title`.
.include "zp.inc"
.import readpad, vsync, setbank, v_look
.importzp pad, new, cb, live, tint, nmis, facen, cntat, ptr, qtr, music
.import ctrl, block, late_n, late_h, rounds
t0      = $00                   ; readpad
mptr    = $02
.ifdef NINE
.macpack longbranch
.include "data.inc"
.include "levels.inc"
.import setram
mcnt    = $0E                   ; only while colours are loaded
.endif
sel     = $08                   ; scratch of the main program: nothing else runs while a menu is open
items   = $09
row     = $0A
mnu     = $0B
beat    = $0C
ITEM1   = 14                    ; row of the first item
.ifdef NINE
.import mln, MQ_H, MQ_L, MQ_V, mrec, viewout, viewpre, viewin, mstop, kload, song, NESP
.endif
.segment "SHELL"
        jmp     title
        jmp     pause
        jmp     look
        jmp     lookpal
.ifdef NINE
        jmp     explore
        jmp     loading
.ifdef SWITCHES
        jmp     switch
.else
        rts
        nop
        nop
.endif
        jmp     mrec                    ; $8015: the melt (nes/melt.s), called from the kernel
        jmp     viewout
        jmp     viewpre
        jmp     viewin
        jmp     nespoke                 ; $8021
        jmp     svgame                  ; $8024
        jmp     svboot                  ; $8027
.endif

.ifdef NINE
.importzp cr, frames
.include "switch.s"
.include "save.s"
.include "title.s"
.else
; ---- the start: leaves v_skill
title:  lda     #1                      ; the middle one, unless somebody chooses
        sta     $0F
@main:  lda     #0
        ldx     #0
        jsr     menu
        bcs     @main
        cmp     #1
.ifdef NINE
        bne     :+
        ldx     #3                      ; the slots of LOAD GAME
        lda     #0
        jsr     menu
        bcs     @main
        jsr     off
        sec                             ; the player goes on with what KEEP holds, at level `level`
        rts
:       cmp     #2
.endif
        beq     @main                   ; the colours: changed inside
.ifdef NINE
        cmp     #3
        bne     :+
        ldx     #4                      ; the credits: any button leads back
        lda     #0
        jsr     menu
        jmp     @main
:       ldx     #5                      ; with Select held one may choose the map too (for tests, named in the notes)
        lda     pad
        and     #$20
        bne     :+
        sta     level
        ldx     #1
:
.else
        ldx     #1
.endif
        lda     #1
        jsr     menu
        bcs     @main
        tax
        lda     skills,x
        sta     v_skill
        jsr     off
        clc
        rts
.endif
skills: .byte   1, 2, 4
; ---- in a game: A = 0 go on, 1 to the title
.ifdef NINE
pause:  jsr     stash
@menu:  ldx     #2
        lda     #0
        jsr     menu
        bcs     @on
        tax
        beq     @on
        cmp     #5
        bcc     @game
        bne     @quit
        jsr     chartv
        jmp     @menu
@game:  lsr                             ; 1 save, 2 load -> 0, 1
        tax
        bne     :+
        ldy     Q_DEAD                  ; the dead save nothing
        bne     @menu
:       jsr     slots
        bcs     @menu
        lda     #1                      ; that level begins, with what the player had
        sta     keep
        bne     @leave
@quit:  lda     #0
        sta     keep
        sta     level                   ; a new game begins with the first map
        lda     #1
        bne     @leave
@on:    lda     #0
@leave: pha
        jsr     heights
        jsr     off
        jsr     svset
        jsr     unstash
        lda     svpend                  ; saved: that took the game's lists
        bpl     :+
        lda     #0
        sta     svpend
        ldy     #CALL_FORGET
        jsr     call
:       pla
        rts
.else
pause:  ldx     #2
        lda     #0
        jsr     menu
        bcs     @on
        cmp     #COLAT
        beq     pause
.ifdef HIGHBAR
        cmp     #3
.else
        cmp     #2
.endif
.ifdef NINE
        bne     :+
        jsr     chartv
        jmp     pause
.ifdef HIGHBAR
:       cmp     #4
.else
:       cmp     #3
.endif
.endif
        beq     @quit
@on:    lda     #0
        beq     :+
@quit:  lda     #1
:       pha
.ifdef SWITCHES
        ldx     #39                     ; the kernel's start of a picture sends the heights as the level begins: the rules tell them all again
        lda     #255
        sta     HLATE
:       sta     VMOLD,x
        dex
        bpl     :-
.endif
.ifdef NINE
        jsr     off
        jsr     svset
.else
        jsr     off
.endif
        pla
        rts

.endif

; everything dark, the chip silent, only the interrupt's counter and the music go on
off:    jsr     vsync
        lda     #0
        sta     live
        sta     block                   ; the status bar's tiles again
        sta     $2001
        sta     R_ON
        lda     #$3F
        sta     $2006
        ldx     #0
        stx     $2006
        lda     #$0F
:       sta     $2007
        inx
        cpx     #32
        bne     :-
        ldx     #0
        stx     $2006
        stx     $2006
        lda     #$F0
:       sta     oam,x
        inx
        bne     :-
        rts

; menu X, A = item under the skull.  -> A = item, carry set: left with B, or with Start in a game
menu:   sta     sel
        stx     mnu
        jsr     off
        sta     beat
        lda     #$24
        sta     $2006
        lda     #0
        sta     $2006
        lda     m_font                  ; blank
        ldx     #4
        ldy     #0
:       sta     $2007
        iny
        bne     :-
        dex
        bne     :-
        lda     #$27                    ; the attributes: palette 0
        sta     $2006
        lda     #$C0
        sta     $2006
        lda     #0
        ldx     #64
:       sta     $2007
        dex
        bne     :-
.ifndef NINE
        ldx     mnu
        cpx     #2                      ; the pause has no picture: its tiles are walls now
        beq     :+
        jsr     name
:
.endif
        ldx     mnu
       lda     mlo,x
        sta     mptr
        lda     mhi,x
        sta     mptr+1
        ldy     #0
        lda     (mptr),y
        sta     items
        iny
@line:  lda     (mptr),y                ; row, column, letters, 0; row 0: end
        beq     @all
        pha
        lsr     a
        lsr     a
        lsr     a
        ora     #$24
        sta     $2006
        pla
        asl     a
        asl     a
        asl     a
        asl     a
        asl     a
        iny
        ora     (mptr),y
        sta     $2006
        iny
@ch:    lda     (mptr),y
        beq     :+
        sec
        sbc     #32
        tax
        lda     m_font,x
        sta     $2007
        iny
        bne     @ch
:       iny
        bne     @line
@all:
.ifdef NINE
        lda     mnu                     ; the places of saved games
        cmp     #3
        bne     :+
        jsr     slotpg
:
.endif
        ldx     mnu                     ; in a game, with Select held: how many views stood too long, how many there were (for tests, named in the notes)
        cpx     #2
        bne     @pal
        lda     pad
        and     #$20
        beq     @pal
        lda     #$27
        sta     $2006
        lda     #$0E
        sta     $2006
        lda     late_n
        ldx     late_h
        jsr     number
        lda     m_font
        sta     $2007
        lda     rounds
        ldx     rounds+1
        jsr     number
@pal:   lda     #$3F
        sta     $2006
        ldx     #0
        stx     $2006
:       lda     m_pal,x
        sta     $2007
        inx
        cpx     #32
        bne     :-
        lda     #$91                    ; second name table, letters from the upper table, sprites of 8 x 8 from the lower one
        sta     ctrl
        lda     #M_BLOCK
        sta     block
        lda     #0
        sta     tint
        sta     cntat
        sta     v_flash
        lda     #$FF
        sta     facen
        jsr     skull
        jsr     vsync                   ; not in the middle of a picture
        lda     #1
        sta     live
@wait:  jsr     vsync
        inc     beat
        jsr     readpad
        jsr     skull
        lda     new
        and     #$08
        beq     :+
        dec     sel
        bpl     :+
        ldx     items
        dex
        stx     sel
:       lda     new
        and     #$04
        beq     :+
        inc     sel
        lda     sel
        cmp     items
        bcc     :+
        lda     #0
        sta     sel
:       jsr     colours
.ifdef HIGHBAR
        ldx     mnu
        cpx     #2
        bne     :+
        jsr     scrline
        bcs     @wait
:
.endif
        lda     new
        and     #$40
        bne     @back
        lda     new
        and     #$90
        beq     @wait
        and     #$10
        beq     :+
        ldx     mnu                     ; Start: on with the game, whatever the skull shows
        cpx     #2
        beq     @back
:       ldx     mnu                     ; the line of the colours is no choice
        lda     sel
        cmp     colat,x
        beq     @wait
@ok:    clc
        rts
@back:  sec
        rts

; X * 256 + A as five digits
number: sta     t0
        stx     t0+1
        ldy     #4
@d:     ldx     #0
:       lda     t0
        sec
        sbc     tenlo,y
        pha
        lda     t0+1
        sbc     tenhi,y
        bcc     :+
        sta     t0+1
        pla
        sta     t0
        inx
        bne     :-
:       pla
        lda     m_font + 16,x
        sta     $2007
        dey
        bpl     @d
        rts
tenlo:  .byte   <1, <10, <100, <1000, <10000
tenhi:  .byte   >1, >10, >100, >1000, >10000

; the line with the colours: left, right and A change it, its number is a sprite
COLAT   = 1
.ifdef NINE
colat:  .byte   255, 255, 3, 255, 255
PAUSE1  = 8                     ; row of the pause's first item
.else
colat:  .byte   1, 255, 1
.endif
colours:ldx     mnu
        lda     colat,x
        bmi     @r
        cmp     sel
        bne     @show
        lda     new
        and     #$81
        beq     :+
        inc     v_look
        lda     v_look
        cmp     #LOOKS
        bcc     :+
        lda     #0
        sta     v_look
:       lda     new
        and     #$02
        beq     @show
        dec     v_look
        bpl     @show
        lda     #LOOKS - 1
        sta     v_look
@show:
.ifdef NINE
        lda     #(PAUSE1 + 6) * 8 - 1
.else
        lda     #(ITEM1 + 2) * 8 - 1
.endif
        sta     oam+16
        ldx     v_look
        lda     m_digit,x
        sta     oam+17
        lda     #1
        sta     oam+18
        lda     #20 * 8
        sta     oam+19
@r:     rts


.ifdef HIGHBAR
; the pause's line with the screen: left, right and A change it; its word goes out with the interrupt's list, always, seven squares.  -> carry set: A changed it, it is no choice
scrline:lda     sel
        cmp     #4
        clc
        bne     @show
        lda     new
        and     #$83
        beq     @show
        lda     v_low
        eor     #16                     ; 16: it was the television
        lsr
        lsr
        lsr
        lsr
        jsr     vset
        lda     new
        asl
@show:  php
        ldy     #6
        lda     v_low
        beq     :+
        ldy     #13
:       ldx     #6
:       lda     scrw,y
        stx     t0
        sty     t0+1
        tay
        lda     m_font - 32,y
        ldy     t0+1
        ldx     t0
        sta     MQ_V,x
        lda     #$24 + (PAUSE1 + 8) / 8 ; column 16
        sta     MQ_H,x
        txa
        ora     #<((PAUSE1 + 8) * 32) + 16
        sta     MQ_L,x
        dey
        dex
        bpl     :-
        lda     #7
        sta     mln
        plp
        rts
scrw:   .byte   "TV     LCD/EMU"
.endif

skull:  lda     beat
        and     #16
        lsr     a
        lsr     a
        tay                             ; four tiles: left and right, upper and lower
.ifdef NINE
        lda     sel                     ; 16 lines an item, 24 for the places of saved games
        asl     a
        ldx     mnu
        cpx     #3
        bne     :+
        adc     sel
:       asl     a
        asl     a
        asl     a
        adc     sk_at-2,x
.else
        lda     sel
        asl     a
        asl     a
        asl     a
        asl     a
.endif
        sta     t0
        ldx     #0
:       lda     m_skull,y
        sta     oam+1,x
        lda     #0
        sta     oam+2,x
        lda     t0
        clc
        adc     sk_y,x
        sta     oam,x
        lda     sk_x,x
        sta     oam+3,x
        iny
        inx
        inx
        inx
        inx
        cpx     #16
        bne     :-
        rts
.ifdef NINE
sk_at:  .byte   <((PAUSE1 - ITEM1) * 8), <((ROW1 - ITEM1) * 8 + 4), 0, 0
.endif
sk_y:
        .byte   ITEM1 * 8 - 5, 5 * 8, 0, 0, ITEM1 * 8 - 5, 6 * 8, 0, 0, ITEM1 * 8 + 3, 5 * 8, 0, 0, ITEM1 * 8 + 3, 6 * 8
sk_x    = sk_y + 1

.ifndef NINE
; the name of the game, rows 2 to 9, columns 8 to 23
name:   ldx     #0
:       txa                             ; row X / 16
        lsr     a
        lsr     a
        lsr     a
        lsr     a
        clc
        adc     #2
        pha
        lsr     a
        lsr     a
        lsr     a
        ora     #$24
        sta     $2006
        pla
        asl     a
        asl     a
        asl     a
        asl     a
        asl     a
        ora     #8
        sta     $2006
:       lda     m_logo,x
        sta     $2007
        inx
        txa
        and     #15
        bne     :-
        cpx     #128
        bne     :--
        lda     #$27
        sta     $2006
        lda     #$C0
        sta     $2006
        ldx     #0
:       lda     m_logoat,x
        sta     $2007
        inx
        cpx     #24
        bne     :-
        rts

.endif
.macro  TOUGH
        .byte   12, 8, "HOW TOUGH ARE YOU?", 0
        .byte   ITEM1, 8, "HEY, NOT TOO ROUGH", 0
        .byte   ITEM1 + 2, 8, "HURT ME PLENTY", 0
        .byte   ITEM1 + 4, 8, "ULTRA-VIOLENCE", 0
        .byte   0
.endmacro
.ifdef NINE
mlo:    .byte   0, 0, <game, <code, <creds
mhi:    .byte   0, 0, >game, >code, >creds
creds:  .byte   1
        .byte   12, 12, "CREDITS", 0
        .byte   ITEM1, 8, "BACK", 0
        .byte   17, 3, "DOOM IS BY ID SOFTWARE", 0
        .byte   19, 3, "MUSIC BY BOBBY PRINCE", 0
        .byte   21, 3, "DRUMS: KARORYFER SAMPLES", 0
        .byte   23, 3, "CHIP BASED ON OPENFIRMWARE", 0
        .byte   25, 3, "PRIVATE, NOT FOR SHARING", 0
        .byte   27, 3, "VERSION 1.0", 0
        .byte   0
code:   .byte   6, 0
.else
mlo:    .byte   <main, <skill, <game
mhi:    .byte   >main, >skill, >game
main:   .byte   2
        .byte   ITEM1, 8, "NEW GAME", 0
        .byte   ITEM1 + 2, 8, "COLORS", 0
        .byte   24, 8, "VERSION 1.0", 0
        .byte   0
skill:  .byte   3
        TOUGH
.endif
.ifdef NINE
game:   .byte   7
        .byte   PAUSE1 - 2, 8, "PAUSE", 0
        .byte   PAUSE1, 8, "BACK TO THE GAME", 0
        .byte   PAUSE1 + 2, 8, "SAVE GAME", 0
        .byte   PAUSE1 + 4, 8, "LOAD GAME", 0
        .byte   PAUSE1 + 6, 8, "COLORS", 0
        .byte   PAUSE1 + 8, 8, "SCREEN", 0
        .byte   PAUSE1 + 10, 8, "MAP", 0
        .byte   PAUSE1 + 12, 8, "QUIT TO TITLE", 0
        .byte   0
.else
game:   .byte   3
        .byte   ITEM1 + 4, 8, "QUIT TO TITLE", 0
        .byte   12, 8, "PAUSE", 0
        .byte   ITEM1, 8, "BACK TO THE GAME", 0
        .byte   ITEM1 + 2, 8, "COLORS", 0
        .byte   0
.endif
.include "shell.inc"
.ifdef NINE
.include "chartv.s"
.include "slots.s"
.endif

; ---- colour sets: shades and pairs of set v_look into the chip.  A set: 512 shades of two bytes, 64 pairs of four, 32 colours of the screen
.ifdef NINE
; the level's own shades, taken along another curve of brightness; colours and pairs stay
look:   lda     #COLOURS
        jsr     setram
        lda     #3
        jsr     table
        lda     #<t_shade
        sta     mptr
        lda     #>t_shade
        sta     mptr+1
@ramp:  ldx     v_look
        lda     lk_at,x
        tax
        lda     #32
        sta     mcnt
@l:     ldy     lk_curve,x
        lda     (mptr),y
        sta     R_D
        iny
        lda     (mptr),y
        sta     R_DW
        inx
        dec     mcnt
        bne     @l
        lda     mptr
        clc
        adc     #64
        sta     mptr
        bcc     @ramp
        inc     mptr+1
        lda     mptr+1
        cmp     #>t_shade + 4
        bne     @ramp
        lda     #$A2
        jmp     setram
table:  sta     R_TAB
        lda     #0
        sta     R_IX
        sta     R_IXH
        rts
lookpal:rts
.else
look:   ldx     v_look
        lda     lk_lo,x
        sta     mptr
        lda     lk_hi,x
        sta     mptr+1
        lda     #3
        jsr     table
        ldx     #4
        ldy     #0
:       lda     (mptr),y
        sta     R_D
        iny
        lda     (mptr),y
        sta     R_DW
        iny
        bne     :-
        inc     mptr+1
        dex
        bne     :-
        lda     #4
        jsr     table
        ldy     #0
:       .repeat 3
        lda     (mptr),y
        sta     R_D
        iny
        .endrepeat
        lda     (mptr),y
        sta     R_DW
        iny
        bne     :-
        rts
table:  sta     R_TAB
        lda     #0
        sta     R_IX
        sta     R_IXH
        rts
; where the palettes of set v_look lie: A low, X high
lookpal:ldy     v_look
        lda     lk_hi,y
        clc
        adc     #5
        tax
        lda     lk_lo,y
        rts
.endif
.include "looks.inc"
