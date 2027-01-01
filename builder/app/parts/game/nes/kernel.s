; kernel.s: the fixed bank of the Doom ROM: start, interrupt, order of work in a picture, camera, figures, light, textures, status bar.
; The game (bank B_GAME) says what to show, see interface/MEMORY.md; the tables come from wad2nes.rom.  SPDX-License-Identifier: GPL-2.0-or-later
.include "zp.inc"
.include "data.inc"
.include "levels.inc"
.include "math.inc"
.macpack longbranch
.ifndef RATE
RATE    = 2             ; pictures of the console for a drawn one
.endif
CTRL    = $A8           ; interrupt, sprites of 8 x 16
.ifndef MOST
FARTHER = 128
SHORT   = 7
MOST    = 14            ; things that are looked at for a picture, nearest first, until the records are used up
.endif
.exportzp cb, cr, pad, new, frames, s0
.ifdef NINE
.exportzp t0, t1, t2, t3, t4, t5, t6, t7, s0
.export v_a, dirb
.exportzp px, pz, pa
.endif
.export setbank, setram

.segment "ZEROPAGE"     ; $1B to $5F
pad:    .res 1          ; these five at $1B to $1F are known to the game
new:    .res 1
frames: .res 1
cb:     .res 1          ; program bank and work memory bank of the main program; the interrupt puts them back
cr:     .res 1
nmis:   .res 1
lastn:  .res 1
live:   .res 1          ; 1: the interrupt may touch the screen, 2: with colours
music:  .res 1
tint:   .res 1
fxin:   .res 1          ; effects that wait for the interrupt: next free place, next one to be played
fxout:  .res 1
cntat:  .res 1          ; status bar: place of the field to be written, 0 none
facen:  .res 1          ; face to be written, $FF none
ptr:    .res 2
qtr:    .res 2
; camera of the picture before: that is the one the line unit draws while the finder works on the new one
px:     .res 2          ; engine place, 1/256 m
pz:     .res 2
py:     .res 2          ; 1/128 m
pa:     .res 2
pox:    .res 1          ; corner of its light window
poz:    .res 1
psec:   .res 1
wx:     .res 1          ; corner of the window that lies in the chip
sblk    = wx            ; still pictures (nes/still.s), no level then: block of tiles on the screen
wz:     .res 1
bx_:    .res 2          ; its eye in map units: x, y in 1/8, z in units
by_:    .res 2
bz_:    .res 2
rec:    .res 1          ; next record of the figures, from the last one down
nth:    .res 1          ; which of the nearest things
used:   .res 1          ; slots given away
left1:  .res 1          ; records that stayed free in the last picture and in the one before
left2:  .res 1
s0:     .res 2          ; tables over the distance
s1:     .res 2
s2:     .res 2
s3:     .res 2
s4:     .res 2
pc_:    .res 1          ; a figure: picture, place of its edge and of its middle, 1/distance, lines for 1/8 unit, first and last lines together
xa:     .res 2
xb:     .res 2
z0:     .res 1
z1:     .res 1
vb:     .res 2
b7:     .res 1
halves: .res 1          ; bit 7: two halves, bit 0: the first one is not needed
sm:     .res 1          ; mirrored and colours
p0:     .res 1
p1:     .res 1
.ifdef SEEN                             ; figures that had no dot in front of the walls (chip 753, registers $5F2B and $5F3B)
seen:   .res 2          ; what the chip said in the last interrupt: bit n = record n of the view that was on the screen until then
whb:    .res 1          ; which of the two lists of things belongs to the newest view: 0 or 12
.include "seen.inc"     ; SID, REPN, REPWHO, REPDOT: the rules' places in work memory $A2
.endif
; only while figures are drawn: between the map screen's buffer and the stack, which is nearly empty then
tdl     = $0148         ; 24: how far away a thing is, 1/8 unit, low bytes
near    = $0160         ; numbers of the nearest things
key     = $0170
; and from the end of a view to the next one:
tq      = $0148         ; places that have to change
tt      = $0160         ; what they are to hold
wish    = $0170         ; what all 16 places are to hold
whoid   = $0180         ; the thing that is being drawn
cur     = $0181         ; the thing that is being placed
.assert MOST < 16, error

.segment "BSS"          ; $0345 to $04FF
dira:   .res 2          ; direction that dirb holds
dirb:   .res 32         ; its words for the chip, see turnto
.ifdef CHECK
chk:    .res 2
.endif
fxq:    .res 16         ; effects of the game on their way to the music driver
cwas:   .res 6          ; what the bar shows: bullets for the weapon, health, armor, weapons, bullets, shells
who:    .res 24         ; the thing in every record of the last two views, 255 not to be reported (SEEN)
tdh:    .res 24
tsl:    .res 24
tsh:    .res 24
nnear:  .res 1
slo:    .res 8          ; lines the eight slots are used on
shi:    .res 8
now:    .res 16         ; texture in every place
texok:  .res 1          ; the area for which `now` is known to be complete, 255 none
.ifdef LOADS
texsq:  .res 2          ; and the square of 128 units and the direction
texdir: .res 1
texsec: .res 1          ; the area that tt belongs to
.endif
texat:  .res 1
wrec:   .res 16         ; the weapon's record
wnow:   .res 1
nums:   .res 4          ; numbers on the status bar
mv1:    .res 40         ; words of the moving heights, if there are more than 16
mv2:    .res 40
mq:     .res 16         ; those that changed with the view before, and how many
mqn:    .res 1
.if .defined(REGIONS) .or .defined(LOADS)
mvno:   .res 38
mset:   .res 1          ; set of numbers in use
mstep:  .res 1          ; 1, 2: the pictures after a change of the set
.endif
rounds: .res 2          ; pictures drawn (tests)
late_n: .res 1          ; pictures that came later than planned
late_h: .res 1
level:  .res 1          ; which level of the program, and how it begins: 0 new game, 1 the player keeps what it has, 2 once more after a death
keep:   .res 1
ready:  .res 1          ; hand-over of a finished view: 1 the interrupt is to tell the chip when the time has come
pend:   .res 1          ; 1 the chip has been told and takes it at the end of the picture
taken:  .res 1          ; 1 it has it, and light and textures are in place: the records are free for the next one
tn:     .res 1          ; textures the newest view still needs: how many
ti:     .res 1
troom:  .res 1          ; what still fits before the next view begins, 1/8 KB of cycles
tleft:  .res 1
sending:.res 1          ; 1 the main program sends textures: the interrupt leaves music and hand-over to it
owed:   .res 1          ; 1 it has done so
armed:  .res 1          ; not 0: the line interrupt is to send the textures
early:  .res 1          ; 1 the next view is being worked out already: the interrupt loads light and textures
acct:   .res 1          ; up to which picture of the console the game has been played
ctrl:   .res 1          ; $2000 in the interrupt
palb:   .res 3          ; colours the interrupt is to write: program bank (0 none), address of 32 bytes
.ifdef SWITCHES
swq:    .res 1          ; a switch was pressed during this view
swp:    .res 1          ; those that stay pressed, a bit each
swa:    .res 2          ; the one that springs back: its entry in nes/switch.s, upper byte 0: none
swt:    .res 1          ; and when
.export swq, swp, swa, swt, now, texok, levin, levout
.endif
mln:    .res 1          ; how many entries the melt's list has (nes/melt.s)
mtop:   .res 1          ; $2001 for the lines the figures do not reach, 0: nothing special
mlt:    .res 1          ; the melt's figures: 1 cover, 2 uncover, 128 at the start of the level that comes
MQ_H    = $0100
MQ_L    = $0120
MQ_V    = $0140
cbuf    = $013F                 ; 9: the squares of the status bar's field.  The melt's list has these places too, but never while a field waits
v_look: .res 1          ; set of colours, 0: that of the level
v_sound:.res 1          ; 0: the voices of the cartridge, 1: those of the console alone
secret: .res 1          ; the secret map is finished
.export v_sound, secret, keep
.export ctrl, level, block, v_look, readpad, vsync, late_n, late_h, rounds
.export mln, MQ_H, MQ_L, MQ_V
.exportzp live, tint, nmis, facen, cntat, ptr, qtr, music

block:  .res 1          ; 8 KB of picture memory for tiles and sprites
lv:     .res LV_SIZE    ; what differs from level to level, see nes/levels.py
lv_level = lv + 0       ; program banks: light, textures, loads
lv_texel = lv + 1       ; texels
lv_start = lv + 2       ; start tables, status bar, weapons
lv_tabs = lv + 3        ; tables of the rules
lv_page = lv + 4        ; page of the music driver, upper byte of its address
lv_pageh= lv + 5
lv_music= lv + 6        ; the music itself
lv_nodes= lv + 7        ; walls, 0: they are in picture memory from the start; how many times eight
lv_blk  = lv + 8
lv_x0   = lv + 9        ; origin * 8
lv_y0   = lv + 11
lv_movers=lv + 13
lv_w    = lv + 14       ; squares of the light map
lv_h    = lv + 15
lv_sect = lv + 16
; one file with all nine maps: the start tables are the same for all of them, so are the pictures' tables, in which E1M8 has other pictures (the barons) for the first lv_other numbers; the rest is unpacked
.ifdef NINE
.define STARTB #B_COMMON
.define PICSB #B_PICS
lv_other = lv_texel
.else
.define STARTB lv_start
.define PICSB #B_PICS
.endif
lv_many = lv + 17       ; not 0: the rules move more than 16 heights and name those that changed

t0 = $00
t1 = $01
t2 = $02
t3 = $03
t4 = $04
t5 = $05
t6 = $06
t7 = $07
dv = $08                ; rows a line, texels a dot, first and last line, all * 64
du = $0A
first = $0C
last = $0E
.segment "FIXED"
        jmp     setbank                 ; $E200, $E203: for the game
        jmp     setram
        jmp     sound                   ; $E206
; an effect of the game, A: number.  The music driver needs its own work memory and its own bank for it, which are in place only in the interrupt, so the effect waits for that
sound:
.ifdef SWITCHES
        cmp     #FX_SWITCH              ; a switch was pressed: its picture changes before the next view (nes/switch.s)
        bne     :+
        inc     swq
:
.endif
.ifdef MUSIC
        ldx     fxin
        sta     fxq,x
        inx
        txa
        and     #15
        sta     fxin
.endif
        rts
setbank:sta     cb
        sta     R_BANK
        rts
setram: sta     cr
        sta     R_RAM
        rts

reset:  sei
        cld
        ldx     #$40
        stx     $4017
        ldx     #$FF
        txs
        inx
        stx     $2000
        stx     $2001
        stx     $4010
        stx     $4015
        stx     R_ON
        stx     R_RAM                   ; a short RESET leaves the save memory's window as it was
        jsr     voff
:       bit     $2002
        bpl     :-
        txa
:       sta     $00,x
        sta     $0100,x
        sta     $0200,x
        sta     $0300,x
        sta     $0400,x
        sta     $0500,x
        sta     $0600,x
        inx
        bne     :-
        lda     #$F0
:       sta     oam,x
        inx
        bne     :-
:       bit     $2002
        bpl     :-
        lda     R                       ; the right FPGA file? else a red screen
        cmp     #'M'
        bne     wrong
        lda     R+1
        cmp     #KIND
        beq     boot
wrong:  lda     #$3F
        sta     $2006
        stx     $2006
        lda     #$16
        sta     $2007
        lda     #$3F
        sta     $2006
        stx     $2006
        jmp     *
boot:   lda     #0
        sta     R_CHR
.ifdef NINE
        lda     #128
        sta     mlt
.endif
        jsr     getlevel
        lda     #CTRL
        sta     ctrl
.ifdef SHELL
        lda     keep
        bne     :+
.ifdef NINE
        jsr     shellb
        jsr     $8027                   ; what was chosen last time
.endif
        ldx     #N_LEVELS               ; the tiles of the title take the place of walls
        lda     #B_LOAD
        jsr     setbank
        jsr     $8000
.ifdef NINE
        lda     #N_LEVELS
        jsr     nesl
.endif
        lda     #0
        sta     loaded
.ifdef music_stop
        jsr     song
.endif
        lda     ctrl
        sta     $2000
        jsr     shellb
        jsr     $8000                   ; title and menus: leaves v_skill
.ifdef NINE
        bcc     @new
        ldx     #1                      ; a saved start: the player begins that level with what KEEP holds
        stx     keep
@new:   jsr     getlevel                ; the saved level, or the one of the menu
        lda     #CTRL                   ; the piece of the menus plays on while the level is loaded
        sta     ctrl
        sta     $2000
.else
.ifdef music_stop
        jsr     mute
.endif
        lda     #0
        sta     $2000
        lda     #CTRL
        sta     ctrl
.endif
:
.endif
.ifdef LOADS
.ifdef NINE
        jsr     shellb                  ; "LOADING E1M1", on whenever the loader leaves the picture memory alone (steps 12 and 13)
        jsr     $800F
.endif
        jsr     loadlev
.ifdef NINE
        jsr     vsync
        lda     #0
        sta     $2001
        sta     R_CHR
.endif
.endif
        jsr     screen
        jsr     tables
.ifdef NINE
        jsr     shellb
        jsr     fresh
.else
.ifdef LOADS
        ldx     #16                     ; and texok
.else
        ldx     #14
.endif
        lda     #$FF
:       sta     now,x
        dex
        bpl     :-
        ldx     #5
:       sta     cwas,x
        dex
        bpl     :-
        ldx     #0
        stx     cntat
        stx     fxin
        stx     fxout
        sta     wnow
        sta     facen
        sta     v_weapon
.endif
        lda     #CTRL
        sta     $2000
        lda     #B_GAME
        jsr     setbank
.ifndef SHELL
        lda     keep
        bne     @same
        ldx     #1                      ; how hard: Down held at the start easy, Up hard, else in between (A may still be held from the menu)
        stx     $4016
        dex
        stx     $4016
        ldx     #4
:       lda     $4016
        dex
        bne     :-
        lda     $4016
        ldy     $4016
        ldx     #4
        lsr
        bcs     :+
        ldx     #1
        tya
        lsr
        bcs     :+
        inx
:       stx     v_skill
@same:
.endif
.if .defined(SHELL) .and (.not .defined(NINE))
        lda     #0
        sta     late_n
        sta     late_h
        sta     rounds
        sta     rounds+1
.endif
.ifdef WALK
        jsr     $8000
.else
        ldx     #0
        lda     keep
        cmp     #1
        bne     :+
        inx
:
.ifdef NINE
        lda     lv_page                 ; the level's tables that are read in place: address, A the bank
        sta     GAME_AT
        lda     lv_pageh
        sta     GAME_AT + 1
.endif
        lda     lv_tabs
        jsr     $8006                   ; the game's own start
.ifdef NINE
        lda     keep
        beq     :+
        lsr
        beq     :++
        bne     enter                   ; once more after a death: it is saved already
:       lda     #B_GAME
        jsr     setbank
        jsr     $8009                   ; a new game: KEEP as at its start
:       jsr     shellb
        jsr     $8024
.endif
.endif
enter:  jsr     hudall
        lda     #0
        sta     mqn
.if .defined(REGIONS) .or .defined(LOADS)
        jsr     mvinit
.endif
; the first two pictures are sent whole: every word of both halves of the double buffer gets a value
        jsr     turnn
        jsr     newcam
        jsr     newcam
        lda     v_sec
        sta     psec
.ifdef LOADS
        jsr     needs                   ; all textures of the first place
        jsr     sendtex
.else
@tex:   jsr     texture                 ; all textures of the first place
        bcs     @tex
.endif
        jsr     winall
        lda     #1
        jsr     sendall
        sta     R_SHOW
        lda     W_ON
        sta     R_ON
        jsr     vsync                   ; screen on, all colours black
        lda     #$1E
        sta     $2001
        lda     #1
        sta     live
        lda     #0
        jsr     sendall2
        sta     R_SHOW
        lda     #0
        jsr     sendall2
        sta     R_SHOW
        jsr     vsync
.ifdef NINE
        lda     #$FF                    ; the set of heights here goes out as a whole: `sendall` has half overwritten a change under way
        sta     mset
.else
        jsr     vsync
        jsr     vsync
.endif
.ifdef NINE
        jsr     warm                    ; the heights as they are now, still in the black
        lda     mlt                     ; a new level comes out of it
        beq     :+
        jsr     $801B
:
.endif
        jsr     palette
        lda     #2
        sta     live
        lda     music                   ; back from a menu: it goes on
        bne     :+
        jsr     song
:
.ifdef NINE
        lda     mlt
        beq     :+
        jsr     shellb
        jsr     $801E
:
.endif
        lda     nmis
        sta     lastn
        sta     acct

; ------------------------------------------------------------------ one drawn picture after the other
; A view that was done in the first of its two pictures leaves time: then the next one begins when it is shown, with the newest buttons.  Otherwise the next one begins at once,
; so a dear view can use what the one before has left; light and textures, which must not come before the picture changes, are then loaded by the interrupt.
loop:   sta     $5FF0                   ; marks for time measurement in the emulator
.ifdef SWITCHES
        lda     swq
        ora     swa+1
        beq     :+
        jsr     switch
:
.endif
.ifdef LOADS
        jsr     needs
.endif
        lda     #1
        sta     ready
        lda     nmis
        sec
        sbc     lastn
        cmp     #RATE - 1
        bcc     @wait
        cmp     #RATE
        bcc     :+
        jsr     tardy
:       lda     ready                   ; or the interrupt was faster
        beq     :+
        sta     R_SHOW                  ; the picture is taken when the console finishes the one it shows
        ldx     #0
        stx     ready
        sta     pend
:
.ifndef CHECK
        lda     pox                     ; a jump: the whole window of light, too long for the interrupt
        sbc     wx
        clc
        adc     #3
        cmp     #7
        bcs     @wait
        lda     poz
        sec
        sbc     wz
        clc
        adc     #3
        cmp     #7
        bcs     @wait
        ldx     #1
        lda     pend
        beq     @wait                   ; it is there already
.ifdef LINEIRQ
        lda     tn                      ; new textures have to wait for the end of the picture: the chip calls at line VL + 1, when it has drawn its last one
        beq     @go
        lda     W_END
        sta     $5F3C
        sta     armed
        cli
        bit     R_ON
        bmi     @go                     ; it still draws, so that line is yet to come
        sei
        lda     #0
        sta     $5F3C
        sta     armed
        beq     @wait
@go:
.elseif .defined(LOADS)
        lda     tn                      ; new textures have to wait for the end of the picture
        bne     @wait
.endif
        stx     early
        ldx     nmis
        inx
        txa
        sec
        sbc     acct
        sta     frames
        stx     acct
        sta     $5FF1
        jmp     @game
.endif
.ifdef LOADS
; New textures take the places of old ones.  They are sent between the last line of the old view and the first one of the new; music and everything else the interrupt has to do then comes after them
@wait:  lda     tn
        beq     @there
@told:  lda     taken                   ; that moment is over
        bne     @there
        lda     ready                   ; the interrupt has not told the chip yet
        bne     @told
        bit     R_ON
        bmi     @told
        inc     sending
        jsr     sendtex
        lda     #0
        sta     sending
        lda     owed
        beq     @there
.ifndef LINEIRQ
        lda     #0
        sta     owed
.endif
        lda     #>@there
        pha
        lda     #<@there
        pha
        php
        pha
        pha
        pha
.ifdef LINEIRQ
        jmp     owing
.else
        jmp     music_
.endif
@there: lda     taken
        beq     @there
.else
@wait:  lda     taken
        beq     @wait
.endif
        lda     lastn
        tax
        sec
        sbc     acct
        sta     frames
        stx     acct
        sta     $5FF1
.ifdef CHECK
        jsr     check
.endif
.ifdef LOADS
        jsr     window
.else
        jsr     texture                 ; textures and light for the picture that begins now.  A texture first: written while the chip draws it, it is torn for one picture; light changes only at the far edge of its window
        jsr     window
        jsr     texture
.endif
@game:  sta     $5FF2
        jsr     readpad
.ifdef SHELL
        lda     new
        and     #$10
        beq     @play
.ifdef LINEIRQ
        jsr     unarm
.endif
        jsr     shellb
        jsr     $8003
        ldx     #0
        stx     ready
        stx     pend
        stx     taken
        stx     early
        stx     cntat
        stx     new
.ifdef NINE
        tay                             ; to the title, or a saved game is to be loaded
        bne     @quit
.else
        cmp     #1
        beq     @quit
.endif
        lda     #CTRL
        sta     ctrl
        jsr     screen                  ; the bar may have to stand elsewhere now
        jsr     tables
        jmp     enter
@quit:
.ifndef NINE
        stx     keep
.endif
        jmp     again
@play:
.endif
.ifdef SEEN
        jsr     report
.endif
        lda     #B_GAME
        jsr     setbank
        jsr     $8003
        sta     $5FF3
        lda     v_mode
        jne     over
        jsr     hud
        jsr     counts
:       lda     taken                   ; the chip still holds the picture before
        beq     :-
        lda     #0
        sta     taken
        sta     early
        sta     $5FF6
        jsr     figures
        sta     $5FF4
        jsr     send
        inc     rounds
        bne     :+
        inc     rounds+1
:
.ifdef NINE
        lda     rounds                  ; every eighth view: the squares of the map around the player are known
        and     #7
        bne     :+
        jsr     shellb
        jsr     $800C
:
.endif
        sta     $5FF5
        jmp     loop

.ifdef SEEN
; tells the rules which figures of the last view that is known were hidden altogether.  The interrupt's bits belong to the view on the screen, in the interrupt that changed the view to the one before
report: lda     R + 3                   ; 3: the trial chip 755; the final chips: revision in bits 7 to 4, bit 3 black edges and figures seen
        cmp     #3
        beq     @again
        cmp     #$10
        bcc     @r
        and     #8
        beq     @r
@again: ldy     nmis
        ldx     whb
        lda     left1
        sta     t3
        lda     pend
        beq     @shown
        cpy     lastn
        beq     @r                      ; that would be a view before the last two
        bne     @before
@shown: cpy     lastn
        bne     @have
@before:txa
        eor     #12
        tax
        lda     left2
        sta     t3
@have:  lda     seen
        sta     t0
        lda     seen+1
        cpy     nmis
        bne     @again
        ldy     #4                      ; record 11 to the top
:       asl     t0
        rol
        dey
        bne     :-
        sta     t1
        txa
        clc
        adc     #11
        tax
        lda     #12
        sec
        sbc     t3
        beq     @r
        sta     t3
@l:     asl     t0
        rol     t1
        lda     #0
        rol
        sta     t2
        lda     who,x
        bmi     @next
        cpy     #0
        beq     @new
        cmp     REPWHO - 1,y            ; the other half of the same figure
        bne     @new
        lda     t2
        ora     REPDOT - 1,y
        sta     REPDOT - 1,y
        bpl     @next
@new:   sta     REPWHO,y
        lda     t2
        sta     REPDOT,y
        iny
@next:  dex
        dec     t3
        bne     @l
        sty     REPN
@r:     rts
.endif
; the level is over: 1 the exit was used, the last picture stays for a while; 2 dead and a button pressed.  Then everything from the start
over:   ldx     #2
        stx     keep
.ifdef LINEIRQ
        pha
        jsr     unarm
        pla
.endif
.ifdef NINE
        cmp     #2
        bne     :+
        jsr     melt
        lda     #2
        cmp     #2
:
        jeq     again                   ; once more after a death
        pha
        lda     #B_GAME
        jsr     setbank
        jsr     $8009                   ; what the player takes along: KEEP
.ifdef SWITCHES
        lda     swq                     ; the switch of an exit is seen pressed for a moment
        beq     :++
        lda     #0
        sta     ready
        sta     pend
        sta     early
        jsr     switch
        jsr     needs
        jsr     vsync
        jsr     sendtex
        ldx     #EXITWAIT
:       jsr     vsync
        dex
        bne     :-
:
.endif
        jsr     melt
        jsr     quiet
        ldy     level
        pla
        cmp     #3
        php
        lda     nextl,y
        plp
        bne     :+
        lda     #8                      ; the secret exit: E1M9
:       ldx     #1
        cmp     #N_LEVELS
        bcc     :+
        ldx     #0                      ; the episode is over
        txa
:       pha
        stx     keep
        tay
        bne     :+
        ldy     #N_LEVELS
:       tya
        pha
        cmp     #N_LEVELS
        lda     #0
        adc     #N_LEVELS + 1           ; the page between two maps, or the last page: the same picture, another piece
        pha
        jsr     kload
        pla
        jsr     nesl
        pla
        tay
        ldx     level
        jsr     page
        pla
        sta     level
        jmp     again
nextl:  .byte   1, 2, 3, 4, 5, 6, 7, N_LEVELS, 3
.else
        cmp     #1
        bne     again
.endif
.ifndef NINE
.if N_LEVELS > 1
        jsr     quiet
        jsr     page                    ; intermission, then the next level
        inc     level
        ldx     #1
        lda     level
        cmp     #N_LEVELS
        bcc     :+
        ldx     #0
        stx     level
:       stx     keep
        jmp     again
.endif
        ldx     #0
        stx     keep
.ifdef music_stop
        jsr     mute                    ; the piece of the page has to be loaded first
.elseif .defined(MUSIC)
.ifndef ONEPIECE
        lda     #1                      ; the short piece, it ends by itself
        jsr     tell
.endif
.endif
        ldx     #240
:       jsr     vsync
        dex
        bne     :-
.endif
again:  jsr     quiet
        ldx     #$FF
        txs
.ifndef NINE
        inx
        stx     $2000
        bit     $2002
:       bit     $2002
        bpl     :-
.endif
        jmp     boot

; screen, chip and sound off; the interrupt goes on counting
.ifdef SWITCHES
EXITWAIT = 21
switch: jsr     shellb
        jmp     $8012
.endif
.ifdef NINE
; the old picture disappears under the black drips; the level that comes appears the same way
melt:   lda     #0
        sta     ready
        sta     pend
        sta     early
        jsr     shellb
        jmp     $8018
; one step of it, for the bank of the menus
mlstep: bit     R_ON
        bmi     mlstep
        jsr     figures
        jsr     send
        sta     R_SHOW
shellb: lda     #B_SHELL
        jmp     setbank
mbar:   jsr     hud
        jsr     counts
        jmp     shellb
.endif
.ifdef NINE
quiet:  jsr     shellb
        jmp     quiet_
.segment "SHELL2"
quiet_: jsr     vsync
        lda     #0
        sta     live
; (the music plays on until the loader has the next piece: its step 11)
        sta     $2001
        sta     R_ON
        sta     v_mode
        sta     tint
        sta     ready
        sta     pend
        sta     taken
        sta     early
        rts
.segment "FIXED"
.else
quiet:  jsr     vsync
        lda     #0
        sta     live
.ifndef NINE                            ; (with nine maps the music plays on until the loader has the next piece: its step 11)
        sta     music
.endif
        sta     $2001
        sta     R_ON
        sta     v_mode
        sta     tint
        sta     ready
        sta     pend
        sta     taken
        sta     early
        sta     $4015
.ifdef music_stop
mute:   lda     #0
        sta     music
        lda     #$A1
        jsr     setram
        jsr     music_stop
        lda     #$A2
        jmp     setram
.else
        tax
:       sta     $5586,x                 ; the 16 voices silent
        pha
        txa
        clc
        adc     #8
        tax
        pla
        cpx     #128
        bcc     :-
        rts
.endif
.endif

.ifdef NINE
; from the bank of the menus into another, A: to (ptr), with Y in A and X
farcall:jsr     setbank
        tya
        tax
        jsr     :+
        lda     #B_SHELL
        jmp     setbank
:       jmp     (ptr)
.export farcall
.endif
; the numbers of this level, and its walls into picture memory (screen off).  A block of 1 KB: one half of the bytes of eight walls, 10 bytes a wall, each eight times, 48 places free
.ifdef LOADS
; the walls are made from the map, unless they are still there
loadlev:ldx     level
        inx
.ifndef NINE                            ; (there the game's first contents are loaded too)
        cpx     loaded
        beq     :+
.endif
        stx     loaded
        dex
.ifdef SWITCHES
        lda     #0                      ; no switch is pressed; the level's tables come new
        sta     swp
        sta     swq
        sta     swa+1
.endif
        lda     #B_LOAD
        jsr     setbank
.ifdef NINE
        jsr     $8000
        lda     level
; the tables of piece A are in place.  With the console's own voices its other form takes their place: a program that is part of it (doom/audio-nes)
nesl:   ldy     v_sound
        beq     :+
        sta     NESP
        clc
        adc     #L_NES
        jsr     kload
        jmp     $8021
:       rts
; list A of the loader, for the bank of the menus
kload:  tax
        lda     #B_LOAD
        jsr     setbank
        jsr     $8000
        jmp     shellb
; the driver of the cartridge's voices, or that program
mfx:    ldy     v_sound
        bne     :+
        jmp     music_fx
:       jmp     $6006
mtick:  lda     v_sound
        bne     :+
        jmp     music_tick
:       jmp     $6003
mplay:  ldy     v_sound
        bne     :+
        jmp     music_play
:       jmp     $6000
mstop:  lda     v_sound
        bne     :+
        jmp     music_stop
:       jmp     $6009
NESP    = $01B6
L_NES   = N_LEVELS + 3
.export mstop, kload, song, NESP
.else
        jmp     $8000
:       rts
.endif
.endif
getlevel:
        ldx     level
        lda     #0
        clc
:       dex
        bmi     :+
        adc     #LV_SIZE
        bcc     :-
:       tay
        ldx     #0
:       lda     levels,y
        sta     lv,x
        iny
        inx
        cpx     #LV_SIZE
        bne     :-
.ifndef LOADS
        lda     lv_nodes
        jeq     @r
        jsr     setbank
        lda     #0
        sta     ptr
        sta     t1                      ; block
        sta     $2006                   ; (first write is the upper byte)
        sta     $2006
        lda     #$80
        sta     ptr+1
        lda     lv_blk
        asl
        sta     t0                      ; half blocks to go
        ldy     #0
@block: lda     t1                      ; four blocks of 2 KB in 8 KB
        lsr
        lsr
        lsr
        ora     #$80 | 32               ; $40000 on, and it may be written
        sta     R_CHRW
        lda     t1
        and     #7
        asl
        asl
        bit     $2002
        sta     $2006
        lda     #0
        sta     $2006
        lda     #8
        sta     t2
@node:  ldx     #10
@byte:  lda     (ptr),y
        .repeat 8
        sta     $2007
        .endrepeat
        iny
        bne     :+
        inc     ptr+1
        lda     ptr+1
        cmp     #$C0
        bne     :+
        lda     #$80                    ; on into the next program bank
        sta     ptr+1
        inc     cb
        lda     cb
        sta     R_BANK
:       dex
        bne     @byte
        ldx     #6
        lda     #0
@skip:  .repeat 8
        sta     $2007
        .endrepeat
        dex
        bne     @skip
        dec     t2
        bne     @node
        inc     t1
        dec     t0
        bne     @block
        lda     #0
        sta     R_CHRW
.endif
@r:     rts
levels: .incbin "levels.bin"

.segment "LOWK"
tardy:  inc     late_n
        bne     :+
        inc     late_h
:       rts
vsync:  lda     nmis
:       cmp     nmis
        beq     :-
        rts
.segment "FIXED"

.segment "LOWK"
readpad:lda     pad
        pha
        jsr     @once
@again: sta     t0
        jsr     @once
        cmp     t0
        bne     @again
        pla
        eor     #$FF
        and     pad
        sta     new
        rts
@once:  ldx     #1
        stx     $4016
        dex
        stx     $4016
        ldx     #8
:       lda     $4016
        and     #3
        cmp     #1
        rol     pad
        dex
        bne     :-
        lda     pad
        rts
.segment "FIXED"

; ------------------------------------------------------------------ interrupt: sprites, status bar, colours, music
nmi:    pha
        txa
        pha
        tya
        pha
.ifdef SEEN
        lda     R + $2B                 ; at once: they hold only for the first 1,300 cycles
        sta     seen
        lda     R + $3B
        sta     seen+1
.endif
        lda     live
        jeq     music_
        lda     #0
        sta     $2003
        lda     #>oam
        sta     $4014
        lda     qtr
        pha
        lda     qtr+1
        pha
.ifdef LINEIRQ
        lda     sending                 ; 2: it came in the middle of what follows a load of textures, music perhaps: no bank may change
        lsr
        bne     @lines
.endif
        ldx     facen
        bmi     @scroll
        lda     STARTB
        sta     R_BANK
        lda     facelo,x
        sta     qtr
        lda     facehi,x
        sta     qtr+1
        ldy     #0
.ifdef HIGHBAR
        lda     v_hudl
        ora     #HUD_FACE
        tax
.else
        ldx     #HUDL + HUD_FACE
.endif
@row:   lda     #$23
        sta     $2006
        stx     $2006
        .repeat 3
        lda     (qtr),y
        sta     $2007
        iny
        .endrepeat
        txa
        clc
        adc     #32
        tax
        cpy     #12
        bne     @row
        lda     #$FF
        sta     facen
@scroll:lda     palb
        beq     @lines
        sta     R_BANK
.ifdef NINE
        lda     #COLOURS                ; those of a level stand in work memory
        sta     R_RAM
.endif
        lda     palb+1
        sta     qtr
        lda     palb+2
        sta     qtr+1
        lda     #$3F
        sta     $2006
        ldy     #0
        sty     $2006
        sty     palb
:       lda     (qtr),y
        sta     $2007
        iny
        cpy     #32
        bne     :-
.ifdef NINE
        lda     cr
        sta     R_RAM
.endif
        lda     #0
        sta     $2006
        sta     $2006
@lines: lda     cntat                   ; one field of the status bar: three squares in two rows, or in three from its upper edge on, down to the names
        beq     @still
        ldx     #0
@field: ldy     #$23
        sty     $2006
        sta     $2006
        .repeat 3
        ldy     cbuf,x
        sty     $2007
        inx
        .endrepeat
        clc
        adc     #$20
        cpx     #6
        bcc     @field
        tay
        and     #$20                    ; the names' row is odd
        bne     :+
        tya
        bne     @field
:
        lda     #0
        sta     cntat
@still:
.ifdef NINE
        ldx     mln                     ; the melt's list: address and what to write there
        beq     @none
:       lda     a:MQ_H-1,x              ; (not in page 0)
        sta     $2006
        lda     MQ_L-1,x
        sta     $2006
        lda     MQ_V-1,x
        sta     $2007
        dex
        bne     :-
        stx     mln
@none:
.endif
        pla
        sta     qtr+1
        pla
        sta     qtr
        lda     block
        sta     R_CHR
        lda     ctrl
        sta     $2000
        lda     #0
        sta     $2005
        sta     $2005
        ldx     tint
        lda     masks,x
        sta     $2001
.ifdef NINE
        lda     mtop                    ; no background above the ninth line: nine sprites on line 8 tell when it is over
        beq     @bg
        sta     $2001
        lda     #$20
        ldx     #0
:       dex
        beq     @full
        bit     $2002
        bne     :-
:       dex
        beq     @full
        bit     $2002
        beq     :-
@full:  ldx     #6
:       dex
        bne     :-
        lda     #$1E
        sta     $2001
@bg:
.endif
.ifdef LINEIRQ
        lda     live                    ; a still picture: the chip calls when the next block of tiles is due, whatever the music is doing then
        bpl     :+
        lda     block
        sta     sblk
        lda     #63
        sta     $5F3C
        cli
:
.endif
.ifdef LOADS
        lda     sending
        beq     music_
.ifdef LINEIRQ
        jmp     later
.else
        sta     owed
        jmp     back_
.endif
.endif
music_: lda     music
        beq     @out
        lda     #$A1
        sta     R_RAM
@fx:    ldx     fxout
        cpx     fxin
        beq     @tick
        lda     fxq,x
        pha
        inx
        txa
        and     #15
        sta     fxout
        lda     lv_music
        sta     R_BANK
        pla
        jsr     mfx
        jmp     @fx
@tick:  jsr     mtick
        lda     cr
        sta     R_RAM
@out:   inc     nmis
        lda     pend
        beq     tell
        bit     R_ON
        bpl     @took
        jsr     tardy                   ; one picture more: it was too late
        jmp     tell
@took:
        lda     nmis
        sta     lastn
        lda     #0
        sta     pend
        lda     early
        beq     hasit
stash:  lda     cb
        pha
.ifdef LOADS
        lda     cr
        pha
.endif
        ldx     #2
:       lda     t3,x
        pha
        dex
        bpl     :-
        lda     ptr
        pha
        lda     ptr+1
        pha
.ifdef LINEIRQ
        jsr     either
.elseif .defined(LOADS)
        jsr     window                  ; a view with new textures is never early
.else
        jsr     texture                 ; first, before the lines of the new picture reach the walls
        jsr     window
        jsr     texture
.endif
        pla
        sta     ptr+1
        pla
        sta     ptr
        ldx     #0
:       pla
        sta     t3,x
        inx
        cpx     #3
        bne     :-
.ifdef LOADS
        pla
        sta     cr
        sta     R_RAM
.endif
        pla
        sta     cb
.ifdef LINEIRQ
        lda     sending
        lsr
        bcc     hasit
        jmp     sent
.endif
hasit:  lda     #1
        sta     taken
tell:   lda     ready
        beq     back_
        lda     nmis
        sec
        sbc     lastn
        cmp     #RATE - 1
        bcc     back_
        sta     R_SHOW
        lda     #0
        sta     ready
        lda     #1
        sta     pend
back_:
.ifdef LINEIRQ
        lda     sending
        beq     quit_
        jmp     owing
quit_:
.endif
        lda     cb
        sta     R_BANK
pulls:  pla
        tay
        pla
        tax
        pla
.ifndef LINEIRQ
irq:
.endif
        rti
.ifdef LINEIRQ
.segment "LOWK"
; line VL + 1: the chip has drawn its last line, and the main program is busy with the view after the next one.  Now the textures of the next one go out, as the main program does it when it waits
irq:    pha
        lda     live
        bpl     :+
        jmp     splits
:
        txa
        pha
        tya
        pha
        lda     #0
        sta     $5F3C
        inc     sending
        jmp     stash
sent:   lda     #0
        sta     tn
        sta     armed
; the rest of the picture's interrupt, which had to wait: until it is over `sending` is 2, and an interrupt that comes meanwhile only leaves word in `owed`.  First 0, then the look at `owed`: so none is lost.  An interrupt that comes just before `owing` leaves the main program's bank behind: nothing that needs a switched bank may stand between `sent` and music_ (which selects its own)
owing:  lda     #0
        sta     sending
        ldx     owed
        beq     @q
        sta     owed
        lda     #2
        sta     sending
        jmp     music_
@q:     jmp     quit_
later:  sta     owed
        lsr
        bne     @p
        jmp     quit_
@p:     jmp     pulls
either: lda     sending                 ; 1: called by the line interrupt
        lsr
        bcc     :+
        jmp     sendtex
:       jmp     window
unarm:  lda     armed
        bne     unarm
        rts
.segment "TOP"
; still pictures: the next block of tiles.  The chip calls at dot 337 of the line before, the new tiles are to count from dots 257 to 320 of this one on: 87 to 108 cycles later (here 93, and up to 8 for the instruction that was interrupted)
splits: txa
        pha
        inc     sblk
        ldx     #11
:       dex
        bne     :-
        lda     sblk
        sta     R_CHR
        lsr                             ; block 1, 2, 3 of the four (they begin at a multiple of 4): 127, 191, none
        ror
        ror
        ora     #63
        cmp     #255
        bne     :+
        lda     #0
:       sta     $5F3C
        pla
        tax
        pla
        rti
.endif
masks:  .byte   $1E, $3E, $7E
.segment "LOWK"
facelo: .repeat 11, k
        .byte   <(t_face + k * 12)
        .endrepeat
.segment "FIXED"
facehi: .repeat 11, k
        .byte   >(t_face + k * 12)
        .endrepeat

; ------------------------------------------------------------------ start: screen, tables, music
screen: bit     $2002
        lda     #$3F
        sta     $2006
        lda     #0
        sta     $2006
        lda     #$0F
        ldx     #32
:       sta     $2007
        dex
        bne     :-
        lda     #$20
        sta     $2006
        lda     #0
        sta     $2006
        ldx     W_ROWS                  ; rows the chip draws, then 4 of the status bar
        tay
:       ldy     #32
:       sta     $2007
        dey
        bne     :-
        dex
        bne     :--
        lda     STARTB
        jsr     setbank
        ldx     #0
:       lda     t_hud,x
        sta     $2007
        inx
        cpx     W_BAR                   ; below the bar its ground goes on
        bne     :-
        ldx     #48                     ; attributes of the view
        lda     #0
:       sta     $2007
        dex
        bne     :-
.ifdef HIGHBAR
        ldx     v_low                   ; 0 or 16
:       lda     t_hudat,x
        sta     $2007
        inx
        txa
        and     #15
        bne     :-
.else
:       lda     t_hudat,x
        sta     $2007
        inx
        cpx     #16
        bne     :-
.endif
        rts
palette:ldy     STARTB
        ldx     #>t_pal
        lda     #<t_pal
.ifndef NINE
.ifdef SHELL
        pha
        lda     v_look
        beq     :+
        pla
        jsr     shellb
        jsr     $8009                   ; A, X: where its colours lie
        ldy     #B_SHELL
        pha
:       pla
.endif
.endif
        sta     palb+1
        stx     palb+2
        sty     palb
        jmp     vsync

; X pages from (ptr) to table A, every byte or every second one completes a value
.macro  TABLE   from, table, place, count, group
        lda     #table
        sta     R_TAB
        lda     #<(place)
        sta     R_IX
        lda     #>(place)
        sta     R_IXH
        lda     #<from
        sta     ptr
        lda     #>from
        sta     ptr+1
        ldx     #<(count)
        ldy     #>(count)
        lda     #group
        jsr     copy
.endmacro
tables: lda     STARTB
        jsr     setbank
.ifdef NINE
        lda     #COLOURS                ; the level's own, unpacked by the loader
        jsr     setram
.endif
        TABLE   t_shade, 3, 0, 512, 2
        TABLE   t_colour, 2, 256, 256, 2
        TABLE   t_pair, 4, 0, 64, 4
.ifndef LOADS                           ; with LOADS `needs` sends the sky like any other texture
        TABLE   t_sky, 5, 2048 + 6 * 256, 512, 1
        TABLE   t_skymat, 2, 14 * 4, 8, 2
.endif
.ifdef NINE
        lda     #$A2
        jsr     setram
.endif
.ifdef SHELL
        lda     v_look
        beq     :+
        jsr     shellb
        jsr     $8006
:
.endif
        rts
copy:   sta     t2                      ; YX values of A bytes
        stx     t0
        sty     t1
@v:     ldy     #0
@b:     iny
        cpy     t2
        bcs     @l
        dey
        lda     (ptr),y
        sta     R_D
        iny
        bne     @b
@l:     dey
        lda     (ptr),y
        sta     R_DW
        lda     ptr
        clc
        adc     t2
        sta     ptr
        bcc     :+
        inc     ptr+1
:       lda     t0
        bne     :+
        dec     t1
:       dec     t0
        lda     t0
        ora     t1
        bne     @v
        rts

; the driver's own memory has to be in the window when it is told which piece comes next; A: piece
.if .defined(MUSIC) .and (.not .defined(music_stop))
tell:   pha
        lda     #$A1
        jsr     setram
        pla
        jsr     music_state
        lda     #$A2
        jmp     setram
.endif

song:
.ifdef music_stop
; its page lies in bank 1 since the level was loaded.  Nothing may change the bank meanwhile
        lda     ctrl
        and     #$7F
        sta     $2000
        lda     #$A1
        jsr     setram
        lda     #0                      ; the driver's own memory begins empty, whatever the cartridge held: one of its counters is never set
        tax
:       sta     $7F00,x
        inx
        bne     :-
        ldx     #$20                    ; the page before it ends at $7E1F
:       sta     $7E00,x
        inx
        bne     :-
        lda     #$0F
        sta     $4015
        lda     v_sound
        bne     :+
        lda     lv_music
        sta     musbank
        lda     #0
:       jsr     mplay
        lda     cb
        jsr     setbank
        lda     fxin                    ; effects from before are not played late
        sta     fxout
        inc     music
        lda     #$A2
        jsr     setram
        bit     $2002                   ; no late interrupt
        lda     ctrl
        sta     $2000
.elseif .defined(MUSIC)
        lda     #$A1                    ; the driver's page of work memory
        jsr     setram
        lda     lv_page
        jsr     setbank
        lda     #<$8000
        sta     ptr
        sta     qtr
        lda     lv_pageh
        sta     ptr+1
        lda     #$60
        sta     qtr+1
        ldx     #31
        ldy     #0
:       lda     (ptr),y
        sta     (qtr),y
        iny
        bne     :-
        inc     ptr+1
        inc     qtr+1
        dex
        bne     :-
        tya                             ; its own memory, $7E40 to $7FFF, starts empty whatever the cartridge held
:       sta     $7E40,y
        sta     $7F00,y
        iny
        cpy     #$C0
        bne     :-
:       sta     $7F00,y
        iny
        bne     :-
        lda     #$0F
        sta     $4015
.ifdef musbank
        lda     lv_music
        sta     musbank
.endif
        lda     lv_music                ; also the interrupt's copy: it puts the bank of cb back in the middle of the driver's start
        jsr     setbank
        lda     #0
        jsr     music_play
        lda     fxin                    ; effects from before are not played late
        sta     fxout
        inc     music
        lda     #$A2
        jsr     setram
.endif
        rts

; ------------------------------------------------------------------ camera
; the game's eye becomes the finder's, the finder's the line unit's
eyex:   lda     v_x                     ; x in 1/256 m = (map x - origin) * 4 = (1/8 units - origin * 8) / 2
        sec
        sbc     lv_x0
        tax
        lda     v_x+1
        sbc     lv_x0+1
        lsr
        sta     t1
        txa
        ror
        sta     t0
        rts
eyez:   lda     lv_y0
        sec
        sbc     v_y
        tax
        lda     lv_y0+1
        sbc     v_y+1
        lsr
        sta     t1
        txa
        ror
        sta     t0
        rts
newcam: jsr     eyex
        lda     t0
        sta     px
        lda     t1
        sta     px+1
        jsr     eyez
        lda     t0
        sta     pz
        lda     t1
        sta     pz+1
        lda     v_z
        sta     bz_
        asl
        sta     py
        lda     v_z+1
        sta     bz_+1
        rol
        sta     py+1
        ldx     #3
:       lda     v_x,x
        sta     bx_,x
        dex
        bpl     :-
        lda     v_a
        sta     pa
        lda     v_a+1
        sta     pa+1
        lda     v_sec
        sta     psec
        lda     PICSB                 ; corner of the light window
        jsr     setbank
        lda     pa+1
        sta     t1
        lda     pa
        lsr     t1
        ror
        lsr     t1
        ror
        tax
        lda     wofx,x
        clc
        adc     px+1
        sta     pox
        lda     wofz,x
        clc
        adc     pz+1
        sta     poz
        rts

; t0, t1, A (low, middle, high) times 64 as the next word of table 0
word6:  lsr
        ror     t1
        ror     t0
        ldx     #0
        stx     t3
        ror     t3
        lsr
        ror     t1
        ror     t0
        ror     t3
        lda     t3
        sta     R_D
        lda     t0
        sta     R_D
        lda     t1
        sta     R_DW
        rts
place:  sta     R_IX
        lda     #0
        sta     R_IXH
        sta     R_TAB
        rts
; turnto: direction v_a -> dirb, the words 68, 69, 70, 71, 72 (14 bytes) and 89 to 94 of the chip.  40 cycles if the direction is the same as in the view before, otherwise about 700 from the table
; of a quarter of a turn, or, with NINE, about 1,300 calculated (nes/turn.s, which stands with its sines in a bank)
turnto: lda     v_a
        cmp     dira
        bne     turnn
        lda     v_a+1
        cmp     dira+1
        bne     turnn
        rts
.ifdef NINE
turnn:  lda     v_a+1
        sta     dira+1
        lda     v_a
        sta     dira
        lda     #B_TURN
        jsr     setbank
        jmp     turn
.else
;--- directions.  The table holds 256 of the 1,024 directions, a quarter of a turn: 32 bytes each, words times 64 as the chip takes them.
;    0 dx  3 dz  6 word 70 of the four quarters  14 sine  17 cosine  20 sx  23 sz  26 dx/32  29 dz/32
; The other quarters are the same numbers in other places and with other signs; dx and dz hold a half of sx and sz rounded down, so where that is odd the opposite of dx is one less.
turnn:  lda     #B_TURN
        jsr     setbank
        lda     v_a+1
        sta     dira+1
        and     #3
        sta     t2                      ; quarter
        lda     v_a
        sta     dira
        lsr
        lsr
        lsr
        ora     #$80
        sta     ptr+1
        lda     v_a
        asl
        asl
        asl
        asl
        asl
        sta     ptr
        lda     t2                      ; word 70
        asl                             ; leaves the carry clear
        adc     #6
        tay
        lda     (ptr),y
        sta     dirb+6
        iny
        lda     (ptr),y
        sta     dirb+7
        ldy     t2                      ; the eight words of this quarter
        ldx     tfirst,y
@word:  lda     tplan,x
        stx     t2
        lsr                             ; carry: the opposite
        tay
        lda     tdest,x
        tax
        bcs     @neg
        lda     (ptr),y
        sta     dirb,x
        iny
        lda     (ptr),y
        sta     dirb+1,x
        iny
        lda     (ptr),y
        sta     dirb+2,x
        jmp     @next
@neg:   lda     #0
        sta     t0
        sta     t1
        cpy     #14                     ; sines are plain numbers
        bcc     @half
        cpy     #26
        bcc     @sub
@half:  sty     t3
        tya
        and     #1                      ; 3 and 29 are dz with sz, 0 and 26 dx with sx
        tay
        lda     toddat,y
        tay
        lda     (ptr),y
        and     #$40
        bne     @less
        ldy     t3
        cpy     #26
        bcc     @sub
        lda     t32at-26,y              ; a 32nd: also one less unless the 32nd was whole
        tay
        lda     (ptr),y
        and     #$C0
        bne     @less
        iny
        lda     (ptr),y
        and     #$07
        bne     @less
        ldy     t3
        jmp     @sub
@less:  ldy     t3
        lda     #$C0
        sta     t0
        lda     #$FF
        sta     t1
@sub:   lda     t0
        sec
        sbc     (ptr),y
        sta     dirb,x
        iny
        lda     t1
        sbc     (ptr),y
        sta     dirb+1,x
        iny
        lda     t1
        sbc     (ptr),y
        sta     dirb+2,x
@next:  ldx     t2
        inx
        lda     tdest,x
        bmi     @mask
        jmp     @word
@mask:
        ldx     #5                      ; words 71 and 72 are words 91 and 92 with 15 bits
:       lda     dirb+20,x
        sta     dirb+8,x
        dex
        bpl     :-
        lda     dirb+10
        and     #$1F
        sta     dirb+10
        lda     dirb+13
        and     #$1F
        sta     dirb+13
        rts
toddat: .byte   20, 23                  ; where sx and sz stand
t32at:  .byte   0, 0, 0, 3              ; where dx and dz stand
tfirst: .byte   0, 9, 18, 27
.macro  PLAN p1, p2, p3, p4, p5, p6, p7, p8
        .byte   p1, p2, p3, p4, p5, p6, p7, p8, 0
.endmacro
tplan:  PLAN    0 * 2, 3 * 2, 14 * 2, 17 * 2, 20 * 2, 23 * 2, 26 * 2, 29 * 2
        PLAN    3 * 2, 0 * 2 + 1, 17 * 2, 14 * 2 + 1, 23 * 2, 20 * 2 + 1, 29 * 2, 26 * 2 + 1
        PLAN    0 * 2 + 1, 3 * 2 + 1, 14 * 2 + 1, 17 * 2 + 1, 20 * 2 + 1, 23 * 2 + 1, 26 * 2 + 1, 29 * 2 + 1
        PLAN    3 * 2 + 1, 0 * 2, 17 * 2 + 1, 14 * 2, 23 * 2 + 1, 20 * 2, 29 * 2 + 1, 26 * 2
tdest:  .repeat 4
        .byte   0, 3, 14, 17, 20, 23, 26, 29, $FF
        .endrepeat
.endif
.macro  TRIPLE at
        lda     at
        sta     R_D
        lda     at+1
        sta     R_D
        lda     at+2
        sta     R_DW
.endmacro
; words 64 to 76 without those that never change: the camera before
lines:  lda     #64
        jsr     place
        lda     px
        sta     t0
        lda     px+1
        and     #$3F
        sta     t1
        lda     #0
        jsr     word6
        lda     pz
        sta     t0
        lda     pz+1
        and     #$3F
        sta     t1
        lda     #0
        jsr     word6
        lda     py
        sta     t0
        lda     py+1
        and     #$1F
        sta     t1
        lda     #0
        jsr     word6
        lda     #68
        sta     R_IX
        TRIPLE  dirb                    ; still the direction of the view before
        TRIPLE  dirb+3
        lda     dirb+6
        sta     R_D
        lda     dirb+7
        sta     R_D
        lda     #0
        sta     R_DW
        TRIPLE  dirb+8
        TRIPLE  dirb+11
        lda     pox                     ; word 73: corner of the light window, fog from 1 m on
        and     #$3F
        sta     t0
        lsr
        lsr
        sta     t1                      ; bits 6 to 11 of the word
        lda     t0
        lsr
        ror
        ror
        and     #$C0
        ora     #1
        sta     t0
        lda     poz
        and     #$3F
        asl
        asl
        asl
        asl
        ora     t1
        sta     t1
        lda     poz
        and     #$3F
        lsr
        lsr
        lsr
        lsr
        jsr     word6
        lda     #0                      ; word 74: light beyond the window 21, direction clockwise
        sec
        sbc     pa
        sta     t0
        lda     #0
        sbc     pa+1
        and     #3
        ora     #21 * 4 & $FF
        sta     t1
        lda     #0
        jsr     word6
        lda     #0                      ; word 75: flash
        sta     t0
        lda     v_flash
        and     #$3F
        asl
        sta     t1
        lda     #0
        jmp     word6
; words 86 to 94: the new camera
finder: lda     #86
        jsr     place
        jsr     eyex
        lda     #0
        jsr     word6
        jsr     eyez
        lda     #0
        jsr     word6
        lda     v_z                     ; height * 32: 1/128 m * 32 = units * 64, times 64 = the two bytes, 4 places to the left
        sta     t0
        lda     v_z+1
        sta     t1
        lda     #0
        sta     R_D
        ldx     #4
:       asl     t0
        rol     t1
        dex
        bne     :-
        lda     t0
        sta     R_D
        lda     t1
        sta     R_DW
        jsr     turnto
        .repeat 6, i
        TRIPLE  dirb+14+3*i
        .endrepeat
        rts
; heights that can move: units * 2 * 32 + 1, times 64
; Moving heights.  Up to 16 come with every view.  More: the game names those that changed, v_hh = number * 4 + two bits of the height.  The chip takes its words from two tables in
; turn, so what changed goes into this one and, with the next view, into the other.
.if .defined(LOADS) .or (.not .defined(REGIONS))
.ifdef LOADS
movers: jsr     levin
        jsr     :+
        jmp     levout
:       lda     k_sets
        jne     bysets
        lda     lv_many
.else
movers: lda     lv_many
.endif
        bne     many
few:    lda     #96
        jsr     place
        ldx     #0
:       lda     v_hh,x
        sta     t1
        lda     v_hl,x
        jsr     mshift
        pha
        lda     #$40
        sta     R_D
        pla
        sta     R_D
        lda     t1
        sta     R_DW
        inx
        cpx     lv_movers
        bcc     :-
        rts
.endif
mshift: .repeat 4
        asl
        rol     t1
        .endrepeat
        rts
many:   ldx     #0
@n:     cpx     v_hn
        beq     @old
        lda     v_hh,x
        and     #3
        cmp     #2
        bcc     :+
        ora     #$FC                    ; signed
:       sta     t1
        lda     v_hh,x
        lsr
        lsr
        tay
        lda     v_hl,x
        jsr     mshift
        sta     mv1,y
        lda     t1
        sta     mv2,y
        jsr     mput
        inx
        bne     @n
@old:   ldx     mqn                     ; those of the view before
        beq     @new
:       ldy     mq - 1,x
        jsr     mput
        dex
        bne     :-
@new:   ldx     v_hn
        stx     mqn
        beq     @r
:       lda     v_hh - 1,x
        lsr
        lsr
        sta     mq - 1,x
        dex
        bne     :-
@r:     rts
.ifdef LOADS
mput:   cpy     lv_movers               ; heights that share the number of another are last in the list of the rules
        bcs     mr
        lda     k_sets
        beq     @no
        lda     mstep
        cmp     #1
        beq     mr                      ; the upper half is under way
        lda     mvno,y
        bmi     mr
        bpl     :+
@no:    tya
:
.elseif .defined(REGIONS)
mput:   cpy     #N_MOVERS
        bcs     mr
        lda     mstep
        cmp     #1
        beq     mr                      ; the upper half is under way
        lda     mvno,y
        bmi     mr
.else
mput:   cpy     lv_movers               ; heights that share the number of another are last in the list of the rules
        bcs     mr
        tya
.endif
        clc
        adc     #96                     ; word 96 + number
        jsr     place
mword:  lda     #$40                    ; the word of moving height Y
        sta     R_D
        lda     mv1,y
        sta     R_D
        lda     mv2,y
        sta     R_DW
        lda     #0
mr:     rts
.if .defined(REGIONS) .or .defined(LOADS)
; The numbers of the heights change their meaning from area to area (wad2nes/level.py, regions).  mv1, mv2: the words of all moving heights; mvno: their numbers here.
; Another set takes four views: the lower 32 numbers, the upper 32 (bit `half` of word 76) in the other table, one as always, the lower 32 in that table.  What is in sight is right in all of them.
.ifdef LOADS
bysets: jsr     many
.else
movers: lda     cb
        pha
        jsr     many
        lda     STARTB
        jsr     setbank
.endif
        ldx     mstep
        beq     @look
        inc     mstep
        dex
        beq     @up
        dex
        beq     @end
        lda     #0                      ; 3: the lower ones
        sta     mstep
        jsr     half
        jmp     @both
@up:    lda     #4
        jsr     half
        ldy     #96
:       lda     #0
        sta     R_D
        lda     (ptr),y
        sta     R_D
        tya
        ora     #$80
        and     #$9F
        tay                             ; 96 + k -> 128 + k
        lda     (ptr),y
        sta     R_DW
        tya
        and     #$1F
        ora     #$60
        tay
        iny
        bpl     :-
        bmi     @end
@look:
.ifdef LOADS
        lda     k_setof
        sta     ptr
        lda     k_setof+1
        sta     ptr+1
        ldy     v_sec
        lda     (ptr),y
.else
        ldx     v_sec
        lda     t_setof,x
.endif
        cmp     mset
        beq     @end
        jsr     mvload
        inc     mstep
@both:  jsr     mvlow
.ifdef LOADS
@end:   rts
.else
@end:   pla
        jmp     setbank
.endif
half:   pha
        jsr     mvptr
        lda     #76
        jsr     place                   ; A = 0
        sta     R_D
        pla
        ora     #STYLE & 255
        sta     R_D
        lda     #STYLE >> 8
        sta     R_DW
        lda     #96
        jmp     place
mvptr:  lda     #0
        sta     ptr
        lda     mset
        clc
.ifdef LOADS
        adc     k_sets
.else
        adc     #>t_sets
.endif
        sta     ptr+1
        rts
mvload: sta     mset                    ; numbers of the moving heights in set A
        jsr     mvptr
.ifdef LOADS
        ldy     #160 + 37
.else
        ldy     #160 + N_MOVERS - 1
.endif
:       lda     (ptr),y
        sta     mvno - 160,y
        dey
        cpy     #160
        bcs     :-
        rts
mvlow:  jsr     mvptr
        lda     #96
        jsr     place
        ldx     #0
@k:     txa
        tay
        lda     (ptr),y
        bmi     @fix
        tay
        jsr     mword
        beq     @next
@fix:   lda     #0
        sta     R_D
        txa
        ora     #32
        tay
        lda     (ptr),y
        sta     R_D
        txa
        ora     #64
        tay
        lda     (ptr),y
        sta     R_DW
@next:  inx
        cpx     #32
        bne     @k
        rts
.ifdef LOADS
mvinit: jsr     levin                   ; at the start of the level
        ldx     #37
:       lda     k_mv1,x
        sta     mv1,x
        lda     k_mv2,x
        sta     mv2,x
        dex
        bpl     :-
        lda     #0
        sta     mstep
        lda     k_sets
        beq     levout
        lda     k_start
        jsr     mvload
levout: lda     #$A2                    ; the rules' own bank
        jmp     setram
levin:  lda     #LEVB
        jmp     setram
.else
mvinit: lda     STARTB                ; at the start of the level
        jsr     setbank
        ldx     #N_MOVERS - 1
:       lda     t_move1,x
        sta     mv1,x
        lda     t_move2,x
        sta     mv2,x
        dex
        bpl     :-
        lda     #0
        sta     mstep
        lda     #START_SET
        jmp     mvload
.endif
.endif
; what changes in a picture
send:   jsr     lines                   ; the figures are there already
        jsr     finder
        lda     lv_movers
        beq     :+
        jsr     movers
:
        jmp     newcam
; every word, A = 1: with the heights 32 to 63
sendall2:
:       bit     R_ON
        bmi     :-
sendall:pha
        lda     #0
        jsr     place
        ldx     #128
:       lda     #0
        sta     R_D
        sta     R_D
        sta     R_DW
        dex
        bne     :-
        ldy     #0
        ldx     #RECORDS - 1
        jsr     empty
        jsr     send
        lda     #67
        jsr     hor
        lda     #80
        jsr     hor
        lda     #76
        jsr     place
        pla
        pha
        asl
        asl
        sta     t1
        lda     #0
        sta     R_D
        lda     t1
        ora     #STYLE & 255
        sta     R_D
        lda     #STYLE >> 8
        sta     R_DW
        lda     #96
        jsr     place
.ifdef LOADS
        jsr     levin
        pla
        beq     :+
        lda     #32
:       tax
        ldy     #32
:       lda     k_height,x              ; bit 0: it can move, bit 6 of the lowest byte
        lsr
        lda     #0
        ror
        lsr
        sta     R_D
        lda     k_height,x
        and     #$FE
        sta     R_D
        lda     k_height+64,x
        sta     R_DW
        inx
        dey
        bne     :-
        jmp     levout
.else
        lda     STARTB
        jsr     setbank
        pla
        beq     :+
        lda     #96
:       tax
        ldy     #32
:       lda     t_height,x
        sta     R_D
        lda     t_height+1,x
        sta     R_D
        lda     t_height+2,x
        sta     R_DW
        inx
        inx
        inx
        dey
        bne     :-
        rts
.endif
hor:    jsr     place                   ; the horizon, line 104
        lda     #<(104 * 64)
        sta     R_D
        lda     #>(104 * 64)
        sta     R_D
        lda     #0
        sta     R_DW
        rts
.if .defined(music_stop) .and (.not .defined(NINE))
.segment "LOWK"                 ; behind the shorter music driver
.endif
; ------------------------------------------------------------------ light: 32 x 32 squares around the eye, each at its place modulo 32
.ifdef NINE
.segment "LOWK"                 ; behind the shorter music driver and the samples
.endif
.ifdef LOADS
winall: jsr     levin
        jsr     allrows
        jmp     levout
window: jsr     levin
        jsr     moved
        jmp     levout
allrows:
        lda     pox
.else
winall: lda     pox
.endif
        sta     wx
        lda     poz
        sta     wz
        ldx     #0
:       txa
        pha
        clc
        adc     wz
        jsr     lrow
        pla
        tax
        inx
        cpx     #32
        bne     :-
        rts
.ifdef NINE
.segment "LOWK"                 ; behind the shorter music driver and the samples
.endif
.ifdef LOADS
moved:  lda     pox
.else
window: lda     pox
.endif
        sec
        sbc     wx
        beq     @z
        bpl     :+
        eor     #$FF
        clc
        adc     #1
:       cmp     #12
        jcs     tall
        lda     poz
        sec
        sbc     wz
        bpl     :+
        eor     #$FF
        clc
        adc     #1
:       cmp     #12
        jcs     tall
@x:     lda     pox
        cmp     wx
        beq     @z
        sec
        sbc     wx
        bmi     :+
        lda     wx                      ; to higher x: the column behind the last one
        clc
        adc     #32
        inc     wx
        jsr     lcol
        jmp     @x
:       dec     wx
        lda     wx
        jsr     lcol
        jmp     @x
@z:     lda     poz
        cmp     wz
        beq     @r
        sec
        sbc     wz
        bmi     :+
        lda     wz
        clc
        adc     #32
        inc     wz
        jsr     lrow
        jmp     @z
:       dec     wz
        lda     wz
        jsr     lrow
        jmp     @z
@r:     rts
.ifdef LOADS
tall    = allrows
.else
tall    = winall
.endif
; first and last square of 32 from A on that lie in a map of X squares -> Y, t3 (one behind)
clip:   stx     t3
        tay
        bmi     @neg
        clc
        adc     #32
        cmp     t3
        bcs     :+
        sta     t3
:       rts
@neg:   ldy     #0
        clc
        adc     #32
        bpl     :+
        lda     #0
:       cmp     t3
        bcs     :+
        sta     t3
:       rts
.ifdef LOADS
.include "light.s"
.else
lrow:   cmp     lv_h                ; row A of the map
        bcs     @no
        tax
        lda     lv_level
        jsr     setbank
        lda     lightlo,x
        sta     ptr
        lda     lighthi,x
        sta     ptr+1
        lda     #1
        sta     R_TAB
        txa
        asl
        asl
        asl
        asl
        asl
        sta     t4
        txa
        lsr
        lsr
        lsr
        and     #3
        sta     t5
        lda     wx
        ldx     lv_w
        jsr     clip
        cpy     t3
        bcs     @no
@run:   tya
        and     #31
        ora     t4
        sta     R_IX
        lda     t5                      ; again after the wrap: the place counts on over the end of a row
        sta     R_IXH
:       lda     (ptr),y
        sta     R_DW
        iny
        cpy     t3
        bcs     @no
        tya
        and     #31
        bne     :-
        beq     @run
@no:    rts
lcol:   cmp     lv_w
        bcs     @no
        tax
        and     #31
        sta     t4
        lda     STARTB
        jsr     setbank
        lda     tlightlo,x
        sta     ptr
        lda     tlighthi,x
        sta     ptr+1
        lda     #1
        sta     R_TAB
        lda     wz
        ldx     lv_h
        jsr     clip
        cpy     t3
        bcs     @no
        tya
        lsr
        lsr
        lsr
        and     #3
        sta     t5
        sta     R_IXH
        tya
        asl
        asl
        asl
        asl
        asl
        ora     t4
:       sta     R_IX
        tax
        lda     (ptr),y
        sta     R_DW
        iny
        cpy     t3
        bcs     @no
        txa
        adc     #32
        bcc     :-
        tax
        lda     t5
        adc     #0
        and     #3
        sta     t5
        sta     R_IXH
        txa
        jmp     :-
@no:    rts
.endif

; ------------------------------------------------------------------ textures of the sector: one that is still missing; carry set if there was one
.ifdef LOADS
; needs: which places have to change for the area of the newest view, its square of 128 units and its direction (wad2nes/deal.py; ram.py, far).   sendtex: sends as many of them as fit between two pictures
.ifdef NINE
needs:  jsr     shellb
        jmp     needs_
.segment "SHELL2"
needs_:
.else
needs:
.endif
        lda     #0
        sta     tn
        lda     pz+1
        lsr
        sta     t1
        lda     px+1
        lsr
        sta     t0
        lda     pa                      ; 16 directions, in the upper half
        clc
        adc     #32
        tay
        lda     pa+1
        adc     #0
        sta     t2
        tya
        and     #$C0
        lsr     t2
        ror
        lsr     t2
        ror
        ora     #15
        sta     t2
        ldy     psec                    ; everything was in place when this was last looked at: nothing else writes textures
        cpy     texok
        bne     @new
        lda     t0
        cmp     texsq
        bne     @new
        lda     t1
        cmp     texsq+1
        bne     @new
        lda     t2
        cmp     texdir
        bne     @new
        rts
@new:   lda     t0
        sta     texsq
        lda     t1
        sta     texsq+1
        lda     t2
        sta     texdir
        lda     #$FF
        sta     texok
        jsr     levin
        ldy     psec
        sty     texsec
        lda     f_lo,y
        sta     tt
        lda     f_hi,y
        sta     tt+1
        lda     f_row,y                 ; what is wanted most of the time
        sta     ptr
        lda     #0
        .repeat 4
        asl     ptr
        rol
        .endrepeat
        tax
        lda     ptr
        adc     k_rows
        sta     ptr
        txa
        adc     k_rows+1
        jsr     farwin
        ldy     #15
:       lda     (ptr),y
        sta     wish,y
        dey
        bpl     :-
        lda     tt
        sta     ptr
        lda     tt+1
        jeq     @diff
        jsr     farwin                  ; boxes where it is something else: column, row and direction, each first << 4 | how many - 1
        ldy     #0
        lda     t0
        sec
        sbc     (ptr),y
        cmp     #16                     ; wider areas: the last square goes on
        bcc     :+
        lda     #15
:       jsr     @nib
        sta     t0
        iny
        lda     t1
        sec
        sbc     (ptr),y
        cmp     #16
        bcc     :+
        lda     #15
:       jsr     @nib
        sta     t1
        lda     #2
@more:  clc
        adc     ptr
        sta     ptr
        bcc     :+
        inc     ptr+1
:       ldy     #0
        lda     (ptr),y
        cmp     #$FF
        beq     @end
        tax
        and     #15
        sta     t3
        txa
        lsr
        lsr
        lsr
        lsr
        tax
        iny
@box:
        .repeat 3, k
        lda     .ident(.sprintf("t%d", (k + 2) .mod 3))
        sec
        sbc     (ptr),y                 ; upper half: how far behind the first; lower half: 16 - how many.  Together 16 or more: outside
        sta     t5
        asl
        asl
        asl
        asl
        clc
        adc     t5
        bcs     .ident(.sprintf("@no%d", k))
        iny
        .endrepeat
        lda     (ptr),y
        sta     wish,x
        iny
        dec     t3
        bne     @box
        beq     @all
@no0:   iny
@no1:   iny
@no2:   iny
        iny
        dec     t3
        bne     @box
@all:
        tya
        bne     @more
@nib:   asl
        asl
        asl
        asl
        ora     #15
        rts
@end:   jsr     levin
@diff:  ldx     #0
@l:     lda     wish,x
        beq     @n
        cmp     now,x
        beq     @n
        ldy     tn
        sta     tt,y
        txa
        sta     tq,y
        inc     tn
@n:     inx
        cpx     #16
        bne     @l
        lda     tn
        bne     :+
        lda     psec
        sta     texok
:       jmp     levout
farwin: tax                             ; upper byte of a place in the work memory, its bank in bits 7 to 5
        lsr
        lsr
        lsr
        lsr
        lsr
        ora     #$A0
        jsr     setram
        txa
        and     #$1F
        ora     #$60
        sta     ptr+1
        rts
.ifdef NINE
.segment "LOWK"
.endif
.ifdef NINE
; the rules take their first steps, so that things, monsters and the weapon are there when the picture comes out of the black
warm:   ldx     #0
        stx     new
        lda     mlt                     ; after a pause no time passes
        beq     :+
        inx
:       stx     frames
        lda     #$7F                    ; seven: 40 heights, 16 a view, and four views for another set of them
:       pha
        lda     #B_GAME
        jsr     setbank
        jsr     $8003
        jsr     mlnext
        pla
        lsr
        bne     :-
        rts
.endif
.ifdef NINE
.segment "TOP"
mlnext: jsr     mlstep                  ; and until the chip has taken it: a change of the set of heights counts on the other table in the next view
        jmp     vsync
.segment "LOWK"
.endif
; 32 x 32 dots of few different rows: 32 numbers (times 8), then the rows (ram.py, short)
rowtex: lda     ptr
        clc
        adc     #32
        sta     t4
        lda     ptr+1
        adc     #0
        sta     t5
        lda     troom                   ; it takes a little longer than the others
        sbc     #ROW_T - 1
        bcs     :+
        lda     #0
:       sta     troom
        ldx     #0
@row:   txa
        tay
        lda     (ptr),y
        tay
        .repeat 8
        lda     (t4),y
        sta     R_DW
        iny
        .endrepeat
        inx
        cpx     #32
        bne     @row
        rts
ROW_T   = 4
.ifdef NINE
.segment "FIXED"
.endif
; The large ones first, all at once: about 40 of these units fit before the first line of the next view, the rest is late for the upper lines of one picture.  That was better than
; to leave it for the next view (counted with recorded games: 0.9 pictures a minute with wrong dots against 2.4).  The limit keeps the interrupt from coming twice
SMALL_T = 7                             ; 1/8 KB of cycles for a texture of 16 x 16 and of 32 x 32
BIG_T   = 25
.ifndef ROOM_T
ROOM_T  = 190 + (208 - VL) * 114 / 128
.endif
sendtex:lda     tn
        sta     ti
        lda     #0
        sta     tleft
        lda     #ROOM_T
        sta     troom
@next:  ldy     ti
        bne     :+
        lda     tleft
        bne     @r
        lda     texsec
        sta     texok
@r:     rts
:       dey
        sty     ti
        ldx     tq,y
        lda     sending                 ; at the start of a level there is time
        beq     @fits
        lda     troom
        cpx     #8
        bcs     :+
        sbc     #SMALL_T - 1
        jmp     :++
:       sbc     #BIG_T
:       bcs     :+
        inc     tleft
        bne     @next
:       sta     troom
@fits:  lda     tt,y
        sta     now,x
        tay
        jsr     levin
        lda     #2                      ; four colours
        sta     R_TAB
        txa
        asl
        asl
        sta     R_IX
        lda     #0
        sta     R_IXH
        lda     k_matlo,y               ; the lowest bits of the four together
        sta     t3
        .repeat 4, k
        lda     t3
        and     #$80
        sta     R_D
        lda     .ident(.sprintf("k_mat%d", k)),y
        sta     R_DW
        .if k < 3
        asl     t3
        .endif
        .endrepeat
        lda     #5
        sta     R_TAB
        lda     k_texlo,y
        sta     ptr
        lda     k_texhi,y
        sta     ptr+1
        lda     k_texbk,y
        sta     t3
        and     #63
        jsr     setbank
        jsr     levout
.else
texture:lda     lv_level
        jsr     setbank
        lda     psec                    ; everything of this area was in place when it was last looked at: nothing else writes textures
        cmp     texok
        clc
        beq     @r
        sta     texat
        lda     #<loads
        clc
        adc     psec
        sta     ptr
        lda     #>loads
        adc     #0
        sta     ptr+1
        ldx     #1
        ldy     #0
@l:     lda     (ptr),y
        beq     @n
        cmp     now,x
        bne     @load
@n:     lda     ptr
        clc
        adc     lv_sect
        sta     ptr
        bcc     :+
        inc     ptr+1
:       inx
        cpx     #14
        bne     @l
        lda     texat
        sta     texok
        clc
@r:     rts
@load:  sta     now,x
        tay
        lda     #2                      ; four colours
        sta     R_TAB
        txa
        asl
        asl
        sta     R_IX
        lda     #0
        sta     R_IXH
        .repeat 4, k
        lda     .ident(.sprintf("mat%dlo", k)),y
        sta     R_D
        lda     .ident(.sprintf("mat%dhi", k)),y
        sta     R_DW
        .endrepeat
        lda     #5
        sta     R_TAB
        lda     texlo,y
        sta     ptr
        lda     texhi,y
        sta     ptr+1
        lda     lv_texel
        jsr     setbank
.endif
        ldy     #0
        cpx     #8
        bcs     @big
        txa                             ; 16 x 16: place * 64
        lsr
        lsr
        sta     R_IXH
        txa
        lsr
        ror
        ror
        and     #$C0
        sta     R_IX
:       .repeat 8
        lda     (ptr),y
        sta     R_DW
        iny
        .endrepeat
.ifdef LOADS
        cpy     #64
        bne     :-
        jmp     @next
.else
        cpy     #64
        bne     :-
        sec
        rts
.endif
@big:   sty     R_IX                    ; 32 x 32: 2048 + (place - 8) * 256; bit 3 of the place is the 2048
        stx     R_IXH
.ifdef LOADS
        bit     t3                      ; it repeats itself: ram.py, short
        bmi     @tile
        bvs     @twice
.endif
:       .repeat 8
        lda     (ptr),y
        sta     R_DW
        iny
        .endrepeat
        bne     :-
.ifdef LOADS
        jmp     @next
@twice: ldx     #2
@half:  ldy     #0
:       .repeat 8
        lda     (ptr),y
        sta     R_DW
        iny
        .endrepeat
        bpl     :-
        dex
        bne     @half
        jmp     @next
@tile:  bvc     :+
        jsr     rowtex
        jmp     @next
:       ldx     #2
@part:  ldy     #0
@line:  .repeat 4
        lda     (ptr),y
        sta     R_DW
        iny
        .endrepeat
        dey
        dey
        dey
        dey
        .repeat 4
        lda     (ptr),y
        sta     R_DW
        iny
        .endrepeat
        cpy     #64
        bne     @line
        dex
        bne     @part
        jmp     @next
.else
        sec
        rts
.endif


.segment "FIXED"
.ifdef CHECK
; the self-test of the replayed walk: the chip's checksum of the last picture of every view against a table made with the emulator, from the second round on.
; status bar: wrong pictures / lines too late, rounds / views too late, bus faults / walls without room
.import sums
check:  lda     #B_GAME
        jsr     setbank
        lda     v_count + 2
        beq     @next                   ; the first round only fills the chip
        lda     chk
        asl
        sta     ptr
        lda     chk+1
        rol
        clc
        adc     #>sums
        sta     ptr+1
        ldy     #0
        lda     (ptr),y
        cmp     R + $28
        bne     @bad
        iny
        lda     (ptr),y
        cmp     R + $29
        beq     @good
@bad:   ldx     #0
        jsr     more
@good:  lda     R + $23
        ldx     #1
        jsr     most
        lda     late_n
        ldx     #3
        jsr     most
        lda     R + $25
        ldx     #4
        jsr     most
        lda     R + $21
        beq     @next
        ldx     #5
        jsr     more
@next:  inc     chk
        bne     :+
        inc     chk+1
:       lda     chk
        cmp     #<N_VIEWS
        bne     nomore
        lda     chk+1
        cmp     #>N_VIEWS
        bne     nomore
        lda     #0
        sta     chk
        sta     chk+1
        ldx     #2
        lda     v_count,x
        bne     more
        sta     R_CLR                   ; the counters of the chip start with the second round
        sta     late_n
        sta     late_h
more:   lda     v_count,x
        cmp     #99
        bcs     nomore
        inc     v_count,x
nomore: rts
most:   cmp     #99
        bcc     :+
        lda     #99
:       sta     v_count,x
        rts
.endif
; the numbers of the status bar: one field a view, three squares in two rows, goes to the interrupt when it has changed
.ifdef NINE
counts: jsr     shellb
        jmp     counts_
.segment "SHELL2"
; a level begins: nothing is known to be on the bar or in the places of the textures
fresh:
        ldx     #16                     ; and texok
        lda     #$FF
:       sta     now,x
        dex
        bpl     :-
        ldx     #5
:       sta     cwas,x
        dex
        bpl     :-
        ldx     #0
        stx     cntat
        stx     fxin
        stx     fxout
        sta     wnow
        sta     facen
        sta     v_weapon
        stx     late_n
        stx     late_h
        stx     rounds
        stx     rounds+1
        rts
counts_:lda     cntat
.else
counts: lda     cntat
.endif
        bne     @r
        ldx     #2
@big:   lda     v_ammo,x                ; bullets, health, armor in large digits
        cmp     cwas,x
        bne     @new
        dex
        bpl     @big
        lda     R_OWNED
        cmp     cwas+3
        bne     @arms
        lda     R_AMMO
        cmp     cwas+4
        bne     @few
        lda     R_AMMO+1
        cmp     cwas+5
        bne     @few
@r:     rts
@new:   sta     cwas,x
        jsr     digits
        ldy     #2
@d:     lda     t0,y
        bpl     :+
        lda     #T_BLANK0
        sta     cbuf,y
        lda     #T_BLANK1
        sta     cbuf+3,y
        bne     :++
:       clc
        adc     #T_BIG
        sta     cbuf,y
        adc     #10
        sta     cbuf+3,y
        adc     #10
:       sta     cbuf+6,y
        dey
        bpl     @d
        lda     hudcol,x
@at:
.ifdef HIGHBAR
        clc
        adc     v_hudl
.endif
        sta     cntat
        rts
@arms:  sta     cwas+3                  ; bit n: weapon n, which is number n + 1 on the bar
        lsr
        ldy     #0
@a:     lsr
        pha
        tya
        bcc     :+
        adc     #5                      ; the light one, six further on
        clc
:       adc     #T_ARMS
        sta     cbuf,y
        pla
        iny
        cpy     #6
        bne     @a
        lda     #HUDL + HUD_ARMS + 32
        jmp     @at
@few:   lda     R_AMMO
        sta     cwas+4
        jsr     digits
        ldy     #2
:       lda     t0,y
        clc
        adc     small0,y
        bcc     :+
        lda     #T_BLANK1
:       sta     cbuf,y
        dey
        bpl     :--
        lda     R_AMMO+1
        sta     cwas+5
        jsr     digits
        ldy     #2
:       lda     t0,y
        clc
        adc     small1,y
        bcc     :+
        lda     #T_BLANK1
:       sta     cbuf+3,y
        dey
        bpl     :--
        lda     #HUDL + HUD_SMALL + 32
        jmp     @at
hudcol: .byte   HUDL + HUD_AMMO, HUDL + HUD_HEALTH, HUDL + HUD_ARMOR
small0: .byte   T_SMALL00, T_SMALL01, T_SMALL02
small1: .byte   T_SMALL10, T_SMALL11, T_SMALL12
digits: ldy     #$FF                    ; A -> t0, t1, t2: digits, $FF where nothing is shown.  255: nothing at all.  Keeps X
        sty     t0
        sty     t1
        sty     t2
        cmp     #255
        beq     @r
        iny
:       cmp     #100
        bcc     :+
        sbc     #100
        iny
        bne     :-
:       cpy     #0
        beq     :+
        sty     t0
:       ldy     #0
:       cmp     #10
        bcc     :+
        sbc     #10
        iny
        bne     :-
:       sta     t2
        cpy     #0
        bne     :+
        bit     t0
        bmi     @r
:       sty     t1
@r:     rts
.ifdef NINE
.segment "FIXED"
.endif

.include "figures.s"
.if N_LEVELS > 1
.ifdef NINE
.include "still.s"
.include "melt.s"
.else
.include "page.s"
.endif
.endif
.ifdef LOADS
.segment "BSS"
loaded: .res 1          ; level + 1 whose walls lie in picture memory
.endif
.ifdef NINE
pict:   .res 1          ; picture of the thing in project
svpend: .res 1          ; a saved game to be loaded: place + 1; bit 7: one was saved in this pause
.export svpend
.endif
.segment "LOWK"
voff:   lda     #$78                    ; RESET does not stop the chip's voices: all sixteen volumes to 0.  X stays 0 for the caller
:       tax
        lda     #0
        sta     $5586,x
        txa
        sec
        sbc     #8
        bcs     :-
        bit     $2002
        ldx     #0
        rts
.segment "VECTORS"
        .addr   nmi, reset, irq
