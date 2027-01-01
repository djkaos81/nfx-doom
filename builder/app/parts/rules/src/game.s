; SPDX-License-Identifier: GPL-2.0-or-later
; game.s: the rules: player, doors and lifts, things, weapons, missiles, monsters.  One program bank; asks the map through far_walk, far_mtry, far_ray, far_area (fixed bank).
; Written for this project; behaves after the rules of the first sector shooters.  GPL-2.0-or-later
.macpack longbranch
.include "ram.inc"
.include "cfg.inc"
.import shrink, vfull : absolute
.include "rules.inc"
.import far_walk, far_mtry, far_ray, far_area, far_row, far_near, far_touch, far_reset, far_ahead, far_need, far_blast, far_heard, far_forget, far_flood, far_pick, far_report, far_sieve : absolute
.include "cache.inc"
.export g_init, g_run, g_scene, game_init, game_view, angles
.segment "GAME"
        jmp     game_init               ; $8000
        jmp     game_view               ; $8003
        jmp     game_start              ; $8006
        jmp     game_keep               ; $8009
        jmp     game_forget             ; $800C
F_STILL = $80           ; mflag: stands where the map says and is in the way there
F_LIVE  = $40
F_AWAKE = $20
F_BODY  = $10           ; awake and in the way
F_DEAF  = $08
F_HIT   = $04           ; was just hit
F_SHOT  = $02           ; has just attacked
EYE     = 21            ; eye of a monster over its feet, 2 units (42)
RBUD    = 6
K_HEAVY = 4             ; kinds from here on: demons, barons
RANGE   = 32            ; tall of the hand: 64 units
.macro  MUL aa, bb, res
        lda     aa
        sta     pa
        sta     pb
        sec
        sbc     bb
        bcs     :+
        eor     #$FF
        adc     #1
:       tax
        ldy     bb
        sec
        lda     (pa),y
        sbc     SQL,x
        sta     res
        lda     (pb),y
        sbc     SQH,x
        sta     res+1
.endmacro
blast:  lda     nliv                    ; at s0, s0+1: who sleeps there and has no place gets one
        bpl     :+
        jmp     far_blast
:       rts
rnd:    inc     rni                     ; chance: keeps X, Y
        stx     m3
        ldx     rni
        lda     rndtab,x
        ldx     m3
        rts
sound:  stx     m3                      ; A = sound; keeps X, Y
        ldx     nsnd
        cpx     #8
        bcs     :+
        sta     snds,x
        inc     nsnd
:       ldx     m3
        rts

; ------------------------------------------------------------------ start.  A = skill bit (1, 2, 4).  The tables have been copied to cartridge RAM before
g_init: sta     skill
        lda     #>SQL
        sta     pa+1
        lda     #>SQH
        sta     pb+1
        lda     gridx
        sta     mapnx
        ldx     #0                      ; things of other skills away
@t:     lda     tflag,x
        and     skill
        bne     :+
        sta     tkind,x
:       inx
        bne     @t
        lda     #$FF                    ; (the living come from crowd.s)
        ldx     #NMV-1
:       sta     vsec,x
        dex
        bpl     :-
        sta     lastsq
        sta     needsq
        sta     nkey
        sta     nkall
        jsr     far_reset
        lda     #RBUD
        sta     rbud
        lda     #$FF
        sta     ksrc
        lda     #41
        sta     vh+1
        lda     #100
        sta     hp
        lda     #50
        sta     ammo
        sta     ammox+1
        sta     ammox+2
        lda     #200
        sta     ammox
        sta     ammox+3
        lda     #3
        sta     owned
        lda     #1
        sta     weapon
        sta     wnext
        lda     #96
        sta     wy
        jsr     wready
        jsr     angles
        jsr     p_place                 ; floor under the player
        lda     pfl
        sta     pz+1
        rts

; ------------------------------------------------------------------ one call: A = pictures that have passed (1 to 4), pad
g_run:  sta     npic
        jsr     far_report
        lda     #WORKV                  ; what may be spent on lists of squares; the player's way comes first
        sta     work
        lda     #0
        sta     sqb
        sta     nsnd
        sta     moved
        sta     strain
        lda     swait                   ; the choice of still things (scene.s) will not wait any longer: this view belongs to it
        cmp     #2
        bcs     :+
        jsr     far_ahead
:
        lda     opad
        eor     #$FF
        and     pad
        ora     hands
        sta     hands
        lda     pad
        sta     opad
        lda     #RBUD                   ; what monsters and shots may cost in this call: squares crossed by rays, steps tried
        ldx     nact                    ; so many cost much by being there: they share less
        cpx     #20
        bcc     :+
        lda     #RBUD-2
:       ldx     swait
        cpx     #2
        bcs     @less
        ldx     work                    ; a list was made for the player: the others get less in this view
        bmi     @less
        cpx     #MONV
        bcc     @less
        ldx     #MONV
        stx     work
        bne     :+
@less:  sec
        sbc     #3
:       sta     rbmax
        sta     rbud
        jsr     shots                   ; what was fired in the last call
        lda     nmore                   ; the rest of those who heard a noise
        bpl     @pic
        lda     strain                  ; (not in the view that aims, nor in one that belongs to the choice of still things)
        bne     @pic
        lda     swait
        cmp     #2
        bcs     @pic
        jsr     noise2
@pic:   jsr     p_step
        lda     acc
        clc
        adc     #149                    ; 35 / 60.1
        sta     acc
        bcc     :+
        jsr     tic
:       dec     npic
        bne     @pic
        ldy     car
        beq     :+
        sta     car                     ; (0)
        dey
        jsr     carryup
:       lda     nasks                   ; things to pick up
        beq     @r
        lda     #0
        sta     nasks
        jsr     far_touch
        ldy     ntouch
        beq     @r
@tch:   dey
        ldx     touch,y
        tya
        pha
        jsr     pick
        pla
        tay
        bne     @tch
@r:     rts

; ------------------------------------------------------------------ the player, once a picture
angles: lda     yaw+1                   ; 256 steps a quarter: quarter, place
        lsr
        lsr
        lsr
        lsr
        lsr
        lsr
        sta     m0
        lda     yaw
        sta     m1
        lda     yaw+1
        asl     m1
        rol
        asl     m1
        rol
        sta     m1
        eor     #$FF
        sta     m2
        lda     m0
        lsr
        bcs     @odd
        ldx     m1
        ldy     m2
        jmp     :+
@odd:   ldx     m2
        ldy     m1
:       stx     isin
        sty     icos
        lda     m0                      ; sine below 0 in quarters 2, 3; cosine in 1, 2
        and     #2
        lsr
        sta     gsin
        lda     m0
        clc
        adc     #1
        and     #2
        lsr
        sta     gcos
        rts
; v +- table[index]
.macro  THRUST vel, tl, th, index, sign, inv
        .local  minus, done
        ldx     index
        lda     sign
        .if     inv
        beq     minus
        .else
        bne     minus
        .endif
        clc
        lda     vel
        adc     tl,x
        sta     vel
        lda     vel+1
        adc     th,x
        sta     vel+1
        jmp     done
minus:  sec
        lda     vel
        sbc     tl,x
        sta     vel
        lda     vel+1
        sbc     th,x
        sta     vel+1
done:
.endmacro
; v = v - v/16 + v/128
.macro  FRICTION vel                    ; v * (1 - 1/16 + 1/128)
        lda     vel
        sta     CA
        lda     vel+1
        sta     CA+1
        lda     #0
        sta     CB
        sta     CC
        sta     CC+1
        lda     #$F2
        sta     CB+1
        lda     vel+1                   ; (the result is rounded down: one more if it goes the other way, or it never stands still)
        asl
        lda     vel
        adc     CR+2
        sta     vel
        lda     vel+1
        adc     CR+3
        sta     vel+1
.endmacro
p_step: lda     dead
        beq     :+
        lda     vh+1                    ; falls
        cmp     #7
        jcc     p_move
        dec     vh+1
        jmp     p_move
:       lda     ptele                   ; just teleported: stands
        jne     pt_nt0
        lda     pad
        and     #$40                    ; B with left, right: sideways
        bne     pt_side
        lda     pad
        and     #3
        jeq     pt_nt
        ldx     turn                    ; slow at first
        cpx     #9                      ; 5 tics
        bcs     :+
        inc     turn
:       lsr
        bcs     @right
        lda     yaw
        adc     tstepl,x
        sta     yaw
        lda     yaw+1
        adc     tsteph,x
        sta     yaw+1
        jsr     angles
        jmp     pt_walk
@right: lda     yaw                     ; (carry set)
        sbc     tstepl,x
        sta     yaw
        lda     yaw+1
        sbc     tsteph,x
        sta     yaw+1
        jsr     angles
        jmp     pt_walk
pt_side:lda     pad
        and     #3
        beq     pt_nt0b
        lsr                             ; carry set: right
        lda     #0
        rol
        eor     #1
        sta     w0                      ; 0 right, 1 left
        ldx     isin
        eor     gsin
        ldy     #0
        jsr     sidev
        ldx     icos
        lda     w0
        eor     gcos
        eor     #1
        ldy     #2
        jsr     sidev
        jmp     pt_nt
pt_nt0b:jmp     pt_nt
; speed Y (0 or 2) +- (A = 0: +) 0.8 * the walking force of index X
sidev:  sta     m2
        sty     w1
        lda     fwdl,x
        sta     m0
        lda     fwdh,x
        sta     m1
        lda     #205
        sta     t4
        MUL     t4, m0, s0
        MUL     t4, m1, s1
        clc
        lda     s1
        adc     s0+1
        sta     s1
        bcc     :+
        inc     s1+1
:       ldx     w1
        lda     m2
        bne     :+
        clc
        lda     pvx,x
        adc     s1
        sta     pvx,x
        lda     pvx+1,x
        adc     s1+1
        sta     pvx+1,x
        rts
:       sec
        lda     pvx,x
        sbc     s1
        sta     pvx,x
        lda     pvx+1,x
        sbc     s1+1
        sta     pvx+1,x
        rts
pt_nt0: lda     #0
        sta     turn
        jmp     p_move
pt_nt:    lda     #0
        sta     turn
pt_walk:  lda     pad
        and     #8
        beq     :+
        THRUST  pvx, fwdl, fwdh, icos, gcos, 0
        THRUST  pvy, fwdl, fwdh, isin, gsin, 0
:       lda     pad
        and     #4
        beq     p_move
        THRUST  pvx, fwdl, fwdh, icos, gcos, 1
        THRUST  pvy, fwdl, fwdh, isin, gsin, 1
p_move: lda     pvx
        ora     pvx+1
        ora     pvy
        ora     pvy+1
        bne     @mv
        lda     still                   ; stands, has stood, nothing has moved the floor: nothing to ask
        beq     :+
        ldx     lastsq
        inx
        beq     :+
        rts
:       jsr     p_place
        lda     pfl
        cmp     pz+1
        bne     :+
        lda     vh+1                    ; (and the eye is up again after a lift or a fall)
        cmp     #40
        bcc     :+
        inc     still
:       rts
@mv:    lda     #0
        sta     still
        jsr     p_place
        FRICTION pvx
        FRICTION pvy
        lda     pad                     ; no crawling for ever
        and     #$0F
        bne     :++
        ldx     #2
@slow:  lda     pvx+1,x
        clc
        adc     #1
        cmp     #2
        bcs     :+
        lda     #0
        sta     pvx,x
        sta     pvx+1,x
:       dex
        dex
        bpl     @slow
:       rts
tstepl: .byte   186, 186, 186, 186, 186, 186, 186, 186, 186, <745
tsteph: .byte   0, 0, 0, 0, 0, 0, 0, 0, 0, >745

p_place:
        .repeat 6, I                    ; ox, oy = place
        lda     px+I
        sta     ox+I
        .endrepeat
        .repeat 4, I
        lda     pvx+I
        sta     vx+I
        .endrepeat
        lda     pz+1
        sta     z8
        lda     #13
        sta     step
        lda     #28
        sta     tall
        jsr     far_walk
        jsr     far_need
        jsr     bodies                  ; monsters in the way
        bcc     :+
        jsr     far_walk                ; the step anew: walls may be there too
        jsr     bodies
        bcc     :+
        lda     #0                      ; stands
        sta     vx
        sta     vx+1
        sta     vy
        sta     vy+1
        jsr     far_walk
:
        .repeat 6, I
        lda     nx+I
        sta     px+I
        .endrepeat
        .repeat 4, I
        lda     vx+I
        sta     pvx+I
        .endrepeat
        lda     zfl
        sta     pfl
        lda     zce
        sta     pce
        lda     asec
        sta     psec
        tay
        lda     sspec,y                 ; a secret place
        cmp     #9
        bne     :+
        lda     secf,y                  ; feet on its own floor
        cmp     pz+1
        bne     :+
        lda     #0
        sta     sspec,y
        inc     secrets
        lda     #SFX_secret
        jsr     sound
        lda     #1
        sta     msg
:       inc     nasks
@tr:    ldy     ntrig
        beq     fall
@tri:   dey
        ldx     trigs,y
        tya
        pha
        lda     #2
        ldy     #0
        jsr     rule
        pla
        tay
        bne     @tri
; up and down
fall:   lda     pfl
        cmp     pz+1
        beq     @on
        bcc     @drop
        sec                             ; a step up: the eye follows slowly
        sbc     pz+1
        asl
        sta     m0
        lda     vh+1
        sec
        sbc     m0
        bcc     :+
        cmp     #21
        bcs     :++
:       lda     #21
:       sta     vh+1
        lda     pfl
        sta     pz+1
@on:    lda     #0
        sta     pz
        sta     pvz
        sta     pvz+1
        jmp     @eye
@drop:  lda     pz+1                    ; one step down or a lift: stay on the floor
        sec
        sbc     pfl
        cmp     #3
        bcs     :+
        lda     pfl
        sta     pz+1
        jmp     @on
:       lda     pvz                     ; speed in 1/256 of 2 units a picture: gravity 0.17
        clc
        adc     #43
        sta     pvz
        bcc     :+
        inc     pvz+1
:       lda     pz
        sec
        sbc     pvz
        sta     pz
        lda     pz+1
        sbc     pvz+1
        bcc     @land
        cmp     pfl
        beq     @land
        bcc     @land
        sta     pz+1
        jmp     @eye
@land:  lda     pfl
        sta     pz+1
        lda     pvz+1                   ; hard landing: knees bend
        cmp     #2
        bcc     @on
        lda     vh+1
        sec
        sbc     #12
        cmp     #21
        bcs     :+
        lda     #21
:       sta     vh+1
        lda     #SFX_oof
        jsr     sound
        jmp     @on
@eye:   lda     dead
        bne     @r
        lda     #0                      ; vh += (41 - vh) / 8
        sec
        sbc     vh
        sta     m0
        lda     #41
        sbc     vh+1
        beq     :+
        bcc     @r
:       lsr
        ror     m0
        lsr
        ror     m0
        lsr
        ror     m0
        sta     m1
        ora     m0
        beq     @r
        lda     vh
        clc
        adc     m0
        sta     vh
        lda     vh+1
        adc     m1
        sta     vh+1
@r:     rts

; monsters that walk about: may the player stand at nx, ny?  Only the part of the step that leads into one is taken back
; carry set: someone is in the way; vx, vy = what is left of the step, to be taken anew
bodies: lda     nx+2
        sec
        sbc     #2
        sta     t4
        ldy     nact
@n:     sec
@l:     dey                             ; (the carry is set whenever it comes back here)
        bmi     @none
        ldx     act,y
        lda     txh,x                   ; near at all?  (high bytes, 32 units)
        sbc     t4
        cmp     #4
        bcs     @l
        lda     mflag,x
        and     #F_BODY
        beq     @n
        lda     ny+2
        sec
        sbc     tyh,x
        clc
        adc     #2
        cmp     #4
        bcs     @n
        sty     m2
        ldy     tkind,x
        lda     k_rad,y                 ; (r + 16) * 8
        clc
        adc     #16
        sta     m0
        lda     #0
        asl     m0
        rol
        asl     m0
        rol
        asl     m0
        rol
        sta     m1
        ldy     #0
        jsr     apart                   ; new place
        bcs     @k
        ldy     #6                      ; was it so before?  then let go
        jsr     apart
        bcc     @k
        lda     nx+1                    ; without x, or without y?
        pha
        lda     nx+2
        pha
        lda     ox+1
        sta     nx+1
        lda     ox+2
        sta     nx+2
        ldy     #0
        jsr     apart
        pla
        sta     nx+2
        pla
        sta     nx+1
        ldx     #3
:       lda     pvx,x                   ; (keeps the carry)
        sta     vx,x
        dex
        bpl     :-
        lda     #0
        bcc     :+
        sta     vx
        sta     vx+1
        rts
:       sta     vy
        sta     vy+1
        sec
        rts
@k:     ldy     m2
        jmp     @n
@none:  clc
        rts
; carry set: thing X and the place at nx (y = 0) or ox (y = 6) are more than m1:m0 apart
apart:  lda     bcell,y
        sta     ptr
        lda     #0
        sta     ptr+1
        ldy     #1
        lda     (ptr),y
        sec
        sbc     txl,x
        sta     s0
        iny
        lda     (ptr),y
        sbc     txh,x
        jsr     magn
        bcs     @far
        ldy     #4
        lda     (ptr),y
        sec
        sbc     tyl,x
        sta     s0
        iny
        lda     (ptr),y
        sbc     tyh,x
        jsr     magn
@far:   rts
bcell:  .byte   nx, 0, 0, 0, 0, 0, ox
magn:   bcs     :+                      ; |A:s0| >= m1:m0 ?
        sta     s0+1
        lda     #0
        sbc     s0                      ; (carry clear: one less, no matter)
        sta     s0
        lda     #0
        sbc     s0+1
:       cmp     m1
        bne     :+
        lda     s0
        cmp     m0
:       rts

; ------------------------------------------------------------------ rules of lines.  X = rule, A = how (1 hand, 2 walked over, 4 shot), Y = 0 player, else a monster.  carry set: something happened
rule:   sta     m0
        sty     rby
        txa
        beq     @no
        lda     rtrig,x
        and     m0
        beq     @no
        cpy     #0
        beq     @player
        lda     rtrig,x
        and     #8
        beq     @no
        lda     rtrig,x
        lsr
        lsr
        lsr
        lsr
        lsr
        bne     @no                     ; locked: not for monsters
        beq     @go
@player:
        lda     rtrig,x
        lsr
        lsr
        lsr
        lsr
        lsr
        beq     @go
        and     keys
        bne     @go
        lda     #SFX_noway
        jsr     sound
        lda     #2
        sta     msg
@no:    clc
        rts
@go:    lda     rwhat,x
        cmp     #1
        beq     @movers
        cmp     #2
        beq     @exit
        cmp     #4
        beq     @sexit
        cmp     #3
        beq     @light
        jmp     tele
@exit:  lda     #1
        .byte   $2C
@sexit: lda     #2
        sta     done
        lda     #SFX_exit
        jsr     sound
        sec
        rts
@light: lda     rnum,x
        sta     m1
        ldy     rfrom,x
:       dec     m1
        bmi     :+
        lda     dsec,y
        sty     m2
        tay
        ldx     m2
        lda     dlow,x
        sta     slight,y
        ldy     m2
        iny
        bne     :-
:       jmp     @once
@movers:
        stx     cur+0
        lda     #0
        sta     m2                      ; did any start?
        lda     rnum,x
        sta     m1
        ldy     rfrom,x
@d:     dec     m1
        bmi     @dend
        jsr     mover
        iny
        bne     @d
@dend:  ldx     cur
        lda     m2
        beq     @no
@once:  lda     rtrig,x
        and     #16
        bne     :+
        sta     rtrig,x                 ; used up
:       sec
        rts
; ---- teleporters: rule X, entry in the d-tables: area behind the line, direction, place; rnum = area of the place.  Only from the front of the line
tele:   ldy     rfrom,x
        lda     asec
        cmp     dsec,y
        bne     @no
        lda     dlow,y
        sta     nx+1
        lda     dhigh,y
        sta     nx+2
        lda     dspd,y
        sta     ny+1
        lda     dwait,y
        sta     ny+2
        lda     dkind,y
        pha
        lda     rnum,x
        tay
        lda     rby
        beq     @player
        ldx     cur                     ; a monster: only when nobody stands there
        jsr     fog
        lda     tz,x
        pha
        lda     secf,y
        sta     tz,x
        jsr     mthere
        ldx     cur
        pla
        bcs     @back
        pla
        sta     mang,x
        jsr     fog
        jmp     @snd
@back:  sta     tz,x
        ldy     fxn
        lda     #0
        sta     fxk,y
        pla
@no:    clc
        rts
@player:sty     psec
        lda     secc,y
        sta     pce
        lda     secf,y
        pha
        jsr     pfog
        pla
        sta     pz+1
        sta     pfl
        ldx     #3
:       lda     nx+1,x                  ; (nx, ny: three bytes each)
        cpx     #2
        bcc     :+
        lda     nx+2,x
:       ldy     pto,x
        sta     px,y
        lda     #0
        sta     pvx,x
        dex
        bpl     :--
        sta     px
        sta     py
        sta     pz
        sta     yaw
        sta     still
        pla
        sta     yaw+1
        lda     #$FF
        sta     lastsq
        sta     nkall
        lda     #18
        sta     ptele
        lda     #41
        sta     vh+1
        jsr     angles
        jsr     pfog
        lda     px+2
        sta     s0
        lda     py+2
        sta     s0+1
        jsr     blast
        ldx     nmo                     ; who stands there dies
@l:     dex
        bmi     @snd
        lda     mflag,x
        and     #F_LIVE
        beq     @l
        ldy     tkind,x
        lda     k_rad,y
        clc
        adc     #16
        jsr     times
        ldy     #0
        jsr     apart
        bcs     @l
        lda     #1
        sta     mhp,x
        txa
        pha
        lda     #255
        tay
        jsr     hurtm
        pla
        tax
        bpl     @l
@snd:   lda     #SFX_tele
        jsr     sound
        sec
        rts
pto:    .byte   1, 2, 4, 5
pfog:   ldx     #ROCK                   ; at the player
        jsr     pplace
fog:    jsr     blood                   ; at thing X.  keeps X
        sty     m0
        ldy     fxn
        lda     #4
        sta     fxk,y
        ldy     m0
        rts
; thing X stands where the player is
pplace: lda     px+1
        sta     txl,x
        lda     px+2
        sta     txh,x
        lda     py+1
        sta     tyl,x
        lda     py+2
        sta     tyh,x
        lda     pz+1
        sta     tz,x
        rts
; starts entry Y of the d-tables.  m2 is set when something moves.  m0 = how
mover:  ldx     #NMV-1
@f:     lda     vsec,x                  ; already on the way?
        cmp     dsec,y
        beq     @same
        dex
        bpl     @f
        ldx     #NMV-1
:       lda     vsec,x
        cmp     #$FF
        beq     @new
        dex
        bpl     :-
        rts                             ; no room: nothing happens
@same:  lda     vkind,x                 ; a door by hand turns round
        cmp     #1
        jne     @r
        lda     m0
        and     #1
        jeq     @r
        lda     rby                     ; monsters never shut a door
        beq     :+
        lda     vdir,x
        bpl     @r2
:       lda     vdir,x
        cmp     #1
        beq     :+                      ; opening or open: shut it
        cmp     #0
        beq     :+
        lda     #1
        sta     vdir,x
        lda     #SFX_door_open
        bne     :++
:       lda     #$FF
        sta     vdir,x
        lda     #SFX_door_close
:       inc     m2
        jmp     sound
@r2:    rts
@new:   lda     dkind,y
        sta     vkind,x
        lda     dlow,y
        sta     vlow,x
        lda     dhigh,y
        sta     vhigh,x
        lda     dspd,y
        sta     vspd,x
        lda     dwait,y
        sta     vend,x
        lda     #0
        sta     vfrc,x
        sty     t5
        lda     dsec,y
        pha
        tay
        lda     vkind,x
        cmp     #4
        bcs     @floor
        lda     #1
        sta     vwhat,x
        lda     vkind,x
        cmp     #3
        beq     @shut
        lda     secc,y                  ; opens; already open: nothing
        cmp     vhigh,x
        bcs     @nothing
        lda     #1
        sta     vdir,x
        lda     #SFX_door_open
        bne     @start
@shut:  lda     #$FF
        sta     vdir,x
        lda     #SFX_door_close
        bne     @start
@floor: bne     @level
        lda     #0
        sta     vwhat,x
        lda     #$FF
        sta     vdir,x
        lda     #SFX_lift_start
        bne     @start
@level: lda     #0
        sta     vwhat,x
        lda     secf,y
        cmp     vhigh,x
        beq     @nothing
        lda     #1
        bcc     :+
        lda     #$FF
:       sta     vdir,x
        lda     #SFX_stone_move
@start: inc     m2
        jsr     sound
        ldy     t5
        pla
        sta     vsec,x
        rts
@nothing:
        pla
        ldy     t5
@r:     rts
; the hand: 64 units before the player
hand:   lda     #$80
        sta     rmode
        jsr     fromeye
        lda     isin                    ; end = place + 64 units
        ldx     #1
        jsr     reach
        lda     #1                      ; (two squares at most: the hand is not kept waiting)
        sta     sqb
        jsr     far_ray
        lda     #0
        sta     sqb
        bcc     @r
        ldx     hitl
        beq     @wall
        lda     #1
        ldy     #0
        jsr     rule
        bcc     @r
        ldx     hitl
        lda     rtrig,x                 ; switches click, doors have their own sound
        and     #8
        bne     @r
        lda     #SFX_switch
        jmp     sound
@wall:  lda     #SFX_noway
        jmp     sound
@r:     rts
; ax, ay = the player's place in half units
fromeye:
        lda     px+1
        sta     ax
        lda     px+2
        lsr
        ror     ax
        lsr
        ror     ax
        sta     ax+1
        lda     py+1
        sta     ay
        lda     py+2
        lsr
        ror     ay
        lsr
        ror     ay
        sta     ay+1
        rts
; bx, by = ax, ay + direction of the player * 2^X * 32 units (X = 1: 64 units ...).  X: number of doublings from 32 units; shorter when it would leave the map
reach:  stx     m2
@again: ldy     icos
        lda     sinq,y
        ldx     gcos
        ldy     #0
        jsr     @part
        lda     bx+1
        cmp     gridx
        bcs     @less
        ldy     isin
        lda     sinq,y
        ldx     gsin
        ldy     #2
        jsr     @part
        lda     by+1
        cmp     gridx+1
        bcc     @ok
@less:  dec     m2
        bpl     @again
@ok:    rts
@part:  lsr                             ; 0..127 = 32 .. -> half units: 64 * sine
        lsr
        sta     m0
        lda     #0
        sta     m1
        stx     m3
        ldx     m2
        beq     :++
:       asl     m0
        rol     m1
        dex
        bne     :-
:       lda     m3
        bne     @minus
        clc
        lda     ax,y
        adc     m0
        sta     bx,y
        lda     ax+1,y
        adc     m1
        sta     bx+1,y
        rts
@minus: sec
        lda     ax,y
        sbc     m0
        sta     bx,y
        lda     ax+1,y
        sbc     m1
        sta     bx+1,y
        rts

; ------------------------------------------------------------------ 35 times a second
tic:    inc     tics
        bne     :+
        inc     tics+1
:       lda     hurt
        beq     :+
        dec     hurt
:       lda     bonus
        beq     :+
        dec     bonus
:       lda     ptele
        beq     :+
        dec     ptele
:       jsr     movers
        lda     dead
        bne     :+
        jsr     buttons
        jsr     weapons
        jsr     ground
:       jsr     missiles
        jsr     slides
        lda     tics                    ; who comes first may spend more
        lsr
        bcs     :+
        jsr     monsters
        jmp     sleepers
:       jsr     sleepers
        jmp     monsters
ground: lda     tics                    ; floors that burn: every 32 tics
        and     #31
        bne     @r
        ldx     #2                      ; what lasts a minute
:       lda     powt,x
        beq     :+
        dec     powt,x
:       dex
        bpl     :--
        ldx     psec                    ; feet on its own floor, not on the edge
        lda     pz+1
        cmp     secf,x
        bne     @r
        lda     sspec,x
        cmp     #7
        beq     @5
        cmp     #5
        beq     @10
        cmp     #16
        beq     @20
        cmp     #4
        beq     @20
        cmp     #11                     ; end of the episode: hurts, never kills, and is the exit
        bne     @r
        lda     hp
        cmp     #11
        bcs     @20
        lda     #1
        sta     done
@r:     rts
@5:     lda     #5
        .byte   $2C
@10:    lda     #10
        ldx     powt
        bne     @r
        beq     @do
@20:    lda     sspec,x                 ; the suit fails once in 51 times, and always at the end of the episode
        cmp     #11
        beq     :+
        lda     powt
        beq     :+
        jsr     rnd
        cmp     #5
        bcs     @r
:       lda     #20
@do:
        ldx     #$FF
        jmp     harm
buttons:
        lda     hands
        and     #$40
        beq     :+
        jsr     hand
:       lda     hands
        and     #$20
        beq     @r
        ldx     wnext                   ; next weapon that is there and has shots
@n:     inx
        cpx     #8
        bcc     :+
        ldx     #0
:       cpx     wnext
        beq     @r
        lda     bits,x
        and     owned
        beq     @n
        jsr     hasammo
        bcc     @n
        stx     wnext
@r:     lda     #0
        sta     hands
        rts
bits:   .byte   1, 2, 4, 8, 16, 32, 64, 128
wammo:  .byte   $FF, 0, 1, 0, 2, 3, 3, $FF
hasammo:                                ; weapon X: carry set when it can shoot.  keeps X
        ldy     wammo,x
        bmi     :+
        lda     ammo,y
        beq     :++
:       sec
        rts
:       clc
        rts

; ------------------------------------------------------------------ doors, lifts, floors
movers: lda     vsec                    ; mostly nothing moves: all $FF
        .repeat NMV-1, I
        and     vsec+1+I
        .endrepeat
        tax
        inx
        beq     @none
        ldx     #NMV-1
@l:     lda     vsec,x
        cmp     #$FF
        beq     @n
        jsr     @one
@n:     dex
        bpl     @l
@none:  rts
@one:   lda     vdir,x
        bne     @go
        lda     vkind,x                 ; 30 seconds: counted in fours
        cmp     #3
        bne     :+
        lda     tics
        and     #3
        jne     @r
:       dec     vwt,x
        jne     @r
        lda     vkind,x                 ; waited long enough
        cmp     #4
        beq     @up
        cmp     #3                      ; a door that shuts for a while opens again
        jeq     @back
        lda     #$FF
        sta     vdir,x
        lda     #SFX_door_close
        jmp     sound
@up:    lda     #1
        sta     vdir,x
        lda     #SFX_lift_start
        jmp     sound
@go:    inc     moved
        lda     #0
        sta     still
        lda     #1
        sta     gatech
        lda     vdir,x
        jpl     @rise
        lda     vkind,x                 ; something under the door?  then open it again
        cmp     #4
        bcs     :+
        ldy     vsec,x
        jsr     under
        bcs     @under
:       ldy     #0                      ; whole steps of this tic at once
        lda     vfrc,x
        sec
        sbc     vspd,x
@dl:    bpl     @nb
        iny
        clc
        adc     #16
        jmp     @dl
@nb:    sta     vfrc,x
        sty     m0
        jsr     get
        sec
        sbc     m0
        bcc     @low
        cmp     vlow,x
        beq     @low
        bcc     @low
        ldy     m0
        beq     @r
        jmp     setz
@low:   lda     vlow,x
        jsr     setz
        lda     #0
        sta     vfrc,x
        lda     vkind,x
        cmp     #3
        bcc     @end
        cmp     #5
        bcs     @end
        lda     vend,x                  ; the lift waits, a door that shuts for a while too
        beq     @end
        sta     vwt,x
        lda     #0
        sta     vdir,x
        lda     vkind,x
        cmp     #3
        beq     @r
        lda     #SFX_lift_stop
        jmp     sound
@end:   lda     #$FF
        sta     vsec,x
@r:     rts
@under: lda     vkind,x
        cmp     #3
        bne     @back
        lda     vend,x
        beq     @r                      ; a door that only shuts waits
@back:  lda     #1
        sta     vdir,x
        lda     #SFX_door_open
        jmp     sound
@rise:  lda     vfrc,x
        clc
        adc     vspd,x
        ldy     #0
@s:     cmp     #16
        bcc     @ns
        sbc     #16
        iny
        jmp     @s
@ns:    sta     vfrc,x
        sty     m0
        jsr     get
        clc
        adc     m0
        ldy     m0
        beq     @r
        cmp     vhigh,x
        bcs     @top
        jmp     setz
@top:
        lda     vhigh,x
        jsr     setz
        lda     #0
        sta     vfrc,x
        lda     vkind,x
        cmp     #1
        bne     @end
        lda     vend,x
        sta     vwt,x
        lda     #0
        sta     vdir,x
        rts
; height of mover X's area; keeps X
get:    ldy     vsec,x
        lda     vwhat,x
        bne     :+
        lda     secf,y
        rts
:       lda     secc,y
        rts
setz:   ldy     vsec,x
        pha
        lda     vwhat,x
        bne     :+
        pla
        sta     secf,y
        iny                             ; (once a call for each area, not in every tic)
        tya
        ldy     car
        sta     car
        beq     :++
        cpy     car
        beq     :++
        dey
        jmp     carryup
:       pla
        sta     secc,y
:       rts
; monsters and bodies on a floor that moved, area Y, go with it.  keeps X
carryup:
        lda     secf,y
        sta     m0
        txa
        pha
        tya                             ; (Y = the area)
        ldx     nmo
        beq     @done
@l:     cmp     tsec-1,x
        beq     @on
@n:     dex
        beq     @done
        cmp     tsec-1,x
        beq     @on
        dex
        beq     @done
        cmp     tsec-1,x
        beq     @on
        dex
        bne     @l
        beq     @done
@on:    lda     m0
        sta     tz-1,x
        inc     sdirty
        tya
        bne     @n                      ; (area 0:)
        beq     @n
@done:  ldx     #256-NDROP              ; dropped things too
@d:     cmp     tsec,x
        bne     :+
        lda     m0
        sta     tz,x
        tya
:       inx
        bne     @d
        pla
        tax
        rts
; Y = 4 * entry of the area of mover X in the d-tables.  carry clear: found
boxof:  lda     vsec,x
        ldy     #55
:       cmp     dsec,y
        beq     :+
        dey
        bpl     :-
        sec
        rts
:       tya
        asl
        asl
        tay
        clc
        rts
; thing X touching the box Y?  carry set: yes
.macro  BOX2 lo_, hi_, k                ; carry clear and out: beyond side k or k+1 by 16 units
        .local  out, ok
        lda     lo_                     ; place + 16 units - low side
        clc
        adc     #128
        sta     s0
        lda     hi_
        adc     #0
        sta     s0+1
        lda     s0
        cmp     dboxl+k,y
        lda     s0+1
        sbc     dbox+k,y
        bcc     out
        lda     dboxl+k+1,y             ; high side + 16 units - place
        clc
        adc     #128
        sta     s0
        lda     dbox+k+1,y
        adc     #0
        sta     s0+1
        lda     s0
        cmp     lo_
        lda     s0+1
        sbc     hi_
        bcs     ok
out:    clc
        rts
ok:
.endmacro
inbox:  BOX2    {txl,x}, {txh,x}, 0
        BOX2    {tyl,x}, {tyh,x}, 2
        rts
inboxp: BOX2    px+1, px+2, 0
        BOX2    py+1, py+2, 2
        rts
; is anybody in the door of mover X?  carry set: yes
under:  lda     secc,y                  ; only when it comes low enough
        sec
        sbc     secf,y
        cmp     #30
        bcs     @no
        jsr     boxof
        bcs     @no
        jsr     inboxp
        bcc     @mon
        lda     dead
        beq     @yes
@mon:   stx     m1
        ldx     nact
@l:     dex
        bmi     @out
        stx     m2
        lda     act,x
        tax
        lda     mflag,x
        and     #F_LIVE
        beq     :+
        jsr     inbox
        bcs     @ouy
:       ldx     m2
        jmp     @l
@ouy:   ldx     m1
@yes:   sec
        rts
@out:   ldx     m1
@no:    clc
        rts
.include "things.s"
.include "monster.s"
.include "scene.s"
.include "rules.s"
