; SPDX-License-Identifier: GPL-2.0-or-later
; things.s: what the player picks up, harm to the player, weapons and shots (part of game.s).  GPL-2.0-or-later
; does kind A count as an item at the end?  carry set: yes.  keeps A, X
counts: ldy     #7
:       cmp     cntk,y
        beq     :+
        dey
        bpl     :-
        clc
:       rts                             ; (equal sets the carry)
cntk:   .byte   IT_2014, IT_2015, IT_2013, IT_2023, IT_2022, IT_2024, IT_2026, IT_2045
; ------------------------------------------------------------------ pick up thing X
pick:   lda     tkind,x
        beq     @no
        cmp     #64
        bcs     @no
        lda     tz,x                    ; within reach in height?
        sec
        sbc     pz+1
        bcc     :+
        cmp     #28
        bcs     @no
        bcc     :++
:       cmp     #$FC
        bcc     @no
:       lda     dead
        bne     @no
        stx     cur
        lda     #0
        sta     tkcnt
        lda     tkind,x
        jsr     counts
        bcc     :+
        inc     tkcnt
:       lda     tkind,x
        sec
        sbc     #32
        tax
        cpx     #32
        bcs     @no
        lda     pickh,x
        pha
        lda     pickl,x
        pha
        rts                             ; -> carry set: taken
@no:    rts
taken:  lda     #SFX_pickup
taken2: jsr     sound
        ldx     cur
        lda     #0
        sta     tkind,x
        inc     sview
        ldy     tkcnt
        beq     :+
        inc     itemsn
:
        lda     #6
        sta     bonus
        rts
.macro  AMMO which, n                   ; carry clear: full
        ldx     #which
        lda     #n
        jsr     addammo
.endmacro
addammo:sta     m0
        lda     skill                   ; easiest level: twice as much
        and     #0                      ; (only for skill 1 of 5; the pad menu may set this)
        lda     ammo,x
        cmp     ammox,x
        bcs     @full
        adc     m0
        bcs     :+
        cmp     ammox,x
        bcc     :++
:       lda     ammox,x
:       sta     ammo,x
        sec
        rts
@full:  clc
        rts
i_clip: AMMO    0, 10
took:   bcs     taken
        rts
i_drop: AMMO    0, 5
        jmp     took
i_shell:AMMO    1, 4
        jmp     took
i_bbox: AMMO    0, 50
        jmp     took
i_sbox: AMMO    1, 20
        jmp     took
i_rock: AMMO    2, 1
        jmp     took
i_rbox: AMMO    2, 5
        jmp     took
i_stim: lda     #10
        .byte   $2C
i_med:  lda     #25
        sta     m0
        lda     hp
        cmp     #100
        bcs     nope
        adc     m0
        cmp     #100
        bcc     :+
        lda     #100
:       sta     hp
        jmp     taken
nope:   rts
i_hbon: lda     hp
        cmp     #200
        bcs     :+
        inc     hp
:       jmp     taken
i_abon: lda     armor
        cmp     #200
        bcs     :+
        inc     armor
:       lda     atype
        bne     :+
        inc     atype
:       jmp     taken
i_green:lda     armor
        cmp     #100
        bcs     nope
        lda     #100
        sta     armor
        lda     #1
        sta     atype
        jmp     taken
i_blue: lda     armor
        cmp     #200
        bcs     nope
        lda     #200
        sta     armor
        lda     #2
        sta     atype
        jmp     taken
; weapons: A = number, shots with it
.macro  GUN n, which, shots
        lda     #n
        ldx     #which
        ldy     #shots
        jmp     getgun
.endmacro
i_shot: GUN     2, 1, 8
i_chain:GUN     3, 0, 20
i_launch:GUN    4, 2, 2
i_saw:  GUN     7, 3, 0
getgun: sta     m1
        sty     m0
        lda     m0
        beq     :+
        lda     m0
        jsr     addammo
:       lda     #0                      ; anything new?
        rol
        sta     m2
        ldx     m1
        lda     bits,x
        and     owned
        bne     :+
        lda     bits,x
        ora     owned
        sta     owned
        stx     wnext
        lda     #SFX_weapon_up
        jmp     taken2
:       lda     m2
        jeq     nope
        jmp     taken
i_key1: lda     #1
        .byte   $2C
i_key2: lda     #2
        .byte   $2C
i_key4: lda     #4
        ora     keys
        sta     keys
        jmp     taken
i_pack: ldx     #3
:       lda     packx,x
        sta     ammox,x
        dex
        bpl     :-
        AMMO    0, 10
        AMMO    1, 4
        AMMO    2, 1
        jmp     taken
packx:  .byte   255, 100, 100, 255      ; (400 and 600 do not fit into a byte)
i_soul: lda     hp
        clc
        adc     #100
        bcs     :+
        cmp     #200
        bcc     :++
:       lda     #200
:       sta     hp
        lda     #SFX_power
        jmp     taken2
i_bers: lda     hp
        cmp     #100
        bcs     :+
        lda     #100
        sta     hp
:       lda     #SFX_power
        jmp     taken2
i_suit: ldx     #0
        .byte   $2C
i_inv:  ldx     #1
        .byte   $2C
i_lamp: ldx     #2
        .byte   $2C
i_map:  ldx     #3
        lda     powv,x
        sta     powt,x
        lda     #SFX_power
        jmp     taken2
powv:   .byte   66, 66, 131, 1          ; 60, 60, 120 seconds
i_other:rts                             ; (nothing of the kind in episode 1)
pickl:  .lobytes i_clip-1, i_shell-1, i_bbox-1, i_sbox-1, i_rock-1, i_rbox-1, i_stim-1, i_med-1, i_hbon-1, i_abon-1, i_green-1, i_blue-1, i_shot-1, i_chain-1, i_launch-1, i_saw-1, i_key1-1, i_key2-1, i_key4-1, i_key1-1, i_key2-1, i_key4-1, i_pack-1, i_soul-1, i_bers-1, i_suit-1, i_inv-1, i_other-1, i_map-1, i_lamp-1, i_drop-1, i_drops-1
pickh:  .hibytes i_clip-1, i_shell-1, i_bbox-1, i_sbox-1, i_rock-1, i_rbox-1, i_stim-1, i_med-1, i_hbon-1, i_abon-1, i_green-1, i_blue-1, i_shot-1, i_chain-1, i_launch-1, i_saw-1, i_key1-1, i_key2-1, i_key4-1, i_key1-1, i_key2-1, i_key4-1, i_pack-1, i_soul-1, i_bers-1, i_suit-1, i_inv-1, i_other-1, i_map-1, i_lamp-1, i_drop-1, i_drops-1
i_drops: GUN    2, 1, 4                 ; a shotgun that somebody dropped
; things dropped by the dead: near the player?  At most 8 at a time, in the last places of the table
drops:  ANY     tkind+256-NDROP, NDROP
        beq     @none
        ldx     #256-NDROP
@l:     lda     tkind,x
        beq     @n
        lda     txh,x
        sec
        sbc     px+2
        clc
        adc     #2
        cmp     #4
        bcs     @n
        lda     tyh,x
        sec
        sbc     py+2
        clc
        adc     #2
        cmp     #4
        bcs     @n
        lda     #<(36*8)
        sta     m0
        lda     #>(36*8)
        sta     m1
        lda     px+1
        sec
        sbc     txl,x
        sta     s0
        lda     px+2
        sbc     txh,x
        jsr     magn
        bcs     @n
        lda     py+1
        sec
        sbc     tyl,x
        sta     s0
        lda     py+2
        sbc     tyh,x
        jsr     magn
        bcs     @n
        txa
        pha
        jsr     pick
        pla
        tax
@n:     inx
        bne     @l
@none:  rts

; ------------------------------------------------------------------ harm to the player: A points, X = who (a thing, $FF the place)
harm:   sta     m0
        lda     dead
        jne     @r
        stx     attack
        lda     m0
        sta     kdm
        jsr     push
        lda     kdm
        sta     m0
        ldx     psec                    ; in the last room of the episode nothing kills: one point of health stays
        ldy     sspec,x
        cpy     #11
        bne     :+
        cmp     hp
        bcc     :+
        ldx     hp
        dex
        stx     m0
:       lda     atype
        beq     @hp
        cmp     #1
        beq     @third
        lda     m0                      ; blue: half
        lsr
        jmp     @arm
@third: lda     m0
        ldx     #0
:       cmp     #3
        bcc     :+
        sbc     #3
        inx
        bne     :-
:       txa
@arm:   cmp     armor
        bcc     :+
        lda     #0                      ; used up
        sta     atype
        lda     armor
:       sta     m1
        lda     armor
        sec
        sbc     m1
        sta     armor
        lda     m0
        sec
        sbc     m1
        sta     m0
@hp:    lda     hurt
        clc
        adc     m0
        cmp     #60
        bcc     :+
        lda     #60
:       sta     hurt
        lda     hp
        sec
        sbc     m0
        beq     @die
        bcc     @die
        sta     hp
        lda     #SFX_pain_player
        jmp     sound
@die:   lda     #0
        sta     hp
        lda     #1
        sta     dead
        lda     #SFX_die_player
        jmp     sound
@r:     rts

; ------------------------------------------------------------------ weapons, once a tic
wready: lda     #$FF
        sta     wst
        rts
weapons:
        jsr     drops
        lda     wfl
        beq     :+
        dec     wfl
:       lda     wst
        cmp     #$FF
        jne     @run
        lda     wnext
        cmp     weapon
        beq     @up
        lda     wy                      ; down with it
        clc
        adc     #6
        sta     wy
        cmp     #96
        jcc     @r
        lda     wnext
        sta     weapon
        lda     #96
        sta     wy
        rts
@up:    lda     wy
        beq     @ready
        sec
        sbc     #6
        sta     wy
        rts
@ready: lda     pad
        bpl     @r
        ldx     weapon
        jsr     hasammo
        bcc     @empty
        lda     #0
        sta     refire
@first: ldx     weapon
        lda     w_first,x
@enter: sta     wst
        tax
        lda     ws_tic,x
        cmp     #255
        beq     wready
        sta     wtic
        lda     ws_act,x
        beq     @r
        cmp     #1
        beq     shoot
        lda     pad                     ; again?
        bpl     @r
        lda     wnext
        cmp     weapon
        bne     @r
        ldx     weapon
        jsr     hasammo
        bcc     @r
        lda     #1
        sta     refire
        bne     @first
@empty: lda     #SFX_noammo             ; nothing left: the best that has
        jsr     sound
        ldx     #2
        jsr     @has
        ldx     #3
        jsr     @has
        ldx     #1
        jsr     @has
        ldx     #0
        stx     wnext
        rts
@has:   lda     bits,x
        and     owned
        beq     @r
        jsr     hasammo
        bcc     @r
        stx     wnext
        pla
        pla
@r:     rts
@run:   dec     wtic
        bne     @r
        ldx     wst
        inx
        txa
        jmp     @enter

; ------------------------------------------------------------------ a shot of the player
shoot:  ldx     weapon
        ldy     wammo,x
        bmi     :+
        lda     ammo,y
        sec
        sbc     #1
        sta     ammo,y
:       lda     wsnd,x
        jsr     sound
        lda     wflash,x
        sta     wfl
        lda     wpell,x
        sta     pell
        lda     #1
        sta     shotp
        jmp     noise
; a shot is spread over the next calls, each with the whole budget: who stands before the gun, whom it hits, the mark on the wall
shots:  ldx     shotp
        beq     @r
        inc     shotp
        dex
        beq     @aims
        dex
        bne     @wall
        jsr     shot2
        ldx     weapon
        cpx     #4
        beq     @rock
        lda     pmiss
        beq     @end
        lda     wfist,x
        bne     @end
@r:     rts
@aims:  dec     strain
        lda     rbmax
        sec
        sbc     #2                 ; (nobody plans a long ray, no rebuilding of lists)
        sta     rbud
        jmp     aims
@rock:  jsr     rocket
        jmp     @end
@wall:  lda     #RBUD-5
        sta     rbud
        jsr     wallpuff
        lda     shotw                   ; not known yet how far it goes
        beq     @end
        dec     shotp
        lda     #0
        sta     shotw
        rts
@end:   lda     #0
        sta     shotp
        rts
shot2:  lda     shotw                   ; goes on where it had to wait
        beq     :+
        lda     #0
        sta     shotw
        beq     @pel
:       lda     #3                      ; at most three are asked for with a ray
        sta     nray
        lda     #0
        sta     pmiss
        ldx     #$FF
        stx     rtgt
@pel:   ldx     weapon                  ; strength
        lda     wfist,x
        beq     @gun
        jsr     rnd                     ; fist, saw: 2 to 20
        and     #7
        clc
        adc     #1
        sta     pdmg
        jsr     rnd
        and     #3
        clc
        adc     pdmg
        cmp     #11
        bcc     :+
        lda     #10
:       asl
        sta     pdmg
        jmp     @off
@gun:   jsr     rnd                     ; 5, 10, 15
        ldy     #5
        cmp     #86
        bcc     :+
        ldy     #10
        cmp     #171
        bcc     :+
        ldy     #15
:       sty     pdmg
@off:   lda     #0
        ldx     weapon
        cpx     #4                      ; a rocket too
        beq     @str
        cpx     #1                      ; the first shot of the pistol is straight
        bne     :+
        ldy     refire
        beq     @str
:       jsr     rnd                     ; aside: (r - r) * 0.094
        sta     m0
        jsr     rnd
        sec
        sbc     m0
        ror                             ; 9 bits -> 8, sign in bit 7 after turning
        eor     #$80
        sta     m0                      ; diff / 2
        cmp     #$80
        ror
        cmp     #$80
        ror
        sta     m1                      ; / 8
        cmp     #$80
        ror
        cmp     #$80
        ror
        sta     m2                      ; / 32
        lda     m1
        sec
        sbc     m2
@str:   sta     dir
        ldx     #0
@c:     cpx     ncan
        jeq     @miss
        ldy     weapon                  ; fist and saw reach 64 units
        lda     wfist,y
        beq     :+
        lda     cfar,x
        cmp     #11
        bcs     @nc
:       lda     cang,x
        sec
        sbc     dir
        bvc     :+
        eor     #$80
        ora     #$7F
:       bpl     :+
        eor     #$FF
        clc
        adc     #1
:       cmp     cwid,x
        beq     :+
        bcs     @nc
:       lda     csee,x
        bmi     @nc
        bne     @hit
        dec     nray
        bmi     @nc
        lda     cfar,x                  ; squares on the way
        lsr
        lsr
        lsr
        lsr
        clc
        adc     #1
        jsr     afford
        bcc     @nc
        stx     cur
        jsr     pseen                   ; one ray for each of them, however many pellets
        ldx     cur
        lda     unk
        bne     @wait
        lda     #1
        bcc     :+
        lda     #$FF
:       sta     csee,x
        bmi     @nc
@hit:   lda     cid,x
        tax
        lda     mflag,x                 ; killed by the pellet before?
        and     #F_LIVE
        beq     @miss
        lda     weapon
        cmp     #4
        bne     :+
        stx     rtgt
        rts
:       jsr     blood
        lda     pdmg
        ldy     #$FF
        jsr     hurtm
        jmp     @next
@nc:    inx
        jne     @c
@wait:  pla                             ; not known yet: the rest of the shot in the next call
        pla
        inc     nray
        dec     shotp
        lda     #1
        sta     shotw
        rts
@miss:  inc     pmiss
@next:  dec     pell
        beq     :+
        jmp     @pel
:       rts
; a rocket leaves: straight on, up or down to the one it is meant for.  It flies two steps of 10 units a tic
rocket: jsr     newmis
        bcs     @r
        lda     isin
        ldy     gsin
        jsr     @part
        sta     isvyh,x
        lda     s0
        sta     isvyl,x
        lda     icos
        ldy     gcos
        jsr     @part
        sta     isvxh,x
        lda     s0
        sta     isvxl,x
        ldx     #ROCK
        jsr     pplace
        stx     cur
        ldx     mi
        lda     pz+1
        clc
        adc     #16
        sta     isz,x
        sta     z0
        lda     #0
        sta     isvzl,x
        sta     isvzh,x
        ldx     rtgt
        bmi     @lev
        jsr     toplayer
        ldy     #10
        jsr     nearoct
        ldx     rtgt
        lda     tz,x
        jsr     slopez
@lev:   jsr     d8
        sta     m0                      ; 20 .. 160
        asl
        asl
        adc     m0
        asl
        asl
        sta     isd
        lda     #3
        jsr     launch
        lda     #$FF
        sta     iswho,x
@r:     rts
@part:  sty     w1                      ; speed: 80 / 8 units * sine -> A:s0
        tay
        lda     sinq,y
        sta     t4
        lda     #80
        sta     t5
        MUL     t4, t5, s0
        ldx     mi
        ldy     w1
        beq     :+
        sec
        lda     #0
        sbc     s0
        sta     s0
        lda     #0
        sbc     s0+1
        rts
:       lda     s0+1
        rts
wsnd:   .byte   SFX_punch, SFX_pistol, SFX_shotgun, SFX_pistol, SFX_launch, SFX_pistol, SFX_pistol, SFX_saw
wflash: .byte   0, 6, 7, 5, 5, 5, 5, 0
wpell:  .byte   1, 1, 7, 1, 1, 1, 1, 1
wfist:  .byte   1, 0, 0, 0, 0, 0, 0, 1
; mark on the wall where a missed shot ends
pufflate:
        sta     shotw
        rts
wallpuff:
        lda     #$40
        sta     rmode
        jsr     fromeye
        lda     pz+1
        clc
        adc     #18
        sta     z0
        lda     #0
        sta     lo
        sta     hi
        ldx     #4
        jsr     reach
        jsr     far_ray
        bcc     @r
        lda     unk
        bne     pufflate
        ldx     hitl                    ; a line that answers to shots
        beq     :+
        lda     #4
        ldy     #0
        jsr     rule
:       jsr     freefx
        ; the point: long axis hitd - 8 half units, short axis the same share
        lda     hitd
        sec
        sbc     #8
        sta     s1
        lda     hitd+1
        sbc     #0
        sta     s1+1
        bcc     @r
        stx     cur
        lda     ymaj
        bmi     @y
        ldy     #0
        lda     sgp
        jsr     @long
        ldy     #2
        jsr     @short
        jmp     @set
@y:     ldy     #2
        lda     sgp
        jsr     @long
        ldy     #0
        jsr     @short
@set:   ldx     cur
        jsr     rndfx
        lda     #1
        sta     fxk,x
        lda     #14
        sta     fxt,x
        lda     z0
        sta     fxz,x
@r:     rts
@long:  bmi     :+
        clc
        lda     ax,y
        adc     s1
        sta     bx,y
        lda     ax+1,y
        adc     s1+1
        sta     bx+1,y
        rts
:       sec
        lda     ax,y
        sbc     s1
        sta     bx,y
        lda     ax+1,y
        sbc     s1+1
        sta     bx+1,y
        rts
@short: sty     m2                      ; way * slope / 256
        MUL     slope, s1, pp
        MUL     slope, s1+1, pq
        clc
        lda     pp+1
        adc     pq
        sta     s1
        lda     pq+1
        adc     #0
        sta     s1+1
        ldy     m2
        lda     sgv
        jmp     @long
; place of effect X = bx, by: half units -> 1/8
rndfx:  lda     bx
        sta     fxxl,x
        lda     bx+1
        sta     fxxh,x
        asl     fxxl,x
        rol     fxxh,x
        asl     fxxl,x
        rol     fxxh,x
        lda     by
        sta     fxyl,x
        lda     by+1
        sta     fxyh,x
        asl     fxyl,x
        rol     fxyh,x
        asl     fxyl,x
        rol     fxyh,x
        rts
freefx: ldx     fxn                     ; the oldest gives way
        inx
        cpx     #NFX
        bcc     :+
        ldx     #0
:       stx     fxn
        rts
blood:  stx     m2                      ; at thing X.  keeps X
        ldy     fxn
        iny
        cpy     #NFX
        bcc     :+
        ldy     #0
:       sty     fxn
        lda     txl,x
        sta     fxxl,y
        lda     txh,x
        sta     fxxh,y
        lda     tyl,x
        sta     fxyl,y
        lda     tyh,x
        sta     fxyh,y
        lda     tz,x
        clc
        adc     #18
        sta     fxz,y
        lda     #14
        sta     fxt,y
        lda     tkind,x
        cmp     #7
        lda     #2
        bcc     :+
        lda     #1                      ; barrels do not bleed
:       sta     fxk,y
        rts
; does the player see candidate X?  carry clear: yes
pseen:  lda     cid,x
        tax
        lda     #0
        sta     rmode
        jsr     fromeye
        jsr     toplace
        lda     pz+1
        clc
        adc     #18
        sta     z0
        ldy     tkind,x
        lda     tz,x
        jsr     heights
        jmp     far_ray
; bx, by = place of thing X
toplace:lda     txl,x
        sta     bx
        lda     txh,x
        lsr
        ror     bx
        lsr
        ror     bx
        sta     bx+1
        lda     tyl,x
        sta     by
        lda     tyh,x
        lsr
        ror     by
        lsr
        ror     by
        sta     by+1
        rts
; lo, hi against z0 from the foot A of a body of kind Y (0: the player)
heights:sta     m0
        jsr     sdiff
        sta     lo
        lda     m0
        clc
        adc     k_tall,y
        cpy     #0
        bne     :+
        lda     m0
        clc
        adc     #28
:       jsr     sdiff
        sta     hi
        rts
sdiff:  sec                             ; A - z0 as signed byte
        sbc     z0
        bcs     :+
        cmp     #$80
        bcs     :++
        lda     #$81
        rts
:       cmp     #$80
        bcc     :+
        lda     #$7F
:       rts

; ---- who stands before the gun: awake monsters, and still ones that may be seen from this square
aims:
.if CALC
        ldx     isin                    ; sine, minus sine, cosine of the player's direction, signed
        lda     sinq,x
        ldy     gsin
        jsr     signed
        sta     ssin
        stx     ssin+1
        sec
        lda     #0
        sbc     ssin
        sta     snsin
        lda     #0
        sbc     ssin+1
        sta     snsin+1
        ldx     icos
        lda     sinq,x
        ldy     gcos
        jsr     signed
        sta     scos
        stx     scos+1
.endif
        lda     #0
        sta     ncan
        sta     csee
        ldy     nact
@a:     dey
        bmi     @s
        ldx     act,y
        lda     mflag,x
        and     #F_LIVE
        beq     @a
        tya
        pha
        jsr     aim0
        pla
        tay
        jmp     @a
@s:     ldy     nvis
@b:     dey
        bmi     @r
        ldx     visl,y
        bmi     @b
        lda     mflag,x
        bpl     @b
        tya
        pha
        jsr     aim0
        pla
        tay
        jmp     @b
@r:     rts
; X:A = A, minus A when Y is not 0
signed: ldx     #0
        cpy     #0
        beq     :+
        eor     #$FF
        clc
        adc     #1
        dex
        bcc     :+
        inx                             ; (minus 0)
:       rts
; from the player to thing X: dx dy signed, adx ady, then both shifted into 7 bits: m0, m1; far
aim0:   ldy     tsec,x                  ; cheap questions first: in an area that can be seen, not behind
        lda     secvis,y
        beq     @no
        lda     mbear,x                 ; bearing known (at most 8 calls old): within 34 degrees?
        beq     :+
        sec
        sbc     yaw+1
        clc
        adc     #24
        cmp     #48
        bcs     @close
:
        lda     txh,x
        cmp     px+2
        beq     aim1
        lda     #0
        rol
        eor     gcos
        bne     aim1
        lda     tyh,x
        cmp     py+2
        beq     aim1
        lda     #0
        rol
        eor     gsin
        bne     aim1
@no:    rts
@close: lda     txh,x                   ; what stands close moves fast across: ask properly
        sec
        sbc     px+2
        clc
        adc     #4
        cmp     #9
        bcs     @no
        lda     tyh,x
        sec
        sbc     py+2
        clc
        adc     #4
        cmp     #9
        bcs     @no
.if CALC
aim1:   stx     oth
        lda     txl,x                   ; dx cos + dy sin = way along the line of fire
        sec
        sbc     px+1
        sta     CA
        lda     txh,x
        sbc     px+2
        sta     CA+1
        lda     tyl,x
        sec
        sbc     py+1
        sta     CC
        lda     tyh,x
        sbc     py+2
        sta     CC+1
        lda     scos
        sta     CB
        lda     scos+1
        sta     CB+1
        lda     snsin
        sta     CD
        lda     snsin+1
        sta     CD+1
        lda     CR+3
        bmi     @o3
        lda     CR+1
        sta     t3
        lda     CR+2
        cmp     #64                     ; 2,048 units and more
        bcs     @o3
        sta     m3
        sta     m1                      ; in 8 units
        lda     t3
        asl
        rol     m1
        asl
        rol     m1
        ldx     ncan                    ; the list is full of nearer ones?
        cpx     #NCAN
        bcc     :+
        lda     m1
        cmp     cfar+NCAN-1
        bcs     @o3
:       lda     #0                      ; dx sin - dy cos = way to the right
        sta     t2
        lda     ssin
        sta     CB
        lda     ssin+1
        sta     CB+1
        lda     scos
        sta     CD
        lda     scos+1
        sta     CD+1
        lda     CR+1
        sta     s0
        lda     CR+2
        ldy     CR+3
        bpl     :+
        inc     t2
        lda     #0
        sec
        sbc     s0
        sta     s0
        lda     #0
        sbc     CR+2
:       ldy     m3
        beq     @ok
@sh:    lsr                             ; way along below 256
        ror     s0
        lsr     m3
        ror     t3
        ldy     m3
        bne     @sh
@ok:    tay
        bne     @o3                     ; more than 45 degrees
        lda     t3
        beq     @o3
        lda     s0
        cmp     t3
        bcc     :+
@o3:    rts
:       sta     s0+1
        lda     #0
        sta     s0
        jmp     @asi
@out:   rts
.else
aim1:   stx     oth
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
        jsr     absol
        lda     adx
        sta     m0
        lda     ady
        sta     m1
        lda     adx+1
        sta     m2
        lda     ady+1
        sta     m3
        ldx     #0
@sh:    lda     m0                      ; both below 128?
        ora     m1
        and     #$80
        ora     m2
        ora     m3
        beq     @ok
        lsr     m2
        ror     m0
        lsr     m3
        ror     m1
        inx
        bne     @sh
@ok:    stx     t5
        ; depth = dx cos + dy sin, aside = dx sin - dy cos (to the right); in 128ths
        ldx     icos
        lda     sinq,x
        sta     t0
        ldx     isin
        lda     sinq,x
        sta     t1
        MUL     m0, t0, s0              ; |dx| cos
        MUL     m1, t1, s1              ; |dy| sin
        lda     dx+1                    ; signs
        asl
        lda     #0
        rol
        eor     gcos
        sta     t2
        lda     dy+1
        asl
        lda     #0
        rol
        eor     gsin
        cmp     t2
        beq     @sum
        lda     s0+1                    ; different: depth = +- (s0 - s1)
        sec
        sbc     s1+1
        ldx     t2
        beq     :+
        eor     #$FF
        clc
        adc     #1
:       sta     t3
        jmp     @dep
@sum:   lda     s0+1
        clc
        adc     s1+1
        ldx     t2
        jne     @out                    ; both behind
        sta     t3
@dep:   lda     t3
        jmi     @out
        jeq     @out
        MUL     m0, t1, s0              ; |dx| sin
        MUL     m1, t0, s1              ; |dy| cos
        lda     dx+1
        asl
        lda     #0
        rol
        eor     gsin
        sta     t2
        lda     dy+1
        asl
        lda     #0
        rol
        eor     gcos
        eor     #1                      ; minus dy cos
        cmp     t2
        beq     @sum2
        lda     s0
        sec
        sbc     s1
        sta     s0
        lda     s0+1
        sbc     s1+1
        bcs     :+
        sta     s0+1                    ; the other sign
        lda     #0
        sec
        sbc     s0
        sta     s0
        lda     #0
        sbc     s0+1
        ldx     t2
        pha
        txa
        eor     #1
        sta     t2
        pla
:       sta     s0+1
        jmp     @asi
@out:   rts
@sum2:  lda     s0
        clc
        adc     s1
        sta     s0
        lda     s0+1
        adc     s1+1
        sta     s0+1
.endif
@asi:   lda     s0+1                    ; aside / depth in 1/256: (s0 16 bits) / t3, must stay below 127
        cmp     t3
        bcs     @out
        ldx     #8
@dv:    asl     s0
        rol
        bcs     :+
        cmp     t3
        bcc     :++
:       sbc     t3
        inc     s0
:       dex
        bne     @dv
        lda     s0
        bmi     @out
        ldx     t2
        beq     :+
        eor     #$FF
        clc
        adc     #1
:       sta     m0                      ; angle
        ; distance along the line in 8 units: depth << shifts >> 6
.if CALC = 0
        lda     t3
        sta     m1
        lda     #0
        sta     m2
        ldx     t5
        cpx     #6
        beq     @sd
        bcs     @up
:       lsr     m1
        inx
        cpx     #6
        bne     :-
        beq     @sd
@up:    asl     m1
        rol     m2
        dex
        cpx     #6
        bne     @up
@sd:    lda     m2
        jne     @out
.endif
        lda     m1
        bne     :+
        inc     m1
:       ldx     oth                     ; half width: radius * 32 / way
        ldy     tkind,x
        lda     k_rad,y
        lsr
        lsr                             ; 4 units
        ldx     m1
        bpl     :+
        lsr
        jmp     :++
:       pha
        txa
        asl
        tax
        pla
:
        jsr     gdiv8
        cmp     #127
        bcc     :+
        lda     #126
:       sta     m2
        ; into the list, nearest first
        ldx     ncan
        cpx     #NCAN
        bcc     :+
        dex
        lda     m1
        cmp     cfar,x
        bcs     @o2
        stx     ncan
:       inc     ncan
@ins:   dex
        bmi     @put
        lda     cfar,x
        cmp     m1
        bcc     @put
        sta     cfar+1,x
        lda     cid,x
        sta     cid+1,x
        lda     cang,x
        sta     cang+1,x
        lda     cwid,x
        sta     cwid+1,x
        jmp     @ins
@put:   inx
        lda     oth
        sta     cid,x
        lda     m1
        sta     cfar,x
        lda     m0
        sta     cang,x
        lda     m2
        sta     cwid,x
        ldx     ncan
        lda     #0
        sta     csee-1,x
@o2:    rts
; A * 256 / X, at most 255
gdiv8:  stx     w0
        cmp     w0
        bcs     @full
        ldx     #8
@b:     asl
        bcs     @s
        cmp     w0
        bcc     @n
        sbc     w0
@n:     rol     w1
        dex
        bne     @b
        lda     w1
        rts
@s:     sbc     w0
        sec
        bcs     @n
@full:  lda     #255
        rts
absol:  lda     dx                      ; adx, ady = without sign
        ldx     dx+1
        bpl     :+
        eor     #$FF
        clc
        adc     #1
        pha
        txa
        eor     #$FF
        adc     #0
        tax
        pla
:       sta     adx
        stx     adx+1
        lda     dy
        ldx     dy+1
        bpl     :+
        eor     #$FF
        clc
        adc     #1
        pha
        txa
        eor     #$FF
        adc     #0
        tax
        pla
:       sta     ady
        stx     ady+1
        rts
; may a ray over A squares be asked?  carry set: yes, and it is paid for: a square costs as much as a monster's step.  A long one only when nothing has been spent yet.  keeps X, Y
afford: cmp     #13                     ; (nobody asks farther than 1,500 units)
        bcs     @no
        sta     m0
        lda     rbud
        bmi     @no
        cmp     m0
        bcs     @pay
        cmp     rbmax
        bcc     @n2
        lda     swait                   ; nor in a view that belongs to the choice of still things
        cmp     #2
        bcs     @no
        inc     strain
        lda     #0
        sta     rbud
        sec
        rts
@pay:   sbc     m0
        sta     rbud
        sec
        rts
@no:    clc
@n2:    rts
