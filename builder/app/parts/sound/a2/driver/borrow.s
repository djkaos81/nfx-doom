; SPDX-License-Identifier: GPL-2.0-or-later
; Sounds of the game on voices that the music does not need at the moment, so that the music may use all sixteen.  Assembled with BORROW = number of effects.
; (in adaptive themes the same call is also named music_fx)
;   sound  A = effect: begins with the next picture; the call only notes the number (two can wait); in a game with banks the work memory of the driver and BANKM must be in place (with BANKE any program bank)
; An effect is a list: waveform slot, then for every picture  volume (0-63) and pitch (2 bytes), or volume + 64 if the pitch stays; 128 = the end.  One or two lists for each effect, four play together.
; The list goes to a silent voice.  If the music begins a note there, the effect moves to another silent voice in the same picture and the note loses nothing.  Only if all sixteen sound it covers the quietest one;
; the music goes on underneath, and the voice gets its present pitch, waveform and loudness back afterwards.
.segment "BSS2"
bsl:  .res 4                 ; place in the list; high byte 0: this channel is free
bsh:  .res 4
bsv:  .res 4                 ; voice, $FF none
bsp:  .res 4                 ; importance
bsw:  .res 4                 ; waveform slot, pitch
bfl:  .res 4
bfh:  .res 4
bsq:  .res 2                 ; effects that wait, $FF none
bsn:  .res 1
bsm:  .res 1
bso:  .res 1
.if EWORK > 0
bwork: .res 1                ; effects that play
.endif
.segment "EXTRA"
.export sound, soundstart
.if .defined(ADAPT) .or .defined(SOLO)
.export music_fx
music_fx = sound
.endif
soundstart: ldx #3
:       lda #0
        sta bsh,x
        lda #$ff
        sta bsv,x
        dex
        bpl :-
        sta bsq
        sta bsq+1
.if EWORK > 0
        lda #0
        sta bwork
.endif
        rts
sound:  ldx bsq
        bmi @put
        ldx bsq+1
        bmi @put1
        tay                  ; two wait: the second gives way if it is not more important
        lda bs_prio,y
        cmp bs_prio,x
        bcc @out
        tya
@put1:  sta bsq+1
@out:   rts
@put:   sta bsq
        rts

borrow: ldy bsq              ; runs after the music's voices
        bmi @run
        jsr bwnew
        lda bsq+1
        sta bsq
        lda #$ff
        sta bsq+1
@run:   ldx #3
.if EWORK > 0
        lda #0
        sta bwork
.endif
@ch:    lda bsh,x
        beq :+
.if EWORK > 0
        inc bwork
.endif
        jsr bwstep
:       dex
        bpl @ch
        rts

bwnew:  lda bs_l0,y
        sta src
        lda bs_h0,y
        jsr bwstart
        lda bs_h1,y
        bne :+
        rts                  ; only one voice
:       pha
        lda bs_l1,y
        sta src
        pla
bwstart: sta src+1           ; the list at src for effect Y goes to a free channel, else to the least important one
        ldx #3
@f:     lda bsh,x
        beq @go
        dex
        bpl @f
        lda #255
        sta tmp
        ldx #3
@m:     lda bsp,x
        cmp tmp
        bcs :+
        sta tmp
        stx bsn
:       dex
        bpl @m
        lda bs_prio,y
        cmp tmp
        bcc @out             ; all four are more important: left out
        ldx bsn              ; it goes on with the voice of the one that ends
@go:    lda src
        sta bsl,x
        lda src+1
        sta bsh,x
        lda bs_prio,y
        sta bsp,x
        sty bsm
        ldy #0
        lda (src),y
        sta bsw,x
        ldy bsm
        inc bsl,x
        bne @out
        inc bsh,x
@out:   rts

bwstep: ldy bsv,x            ; one picture of channel X
        bmi @find
        lda cur,y
        cmp #96
        bcs @play            ; the music is still silent there
@find:  ldy #N_WAVE-1        ; a voice whose sound has ended and that no other effect uses
@s:     lda cur,y
        cmp #96
        bcs @quiet
@no:    dey
        bpl @s
        ldy bsv,x
        bpl @play            ; none: it stays where it is
        lda #0               ; and a new one covers the quietest
        sta tmp
        sta bsn
        ldy #N_WAVE-1
@q:     tya
        cmp bsv
        beq :+
        cmp bsv+1
        beq :+
        cmp bsv+2
        beq :+
        cmp bsv+3
        beq :+
        lda cur,y
        cmp tmp
        bcc :+
        sta tmp
        sty bsn
:       dey
        bpl @q
        ldy bsn
        jmp @take
@quiet: tya
.ifdef ADAPT
        cmp #N_WAVE-1        ; the place's own sound (wind, fire) keeps the last voice
        bne :+
        lda amb
        bne @no
        tya
:
.endif
        cmp bsv
        beq @no
        cmp bsv+1
        beq @no
        cmp bsv+2
        beq @no
        cmp bsv+3
        beq @no
        sty bsn
        jsr bwback           ; the voice that the music needs now
        ldy bsn
@take:  tya
        sta bsv,x
@play:  sty bsn
        lda bsl,x
        sta src
        lda bsh,x
        sta src+1
        ldy #0
        lda (src),y
        bmi @end
        cmp #64
        bcs @same
        pha
        iny
        lda (src),y
        sta bfl,x
        iny
        lda (src),y
        sta bfh,x
        pla
@same:  and #63
        sta tmp
        tya                  ; 1 or 3 bytes further
        sec
        adc bsl,x
        sta bsl,x
        bcc :+
        inc bsh,x
:       lda bsn
        asl
        asl
        asl
        tay
        lda bfl,x
        sta WREG,y
        lda bfh,x
        sta WREG+1,y
        lda bsw,x
        sta WREG+5,y
        lda tmp
        sta WREG+6,y
        rts
@end:   jsr bwback
        lda #0
        sta bsh,x
        lda #$ff
        sta bsv,x
        rts
bwback: ldy bsv,x            ; the voice as the music has it now
        bmi @no
        stx bso
        lda cur,y
        tax
        lda exp6,x
        pha
        lda vsl,y
        pha
        lda fhi,y
        pha
        lda flo,y
        pha
        tya
        asl
        asl
        asl
        tay
        pla
        sta WREG,y
        pla
        sta WREG+1,y
        pla
        sta WREG+5,y
        pla
        sta WREG+6,y
        ldx bso
@no:    rts
