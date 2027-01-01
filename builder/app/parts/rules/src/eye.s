; SPDX-License-Identifier: GPL-2.0-or-later
; eye.s: where the eye is and what the hand holds, once a view.  In the bank of questions.  GPL-2.0-or-later
v_x     = $0500                         ; (names of the page: scene.s)
v_y     = $0502
v_z     = $0504
v_a     = $0506
v_weapon = $050A
v_wx    = $050B
v_wy    = $050C
eye:
        clc                             ; eye
        lda     px+1
        adc     lvx
        sta     v_x
        lda     px+2
        adc     lvx+1
        sta     v_x+1
        clc
        lda     py+1
        adc     lvy
        sta     v_y
        lda     py+2
        adc     lvy+1
        sta     v_y+1
        lda     yaw                     ; 65536 a turn from east -> 1024 from north
        sta     m0
        lda     yaw+1
        sec
        sbc     #$40
        sta     m1
        lda     #0
        asl     m0
        rol     m1
        rol
        asl     m0
        rol     m1
        rol
        sta     v_a+1
        lda     m1
        sta     v_a
        jsr     bobs
        lda     pz+1                    ; height: feet, eye over the feet, bob
        jsr     qunits
        sty     m1
        ldy     pz
        cpy     #$80
        adc     #0
        sta     m0
        bcc     :+
        inc     m1
:        clc
        lda     m0
        adc     vh+1
        sta     m0
        bcc     :+
        inc     m1
:       ldy     #0
        lda     m2                      ; bob of the eye, signed
        bpl     :+
        dey
:       clc
        adc     m0
        sta     m0
        sta     v_z
        tya
        adc     m1
        sta     v_z+1
        jsr     wframe
        rts
; A (2 units over the local 0) -> A low, Y high byte in units.  keeps X
qunits:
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
sin16:  .byte   1, 26, 51, 75, 98, 121, 142, 162, 181, 198, 212, 225, 236, 244, 250, 254
; ---- the weapon and how it sways.  m2 = bob of the eye
bobs:   lda     pvx+1                   ; how fast: 0..16
        bpl     :+
        eor     #$FF
:       sta     m0
        lda     pvy+1
        bpl     :+
        eor     #$FF
:       cmp     m0
        bcs     :+
        lda     m0
:       lsr
        lsr
        cmp     #16
        bcc     :+
        lda     #16
:       sta     t4
        lda     dead
        beq     :+
        lda     #0
        sta     t4
:       lda     tics                    ; eye: a turn in 20 tics (kept as tics mod 20 by the difference to the last call)
        sec
        sbc     bobo
        sta     m0
        lda     tics
        sta     bobo
        lda     bobt
        clc
        adc     m0
:       cmp     #20
        bcc     :+
        sbc     #20
        bcs     :-
:       sta     bobt
        cmp     #10
        bcc     :+
        sbc     #10
:       tay
        ldx     bobs10,y
        stx     t5
        MUL     t4, t5, s0
        lda     s0+1
        lsr
        ldy     bobt
        cpy     #10
        bcc     :+
        eor     #$FF
        clc
        adc     #1
:       pha
        lda     #0                      ; weapon: only when it is ready
        sta     v_wx
        ldx     wst
        inx
        bne     @still
        lda     wy
        bne     @still
        lda     tics
        jsr     sin64
        sta     v_wy
        lda     tics
        clc
        adc     #16
        jsr     sin64
        lsr
        eor     #$FF                    ; x: 0.8 of a dot
        sec
        adc     v_wx
        ldx     s1
        beq     :+
        eor     #$FF
        clc
        adc     #1
:       sta     v_wx
        jmp     @e
@still: lda     wy
        sta     v_wy
@e:     pla
        sta     m2
        rts
bobs10: .byte   0, 79, 150, 206, 243, 255, 243, 206, 150, 79
; t4 * |sin(A * 2 pi / 64)|, s1 = 1: below 0
sin64:  tax
        and     #32
        beq     :+
        lda     #1
:       sta     s1
        txa
        and     #16
        beq     :+
        txa
        eor     #15
        tax
:       txa
        and     #15
        tax
        lda     sin16,x
        sta     t5
        MUL     t4, t5, s0
        lda     s0+1
        rts
; number of the weapon's picture: 0-3 pistol, 4-9 shotgun, 10-13 fist, 14 chaingun, 15 16 it fires, 17 rocket launcher, 18 19 flash, 20 after it, 21 22 chainsaw, 23 24 it saws
wframe: ldx     wst
        inx
        bne     :+
        lda     #0
        beq     :++
:       ldy     wst
        lda     qws_frame,y
:       sta     m0
        lda     dead
        bne     @none
        lda     weapon
        beq     @fist
        cmp     #7
        beq     @saw
        cmp     #2
        beq     @shot
        cmp     #3
        beq     @chain
        cmp     #4
        beq     @rock
        ldy     m0                      ; pistol and what has no picture of its own
        lda     wfp,y
        ldx     wfl
        beq     @set
        lda     #1
        bne     @set
@shot:  ldy     m0
        lda     wfs,y
        ldx     wfl
        beq     @set
        lda     #6
        cpx     #4
        bcc     @set
        lda     #5
        bne     @set
@fist:  lda     m0
        clc
        adc     #10
        bne     @set
@chain: ldx     #14
        lda     wst
        cmp     #$FF
        beq     @x
        inx
@two:   txa
        clc
        adc     m0
        bne     @set
@saw:   ldx     #23
        lda     wst
        cmp     #$FF
        bne     @two
        ldx     #21                     ; it rattles
        lda     tics
        and     #4
        beq     @x
        inx
        bne     @x
@rock:  ldx     #17
        lda     m0
        beq     @x
        ldx     #20
        lda     wfl
        beq     @x
        dex
        cmp     #4
        bcc     @x
        dex
@x:     txa
        bne     @set
@none:  lda     #$FF
@set:   sta     v_weapon
        rts
wfp:    .byte   0, 2, 3, 3
wfs:    .byte   4, 7, 8, 9
