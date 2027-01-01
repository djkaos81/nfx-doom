; SPDX-License-Identifier: GPL-2.0-or-later
; board.s: numbers and face for the bar under the picture, once a view; first contents of what the image does not hold.  In the bank of questions.  GPL-2.0-or-later
v_flash = $050D                         ; (names of the page: scene.s)
v_tint  = $050E
v_face  = $050F
v_ammo  = $0510
v_health = $0511
v_armor = $0512
v_mode  = $0513
v_kills = $0515
v_time  = $051B
.export view
view:   jsr     eye
        jsr     board
        jmp     near
wammo:  .byte   $FF, 0, 1, 0, 2, 3, 3, $FF
board:
        lda     #0
        ldx     wfl
        beq     :+
        lda     #4
:       sta     v_flash
        ldy     #1
        lda     hurt
        bne     :+
        ldy     #2
        lda     bonus
        bne     :+
        ldy     #0
:       sty     v_tint
        lda     hp
        sta     v_health
        lda     armor
        sta     v_armor
        ldx     weapon
        ldy     wammo,x
        lda     #255
        cpy     #0
        bmi     :+
        lda     ammo,y
        cmp     #255
        bcc     :+
        lda     #254
:       sta     v_ammo
        lda     kills
        sta     v_kills
        lda     totk
        sta     v_kills+1
        lda     itemsn
        sta     v_kills+2
        lda     toti
        sta     v_kills+3
        lda     secrets
        sta     v_kills+4
        lda     tots
        sta     v_kills+5
        lda     tics
        sta     v_time
        lda     tics+1
        sta     v_time+1
        lda     done                    ; 1 exit, 2 the secret one
        beq     :+
        asl
        sbc     #0                      ; (carry clear: one less)
        sta     v_mode
:       ldy     #10                     ; face: dead, hurt, pleased, else by health, glancing about
        lda     dead
        bne     @face
        ldy     #9
        lda     hurt
        cmp     #20
        bcs     @face
        ldy     #7
        cmp     #1
        bcs     @face
        ldy     #8
        lda     bonus
        beq     :+
        lda     wnext
        cmp     weapon
        bne     @face                   ; a new weapon
:       ldy     #0
        lda     hp
@fh:    cmp     #80
        bcs     @fd
        adc     #20
        iny
        cpy     #4
        bcc     @fh
@fd:    tya
        bne     @face
        lda     tics                    ; healthy: looks left and right
        and     #$60
        cmp     #$20
        bne     :+
        ldy     #5
:       cmp     #$60
        bne     @face
        ldy     #6
@face:  sty     v_face
        rts
