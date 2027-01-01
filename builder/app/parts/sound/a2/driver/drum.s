; SPDX-License-Identifier: GPL-2.0-or-later
; The drum kit of a game (KIT = 1): kick, snare, toms = the console's sample channel and two sine voices, cymbals = two or four voices whose common table changes every fourth picture.
; Made by a5/drums/kitlib.py.  An event of the noise voice names a combination of strokes (tables dmcrate, dmcaddr, dmclen of the music, in this use: first stroke, lane + drum, attenuation).
; Three lanes, each a pair of voices: lane k = voices 2k and 2k+1.  The compiler keeps the notes away from them in every bar in which they are used; if a note begins there all the same, the drum gives way.
;   kitdry   a byte that the game may set after music_play: not 0 = without the sample channel (for pictures that are timed by counting cycles; the drums lose their stroke, not their tone)
; Waveform places: KSIN (sine, always) and KTAB, which it shares with the second of two recorded effects: while that one plays, the cymbals sound with the noise of the chip.
.ifndef KWORK
KWORK = 6                    ; a picture in which strokes begin counts as so many events
.endif
.ifndef KFULL
KFULL = 9
.endif
KCUR = 8                     ; the loudness that a lane's voices seem to have, so that no effect takes them
; FXBUSY: is the cymbals' table taken by an effect?  With FX4 only while the first effect has two streams and a second one plays
.ifdef STREAM
.macro FXBUSY reg
.if .xmatch({reg}, Y)
        ldy fph+1
.ifdef FX4
        beq *+6              ; (no label here: @names go on)
        ldy fk
        dey
.endif
.else
        ldx fph+1
.ifdef FX4
        beq *+6              ; (no label here: @names go on)
        ldx fk
        dex
.endif
.endif
.endmacro
.endif
KNOISE = 8                   ; the table counts as this much softer than the reference while the chip's noise takes its place (steps of 0.376 dB)
.segment "BSS2"
kn:     .res 3               ; pictures that are left, 0: free
kpl:    .res 3
kph:    .res 3
ka:     .res 3               ; attenuation of the stroke
kt:     .res 3               ; kind: 0 skin, bit 0 cymbal with table, bit 1 its second pair, bit 2 it rings
ku:     .res 3               ; picture within the table
kown:   .res 1               ; lane whose table sounds, bit 7: none
kpk:    .res 1               ; how much softer that table is than the reference
kq:     .res 1               ; combination that begins in this picture, 0: none
kfx:    .res 1               ; not 0: an effect has the place of the table
kzn:    .res 1               ; the console's noise: pictures left, place in its data, attenuation, rank
kzl:    .res 1
kzh:    .res 1
kza:    .res 1
kzr:    .res 1
kzq:    .res 1               ; its speed in the next picture and in all later ones
kzp:    .res 1
kitdry: .res 1
.export kitdry
.segment "EXTRA"
kitstart: lda #0             ; before a piece begins
        ldx #kzn-kn
:       sta kn,x
        dex
        bpl :-
        sta kitdry
.if .defined(TAKE) .and .defined(ADAPT)
        sta fagn             ; (a5/fx/take.py's count of pictures; Doom clears the memory itself, its addresses stay)
.endif
        lda #$ff
        sta kown
        lda #64              ; the level at which the kit's samples begin and end
        sta $4011
        BANK BANKK
        ldx #31
:       lda ksine,x
        sta WAVES+32*KSIN,x
        dex
        bpl :-
        BANK BANKM
        rts
kitstop: lda #0              ; the piece is stopped: the voices are silent already
        sta kn
        sta kn+1
        sta kn+2
        sta kzn
        sta kq
        lda #$0f
        sta $4015
        rts
kitmark: ldy kq              ; before the effects look for silent voices: these are taken
        beq @out
@l:     lda dmcaddr,y
        and #3
        cmp #3
        beq @n
        asl
        tax
        lda dmcaddr,y
        and #$7c
        beq @n
        lda row,x            ; nothing to end there but the notes between the strokes
        ora row+1,x
        beq :+
        lda #0
        sta row,x
        sta row+1,x
        sta cnt,x
        sta cnt+1,x
        sta rem,x
        sta rem+1,x
        sta vib,x
        sta vib+1,x
:       lda #KCUR
        sta cur,x
        sta cur+1,x
@n:     lda dmcaddr,y
        bmi @w
        iny
        bne @l
@w:
@out:   rts
kitplay: lda kq
        ora kn
        ora kn+1
        ora kn+2
        ora kzn
        beq :+
        BANK BANKK
        jsr kitrun
        BANK BANKM
:       rts
        KITSEGMENT
krg:    .byte 0, 16, 32      ; registers of a lane's first voice
kitrun: ldy kq
        jeq kitgo
        sty sy
kstroke: ldy sy              ; ---- a stroke begins
        lda dmcaddr,y
        and #3
        sta vx
        tax
        lda dmcaddr,y
        lsr
        lsr
        and #31
        sta tmp
        bne :+
        jsr kitend           ; drum 0: only what sounds in this lane ends
        jmp @next
:       tay
        cpx #3
        jeq @smp             ; a sample without voices
        cpx kown             ; a table that was renewed for this lane stays as it is
        bne :+
        lda #$80
        sta kown
:       ldy sy
        lda dmclen,y
        and #$7f
        sta ka,x
        lda #0
        sta ku,x
        ldy tmp
        lda kd_len,y
        sta kn,x
        lda kd_lo,y          ; phases (middle byte, highest of each) and pitches of both voices at the beginning
        sta src
        lda kd_hi,y
        sta src+1
        lda kd_b_lo,y        ; what follows picture by picture
        sta kpl,x
        lda kd_b_hi,y
        sta kph,x
        lda kd_type,y
        lsr
        bcc @kind
        ora #$40             ; (bit 7 after turning it back: its first picture)
@kind:  rol
        sta kt,x
        lsr
        bcc @voices
        and #2
        bne @own             ; a ringing cymbal brings its own table
        lda kown             ; a hi-hat sounds with the table of a cymbal that still rings
        bpl @voices
@own:   stx kown
@voices: lda krg,x
        tax
        ldy #0               ; both voices stand still, then they begin together, the second one half a step further.  Twice, because the engine writes the same places back once per sample
        tya
        sta WREG,x
        sta WREG+1,x
        sta WREG+8,x
        sta WREG+9,x
        sta WREG+2,x         ; (the lowest byte of a phase is 0 everywhere)
        sta WREG+10,x
.repeat 2, J
        lda (src),y
        sta WREG+3,x
        sta WREG+11,x        ; (half a step is one in the highest byte)
        iny
        lda (src),y
        sta WREG+4,x
        iny
        lda (src),y
        sta WREG+12,x
.if J = 0
        ldy #0
.endif
.endrepeat
        iny
        lda (src),y
        sta WREG,x
        iny
        lda (src),y
        sta WREG+1,x
        iny
        lda (src),y
        sta WREG+8,x
        iny
        lda (src),y
        sta WREG+9,x
        lda #KSIN            ; (a cymbal gets its place below)
        sta WREG+5,x
        sta WREG+13,x
        ldy tmp
        lda kd_nlen,y        ; the console's noise belongs to the most important drum
        beq @smp
        ldx kzn
        beq :+
        lda kzr
        cmp kd_rank,y
        bcc @smp
        lda kd_nlen,y
:       sta kzn
        lda kd_rank,y
        sta kzr
        ldx vx
        lda ka,x
        sta kza
        lda kd_n_lo,y
        sta src
        clc
        adc #2
        sta kzl
        lda kd_n_hi,y
        sta src+1
        adc #0
        sta kzh
        ldy #0
        lda (src),y
        sta kzq
        iny
        lda (src),y
        sta kzp
@smp:   ldy sy
        lda dmclen,y
        bpl @next
        lda kitdry
        bne @next
        ldy tmp
        lda kd_rate,y
        sta $4010
        ldx kd_smp,y
        lda ksa,x
        sta $4012
        lda ksl,x
        sta $4013
        lda #$0f
        sta $4015
        lda #$1f
        sta $4015
@next:  ldy sy
        inc sy
        lda dmcaddr,y
        jpl kstroke
        lda #0
        sta kq
kitgo:                       ; ---- what sounds goes on
        ldx kown             ; whose table?  $FF: no cymbal, $80: the one whose table it was has ended
        bpl @have
        inx
        jeq @none
        ldx #2
        ldy #$ff
@find:  lda kn,x             ; a hi-hat that still sounds goes on with its own table, from its next one on
        beq :+
        lda kt,x
        lsr
        bcc :+
        ldy kown
        lda ku,x
        beq @take
:       dex
        bpl @find
        sty kown
        jmp @none
@take:  stx kown
@have:  lda ku,x
        beq @new
.ifdef STREAM
        lda kfx              ; a table that has waited
        jeq @none
        bne @fetch
.else
        jne @none
.endif
@new:   lda kt,x             ; the first table of a stroke at once, the later ones a picture late if this one is full
        bmi @fetch
        lda load_
        cmp #KFULL
        bcc @fetch
        ldy kfx
        bne @fetch
        inc kfx
        jne @none
@fetch: lda kpl,x
        sta src
        lda kph,x
        sta src+1
        ldy #0
        lda (src),y
        sta kpk
.ifdef STREAM
        FXBUSY Y             ; the second effect has the place: the table comes when it has ended
        sty kfx
        jne @none
.else
        sty kfx
.endif
        ldy #5
.repeat 32, I
        lda (src),y
        sta WAVES+32*KTAB+I
        iny
.endrepeat
@none:  lda kpk
.ifdef STREAM
        FXBUSY X
        beq :+
        lda #KNOISE
:
.endif
        sta ptr
.repeat 3, Z
.scope
R = WREG+16*Z
        lda kn+Z
        jeq done
        lda row+2*Z          ; the music plays a note here: the drum gives way
        ora row+2*Z+1
        beq :+
        lda #0
        sta kn+Z
        jmp gone
:       dec kn+Z
        bne :+
        ldx #Z
        jsr kitend
        jmp done
:       lda #KCUR
        sta cur+2*Z
        sta cur+2*Z+1
        lda kpl+Z
        sta src
        lda kph+Z
        sta src+1
        lda kt+Z
        bne cymbal
        ldy #2
        lda (src),y
        clc
        adc ka+Z
        bcc :+
        lda #255
:       tax
        lda kx0,x
        sta R+6
        lda kx1,x
        sta R+14
        dey
        lda (src),y
        sta R+1
        sta R+9
        dey
        lda (src),y
        sta R
        sta R+8
        lda #3
        jmp on
cymbal:
.ifdef STREAM
        lda #KTAB
        FXBUSY Y
        beq :+
        lda #15
:
.else
        lda #KTAB
.endif
        sta R+5
        sta R+13
        ldy ku+Z
        iny
        lda (src),y
        clc
        adc ka+Z
        bcs silence_
        sec
        sbc ptr
        bcs :+
        lda #0
:       tax
        lda kx0,x
        jmp :+
silence_: lda #0
:       sta R+6
        sta R+14
        sty ku+Z
        cpy #1
        bne :+
        lda kt+Z
        and #$7f
        sta kt+Z
:       cpy #4
        bne done
        lda #0
        sta ku+Z
        lda #37
on:     clc
        adc src
        sta kpl+Z
        bcc done
        inc kph+Z
        jmp done
gone:   lda #$80
        ldx kown
        cpx #Z
        bne done
        sta kown
done:
.endscope
.endrepeat
        lda kzn
        beq @out
        dec kzn
        beq @still
        lda kzq
        sta $400e
        lda kzp
        sta kzq
        lda kzl
        sta src
        lda kzh
        sta src+1
        ldy #0
        lda (src),y
        inc kzl
        bne :+
        inc kzh
:       clc
        adc kza
        bcc :+
        lda #255
:       tax
        lda kxn,x
        ora #$30
        sta $400c
@out:   rts
@still: lda #$30
        sta $400c
        rts
kitend: lda #0               ; lane X falls silent and belongs to the music again
        sta kn,x
        cpx kown
        bne :+
        lda #$80
        sta kown
:       ldy krg,x
        lda #0
        sta WREG+6,y
        sta WREG+14,y
        txa
        asl
        tay
        lda #255
        sta cur,y
        sta cur+1,y
        rts
