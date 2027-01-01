; SPDX-License-Identifier: GPL-2.0-or-later
; scene.s: calls of the kernel and the picture it is to draw, $0500-$05FF (interface/MEMORY.md); part of game.s.  GPL-2.0-or-later
v_x     = $0500
v_y     = $0502
v_z     = $0504
v_a     = $0506
v_sec   = $0508
v_n     = $0509
v_weapon = $050A
v_wx    = $050B
v_wy    = $050C
v_flash = $050D
v_tint  = $050E
v_face  = $050F
v_ammo  = $0510
v_health = $0511
v_armor = $0512
v_mode  = $0513
v_skill = $0514                         ; asked for before game_init: 0 as compiled, else 1 easy, 2 medium, 4 hard
v_kills = $0515                         ; for the page after the level: killed, of; items, of; secrets, of; time in 1/35 s (16 bits)
v_time  = $051B
v_hn    = $051D                         ; more than 16 heights that move: how many stand in v_hl, v_hh this time
v_hl    = $0520
v_hh    = $0530
t_xl    = $0540
t_xh    = $0558
t_yl    = $0570
t_yh    = $0588
t_zl    = $05A0
t_zh    = $05B8
NT      = 24
DARK    = 136                           ; light of an area below which figures take the dark colours
NKEEP   = 14                    ; hp .. weapon: health, armour, ammunition, keys, weapons stand side by side
.assert weapon - hp = NKEEP - 1, lderror, "NKEEP"
; Before a start the loader has written the first contents of work memory bank GRAM and the banks of the map.  m0, m1 = address of the level's file, A = its program bank.  X = 0: new game, else the player gets what stands in KEEP
game_init:
        ldx     #0
game_start:
        pha
        lda     #GRAM
        jsr     setram
        pla
        sta     tbank
        lda     m0
        sta     tbase
        lda     m1
        sta     tbase+1
        txa
        pha
        lda     v_skill
        bne     :+
        lda     skill                   ; bit of the level of difficulty, from the compiler: 1, 2, 4
:       jsr     g_init
        pla
        beq     @new
        ldx     #NKEEP-1
:       lda     KEEP,x
        sta     hp,x
        dex
        bpl     :-
        lda     #0                      ; keys are for one level (and so are the powers)
        sta     keys
        lda     weapon
        sta     wnext
        jsr     wready
@new:   ldx     #0                      ; count what there is
        stx     totk
        lda     skill
        lsr
        tax
        lda     xtoti,x                 ; (not all of them need be here)
        sta     toti
        ldx     #0
        stx     tots
@c:     lda     sspec,x
        cmp     #9
        bne     :+
        inc     tots
:       inx
        bne     @c
        stx     v_mode
        ldy     #0                      ; monsters of this difficulty: from the map's own list, because on maps with many most have no record yet
        ldx     nliv
        beq     @cm
        WIN     #LIVB
@cl:    lda     mslot-1,x
        cmp     #$FF                    ; of another difficulty (GONE in crowd.s)
        beq     :+
        lda     r_flag-1,x              ; kind in bits 4 to 6: 0 lies there, 7 a barrel
        and     #$70
        beq     :+
        cmp     #$70
        beq     :+
        iny
:       dex
        bne     @cl
        WIN     #GRAM
@cm:    sty     totk
        ldx     #MO-1
        lda     #0
:       sta     mbear,x
        dex
        bpl     :-
        sta     knew
        lda     #$FF
        sta     lastsec
        sta     moved
        jmp     g_scene
game_forget:                            ; somebody else has written on CBANK: no lists any more
        lda     #GRAM
        jsr     setram
        jmp     far_forget
game_keep:                              ; what outlives the level: KEEP + 0 health, armour, 4 ammunition, keys, weapons, ... (NKEEP bytes from hp on), + 16 the numbers for the page ($0515 to $051C), + 24 difficulty
        lda     #GRAM
        jsr     setram
        ldx     #NKEEP-1
:       lda     hp,x
        sta     KEEP,x
        dex
        bpl     :-
        ldx     #7
:       lda     v_kills,x
        sta     KEEP+16,x
        dex
        bpl     :-
        lda     skill
        sta     KEEP+24
        rts
game_view:
        lda     #GRAM
        jsr     setram
        lda     v_mode                  ; 1, 3: over, everything stands still
        lsr
        bcc     :+
        rts
:
        lda     knew                    ; a short tap counts too
        ora     hands
        sta     hands
        lda     kpad
        ora     knew
        sta     pad
        lda     dead                    ; dead and a button: again from the start
        beq     :+
        lda     vh+1
        cmp     #7
        bcs     :+
        lda     knew
        and     #$D0
        beq     :+
        lda     #2
        sta     v_mode
:       lda     kframes
        beq     @go
        cmp     #5                      ; no more than 4 at once
        bcc     :+
        lda     #4
:       jsr     g_run
@go:    jsr     g_scene
        ldy     nsnd                    ; sounds of this call
        beq     @r
@s:     dey
        ldx     snds,y
        lda     sfxno,x
        bmi     :+
        tya
        pha
        lda     sfxno,x
        jsr     music_fx
        pla
        tay
:       tya
        bne     @s
@r:     rts

; ------------------------------------------------------------------ the picture
g_scene:
        ; heights
        lda     #0
        sta     v_hn
        lda     hlate
        ora     moved
        beq     @sec
        ldx     vmn
        beq     @sec
        cpx     #17
        jcs     manyh
@h:     dex
        ldy     vmsec,x
        lda     vmwhat,x
        beq     :+
        lda     secc,y
        jmp     :++
:       lda     secf,y
:       jsr     tounits
        sta     v_hl,x
        tya
        sta     v_hh,x
        txa
        bne     @h
@sec:
held:   lda     psec
        sta     v_sec
        cmp     lastsec
        bne     @row
        lda     px+2                    ; (large areas are seen in cells of 256 units)
        eor     lcell
        and     #$F8
        bne     @row
        lda     py+2
        eor     lcell+1
        and     #$F8
        beq     @near
@row:   lda     psec
        sta     lastsec
        lda     px+2
        sta     lcell
        lda     py+2
        sta     lcell+1
        jsr     far_row
        bcc     @near
        inc     sview
        dec     strain
        inc     rscan
        lda     #$FF                    ; (near.s: who lies in sight now?)
        sta     nkey+2
@near:  jsr     turns
        jsr     far_near                ; and what the page shows besides the picture (board.s)
        jmp     things
; more than 16 heights: only those that have changed, at most 16 a call: low byte; number * 4 + bits 8 and 9
manyh:  ldy     #0
        sty     hlate
@h:     dex
        bmi     held
        ldy     vmsec,x
        lda     vmwhat,x
        beq     :+
        lda     secc,y
        jmp     :++
:       lda     secf,y
:       cmp     vmold,x
        beq     @h
        ldy     v_hn
        cpy     #16
        bcs     @full
        sta     vmold,x
        jsr     tounits
        sta     m0
        tya
        and     #3
        sta     m1
        txa
        asl
        asl
        ora     m1
        ldy     v_hn
        sta     v_hh,y
        lda     m0
        sta     v_hl,y
        inc     v_hn
        jmp     @h
@full:  inc     hlate                   ; the rest the next time
        jmp     held
; ---- things
things: inc     scp
        lda     #0
        sta     calm
        jsr     statics
        lda     yaw+1                   ; the borders of this very picture
        ldy     #1                      ; (the low byte of yaw is left out)
        jsr     edges
        lda     yaw+1                   ; turned by less than 5 degrees, or the choice is new: half of those that stand still will do
        sec
        sbc     yawold
        clc
        adc     #3
        cmp     #7
        bcs     :+
        inc     calm
:       lda     yaw+1
        sta     yawold
        jsr     far_sieve               ; who is in it (many.s)
        ldy     scn
        sty     nleft
        lda     nstat
        sta     scn
@q:     ldy     nleft
        beq     @mis
        dec     nleft
        lda     tfar
        cmp     cdis-1,y
        lda     cdis-1,y
        bcs     :+
        cmp     #TRIAL
        bcc     @q
:       sta     fd
        ldx     cand-1,y
        jsr     put1
        jmp     @q
@mis:   ANY     iskind, NMIS            ; fireballs
        beq     @fx
        ldx     #NMIS-1
@m:     lda     iskind,x
        beq     @mn
        lda     isxl,x
        sta     dx
        lda     isxh,x
        sta     dx+1
        lda     isyl,x
        sta     dy
        lda     isyh,x
        sta     dy+1
        lda     isz,x
        sta     m0
        ldy     iskind,x                ; 1, 2, 3 -> places 2, 4, 6
        beq     @mn
        tya
        asl
        tay
        lda     epl,y
        tay
        lda     tics
        and     #4
        beq     :+
        iny
:       lda     plst,y
        jsr     put2
@mn:    dex
        bpl     @m
@fx:    ANY     fxk, NFX                ; short pictures
        jeq     vfull
        ldx     #NFX-1
@f:     lda     fxk,x
        beq     @fn
        sta     m1
        lda     fxxl,x
        sta     dx
        lda     fxxh,x
        sta     dx+1
        lda     fxyl,x
        sta     dy
        lda     fxyh,x
        sta     dy+1
        lda     fxz,x
        sta     m0
        lda     fxt,x                   ; tics left -> how far on
        cmp     #18
        bcc     :+
        lda     #17
:       tay
        lda     fxage,y
        ldy     m1
        cpy     #2                      ; (blood has three pictures)
        bne     :+
        cmp     #3
        bcc     :+
        lda     #2
:       cpy     #3
        bcc     :+
        cpy     #4
        beq     :+
        clc
        adc     #2                      ; a fireball that bursts: from its third picture on
        cmp     #5
        bcc     :+
        lda     #4
:       dey
        clc
        adc     epl,y
        tay
        lda     plst,y
        jsr     put2
@fn:    dex
        bpl     @f
        jmp     vfull
; the borders of the picture (39 degrees to either side, half its width / 160 = tangent): B, D of the calculator so that A * B - C * D > 0 before them, with A = dx, C = dy: high bytes, the low ones are 0
FOV     = 28                            ; 256 steps a turn
edges:  sta     m0                      ; A = direction, Y = steps it may turn to the left
        tya
        clc
        adc     #FOV
        adc     m0
        pha
        jsr     sin8
        sta     edge                    ; left: sin, cos
        pla
        clc
        adc     #64
        jsr     sin8
        sta     edge+1
        lda     m0                      ; right: -sin, -cos
        clc
        adc     #128 - FOV
        pha
        jsr     sin8
        sta     edge+2
        pla
        clc
        adc     #64
        jsr     sin8
        sta     edge+3
        lda     #$80
        sta     CA
        sta     CC
        lda     #0
        sta     CB
        sta     CD
        rts
.segment "FIXED"
sin8:   tay                             ; sine of A, 256 a turn -> -127..127
        asl
        asl
        cpy     #0
        php
        tax
        tya
        and     #64
        beq     :+
        txa
        eor     #$FF
        tax
:       lda     sinq,x
        lsr
        plp
        bpl     :+
        eor     #$FF
        clc
        adc     #1
:       rts
.segment "GAME"

; who sleeps, barrels and what lies where the map put it keeps the first places of the list.  Which: found again only when the player has moved 64 units or turned by 11 degrees, or the region, the square
; or the things have changed (sdirty: then all are written anew), and not in a call with a shot.  Pictures in turn every 8 tics
TURN    = 16                             ; steps of 256 a turn for which a choice is good
statics:lda     tics
        lsr
        lsr
        lsr
        cmp     sanim
        beq     :+
        sta     sanim
        jsr     inturn
:       lda     sall
        bne     @ask
        lda     yaw+1
        eor     squart
        and     #256 - TURN
        bne     @view
        lda     px+2
        eor     spos
        and     #$FE
        bne     @view
        lda     py+2
        eor     spos+1
        and     #$FE
        bne     @view
@ask:   lda     sdirty
        ora     sview
        bne     @some
@u:     jmp     halfs
@view:  inc     sview
@some:  lda     strain
        bmi     @u                      ; (more than $80: a row of the table, a noise, aiming: not in this view at all)
        bne     @late
        lda     work
        bmi     @late
        cmp     #WORKV-10
        bcc     @late
        lda     rbud                    ; a full call: later, but not for ever
        cmp     rbmax
        bcs     @make
@late:
        inc     swait
        lda     swait
        cmp     #3
        bcc     @u
@make:  lda     yaw+1
        sta     squart
        lda     px+2
        sta     spos
        lda     py+2
        sta     spos+1
        lda     yaw+1
        and     #256 - TURN
        ldy     #TURN
        jsr     edges
        lda     #0
        sta     swait
        sta     sview
        inc     calm
        lda     sdirty
        beq     :+
        lda     #0
        sta     sdirty
        sta     nstat
:       jsr     far_pick                ; which of them stay, which are new?
        ldy     nstat
        beq     @more
@o:     dey
        bmi     @more
        lda     marks,y
        bne     @o
        ldx     nadd
        beq     @less
        dex
        stx     nadd
        sty     sl
        lda     adds,x
        jsr     putst
        ldy     sl
        jmp     @o
@less:  sty     nleft
        jsr     shrink                  ; the last one comes here
        ldy     nleft
        jmp     @o
@m:     dex
        stx     nadd
        ldy     nstat
        inc     nstat
        sty     sl
        lda     adds,x
        jsr     putst
@more:  ldx     nadd
        bne     @m
        stx     sless
        rts
; thing A of those that stand still to place sl of the list
putst:  tax
        ldy     sl
        sta     sid,y
        lda     #0
        sta     sdist,y                 ; (asked at once)
        sta     m2
        txa
        bmi     @t
        lda     tkind,x
        cmp     #8
        bcs     @t
        lda     mflag,x
        bpl     @dead
        jsr     stpic
        bcc     @put
@none:  lda     #$FF                    ; (no picture)
        sta     m1
        bne     @put
@dead:  ldy     mst,x
        lda     st_frame,y
        ldy     tkind,x
        clc
        adc     kfr,y
        tay
        lda     frp,y
        sta     m1
        jmp     @put
@t:     ldy     tkind,x
        lda     kpn-32,y
        bmi     @none
        lda     kpl-32,y
        tay
        lda     plst,y
        sta     m1
@put:   ldy     sl
        lda     m1
        sta     kpic,y
        jmp     putat
; half of the sleepers in the list each time: which side is seen, which foot
halfs:
        ldy     nstat
@u:     dey
        bmi     @ur
        ldx     sid,y
        bmi     @u
        tya
        eor     scp
        lsr
        bcs     @u
        lda     mflag,x
        bpl     @u
        sty     nleft
        jsr     stpic
        ldy     nleft
        bcs     @u
        lda     m1
        sta     kpic,y
        lda     t_flag,y
        and     #DARKER | LIES | HID
        ora     m2
        sta     t_flag,y
        jmp     @u
@ur:    rts
inturn: ldy     nstat                   ; pictures in turn
@t:     dey
        bmi     @tr
        ldx     sid,y
        bpl     @t
        sty     nleft
        ldy     tkind,x
        beq     @t1
        lda     kpn-32,y
        beq     @t1
        bmi     @t1
        sta     m1
        txa
        clc
        adc     sanim
        and     m1
        clc
        adc     kpl-32,y
        tay
        lda     plst,y
        ldy     nleft
        sta     kpic,y
@t1:    ldy     nleft
        bpl     @t
@tr:    rts
fxage:  .byte   3, 3, 3, 3, 3, 2, 2, 2, 2, 1, 1, 1, 1, 0, 0, 0, 0, 0

; A (2 units over the local 0) -> A low, Y high byte in units.  keeps X
tounits:
        cmp     dpk                     ; deep pits of a level that is too high: their heights come from a table
        bcc     @deep
        asl
        bcs     @h
        adc     lvz
        sta     m3
        lda     lvz+1
        adc     #0
        tay
        lda     m3
        rts
@h:     clc
        adc     lvz
        sta     m3
        lda     lvz+1
        adc     #1
        tay
        lda     m3
        rts
@deep:  tay
        lda     dpt,y                   ; how much deeper than it seems
        sta     m3
        tya
        asl
        sec
        sbc     m3
        sta     m3
        lda     #0
        sbc     #0
        tay
        clc
        lda     m3
        adc     lvz
        sta     m3
        tya
        adc     lvz+1
        tay
        lda     m3
        rts

; thing X, which is in the picture at the distance fd, into the list
put1:   txa
        bmi     @still
        lda     tkind,x
        cmp     #7
        bcc     @mi
@still:
@in:    ldy     tkind,x
        cpy     #7                      ; a barrel: at rest or bursting
        bne     @lie
        ldy     mst,x
        lda     st_frame,y
        clc
        adc     kfr+7
        tay
        lda     frp,y
        jmp     @pic
@lie:   lda     kpn-32,y
        bmi     @no3
        sta     m1                      ; pictures in turn, 6 tics each
        beq     :+
        stx     m2
        lda     tics
        lsr
        lsr
        lsr
        clc
        adc     m2
        and     m1                      ; (numbers of pictures are 2, 4, 8: taken as mask)
:       clc
        adc     kpl-32,y
        tay
        lda     plst,y
@pic:   cmp     #$FF                    ; a barrel that is no more
        beq     @no3
        sta     m1
        lda     #0
        sta     m2
        jmp     putout
@no3:   rts
; a monster: from which side?
@mi:    ldy     mst,x                   ; its frame
        lda     st_frame,y
        jsr     frame
        bcs     @no3
        jeq     putout
        jsr     side
        jmp     putout
; picture of X, which stands still: m1, m2; carry set: none.  Keeps X
stpic:  lda     tkind,x
        cmp     #7
        beq     @bar
        txa                             ; shifts from foot to foot
        asl
        asl
        adc     tics
        lsr
        lsr
        lsr
        lsr
        and     #1
        jsr     frame
        bcs     @q
        bne     side
@q:     rts
@bar:   lda     tics
        lsr
        lsr
        lsr
        and     #1
        clc
        adc     #6                      ; (its pictures at rest come after those of the burst)
; frame A of X -> m1 (first side), m2 = 0; bearing; Z set: it has one side only; carry set: no picture
frame:  ldy     tkind,x
        clc
        adc     kfr,y
        tay
        lda     frp,y
        cmp     #$FF
        beq     @r
        sta     m1
        lda     #0
        sta     m2
        lda     frr,y                   ; 0 one picture, 1 five sides, 2 eight
        sta     last
        beq     @c
        lda     mbear,x                 ; bearing: new every eighth call, for each in its turn
        beq     @new
        txa
        eor     scp
        and     #7
        bne     @have
@new:   jsr     tobear
@have:  lda     last
@c:     clc
@r:     rts
; the side from which X is seen -> m1, m2; carry clear
side:   lda     mbear,x
        sec
        sbc     mang,x
        clc
        adc     #144
        .repeat 5
        lsr
        .endrepeat
        ldy     last
        cpy     #2
        beq     :+
        tay
        lda     sides,y
        bpl     :+
        and     #$7F
        ldy     #$80
        sty     m2
:       clc
        adc     m1
        sta     m1
        rts
putout: jsr     slot
        bcs     putr
putat:  ldy     sl
        lda     m1
        sta     t_pic,y
        clc
        lda     txl,x
        adc     lvx
        sta     t_xl,y
        lda     txh,x
        adc     lvx+1
        sta     t_xh,y
        clc
        lda     tyl,x
        adc     lvy
        sta     t_yl,y
        lda     tyh,x
        adc     lvy+1
        sta     t_yh,y
        lda     tz,x
        jsr     tounits
        sty     m0
        ldy     sl
        sta     t_zl,y
        lda     m0
        sta     t_zh,y
        lda     tsec,x
        tay
        lda     slight,y
        cmp     #DARK
        lda     m2
        bcs     :+
        ora     #DARKER
:       cpx     #128
        bcs     @li
        tay
        lda     mflag,x
        lsr
        tya
        bcc     @lv
        ora     #HID
@lv:    ldy     mflag,x                 ; F_STILL, F_LIVE
        cpy     #F_LIVE
        bcs     :+
@li:    ora     #LIES
:       ldy     sl
        sta     t_flag,y
        txa
        sta     sid,y
putr:   rts
.segment "FIXED"
; a place Y (sl) in the list for something at the distance fd: the next one; when all are taken that of the farthest, if it is farther.  Carry set: none.  Keeps X
slot:   ldy     scn
        cpy     #NT
        bcs     @full
        inc     scn
        cpy     #NT-1
        jmp     @set
@full:  lda     fd
        cmp     dfar
        bcs     @no
        ldy     sfar
        cpy     nstat                   ; one of those that are kept: they become one less
        bcs     @set
        jsr     shrink
@set:   sty     sl
        lda     fd
        sta     sdist,y
        bcc     @r                      ; not full yet
        stx     m3
        ldx     #NT-1
        lda     #0
@l:     cmp     sdist,x
        bcs     :+
        lda     sdist,x
        stx     sfar
:       dex
        bpl     @l
        sta     dfar
        ldx     m3
@r:     clc
@no:    rts
.segment "GAME"
sides:  .byte   0, 1, 2, 3, 4, $83, $82, $81
; mbear of X
tobear: stx     oth
        lda     txl,x
        sec
        sbc     px+1
        sta     dx
        lda     txh,x
        sbc     px+2
        sta     dx+1
        lda     tyl,x
        sec
        sbc     py+1
        sta     dy
        lda     tyh,x
        sbc     py+2
        sta     dy+1
        lda     m1
        pha
        jsr     absol
        jsr     bearing
        ora     #1
        ldx     oth
        sta     mbear,x
        pla
        sta     m1
        lda     #0
        sta     m2
        rts
; a picture A at dx, dy, height m0.  keeps X
put2:   cmp     #255                    ; no such picture
        beq     @no
        ldy     #0                      ; always finds room
        sty     fd
        pha
        jsr     slot
        pla
        bcs     @no
        sta     t_pic,y
        lda     #NOBODY
        sta     sid,y
        clc
        lda     dx
        adc     lvx
        sta     t_xl,y
        lda     dx+1
        adc     lvx+1
        sta     t_xh,y
        clc
        lda     dy
        adc     lvy
        sta     t_yl,y
        lda     dy+1
        adc     lvy+1
        sta     t_yh,y
        lda     m0
        jsr     tounits
        sty     m0
        ldy     sl
        sta     t_zl,y
        lda     m0
        sta     t_zh,y
        lda     #0
        sta     t_flag,y
@no:    rts

