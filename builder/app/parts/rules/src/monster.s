; SPDX-License-Identifier: GPL-2.0-or-later
; monster.s: missiles, monsters, noise (part of game.s).  GPL-2.0-or-later
; ------------------------------------------------------------------ states.  X = thing.  The action of a state happens when it begins
setst:  sta     mst,x
        tay
        lda     st_tic,y
        sta     mtic,x
        lda     st_act,y
        beq     :+
        asl
        tay
        lda     acts+1-2,y
        pha
        lda     acts-2,y
        pha
:       rts
acts:   .word   a_none-1, a_chase-1, a_face-1, a_gun-1, a_guns-1, a_claw-1, a_bite-1, a_scream-1, a_fall-1, a_pain-1, a_burst-1, a_xscr-1, a_claw-1, a_bdie-1
a_none: rts

; all that are awake: count down, whoever is due goes on.  Steps are rationed (mbud); who gets none is first the next time
monsters:
        lda     nact
        jeq     @r
        sta     mnow
        ldy     mrot
@l:     cpy     nact
        bcc     @f
        ldy     #0
        lda     nact
        jeq     @r
@f:     ldx     act,y
        dec     mtic,x
        beq     @due
        iny                             ; most of them only wait
        dec     mnow
        bne     @l
        rts
@over:  inc     mtic,x                  ; no step left for walkers in this view: the next tic then (@late has noted who was the first)
        ldy     ai
        iny
        dec     mnow
        bne     @l
        rts
@due:   sty     ai
        ldy     mst,x
        lda     st_next,y
        tay
        lda     st_act,y
        cmp     #2                      ; walking
        bne     @first
        lda     mbud
        bmi     @over
        beq     @late
        stx     cur
        cmp     #3                      ; the last ones are for those in sight
        bcs     @go
        lda     tics                    ; (half of the time, or the others would never walk)
        and     #2
        beq     @go
        tya
        pha
        jsr     never
        beq     @wait
        pla
        tay
@first: stx     cur
@go:    tya
        jsr     setst
        ldx     cur
        ldy     mst,x
        lda     st_tic,y
        cmp     #255
        bne     @n
        jsr     sleep                   ; (another one is in this place now)
        jmp     @m
@wait:  pla
        inc     mtic,x
        bne     @n
@late:  inc     mtic,x                  ; the next tic then, and before the others
        lda     ai
        sta     mrot
        lda     #$80
        sta     mbud
@n:     ldy     ai
        iny
        bne     :+
@m:     ldy     ai
:        dec     mnow
        jne     @l
@r:     rts
; entry ai leaves the list (the last one takes its place)
sleep:  ldx     cur                     ; the dead lie among the things that do not move from now on
        lda     mflag,x
        and     #<~(F_AWAKE | F_BODY)
        sta     mflag,x
        and     #F_LIVE
        bne     @sl
        ldy     nstat                   ; was it in the list a moment ago, asleep?  Then its place there is an old one
        beq     @sn
        txa
:       cmp     sid-1,y
        beq     @sd
        dey
        bne     :-
        beq     @sn
@sd:    inc     sdirty
@sn:    inc     sview
        lda     #3                      ; at once, or the body is gone for a moment
        sta     swait
@sl:    ldy     nact
        dey
        sty     nact
        lda     act,y
        ldy     ai
        sta     act,y
        rts
; thing X becomes active.  keeps X.  carry clear: no room
enlist: ldy     nact
        cpy     #NACT
        bcs     @no
        txa
        sta     act,y
        inc     nact
        jsr     leave
        sec
        rts
@no:    clc
        rts
; X leaves the place that the map gave it
leave:  lda     mflag,x
        bpl     :+
        ldy     nloose
        cpy     #NLOOSE                 ; (sweep keeps it shorter)
        bcs     :+
        txa
        sta     loose,y
        inc     nloose
:       rts
; ---- not all that are awake can hunt at once: with TACT and more in the list those out of sight rest in turn, one a view leaves it and one comes back.  Who rests: F_LIVE, neither F_AWAKE nor F_STILL.
; Whoever is in an area in sight does not rest: comes back at once
TACT    = 20
turns:  lda     nact
        cmp     #TACT
        bcc     @back
        ldy     tptr
        iny
        cpy     nact
        bcc     :+
        ldy     #0
:       sty     tptr
        ldx     act,y
        lda     mflag,x
        and     #F_LIVE | F_BODY
        beq     @back
        cmp     #F_LIVE                 ; it came back where another one stood: in nobody's way until it is alone
        bne     :+
        jsr     alone
        bcs     @back
        lda     mflag,x
        ora     #F_BODY
        sta     mflag,x
        bne     @back
:       jsr     never                   ; hunts the player and is out of its sight?
        bne     @back
        ldy     mst,x                   ; and walks
        lda     st_act,y
        cmp     #2
        bne     @back
        lda     tptr
        sta     ai
        stx     cur
        jsr     sleep
@back:  lda     nloose                  ; who comes back: one is asked in every view, all when other areas are in sight
        jeq     @r
        ldy     rscan
        bne     :+
        lda     #1
:       sta     s1
        lda     #0
        sta     rscan
@n:     dec     s1
        bmi     @r
        ldy     lptr
        iny
        cpy     nloose
        bcc     :+
        ldy     #0
:       sty     lptr
        ldx     loose,y
        lda     mflag,x
        and     #F_LIVE | F_AWAKE | F_STILL
        cmp     #F_LIVE
        bne     @n
        lda     tkind,x                 ; (a barrel that has burst)
        cmp     #7
        bcs     @n
        ldy     tsec,x
        lda     secvis,y
        bne     :+
        lda     nact
        cmp     #TACT
        bcs     @wait
:       jsr     alone
        lda     #F_AWAKE | F_BODY
        bcc     :+
        ldy     tsec,x                  ; not in sight: later
        lda     secvis,y
        beq     @n
        lda     #F_AWAKE
:       sta     m0
        jsr     enlist
        bcc     @full
        lda     mflag,x
        ora     m0
        sta     mflag,x
        lda     #1
        sta     mtic,x
        bne     @n
@wait:  lda     s1                      ; no room yet: the same one is asked again
        bne     @n
        dec     lptr
        rts
@full:  inc     rscan                   ; 48 at once: in the next view
        bne     @n
@r:     rts
; does somebody stand where X is?  carry set: yes.  Keeps X, s1
alone:  stx     cur
        lda     #0
        sta     nx
        sta     ny
        lda     txl,x
        sta     nx+1
        lda     txh,x
        sta     nx+2
        lda     tyl,x
        sta     ny+1
        lda     tyh,x
        sta     ny+2
        lda     s1
        pha
        jsr     crowd
        pla
        sta     s1
        ldx     cur
        rts
; sleeper X wakes
wake:   lda     mflag,x
        and     #F_AWAKE
        bne     @r
        lda     mflag,x
        and     #F_LIVE
        beq     @r
        lda     #F_AWAKE | F_BODY
        sta     m0
        jsr     enlist
        bcs     :+
        jsr     leave                   ; no room: rests, until it is its turn
        inc     rscan
        lda     #0
        sta     m0
:       lda     mflag,x
        and     #<~(F_STILL)
        ora     m0
        sta     mflag,x
        ldy     tkind,x
        lda     k_see,y
        jsr     sound
        lda     k_run,y
        sta     mst,x
        jsr     rnd
        and     #3
        clc
        adc     #1
        sta     mtic,x
        lda     #8
        sta     mrea,x
        sta     mdir,x
        lda     #0
        sta     mcnt,x
        inc     sview                   ; it leaves those that stand still, at once
        lda     #3
        sta     swait
@r:     rts

; ---- sleepers: one of those that could see this square, each tic
sleepers:
        lda     nwake
        beq     @r
        lda     dead
        bne     @r
        ldx     wakei
        inx
        cpx     nwake
        bcc     :+
        ldx     #0
:       stx     wakei
        lda     wakes,x
        tax
        lda     mflag,x
        and     #F_STILL | F_LIVE
        cmp     #F_STILL | F_LIVE
        bne     @r
        ldy     tsec,x                  ; areas that never see each other: no ray
        lda     secvis,y
        beq     @r
        stx     cur
        jsr     totarget
        lda     far+1                   ; behind it it sees only what is close
        bne     @fr
        lda     far
        cmp     #64
        bcc     @see
@fr:    jsr     facing
        bcc     @r
@see:   jsr     rayleft
        bcc     @again
        jsr     sees
        bcs     @late
        ldx     cur
        jmp     wake
@late:  lda     unk                     ; not known yet: the same one again
        beq     @r
        dec     wakei
        rts
@again: lda     far+1                   ; nothing left for a ray: the same one again the next tic, but not one too far away
        cmp     #6
        bcs     @r
        dec     wakei
@r:     rts
; is the target in the half before it?  dx, dy; 8 directions.  carry set: yes
facing: ldx     cur
        lda     mang,x
        clc
        adc     #16
        lsr
        lsr
        lsr
        lsr
        lsr
        tay
        lda     #0
        sta     m0
        sta     m1
        lda     dirx,y                  ; m1:m0 = dx * dirx + dy * diry (signs only)
        beq     @y
        bmi     @xm
        lda     dx
        sta     m0
        lda     dx+1
        sta     m1
        jmp     @y
@xm:    sec
        lda     #0
        sbc     dx
        sta     m0
        lda     #0
        sbc     dx+1
        sta     m1
@y:     lda     diry,y
        beq     @e
        bmi     @ym
        clc
        lda     m0
        adc     dy
        sta     m0
        lda     m1
        adc     dy+1
        sta     m1
        jmp     @e
@ym:    sec
        lda     m0
        sbc     dy
        sta     m0
        lda     m1
        sbc     dy+1
        sta     m1
@e:     lda     m1
        bmi     :+
        sec
        rts
:       clc
        rts
dirx:   .byte   1, 1, 0, $FF, $FF, $FF, 0, 1, 0
diry:   .byte   0, 1, 1, 1, 0, $FF, $FF, $FF, 0

; vector from thing cur to its target: dx, dy, adx, ady, far = long + short / 2 in units
totarget:
        ldx     cur
        ldy     mtgt,x
        cpy     #$FF
        beq     toplayer
        lda     mflag,y                 ; the one it hunts is dead: the player again
        and     #F_LIVE
        bne     tothing
        lda     #$FF
        sta     mtgt,x
toplayer:
        lda     px+1
        sec
        sbc     txl,x
        sta     dx
        lda     px+2
        sbc     txh,x
        sta     dx+1
        lda     py+1
        sec
        sbc     tyl,x
        sta     dy
        lda     py+2
        sbc     tyh,x
        sta     dy+1
        jmp     dist
tothing:lda     txl,y
        sec
        sbc     txl,x
        sta     dx
        lda     txh,y
        sbc     txh,x
        sta     dx+1
        lda     tyl,y
        sec
        sbc     tyl,x
        sta     dy
        lda     tyh,y
        sbc     tyh,x
        sta     dy+1
dist:   jsr     absol
        lda     adx
        cmp     ady
        lda     adx+1
        sbc     ady+1
        bcc     @yy
        lda     ady+1                   ; x is longer
        lsr
        sta     m1
        lda     ady
        ror
        clc
        adc     adx
        sta     far
        lda     m1
        adc     adx+1
        jmp     @s
@yy:    lda     adx+1
        lsr
        sta     m1
        lda     adx
        ror
        clc
        adc     ady
        sta     far
        lda     m1
        adc     ady+1
@s:     lsr
        ror     far
        lsr
        ror     far
        lsr
        ror     far
        sta     far+1
        rts
; does cur see its target?  carry clear: yes.  Uses one ray
sees:   lda     #0
        sta     rmode
        ldx     cur
        jsr     toplace                 ; (its own place as start)
        lda     bx
        sta     ax
        lda     bx+1
        sta     ax+1
        lda     by
        sta     ay
        lda     by+1
        sta     ay+1
        lda     tz,x
        clc
        adc     #EYE
        sta     z0
        ldy     mtgt,x
        cpy     #$FF
        bne     @oth
        lda     px+1
        sta     bx
        lda     px+2
        lsr
        ror     bx
        lsr
        ror     bx
        sta     bx+1
        lda     py+1
        sta     by
        lda     py+2
        lsr
        ror     by
        lsr
        ror     by
        sta     by+1
        ldy     #0
        lda     pz+1
        jsr     heights
        jmp     far_ray
@oth:   tya
        tax
        jsr     toplace
        ldy     tkind,x
        lda     tz,x
        jsr     heights
        jmp     far_ray

; ------------------------------------------------------------------ actions.  X = cur
; walk towards the target, attack now and then
a_chase:lda     mrea,x                  ; reaction time
        beq     :+
        dec     mrea,x
:       lda     mdir,x                  ; turns an eighth at a time towards where it walks
        cmp     #8
        bcs     @turned
        asl
        asl
        asl
        asl
        asl
        sta     m0
        lda     mang,x
        and     #$E0
        sta     mang,x
        sec
        sbc     m0
        beq     @turned
        bmi     :+
        lda     mang,x
        sbc     #32
        sta     mang,x
        jmp     @turned
:       lda     mang,x
        clc
        adc     #32
        sta     mang,x
@turned:jsr     totarget
        lda     dead                    ; nobody left to hunt: stands about
        beq     :+
        lda     mtgt,x
        cmp     #$FF
        beq     @idle
:       ldx     cur
        lda     mflag,x                 ; never two attacks in a row
        and     #F_SHOT
        beq     @att
        lda     mflag,x
        and     #<~F_SHOT
        sta     mflag,x
        jmp     newdir
@idle:  lda     #8
        sta     mdir,x
        rts
@att:   ldy     tkind,x
        lda     far+1
        bne     @miss
        lda     k_melee,y
        beq     @miss
        lda     far
        cmp     #64
        bcs     @miss
        jsr     rayleft
        bcc     @miss
        jsr     sees
        ldx     cur
        bcs     @miss
        ldy     tkind,x
        lda     k_atk,y
        jmp     setst
@miss:  ldx     cur
        ldy     tkind,x
        lda     k_shoots,y
        beq     @walk
        lda     mcnt,x
        bne     @walk
        lda     mflag,x                 ; was just hit: shoots back at once
        and     #F_HIT
        bne     @try
        lda     mrea,x
        bne     @walk
        lda     far                     ; the farther the rarer: way - 64, 128 more without claws, at most 200
        sec
        sbc     #64
        sta     m0
        lda     far+1
        sbc     #0
        sta     m1
        lda     k_melee,y
        bne     :+
        lda     m0
        sec
        sbc     #128
        sta     m0
        lda     m1
        sbc     #0
        sta     m1
:       lda     m1
        bmi     @try
        bne     @cap
        lda     m0
        cmp     #200
        bcc     :+
@cap:   lda     #200
:       sta     m0
        jsr     rnd
        cmp     m0
        bcc     @walk
@try:   jsr     rayleft
        bcc     @walk
        jsr     sees
        ldx     cur
        bcs     @walk
        lda     mflag,x
        and     #<~F_HIT
        ora     #F_SHOT
        sta     mflag,x
        ldy     tkind,x
        lda     k_atk,y
        jmp     setst
@walk:  ldx     cur
        lda     mcnt,x
        beq     @new
        dec     mcnt,x
        dec     mbud
        jsr     never                   ; in an area out of sight: twice as far, half as often
        bne     :+
        lda     #1
        sta     mdbl
        jsr     mwalk
        lda     #0
        sta     mdbl
        bcs     @new
        ldx     cur
        asl     mtic,x
        bcc     @noise
:       jsr     mwalk
        bcc     @noise
@new:   jsr     newdir
@noise: jsr     rnd
        cmp     #3
        bcs     :+
        ldx     cur
        ldy     tkind,x
        lda     k_asnd,y
        beq     :+
        jmp     sound
:       rts
; may cur ask with a ray?  carry set: yes.  far = way to its target.  Areas that never see each other need none
rayleft:ldx     cur
        jsr     never
        beq     @no
        lda     far                     ; squares on the way: far / 128 + 1
        asl
        lda     far+1
        rol
        bcs     @no
        adc     #1
        jmp     afford
@no:    clc
        rts
; Z set: cur (X) and its target can never see each other.  keeps X
never:  lda     mtgt,x
        cmp     #$FF
        bne     :+
        ldy     tsec,x
        lda     secvis,y
:       rts

; one step in direction mdir.  carry clear: done (or a door is opening)
mwalk:  ldx     cur
        lda     mdir,x
        cmp     #8
        bcs     @no
        sta     m2
        ldy     tkind,x
        lsr
        lda     k_step,y
        bcc     :+
        lda     k_diag,y
:       ldy     mdbl
        beq     :+
        asl
:       sta     m0
        jsr     mstep
        bcc     @ok
        ldx     hitl
        beq     @no
        lda     cur                     ; (rule uses cur)
        pha
        lda     #1
        ldy     #1
        jsr     rule
        pla
        sta     cur
        bcc     @no
        clc
@ok:    rts
@no:    sec
        rts
; thing X = cur goes m0 / 8 units on the way m2 (0..7).  carry set: something is in the way; hitl: a door
mstep:  lda     #0
        sta     hitl
        ldy     m2
        lda     txl,x
        sta     nx+1
        lda     txh,x
        sta     nx+2
        lda     dirx,y
        beq     @y
        bmi     @xm
        lda     nx+1
        clc
        adc     m0
        sta     nx+1
        bcc     @y
        inc     nx+2
        bcs     @y
@no:    sec
        rts
@xm:    lda     nx+1
        sec
        sbc     m0
        sta     nx+1
        bcs     @y
        dec     nx+2
@y:     lda     tyl,x
        sta     ny+1
        lda     tyh,x
        sta     ny+2
        lda     diry,y
        beq     @go
        bmi     @ym
        lda     ny+1
        clc
        adc     m0
        sta     ny+1
        bcc     @go
        inc     ny+2
        bcs     @go
@ym:    lda     ny+1
        sec
        sbc     m0
        sta     ny+1
        bcs     @go
        dec     ny+2
@go:    jsr     mthere
        bcc     :+
        lda     unk                     ; nobody knows what stands there: waits, the way stays the same
        beq     :+
        clc
:       rts
mthere: lda     tz,x                    ; cur to nx, ny
        sta     z8
        lda     #13
        sta     step
        ldy     tkind,x
        lda     k_tall,y
        sta     tall
        jsr     crowd                   ; others in the way?  (cheaper than the map)
        bcs     @wall
        jsr     far_mtry
        bcs     @wall
        ldx     cur
        lda     nx+1
        sta     txl,x
        lda     nx+2
        sta     txh,x
        lda     ny+1
        sta     tyl,x
        lda     ny+2
        sta     tyh,x
        lda     zfl
        sta     tz,x
        lda     tsec,x
        cmp     asec
        beq     @same
        ldy     asec
        sta     m1                      ; into another area: over a line that monsters set off?
        tya
        sta     tsec,x
        ldy     nmtr
        beq     @same
@tr:    lda     mtra-1,y
        cmp     m1
        bne     :+
        lda     mtrb-1,y
        cmp     asec
        beq     @hit
:       lda     mtrb-1,y
        cmp     m1
        bne     :+
        lda     mtra-1,y
        cmp     asec
        beq     @hit
:       dey
        bne     @tr
@same:  clc
@wall:  rts
@hit:   txa
        pha
        ldx     mtrr-1,y
        lda     #2
        ldy     #1
        jsr     rule
        pla
        sta     cur
        clc
        rts
; ------------------------------------------------------------------ pushed by a hit: up to NK things slide on, each every third tic a quarter of the way that is left
slides: ldx     kslot
        inx
        cpx     #NK
        bcc     :+
        ldx     #0
:       stx     kslot
        lda     kdist,x
        beq     @r
        lda     rbud                    ; costs a step
        beq     @r
        bmi     @r
        dec     rbud
        lda     kdist,x
        pha
        cmp     #8
        bcc     :+
        lsr
        lsr
:       sta     m0
        lda     kdist,x
        sec
        sbc     m0
        sta     kdist,x
        asl     m0
        lda     kdir,x
        sta     m2
        lsr
        lda     m0                      ; * 8, aslant * 6
        bcs     :+
        asl
        bcc     :++
:       adc     m0                      ; (carry set: 1 more)
        adc     m0
        sta     m0
        jmp     :++
:       asl
        sta     m0
:       lda     kid,x
        sta     cur
        tax
        lda     #0
        sta     unk
        jsr     mstep
        pla
        ldx     kslot
        ldy     unk                     ; nobody knows yet: the same again in the next tic
        bne     @back
        bcc     :+
        lda     #0
@back:  sta     kdist,x
:       ldx     cur
        lda     mflag,x                 ; already lies: its picture is among the lying ones
        and     #F_AWAKE
        bne     @r
        inc     sdirty                  ; (its new place)
@r:     rts
; way from 0 east .. 7 of dx, dy
oct:    lda     adx+1
        lsr
        sta     s0+1
        lda     adx
        ror
        sta     s0
        lda     ady
        cmp     s0
        lda     ady+1
        sbc     s0+1
        bcs     :+
        lda     dx+1                    ; east, west
        asl
        lda     #0
        bcc     @r
        lda     #4
@r:     rts
:       lda     ady+1
        lsr
        sta     s0+1
        lda     ady
        ror
        sta     s0
        lda     adx
        cmp     s0
        lda     adx+1
        sbc     s0+1
        bcs     :+
        lda     dy+1
        asl
        lda     #2
        bcc     @r
        lda     #6
        rts
:       lda     dy+1
        bmi     :+
        lda     dx+1
        asl
        lda     #1
        bcc     @r
        lda     #3
        rts
:       lda     dx+1
        asl
        lda     #7
        bcc     @r
        lda     #5
        rts
; do the player or other awake monsters stand at nx, ny?  X = cur.  carry set: yes
crowd:  ldx     cur
        ldy     tkind,x
        lda     k_rad,y
        sta     t5
        clc
        adc     #16
        jsr     times
        lda     dead
        bne     @oth
        lda     px+1
        sec
        sbc     nx+1
        sta     s0
        lda     px+2
        sbc     nx+2
        jsr     magn
        bcs     @oth
        lda     py+1
        sec
        sbc     ny+1
        sta     s0
        lda     py+2
        sbc     ny+2
        jsr     magn
        bcc     @yes
@oth:   lda     nx+2
        sec
        sbc     #2
        sta     m2
        ldy     nact
        sec
@l:     dey                             ; (the carry is set whenever it comes back here)
        bmi     @no
        ldx     act,y
        lda     txh,x                   ; most are far away
        sbc     m2
        cmp     #4
        bcs     @l
        lda     tyh,x
        sec
        sbc     ny+2
        clc
        adc     #2
        cmp     #4
        bcs     @l
        sec
        cpx     cur
        beq     @l
        lda     mflag,x
        and     #F_BODY
        beq     @l
        sty     t4
        ldy     tkind,x
        lda     k_rad,y
        clc
        adc     t5
        jsr     times
        ldy     #0
        jsr     apart
        ldy     t4
        bcs     @l
@yes:   sec
        rts
@no:    clc
        rts
times:  sta     m0                      ; m1:m0 = A * 8
        lda     #0
        asl     m0
        rol
        asl     m0
        rol
        asl     m0
        rol
        sta     m1
        rts

; a new way to the target.  At most five tries a thought; who finds none stands until the next one
newdir: ldx     cur
        lda     #4
        sta     ntry
        lda     mdir,x
        sta     nold
        cmp     #8                      ; found nothing the last time: every second time straight on with the search
        bcc     :+
        lda     #8
        sta     nback
        jsr     rnd
        lsr
        jcs     @round
        bcc     :++
:       tay
        lda     back,y
        sta     nback
:
        lda     #8                      ; east or west, north or south, if more than 10 units
        sta     nd1
        sta     nd2
        lda     adx+1
        bne     :+
        lda     adx
        cmp     #80
        bcc     @y
:       lda     #0
        ldy     dx+1
        bpl     :+
        lda     #4
:       sta     nd1
@y:     lda     ady+1
        bne     :+
        lda     ady
        cmp     #80
        bcc     @s
:       lda     #2
        ldy     dy+1
        bpl     :+
        lda     #6
:       sta     nd2
@s:     lda     nd1                     ; straight at it
        cmp     #8
        beq     @sing
        lda     nd2
        cmp     #8
        beq     @sing
        lda     #1                      ; 1 NE, 3 NW, 5 SW, 7 SE
        ldy     dy+1
        bpl     @no
        lda     #7
        ldy     dx+1
        bpl     @di
        lda     #5
        bne     @di
@no:    ldy     dx+1
        bpl     @di
        lda     #3
@di:    cmp     nback
        beq     @sing
        jsr     attempt
        jcc     @ok
@sing:  jsr     rnd                     ; which axis first
        cmp     #200
        bcs     @swap
        lda     ady
        cmp     adx
        lda     ady+1
        sbc     adx+1
        bcc     :+
@swap:  lda     nd1
        ldy     nd2
        sta     nd2
        sty     nd1
:       lda     nd1
        jsr     attemptn
        bcc     @ok
        lda     nd2
        jsr     attemptn
        bcc     @ok
        lda     nold
        jsr     attemptn
        bcc     @ok
@round: lda     nold                    ; any other, one way round or the other; goes on where the last search ended
        cmp     #8
        bcs     :+
        jsr     rnd
:       and     #7
        sta     nd1
        lda     nold
        cmp     #8
        lda     #1
        bcs     :+
        jsr     rnd
        lsr
        lda     #1
        bcs     :+
        lda     #7
:       sta     nd2
        ldy     #8
@any:   lda     ntry                    ; no tries or steps left: the rest the next time
        beq     @none
        lda     mbud
        beq     @none
        bmi     @none
        tya
        pha
        lda     nd1
        jsr     attemptn
        pla
        tay
        bcc     @ok
        lda     nd1
        clc
        adc     nd2
        and     #7
        sta     nd1
        dey
        bne     @any
        lda     nback
        jsr     attempt
        bcc     @ok
@none:  ldx     cur
        lda     nd1
        and     #7
        ora     #8                      ; 8 + where to go on
        sta     mdir,x
@ok:    rts
attemptn:
        cmp     nback
        beq     nono
attempt:cmp     #8
        bcs     nono
        ldy     ntry
        beq     nono
        dec     ntry
        ldy     mbud                    ; no steps left in this call: stands until its next thought
        beq     nono
        bmi     nono
        dec     mbud
        ldx     cur
        sta     mdir,x
        jsr     mwalk
        bcs     nono
        jsr     rnd
        and     #15
        ldx     cur
        sta     mcnt,x
        clc
        rts
nono:   sec
        rts
back:   .byte   4, 5, 6, 7, 0, 1, 2, 3, 8

; ---- attacks
a_face: jsr     totarget
        jsr     bearing
        ldx     cur
        sta     mang,x
        rts
; direction of dx, dy: 256 a turn.  adx, ady are lost
bearing:lda     adx+1
        ora     ady+1
        beq     :+
        lsr     adx+1
        ror     adx
        lsr     ady+1
        ror     ady
        jmp     bearing
:       lda     adx
        cmp     ady
        bcc     @yy
        beq     @diag
        tax
        lda     ady
        jsr     gdiv8
        tax
        lda     atn,x                   ; 0..32 from the x axis
        jmp     @q
@diag:  lda     #32
        bne     @q
@yy:    lda     ady
        tax
        lda     adx
        jsr     gdiv8
        tax
        lda     #64
        sec
        sbc     atn,x
@q:     ldx     dx+1
        bpl     :+
        eor     #$FF                    ; 128 - a
        sec
        adc     #128
:       ldx     dy+1
        bpl     :+
        eor     #$FF
        clc
        adc     #1
:       rts
a_guns: lda     #3
        .byte   $2C
a_gun:  lda     #1
        sta     npel
        jsr     a_face
        ldy     tkind,x
        lda     #SFX_pistol
        cpy     #1
        beq     :+
        lda     #SFX_shotgun
:       jsr     sound
        jsr     dist                    ; (adx, ady again)
        jsr     never
        jeq     @r
        jsr     rayleft                 ; too much to do: what it saw when it took aim
        bcc     @p
        jsr     sees
        jcs     @r
@p:     jsr     rnd                     ; aside by (r - r): hits when |r - r| * way < 16 units / 0.00153
        sta     m0
        jsr     rnd
        sec
        sbc     m0
        bcs     :+
        eor     #$FF
        adc     #1
:       sta     t4
        ldx     cur                     ; the player cannot be seen well: three times as wide
        ldy     mtgt,x
        iny
        bne     :+
        lda     powt+1
        beq     :+
        lda     t4
        asl
        bcs     @p1
        adc     t4
        bcc     @p2
@p1:    lda     #255
@p2:    sta     t4
:
        lda     far+1                   ; way in 16 units
        sta     m1
        lda     far
        .repeat 4
        lsr     m1
        ror
        .endrepeat
        sta     t5
        MUL     t4, t5, s0
        lda     s0+1
        cmp     #>750                   ; 12,000 / 16
        bcc     @hit
        bne     @n
        lda     s0
        cmp     #<750
        bcs     @n
@hit:   jsr     d5                      ; 3, 6 .. 15
        sta     m0
        asl
        adc     m0
        jsr     strike
@n:     dec     npel
        bne     @p
@r:     rts
d5:     jsr     rnd                     ; 1..5
:       cmp     #5
        bcc     :+
        sbc     #5
        bcs     :-
:       adc     #1
        rts
; A points to the target of cur
strike: ldx     cur
        ldy     mtgt,x
        cpy     #$FF
        bne     :+
        jmp     harm                    ; X = who
:       pha
        tya
        tax
        pla
        ldy     cur
        jmp     hurtm
a_bite: jsr     a_face
        jsr     dist
        lda     far+1
        bne     @r
        lda     far
        cmp     #64
        bcs     @r
        lda     #SFX_bite
        jsr     sound
        jsr     d5                      ; 4 .. 40
        sta     m0
        jsr     d5
        clc
        adc     m0
        asl
        asl
        jmp     strike
@r:     rts
a_claw: jsr     a_face
        jsr     dist
        lda     far+1
        bne     @throw
        lda     far
        cmp     #64
        bcs     @throw
        lda     #SFX_claw
        jsr     sound
        jsr     d8
        jsr     baron
        bcs     :+
        asl                             ; 10, 20 .. 80
        asl
        adc     m0
        asl
        jmp     strike
:       jsr     by3                     ; 3, 6 .. 24
        jmp     strike
@throw: jsr     d8
        jsr     baron
        bcs     :+
        asl                             ; 8, 16 .. 64
        asl
        asl
        bcc     :++
:       jsr     by3
:       sta     isd
        jmp     throw
d8:     jsr     rnd                     ; 1 .. 8
        and     #7
        clc
        adc     #1
        rts
by3:    sta     m0
        asl
        adc     m0
        rts
baron:  sta     m0                      ; is cur a baron?  carry clear: yes.  A = m0 = A
        ldy     cur
        lda     tkind,y
        eor     #6
        cmp     #1
        lda     m0
        rts
; the last baron is dead: something happens to the map
a_bdie: lda     brule
        beq     @r
        lda     dead
        bne     @r
        ldy     nmo
:       dey
        bmi     :+
        lda     tkind,y
        cmp     #6
        bne     :-
        lda     mflag,y
        and     #F_LIVE
        beq     :-
@r:     rts
:       lda     cur
        pha
        ldx     brule
        lda     #2
        ldy     #0
        jsr     rule
        pla
        sta     cur
        tax
        rts
a_scream:
        ldy     tkind,x
        lda     k_dsnd,y
        jmp     sound
a_xscr: lda     #SFX_gib
        jmp     sound
a_pain: ldy     tkind,x
        lda     #SFX_pain
        jmp     sound
a_fall: rts                             ; (it was no longer in the way from the moment it died)

; ------------------------------------------------------------------ harm to thing X: A points, Y = who did it ($FF the player).  keeps nothing
hurtm:  sta     hdm
        sty     hwho
        lda     mflag,x
        and     #F_LIVE
        jeq     pushr
        lda     hdm
        sta     kdm
        txa
        pha
        jsr     hurtm1
        pla
        tay                             ; pushed away, whether it lives or not
        lda     tkind,y
        cmp     #7                      ; barrels stay
        jeq     pushr
        cmp     #K_HEAVY                ; four times as heavy
        bcc     :+
        lsr     kdm
        lsr     kdm
        cmp     #6
        bne     :+
        lsr     kdm
:       lda     kdm                     ; way in all: 1.33 units a point
        lsr
        lsr
        sta     m0
        lsr
        lsr
        adc     m0
        adc     kdm
        bcs     :+
        cmp     #120
        bcc     :++
:       lda     #120
:       sta     kdm
        beq     pushr
        ldx     #NK-1                   ; its own place, a free one, or the next
:       tya
        cmp     kid,x
        beq     @slot
        dex
        bpl     :-
        ldx     #NK-1
:       lda     kdist,x
        beq     @new
        dex
        bpl     :-
        ldx     kslot
@new:   lda     #0
        sta     kdist,x
@slot:  tya
        sta     kid,x
        lda     kdist,x
        clc
        adc     kdm
        bcs     :+
        cmp     #120
        bcc     :++
:       lda     #120
:       sta     kdist,x
        txa
        pha
        ldx     hwho                    ; from where
        cpx     #$FF
        bne     @thing
        ldx     ksrc                    ; a barrel?
        cpx     #$FF
        bne     @thing
        tya
        tax
        jsr     toplayer
        jsr     oct
        eor     #4
        jmp     @dir
@thing: jsr     tothing
        jsr     oct
@dir:   sta     m0
        pla
        tax
        lda     m0
        sta     kdir,x
pushr:  rts
; the player is pushed: kdm points by thing X ($FE: the barrel at hand)
push:   cpx     #$FE
        bne     :+
        ldx     bme
:       cpx     #128
        bcs     pushr
        jsr     toplayer
        jsr     oct
        tax
        lda     kdm
        cmp     #41
        bcc     :+
        lda     #40
:       sta     m2
        lda     #149                    ; 1/8 unit a tic for a point = 149 / 2048 a picture
        sta     m3
        txa
        lsr
        bcc     :+
        lda     #105
        sta     m3
:       stx     kold
        MUL     m2, m3, s0
        ldx     kold
        ldy     #0
        lda     dirx,x
        jsr     @add
        ldy     #2                      ; pvy
        lda     diry,x
@add:   beq     pushr
        bmi     @sub
        lda     pvx,y
        clc
        adc     s0
        sta     pvx,y
        lda     pvx+1,y
        adc     s0+1
        sta     pvx+1,y
        rts
@sub:   lda     pvx,y
        sec
        sbc     s0
        sta     pvx,y
        lda     pvx+1,y
        sbc     s0+1
        sta     pvx+1,y
        rts
hurtm1: lda     tkind,x                 ; a baron has 1,000 points: counted in fours, what is left over by chance
        cmp     #6
        bne     :+
        jsr     rnd
        and     #3
        clc
        adc     hdm
        ror
        lsr
        sta     hdm
:
        lda     mhp,x
        sec
        sbc     hdm
        beq     @die
        bcc     @die
        sta     mhp,x
        lda     mflag,x                 ; asleep: wakes
        and     #F_AWAKE
        bne     :+
        jsr     wake
:       lda     tkind,x
        cmp     #7
        beq     @r
        lda     hwho
        sta     mtgt,x
        jsr     rnd
        ldy     tkind,x
        cmp     k_chance,y
        bcs     @r
        lda     mflag,x
        and     #F_AWAKE
        beq     @r
        ora     #0
        lda     mflag,x
        ora     #F_HIT
        sta     mflag,x
        lda     cur
        pha
        stx     cur
        lda     k_pain,y
        jsr     setst
        pla
        sta     cur
@r:     rts
@die:   sta     hdm                     ; how far below 0
        lda     mflag,x
        and     #F_AWAKE
        bne     :+
        jsr     enlist
        bcc     @r
:       lda     mflag,x
        and     #<~(F_STILL | F_LIVE | F_BODY)
        ora     #F_AWAKE
        sta     mflag,x
        ldy     tkind,x
        cpy     #7
        beq     @plain
        inc     kills
        lda     hdm                     ; torn to pieces?
        beq     @plain
        clc
        adc     k_hp,y
        bcs     @plain
        lda     k_xdie,y
        jmp     @set
@plain: lda     k_die,y
@set:   jsr     setst2
        ldy     tkind,x
        lda     k_drop,y
        beq     @r
        ; drops something: next free place at the end of the things
        sta     m0
        ldy     #0                      ; 256 - NDROP .. 255
:       lda     tkind+256-NDROP,y
        beq     :+
        iny
        cpy     #NDROP
        bcc     :-
        ldy     #0
:       lda     m0
        cmp     #IT_2007
        bne     :+
        lda     #62                     ; a clip with 5
        bne     :++
:       lda     #63                     ; a shotgun with 4
:       sta     tkind+256-NDROP,y
        lda     txl,x
        sta     txl+256-NDROP,y
        lda     txh,x
        sta     txh+256-NDROP,y
        lda     tyl,x
        sta     tyl+256-NDROP,y
        lda     tyh,x
        sta     tyh+256-NDROP,y
        lda     tz,x
        sta     tz+256-NDROP,y
        lda     tsec,x
        sta     tsec+256-NDROP,y
        rts
; state A for thing X (not cur), with its first tics a little shorter.  keeps X
setst2: tay
        lda     cur
        pha
        stx     cur
        txa
        pha
        tya
        jsr     setst
        pla
        tax
        pla
        sta     cur
        rts
; a barrel bursts: 128 points less the distance, to all that see it
a_burst:lda     hwho2
        lda     #0
        sta     bi
        lda     cur
        sta     bme
        ; the player
        lda     #$FF
        sta     mtgt,x
        jsr     @one
        bcc     :+
        ldx     #$FE
        jsr     harm
:       ldx     bme
        lda     txh,x
        sta     s0
        lda     tyh,x
        sta     s0+1
        jsr     blast
        ldy     #0
@l:     cpy     nmo
        bcs     @out
        cpy     bme
        beq     @n
        lda     mflag,y
        and     #F_LIVE
        beq     @n
        ldx     bme                     ; near enough at all?
        lda     txh,y
        sec
        sbc     txh,x
        clc
        adc     #5
        cmp     #11
        bcs     @n
        lda     tyh,y
        sec
        sbc     tyh,x
        clc
        adc     #5
        cmp     #11
        bcs     @n
        sty     bi
        ldx     bme
        stx     cur
        tya
        sta     mtgt,x
        jsr     @one
        bcc     :+
        ldx     bme
        stx     ksrc
        ldx     bi
        ldy     #$FF
        jsr     hurtm
        lda     #$FF
        sta     ksrc
:       ldy     bi
@n:     iny
        bne     @l
@out:   ldx     bme
        stx     cur
        rts
; harm to the target of cur by distance.  carry set: A points
@one:   jsr     totarget
        ldy     mtgt,x                  ; (dead ones turn to the player)
        lda     adx
        cmp     ady
        lda     adx+1
        sbc     ady+1
        bcs     :+
        lda     ady
        sta     adx
        lda     ady+1
        sta     adx+1
:       lda     adx+1                   ; units
        lsr
        ror     adx
        lsr
        ror     adx
        lsr
        ror     adx
        cmp     #0
        bne     @far
        lda     adx
        sec
        sbc     #16
        bcs     :+
        lda     #0
:       sta     m0
        lda     #128
        sec
        sbc     m0
        beq     @far
        bcc     @far
        pha
        lda     #2
        jsr     afford
        bcc     :+                      ; too many at once: as if in sight
        jsr     sees
        bcc     :+
        pla
        clc
        rts
:       pla
        clc
        bcs     @far
        ldx     cur
        sec
        rts
@far:   clc
        rts

; ------------------------------------------------------------------ noise of a shot: runs through all parts of the map that are open to the player's, wakes who sleeps there
noise:  ldx     psec
        ldy     pzone,x
        lda     zheard,y
        cmp     #2
        bne     nz_do
        lda     gatech                  ; all here have been woken; and no door has moved since
        jeq     nz_r
nz_do:  lda     nmore                   ; a noise that covers this place is still being told
        bpl     nz_new
        lda     gatech
        bne     nz_new
        lda     zmark,y
        cmp     #2
        jeq     nz_r
nz_new: lda     #0
        sta     gatech
        dec     strain
        jsr     far_flood
        beq     nz_r
        ldx     nmo
nz_m:   dex
        bmi     nz_done
        lda     mflag,x
        and     #F_STILL | F_LIVE | F_DEAF
        cmp     #F_STILL | F_LIVE
        bne     nz_m
        lda     tkind,x
        cmp     #7
        beq     nz_m
        ldy     tsec,x                  ; (it has not moved)
        lda     pzone,y
        tay
        lda     zmark,y
        beq     nz_m
        lda     zheard,y
        bne     nz_m
        jsr     wake
        jmp     nz_m
nz_done:lda     nliv                    ; those who have no place yet
        bpl     nz_all
        lda     #0
        sta     hrd
        lda     #$FF                    ; in the next views
        sta     nmore
        rts
noise2: dec     strain
        lda     #6                      ; so many a view
        sta     nmore
nz_p:   dec     nmore
        bmi     nz_r
        jsr     far_heard
        bcc     nz_all
        jsr     wake
        jmp     nz_p
nz_all: ldx     nzone
:       dex
        bmi     nz_r
        lda     zmark,x
        beq     :-
        cmp     zheard,x
        bcc     :-
        sta     zheard,x
        bcs     :-
nz_r:   rts

; ------------------------------------------------------------------ missiles
; cur throws at its target: isd points
newmis: ldx     #NMIS-1                 ; a free place, mi.  carry set: none
:       lda     iskind,x
        beq     @free
        dex
        bpl     :-
        sec
        rts
@free:  stx     mi
        clc
        rts
throw:  jsr     newmis
        bcc     :+
        rts
:       jsr     dist
        ldy     mtgt,x
        iny
        bne     @sharp
        lda     powt+1                  ; the player cannot be seen well: up to 14 degrees aside
        beq     @sharp
        jsr     rnd
        and     #3
        beq     @sharp
        sta     m2                      ; 1 .. 3: a quarter .. a sixteenth
        lda     dx
        pha
        lda     dx+1
        pha
        lda     dy
        sta     s0
        lda     dy+1
        jsr     @aside
        clc
        lda     dx
        adc     s0
        sta     dx
        lda     dx+1
        adc     s0+1
        sta     dx+1
        pla
        tay
        pla
        sta     s0
        tya
        jsr     @aside
        sec
        lda     dy
        sbc     s0
        sta     dy
        lda     dy+1
        sbc     s0+1
        sta     dy+1
@sharp: jsr     baron                   ; way in tics to the target: far / 10, a baron's / 15
        ldy     #10
        bcs     :+
        ldy     #15
:       jsr     nearoct
        ; speed = vector / tics
        lda     dx
        sta     s0
        lda     dx+1
        jsr     sdiv
        ldx     mi
        lda     s1
        sta     isvxl,x
        lda     s1+1
        sta     isvxh,x
        lda     dy
        sta     s0
        lda     dy+1
        jsr     sdiv
        ldx     mi
        lda     s1
        sta     isvyl,x
        lda     s1+1
        sta     isvyh,x
        ldy     cur                     ; height: from 32 units over its foot to as much over the target's
        lda     tz,y
        clc
        adc     #16
        sta     isz,x
        sta     z0
        lda     #128
        sta     iszf,x
        lda     mtgt,y
        cmp     #$FF
        beq     @pz
        tay
        lda     tz,y
        jmp     :+
@pz:    lda     pz+1
:       jsr     slopez
        jsr     baron
        lda     #1
        bcs     launch
        lda     #2
        jmp     launch
@aside: sta     s0+1                    ; s0 = +- A:s0 / 4, 8, 16
        ldy     m2
        iny
:       lda     s0+1
        cmp     #$80
        ror     s0+1
        ror     s0
        dey
        bne     :-
        lda     rni
        and     #4
        beq     :+
        sec
        lda     #0
        sbc     s0
        sta     s0
        lda     #0
        sbc     s0+1
        sta     s0+1
:       rts
; rises or falls to height A + 32 units in m0 tics
slopez: clc
        adc     #16
        jsr     sdiff
        sta     zdif
        sta     s0                      ; signed byte -> 8.8 / tics: treat as 1/8 units
        lda     #0
        ldy     s0
        bpl     :+
        lda     #$FF
:       jsr     sdiv
        ldx     mi
        lda     s1
        sta     isvzl,x
        lda     s1+1
        sta     isvzh,x
        rts
; missile mi of kind A starts at cur
launch: ldx     mi
        sta     iskind,x
        ldy     cur
        lda     txl,y
        sta     isxl,x
        lda     txh,y
        sta     isxh,x
        lda     tyl,y
        sta     isyl,x
        lda     tyh,y
        sta     isyh,x
        lda     #0
        sta     isxf,x
        sta     isyf,x
        lda     cur
        sta     iswho,x
        lda     isd
        sta     isdmg,x
        lda     iskind,x
        cmp     #3                      ; (a rocket has been heard already)
        beq     :+
        lda     #SFX_fire_throw
        jsr     sound
:
        ; fireball X: a ray over the way of the next LEG tics; istic = tics to the wall, or LEG
LEG = 12
.macro  AHEAD l, h                      ; s0 = speed * 3 / 256: half units in LEG tics
        lda     l,x
        sta     s0
        lda     h,x
        .repeat 6
        cmp     #$80
        ror
        ror     s0
        .endrepeat
        jsr     by34
.endmacro
        ldx     mi                      ; the first piece of its way is looked at in the next tic
        lda     #0
        sta     isend,x
        lda     #1
        sta     istic,x
        rts
leg:    lda     isxl,x
        sta     ax
        lda     isxh,x
        lsr
        ror     ax
        lsr
        ror     ax
        sta     ax+1
        lda     isyl,x
        sta     ay
        lda     isyh,x
        lsr
        ror     ay
        lsr
        ror     ay
        sta     ay+1
        AHEAD   isvxl, isvxh
        clc
        lda     s0
        adc     ax
        sta     bx
        lda     s0+1
        adc     ax+1
        sta     bx+1
        cmp     gridx
        jcs     @out
        AHEAD   isvyl, isvyh
        clc
        lda     s0
        adc     ay
        sta     by
        lda     s0+1
        adc     ay+1
        sta     by+1
        cmp     gridx+1
        jcs     @out
        lda     isz,x
        sta     z0
        lda     isvzl,x                 ; height: speed * 12 / 256
        sta     s0
        lda     isvzh,x
        .repeat 4
        cmp     #$80
        ror
        ror     s0
        .endrepeat
        jsr     by34
        lda     s0
        ldy     s0+1
        beq     :+
        iny
        beq     :+
        lda     #0                      ; (steeper than a ray can be: level)
:       sta     lo
        sta     hi
        lda     #$40
        sta     rmode
        stx     mi
        lda     rbud                    ; (may fall below 0: nobody else asks then)
        bmi     :+
        dec     rbud
        dec     rbud
:
        jsr     far_ray
        ldx     mi
        lda     unk
        bne     @hold
        lda     #1
        sta     isend,x
        bcs     @wall
        lda     #0
        sta     isend,x
        lda     #LEG
        sta     istic,x
        rts
@out:   lda     #1
        sta     isend,x
        sta     istic,x
        rts
@hold:  lda     #1                      ; not known yet: hangs in the air for a tic
        sta     istic,x
        rts
@wall:  ; tics = way along the long axis / speed along it; half units and 1/8 units: way * 4 / speed
        lda     isvxh,x
        bpl     :+
        eor     #$FF
:       sta     m0
        lda     isvyh,x
        bpl     :+
        eor     #$FF
:       cmp     m0
        bcs     :+
        lda     m0
:       tax                             ; speed, whole 1/8 units a tic (about 57 to 80)
        inx
        lda     hitd                    ; - 6 units for its size
        sec
        sbc     #12
        sta     s0
        lda     hitd+1
        sbc     #0
        bcs     :+
        lda     #0
        sta     s0
:       asl     s0
        rol
        asl     s0
        rol
        stx     w0
        ldy     #0                      ; (small numbers: 16 bits / 8 bits, result below 256)
        cmp     w0
        bcs     @max
        ldx     #8
:       asl     s0
        rol
        bcs     :+
        cmp     w0
        bcc     :++
:       sbc     w0
        inc     s0
:       dex
        bne     :---
        lda     s0
        clc
        adc     #1
        bcc     :+
@max:   lda     #255
:       ldx     mi
        sta     istic,x
        rts
; s0 = A:s0 * 3 / 4, signed.  keeps X
by34:   sta     s0+1
        tay
        lda     s0
        asl
        sta     s1
        tya
        rol
        sta     s1+1
        clc
        lda     s0
        adc     s1
        sta     s0
        lda     s0+1
        adc     s1+1
        cmp     #$80
        ror
        ror     s0
        cmp     #$80
        ror
        ror     s0
        sta     s0+1
        rts
; m0 = tics of 10 units to the target, from adx, ady: the long side and a part of the short one.  far is close to the true way + 0..12 %
nearoct:sty     w0
        jsr     dist
        lda     far
        sta     s0
        lda     far+1
        sta     s0+1
        ldx     #16
        lda     #0
:       asl     s0
        rol     s0+1
        rol
        cmp     w0
        bcc     :+
        sbc     w0
        inc     s0
:       dex
        bne     :--
        lda     s0+1
        bne     :+
        lda     w0
        cmp     #11                     ; (rounded up for the fast ones: speeds stay below 128)
        lda     #0
        adc     s0
        bne     :++
        lda     #1
        bne     :++
:       lda     #255
:       sta     m0
        rts
; s1 = A:s0 (signed) / m0, with 8 bits of fraction
sdiv:   sta     s0+1
        php
        plp
        bpl     :+
        sec
        lda     #0
        sbc     s0
        sta     s0
        lda     #0
        sbc     s0+1
        sta     s0+1
        lda     #$FF
        .byte   $2C
:       lda     #0
        sta     m3
        lda     #0
        sta     s1
        ldx     #24
        sta     t4
:       asl     s1
        rol     s0
        rol     s0+1
        rol     t4
        lda     t4
        bcs     :+
        cmp     m0
        bcc     :++
:       sbc     m0
        sta     t4
        inc     s1
:       dex
        bne     :---
        lda     s0                      ; result: s0 : s1
        sta     s1+1
        lda     m3
        beq     :+
        sec
        lda     #0
        sbc     s1
        sta     s1
        lda     #0
        sbc     s1+1
        sta     s1+1
:       rts
.macro  FLY f, l, h, vl, vh_
        clc
        lda     f,x
        adc     vl,x
        sta     f,x
        lda     l,x
        adc     vh_,x
        sta     l,x
        lda     vh_,x
        bmi     :+
        bcc     :++
        inc     h,x
        bcs     :++
:       bcs     :+
        dec     h,x
:
.endmacro
missiles:
        ANY     fxk, NFX
        beq     @mis
        ldx     #NFX-1                  ; short pictures burn down
:       lda     fxk,x
        beq     :+
        dec     fxt,x
        bne     :+
        lda     #0
        sta     fxk,x
:       dex
        bpl     :--
@mis:   ANY     iskind, NMIS
        bne     :+
        rts
:       ldx     #NMIS-1
@l:     lda     iskind,x
        beq     @n
        cmp     #3
        bne     :+
        jsr     @fly                    ; rockets twice
        lda     iskind,x
        beq     @n
:       jsr     @fly
@n:     dex
        bpl     @l
        rts
@fly:   dec     istic,x
        bne     @on
        lda     isend,x                 ; at a wall, or only at the end of what was looked at?
        jne     @wall
        lda     #0
        sta     unk
        jsr     leg
        lda     unk
        beq     @on
        rts
@on:
        FLY     isxf, isxl, isxh, isvxl, isvxh
        FLY     isyf, isyl, isyh, isvyl, isvyh
        clc
        lda     iszf,x
        adc     isvzl,x
        sta     iszf,x
        lda     isz,x
        adc     isvzh,x
        sta     isz,x
        ; the player?
        lda     iskind,x
        cmp     #3
        beq     @oth
        lda     dead
        bne     @oth
        lda     isxh,x
        sec
        sbc     px+2
        clc
        adc     #1
        cmp     #3
        bcs     @oth
        lda     isyh,x
        sec
        sbc     py+2
        clc
        adc     #1
        cmp     #3
        bcs     @oth
        lda     #<(22*8)
        sta     m0
        lda     #>(22*8)
        sta     m1
        lda     isxl,x
        sec
        sbc     px+1
        sta     s0
        lda     isxh,x
        sbc     px+2
        jsr     magn
        bcs     @oth
        lda     isyl,x
        sec
        sbc     py+1
        sta     s0
        lda     isyh,x
        sbc     py+2
        jsr     magn
        bcs     @oth
        lda     isz,x                   ; height: from 4 below the feet to the head
        sec
        sbc     pz+1
        clc
        adc     #4
        cmp     #32
        bcs     @oth
        stx     mi
        lda     isdmg,x
        pha
        lda     iswho,x
        tax
        pla
        jsr     harm
        ldx     mi
        jmp     @wall
@oth:   txa                             ; other monsters: every second tic
        eor     tics
        lsr
        bcs     @r2
        ldy     nact
@o:     dey
        bmi     @r
        lda     act,y
        cmp     iswho,x
        beq     @o
        jsr     @near
        bcc     @o
        jmp     @wall
@r:     lda     iskind,x                ; a rocket: those asleep too, and barrels
        cmp     #3
        jeq     @all
@r2:    rts
; does missile X meet thing A?  carry set: yes, harm is done.  keeps X, Y
@near:  sty     m2
        tay
        lda     txh,y
        sec
        sbc     isxh,x
        clc
        adc     #1
        cmp     #3
        bcs     @o2
        lda     tyh,y
        sec
        sbc     isyh,x
        clc
        adc     #1
        cmp     #3
        bcs     @o2
        lda     mflag,y
        and     #F_LIVE
        beq     @o2
        lda     #<(26*8)
        sta     m0
        lda     #>(26*8)
        sta     m1
        lda     isxl,x
        sec
        sbc     txl,y
        sta     s0
        lda     isxh,x
        sbc     txh,y
        jsr     magn
        bcs     @o2
        lda     isyl,x
        sec
        sbc     tyl,y
        sta     s0
        lda     isyh,x
        sbc     tyh,y
        jsr     magn
        bcs     @o2
        lda     isz,x
        sec
        sbc     tz,y
        clc
        adc     #4
        cmp     #32
        bcs     @o2
        stx     mi
        lda     iswho,x                 ; its own kind takes no harm
        sta     m2
        tax
        lda     tkind,x
        cmp     tkind,y
        beq     @own
        ldx     mi
        lda     isdmg,x
        pha
        tya
        tax
        pla
        ldy     m2
        jsr     hurtm
@own:   ldx     mi
        sec
        rts
@o2:    ldy     m2
        clc
        rts
@all:   ldy     nvis
@a:     dey
        jmi     @r2
        lda     visl,y
        bmi     @a
        jsr     @near
        bcc     @a
        bcs     @wall
@wall:  lda     iskind,x
        cmp     #3
        beq     @rock
        asl                             ; pictures 3, 5
        adc     #1
        pha
        lda     #0
        sta     iskind,x
        ldy     fxn
        iny
        cpy     #NFX
        bcc     :+
        ldy     #0
:       sty     fxn
        pla
        sta     fxk,y
        lda     #18
        sta     fxt,y
        lda     isxl,x
        sta     fxxl,y
        lda     isxh,x
        sta     fxxh,y
        lda     isyl,x
        sta     fxyl,y
        lda     isyh,x
        sta     fxyh,y
        lda     isz,x
        sta     fxz,y
        lda     #SFX_fire_hit
        jmp     sound
@rock:  lda     #0                      ; bursts like a barrel
        sta     iskind,x
        txa
        pha
        ldy     #ROCK
        lda     isxl,x
        sta     txl,y
        lda     isxh,x
        sta     txh,y
        lda     isyl,x
        sta     tyl,y
        lda     isyh,x
        sta     tyh,y
        lda     isz,x
        sec
        sbc     #16
        sta     tz,y
        ldx     #ROCK
        stx     cur
        jsr     blood
        ldy     fxn
        lda     #7
        sta     fxk,y
        lda     #SFX_barrel
        jsr     sound
        ldx     #ROCK
        jsr     a_burst
        pla
        tax
        rts
