; save.s: the saved game, one, in the cartridge's battery memory (nes/n8save.s, phase4/saves).  It is the start of the newest level, what was chosen in the menus, and the directory of the saved games.  Part of the bank of the menus.  SPDX-License-Identifier: GPL-2.0-or-later
.importzp s0
KEEP    = $04E0                 ; what outlives a level (docs/COMPACT.md of the rules): health, armor, its kind, bullets, shells, rockets, cells, four times how many can be carried, keys, weapons, the one in hand
.import level
.define SV_ID "DOOM"            ; never change these three
SV_ROOM = 64
SV_SLOTS = 1
SV_LEN  = 62                    ; what the player had at the start of the level, level, difficulty, colours, sound (and 2: the screen), secret map finished, 1: there is a game; then the directory of nes/slots.s
SV_VER  = 2
SV_SHADOW = cr
SV_SEGS = 1
SV_SMALL = 1
.define SV_CODE "SHELL"
SV_FIXED = s0                   ; (the music uses $10 to $1A, the menus $00 to $0F; s0 to s3 are free while nothing is drawn)
SV_FIXED2 = $0130
.include "n8save.s"
sym     = $05C0                 ; the record (console RAM that is free or put aside, nes/slots.s): KEEP as the level began,
s_level = sym + 14
s_skill = sym + 15
s_look  = sym + 16
s_sound = sym + 17
s_secret= sym + 18
s_game  = sym + 19
DIR     = sym + 20              ; six entries of seven bytes
svwhere:lda     #<sym
        sta     sv_p
        lda     #>sym
        sta     sv_p+1
        ldx     #0
        stx     sv_b
        rts
svload: jsr     svwhere                 ; -> carry clear: the record is at `sym`
        jsr     sv_load
        bcs     svend
        eor     #SV_VER                 ; (another version: a test build of before)
        cmp     #1
        jmp     svend
svstore:jsr     svwhere
        jsr     sv_store
svend:  php
        lda     #$A2                    ; the rules' bank again
        jsr     setram
        plp
        rts
; at the start: the colours and the voices chosen last time
svboot: jsr     svload
        bcs     @r
        lda     s_look
        cmp     #LOOKS
        bcs     :+
        sta     v_look
:       lda     s_sound
        and     #1
        sta     v_sound
.ifdef HIGHBAR
        lda     s_sound                 ; bit 1: the screen.  Games saved before there was that choice have 0, the television
        and     #2
        lsr
        bpl     vset
@r:     lda     #0
; the screen: A = 0 television, 1 emulator, and what follows from it
vset:   tax
        beq     :+
        ldx     #7
        lda     #16
:       sta     v_low
        asl
        asl
        sta     v_hudl
        ldy     #0
:       lda     vs_tab,x
        sta     v_on,y
        inx
        iny
        cpy     #7
        bne     :-
        rts
.macro VS L, ON
        .byte   ON, L - 1, L + 1, L / 8, (L - 1) / 4, 128 + (208 - L) * 4, L - 1 + HUD_KEYY
.endmacro
vs_tab: VS      192, $09
        VS      208, $01
.else
@r:     rts
.endif
; what is chosen in the menus has changed
svset:  jsr     dirload
svput:  lda     v_look
        sta     s_look
.ifdef HIGHBAR
        lda     v_low                   ; 0 or 16
        lsr
        lsr
        lsr
        ora     v_sound
.else
        lda     v_sound
.endif
        sta     s_sound
        jmp     svstore
; a level begins
svgame: jsr     stash
        ldx     svpend
        beq     :+
        jsr     restore
:       jsr     dirload
        ldx     #13
@k:     lda     KEEP,x
        sta     sym,x
        dex
        bpl     @k
        lda     level
        sta     s_level
        lda     v_skill
        sta     s_skill
        lda     secret
        sta     s_secret
        lda     #1
        sta     s_game
        jsr     svput
        jsr     unstash
        lda     svpend
        beq     :+
        jmp     follow
:       rts
; -> carry clear: there is a game, and level, v_skill and KEEP are set
svcont: jsr     svload
        bcs     @r
        lda     s_game
        cmp     #1
        bne     @no
        lda     s_level
        sta     level
        lda     s_skill
        sta     v_skill
        ldx     #13
:       lda     sym,x
        sta     KEEP,x
        dex
        bpl     :-
        ldx     #8                      ; (14, 15 and 25 to 31 are the screen's, nes/zp.inc)
        lda     #0
:       sta     KEEP + 16,x
        dex
        bpl     :-
        clc
        rts
@no:    sec
@r:     rts
