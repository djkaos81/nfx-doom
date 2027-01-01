; title.s: the start.  Doom's title picture and the menus on top of it, on a dark plate made from the picture itself (nes/still.s).  Part of the bank of the menus.  Leaves v_skill.  SPDX-License-Identifier: GPL-2.0-or-later
.import meltout, stclear, stburn, sttext, stnames, stattr, stframe, stlight, stdry, stwet, tl_empty, tl_skull, stzero, stoff, onepair, secret, v_sound
.importzp sb_r, sb_c, sb_n, sb_p, sb_m
.include "still.inc"
line    = $0A                   ; (row of the other menus)
tt      = $01
tcol    = $0D
title:  lda     #1                      ; the middle one, unless somebody chooses
        sta     $0F
        lda     #0
        sta     secret
        jsr     stdry
@show:  jsr     off                     ; the picture alone
        lda     #255
        sta     mnu
        jsr     tlpic
:       jsr     stframe
        jsr     readpad
        lda     new
        and     #$90
        beq     :-
@main:  jsr     svcont                  ; a saved game: one line more
        lda     #0
        tax
        bcs     :+
        ldx     #3
:       jsr     tlmenu
        bcs     @show
        ldx     mnu
        beq     :+
        sbc     #0                      ; (carry clear: one less)
        bcs     :+
        lda     #0
        jsr     meltout
        jsr     off
        jsr     svcont
        lda     s_secret
        sta     secret
        jsr     stwet
        sec
        rts
:       cmp     #TL_MAIN - 1
        bne     :+
        ldx     #4                      ; the credits: any button leads back
        lda     #0
        jsr     menu
        jmp     @main
:       cmp     #1
        bne     :+
        jsr     slots                   ; LOAD GAME (A = 1)
        bcs     @main
        jsr     off
        jsr     stwet
        sec                             ; the player goes on with what KEEP holds, at level `level`
        rts
:       ldx     #2                      ; with Select held one may choose the map too (for tests, named in the notes)
        lda     pad
        and     #$20
        bne     :+
        sta     level
        ldx     #1
:       lda     $0F
        jsr     tlmenu
        bcs     @main
        sta     $0F
        tax
        lda     skills,x
        sta     v_skill
        lda     #0
        jsr     meltout
        jsr     off
        jsr     stwet
        clc
        rts
; the title picture; with the plate and the lines of menu mnu, if that is not negative
tlpic:  jsr     stclear
        lda     #0
        sta     sb_m
        lda     #TL_C_R0                ; the picture itself again, where the plates can be
        sta     sb_r
        lda     #TL_O_C0
        sta     sb_c
        lda     #TL_O_C1 - TL_O_C0
        sta     sb_n
        lda     #(TL_M_R1 - TL_C_R0) / 2
        sta     sb_p
        jsr     stburn
        ldx     #0
        jsr     stnames
        ldx     mnu
        bmi     @plain
        lda     #>TL_PRESS              ; the words below give way
        sta     $2006
        lda     #<TL_PRESS
        sta     $2006
        lda     tl_empty+3
        ldy     #TL_PRESSN
:       sta     $2007
        nop
        dey
        bne     :-
@line:  sty     line
        jsr     tlline
        ldy     line
        iny
        tya
        ldx     mnu
        cmp     tm_n,x
        bcc     @line
@plain: ldx     mnu
        inx
        lda     tl_atlo,x
        sta     ptr
        lda     tl_athi,x
        sta     ptr+1
        jsr     stattr
        jsr     stzero
        ldx     #0                      ; the accents: sprites 3 on
@acc:   lda     TL_OAM+1,x
        sta     oam+13,x
        lda     TL_OAM+2,x
        sta     oam+14,x
        lda     TL_OAM+3,x
        sta     oam+15,x
        ldy     mnu
        bmi     @put
        cmp     tm_x0,y                 ; none on the plate
        bcc     @out
        cmp     tm_x1,y
        bcs     @out
        lda     TL_OAM,x
        cmp     tm_y0,y
        bcc     @out
        cmp     #TL_M_R1 * 8 - 1
        bcc     @no
@out:   lda     TL_OAM+2,x              ; with a menu the last colours are the skull's
        cmp     #3
        bne     @put
@no:    lda     #$F0
        bne     :+
@put:   lda     TL_OAM,x
:       sta     oam+12,x
        inx
        inx
        inx
        inx
        cpx     #4 * TL_N
        bne     @acc
        ldy     #2                      ; those colours
        lda     mnu
        bmi     :+
        jsr     tlskull
        ldy     #5
:       ldx     #2
:       lda     tl_last,y
        sta     TL_PAL + 29,x
        dey
        dex
        bpl     :-
        lda     #<TL_PAL
        sta     ptr
        lda     #>TL_PAL
        sta     ptr+1
        jmp     stlight
tl_last:.byte   TL_LAST, $00, $10, $30
tl_atlo:.byte   <TL_AT, <TL_ATM, <TL_ATS, <TL_ATO, <TL_ATC
tl_athi:.byte   >TL_AT, >TL_ATM, >TL_ATS, >TL_ATO, >TL_ATC
; line `line` of the menu into the picture
tlline: jsr     stclear
        ldx     mnu
        lda     tm_lo,x
        sta     ptr
        lda     tm_hi,x
        sta     ptr+1
        lda     tm_col,x
        sta     tcol
        ldy     #0
        ldx     line
        beq     @it
@skip:  lda     (ptr),y
        iny
        cmp     #0
        bne     @skip
        dex
        bne     @skip
@it:    ldx     tcol
        jsr     sttext
        lda     line                    ; what can be chosen in the line itself
        jsr     tlwhat
        beq     @burn
        cmp     #2
        bcc     @look
        beq     @sound
.ifdef HIGHBAR
        cmp     #5
        beq     @view
.endif
        lda     level
        jmp     @digit
@sound: ldy     #<(tm_exp - tm_val)
        lda     v_sound
        beq     @val
        ldy     #<(tm_nes - tm_val)
        bne     @val
.ifdef HIGHBAR
@view:  ldy     #<(tm_tv - tm_val)
        lda     v_low
        beq     @val
        ldy     #<(tm_emu - tm_val)
        bne     @val
.endif
@look:  lda     v_look
@digit: asl
        tay
@val:   lda     #<tm_val
        sta     ptr
        lda     #>tm_val
        sta     ptr+1
        jsr     sttext
@burn:  lda     #2
        sta     sb_m
        ldx     mnu
        lda     line
        asl
        adc     tm_row,x
        pha
        ldy     tm_n0,x
        lda     tm_c0,x
        tax
        pla
        jmp     onepair
; line A of menu mnu, keeps X -> A: 0 only a word, 1 the colours, 2 the sound, 3 the map, 4 the map that was saved, 5 the screen
tlwhat: ldy     mnu
        beq     @main
        cpy     #3
        bne     @other
        cmp     #1
        bcc     @saved
        sbc     #1
@main:  cmp     #2
        beq     @one
        cmp     #3
.ifdef HIGHBAR
        beq     @two
        cmp     #4
        bne     @no
        lda     #5
        rts
@two:
.else
        bne     @no
.endif
        lda     #2
        rts
@saved: lda     #4
        rts
@one:   lda     #1
        rts
@other: cpy     #2
        bne     @no
        cmp     #3
        beq     @r                      ; 3
@no:    lda     #0
@r:     rts
tm_val: .byte   "1", 0, "2", 0, "3", 0, "4", 0, "5", 0, "6", 0, "7", 0, "8", 0, "9", 0
tm_exp: .byte   "EXPANSION", 0
tm_nes: .byte   "NES ONLY", 0
.ifdef HIGHBAR
tm_tv:  .byte   "TV", 0
tm_emu: .byte   "LCD/EMU", 0
TL_MAIN = 6
.else
TL_MAIN = 5
.endif
tm_lo:  .byte   <tm_main, <tm_skill, <tm_skill, <tm_cont
tm_hi:  .byte   >tm_main, >tm_skill, >tm_skill, >tm_cont
tm_n:   .byte   TL_MAIN, 3, 4, TL_MAIN + 1                 ; lines
tm_row: .byte   TL_M_R0, TL_O_R0, TL_O_R0, TL_C_R0
tm_c0:  .byte   TL_M_C0, TL_O_C0, TL_O_C0, TL_M_C0
tm_n0:  .byte   TL_M_C1 - TL_M_C0, TL_O_C1 - TL_O_C0, TL_O_C1 - TL_O_C0, TL_M_C1 - TL_M_C0
tm_col: .byte   10, 8, 8, 10
tm_x0:  .byte   TL_M_C0 * 8, TL_O_C0 * 8, TL_O_C0 * 8, TL_M_C0 * 8
tm_x1:  .byte   TL_M_C1 * 8, TL_O_C1 * 8, TL_O_C1 * 8, TL_M_C1 * 8
tm_y0:  .byte   TL_M_R0 * 8 - 1, TL_O_R0 * 8 - 1, TL_O_R0 * 8 - 1, TL_C_R0 * 8 - 1
tm_cont:.byte   "CONTINUE E1M", 0
tm_main:.byte   "NEW GAME", 0, "LOAD GAME", 0, "COLORS ", 0, "SOUND ", 0
.ifdef HIGHBAR
        .byte   "SCREEN ", 0
.endif
        .byte   "CREDITS", 0
tm_skill:.byte  "HEY, NOT TOO ROUGH", 0, "HURT ME PLENTY", 0, "ULTRA-VIOLENCE", 0, "START AT E1M", 0
; menu X on the title, A = line under the skull -> A = line, carry set: back with B
tlmenu: sta     sel
        stx     mnu
        jsr     off
        lda     #0
        sta     beat
        jsr     tlpic
@wait:  jsr     stframe
        jsr     tlskull
        inc     beat
        jsr     readpad
        ldx     mnu
        lda     new
        and     #$08
        beq     :+
        dec     sel
        bpl     :+
        ldy     tm_n,x
        dey
        sty     sel
:       lda     new
        and     #$04
        beq     :+
        inc     sel
        lda     sel
        cmp     tm_n,x
        bcc     :+
        lda     #0
        sta     sel
:       lda     new
        and     #$40
        bne     @back
        jsr     tlvalue
        bcs     @wait                   ; a line with a choice of its own
        lda     new
        and     #$90
        beq     @wait
        lda     sel
        clc
        rts
@back:  sec
        rts
; left, right and A in a line with a choice of its own.  -> carry set: it is one
tlmany: .byte   LOOKS, 2, 9, 0, 2
tlvalue:lda     sel
        jsr     tlwhat
        tax
        dex                             ; X: which value, Y: how many
        bmi     @no
        ldy     tlmany,x
        beq     @no
@is:    sty     tcol
        jsr     @get
        sta     tt
        lda     new
        and     #$81
        beq     :+
        inc     tt
        lda     tt
        cmp     tcol
        bcc     :+
        lda     #0
        sta     tt
:       lda     new
        and     #$02
        beq     :+
        dec     tt
        bpl     :+
        ldy     tcol
        dey
        sty     tt
:       jsr     @get
        cmp     tt
        beq     @yes
        lda     tt
        cpx     #1
        bcc     @look
        beq     @snd
.ifdef HIGHBAR
        cpx     #4
        beq     @scr
.endif
        sta     level
        jmp     @new
@snd:   jsr     soundsw
        jmp     @new
.ifdef HIGHBAR
@scr:   jsr     vset
        jmp     @new
.endif
@look:  sta     v_look
@new:   lda     sel
        sta     line
        jsr     stoff
        jsr     svset
        jsr     tlline
        lda     #0
        sta     $2006
        sta     $2006
        lda     #$80                    ; the line interrupt exchanges the blocks of tiles
        sta     live
@yes:   sec
        rts
@no:    clc
        rts
@get:   lda     v_look
        cpx     #1
        bcc     @r
        lda     v_sound
        cpx     #1
        beq     @r
.ifdef HIGHBAR
        cpx     #4
        beq     @scr2
.endif
        lda     level
@r:     rts
.ifdef HIGHBAR
@scr2:  lda     v_low
        lsr
        lsr
        lsr
        lsr
        rts
.endif
; the skull beside the line: sprites 1 and 2
tlskull:lda     beat
        and     #16
        lsr
        lsr
        lsr
        tay
        lda     tl_skull,y
        sta     oam+5
        lda     tl_skull+1,y
        sta     oam+9
        lda     #3
        sta     oam+6
        sta     oam+10
        ldx     mnu
        lda     sel
        asl
        adc     tm_row,x
        asl
        asl
        asl
        sec
        sbc     #2
        sta     oam+4
        sta     oam+8
        lda     tm_col,x
        sbc     #3
        asl
        asl
        asl
        sta     oam+7
        adc     #8
        sta     oam+11
        rts

; A: 0 the cartridge's voices, 1 the console's own.  The piece of the title begins again
soundsw:pha
        jsr     stoff
        ldx     #4                      ; the menu's own numbers: the loader takes their place
:       lda     sel,x
        pha
        dex
        bpl     :-
        lda     $0F
        pha
        lda     #0
        sta     music
        lda     #$A1
        jsr     setram
        jsr     mstop
        tsx
        lda     $0107,x
        sta     v_sound
        bne     @nes
        lda     #N_LEVELS + 3 + 12      ; the driver of the cartridge and its tables again
        jsr     kload
        jmp     @go
@nes:   lda     #N_LEVELS
        sta     NESP
        lda     #N_LEVELS + 3 + N_LEVELS
        jsr     kload
        jsr     nespoke
@go:    jsr     song
        jsr     stdry
        pla
        sta     $0F
        ldx     #0
:       pla
        sta     sel,x
        inx
        cpx     #5
        bne     :-
        pla
        rts
; the piece NESP lies in work memory: program at $6000, its song behind it, 34 bytes that belong into the program behind the song.  Bank of the effects, place of the samples
nespoke:lda     #$A1
        jsr     setram
        ldx     NESP
        lda     nes_lo,x
        sta     ptr
        lda     nes_hi,x
        sta     ptr+1
        ldy     #33
:       lda     nes_plo,y
        sta     qtr
        lda     nes_phi,y
        sta     qtr+1
        ldx     #0
        lda     (ptr),y
        sta     (qtr,x)
        dey
        bpl     :-
        lda     #B_NESFX
        sta     $641C
        sta     $6482
        ldx     #7
:       lda     $67A9,x
        clc
        adc     #NESDMC
        sta     $67A9,x
        dex
        bpl     :-
        lda     #$A2
        jmp     setram
.include "nes.inc"
