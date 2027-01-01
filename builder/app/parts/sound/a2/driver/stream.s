; SPDX-License-Identifier: GPL-2.0-or-later
; Recorded sounds of a game on voices that the music does not need at the moment.  Takes the place of borrow.s when STREAM is defined (with SOLO).  The call is the same:
;   music_fx  A = effect: the call only notes the number (two can wait).  Any program bank; the work memory of the driver must be in the window
;   fxlean    a byte that the game may set (0 or not 0) between two effects: not 0 = only the first of two streams is played from the next effect on (less processor time, duller)
; How: a voice runs through its 32 steps once a picture, and once a picture its table gets the next 32 values of the recording (1,890 a second).  music_tick does this before anything else, so that the moment hardly moves,
; and puts the voices back to the beginning of the table at the same moment: a picture that comes late or early makes the last value a little longer or shorter and is not heard as a click.
; An effect has one stream (two voices with the same table: twice the loudness) or two (the second half a step later and a refinement of the first), and one more voice for noise.
; Two effects play together: the first player has two tables (slots FXSLOT, FXSLOT+1), the second one (FXSLOT+2) and plays the first stream only.
; The data of an effect lie in one bank, anywhere in it: a5/fx/packed.py.  A picture: noise (loudness * 16 + speed), then for each stream loudness and 8 bytes of four values.
; FX4 (29 December 2026, less noise): sixteen levels in place of four (a5/fx/smooth.py), a picture is noise, then for each stream loudness and 16 bytes of two values; one stream is played by two voices HALF A STEP APART,
; which rounds its steps off; a second stream only where the recording lies high.
.ifdef FXSAFE                 ; (29 December 2026, evening) no value changes while a voice is reading it: see TAILS
.ifndef FXINC
FXINC = 1250                 ; 31 steps a picture: a tick may come half a step late before the table begins again
.endif
.else
FXINC = 1270                 ; 31.5 steps a picture
.endif
.ifdef FX4
FX1ST = 18                   ; bytes of a picture with one stream, with two
FX2ST = 35
.else
FX1ST = 10
FX2ST = 19
.endif
FXSLOT = 9
.ifdef FXWORK
.ifndef FXNEW
FXNEW = 6
.endif
.endif
.segment "BSS2"
bsq:  .res 2                 ; effects that wait, $FF none
fpl:  .res 2                 ; the two players: next picture of the data; high byte 0 = free
fph:  .res 2
fpb:  .res 2                 ; its bank
fpn:  .res 2                 ; pictures that are left
fpp:  .res 2                 ; importance
fst:  .res 2                 ; bytes of a picture
fk:   .res 2                 ; streams that are played
fva:  .res 2                 ; loudness of the first stream
.ifdef FXHELP                 ; (with FX4 and FXSAFE) HELPERS: an effect of one stream is played by four voices a quarter of a step apart, each half as loud, as long as the music leaves two more silent: its steps become rounder
FXPL = 10
.else
FXPL = 6
.endif
fvo:  .res FXPL              ; voices: first, second, noise of each player, then two helpers of each; $FF none
fvq:  .res FXPL              ; the same as places of their registers (voice * 8), $FF none
.ifdef FXHELP
hon:  .res 2                 ; the player has its helpers
hvl:  .res 1
hv2:  .res 1                 ; with two streams: loudness of the second one's helper
fvb:  .res 1                 ; and its whole loudness
.endif
fb:   .res FX2ST             ; the picture
bso:  .res 1
fxlean: .res 1
.ifdef TONES
fton: .res 2                 ; a player plays tones instead of values: 1 = its table is not there yet, 2 = it is
.endif
.ifdef FXWORK
bwork: .res 1
fdry: .res 1                 ; the search for a silent voice goes on here in this picture, $FF: there is none
.endif
.export music_fx, sound, soundstart, fxlean
.segment "EXTRA"
music_fx = sound
soundstart: ldx #2*FXPL-1
        lda #$ff
:       sta fvo,x
        dex
        bpl :-
        sta bsq
        sta bsq+1
        lda #0
        sta fph
        sta fph+1
        sta fxlean
.ifdef FXHELP
        sta hon
        sta hon+1
.endif
.ifdef FX4
        lda #1
        sta fk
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
fxbegin:                     ; the first thing in every picture
.ifdef FXWORK
        lda #0
        sta bwork
.endif
        lda bsq
        bpl :+
        lda fph
        ora fph+1
        beq fxno
:       BANK BANKE
        jmp fxrun
.ifdef FXHELP
fxafter: jsr fxmain
        lda hon
        ora hon+1
        beq :+
        BANK BANKE
        jsr hcheck
        BANK BANKM
:       rts
fxmain:
.else
fxafter:
.endif
        lda fph              ; after the music's voices: is the music still silent on those that the effects use?
        beq :+
        .repeat 3, I
        ldy fvo+2-I
        bmi fxask
        lda cur,y
        cmp #96
        bcc fxask
        .endrepeat
:       lda fph+1
        beq fxno
        .repeat 3, I
        ldy fvo+5-I
        bmi fxask
        lda cur,y
        cmp #96
        bcc fxask
        .endrepeat
fxno:   rts
fxask:  BANK BANKE
.ifdef FXHELP
        jsr hdrop            ; the effects' own voices come first
.endif
        jsr fxcheck
        BANK BANKM
        rts
fxcopy: sta BANKREG          ; the picture at src, Y+1 bytes (10 or 19) from bank A
        cpy #FX1ST-1
        beq @ten
        .repeat FX2ST-FX1ST, I
        lda (src),y
        sta fb,y
        dey
        .endrepeat
@ten:   .repeat FX1ST-1
        lda (src),y
        sta fb,y
        dey
        .endrepeat
        lda (src),y
        sta fb
        BANK BANKE
        rts
.segment "EFFECTS"
.ifdef FX4
.macro TABLE slot, data, from, to    ; from, to: groups of four values = two bytes
.repeat 2 * (to - from + 1), I
        ldx fb + data + 2 * from + I
        lda fxt,x
        sta WAVES + 32 * (FXSLOT + slot) + 4 * from + 2 * I
        lda fxt + 256,x
        sta WAVES + 32 * (FXSLOT + slot) + 4 * from + 2 * I + 1
.endrepeat
.endmacro
.else
.macro TABLE slot, data, from, to    ; four values of two bits from every byte
.repeat to - from + 1, I
        ldx fb + data + from + I
        .repeat 4, J
        lda fxt + 256 * J,x
        sta WAVES + 32 * (FXSLOT + slot) + 4 * (from + I) + J
        .endrepeat
.endrepeat
.endmacro
.endif
fxrun:
.ifdef FXHELP
        jsr fxplay           ; first what must not be late
        lda bwork            ; not in a picture in which an effect begins, and only one search in a picture
        bne @quit
        ldx #0
        jsr hfind
        bcs @quit
        inx
        jmp hfind
@quit:  rts
hfind:  clc                  ; C = 1: it has searched
        lda hon,x            ; helpers for player X from the next picture on
        bne @no
        lda fph,x
        beq @no
        lda hfr,x            ; its own three voices first
        tay
        lda fvo,y
        ora fvo+1,y
        ora fvo+2,y
        bmi @no
        lda #$ff
        sta hvl
        ldy #N_WAVE-1
@s:     lda cur,y
        cmp #96
        bcc @next
        jsr fxused
        beq @next
        tya
        cmp fvo+6
        beq @next
        cmp fvo+7
        beq @next
        cmp fvo+8
        beq @next
        cmp fvo+9
        beq @next
        lda hvl
        bpl @both
        sty hvl
@next:  dey
        bpl @s
        sec
@no:    rts
@both:  stx tmp
        lda hhe,x
        tax
        tya
        jsr @take
        inx
        lda hvl
        jsr @take
        ldx tmp
        inc hon,x
        sec
        rts
@take:  sta fvo,x
        asl
        asl
        asl
        sta fvq,x
        tay
        lda #0
        sta WREG+6,y
        sta WREG+2,y
        lda #<FXINC
        sta WREG,y
        lda #>FXINC
        sta WREG+1,y
        rts
hfr:    .byte 0,3
hhe:    .byte 6,8
hregs:  sta bso              ; the helpers of player X play too, from tables A and Y
        sty tmp
        lda hon,x
        beq @no
        lda hhe,x
        tax
        ldy fvq,x
        lda #0
        jsr @h
        ldy fvq+1,x
        lda hv2
        sta hvl
        lda tmp
        sta bso
        lda #1
@h:     sta WREG+4,y
        lda hvl
        sta WREG+6,y
        lda #$80
        sta WREG+3,y
        lda bso
        sta WREG+5,y
@no:    rts
hhalf:  lda hon,x            ; loudness of player X shared out, before fxregs
        beq :+
        lda fb+1
        lsr
        sta hvl
        sta hv2
        adc #0
        sta fb+1
        lda #1
:       rts
hcheck: ldx #1               ; the music has moved on: does it need a helper of player X?
@p:     lda hon,x
        beq @next
        lda hhe,x
        tay
        lda fvo,y
        sta tmp
        lda fvo+1,y
        tay
        lda cur,y
        cmp #96
        bcc @off
        ldy tmp
        lda cur,y
        cmp #96
        bcs @next
@off:   jsr hoff
@next:  dex
        bpl @p
        rts
hdrop:  stx hvl              ; no helpers from here on; keeps X
        ldx #1
        jsr hoff
        dex
        jsr hoff
        ldx hvl
        rts
hoff:   lda hon,x            ; the helpers of player X go back to the music, its own two voices get their whole loudness.  Keeps X
        beq @no
        dec hon,x
        txa
        pha
        lda hhe,x
        tax
        jsr @back
        inx
        jsr @back
        pla
        tax
        lda hfr,x
        tay
        lda fva,x
        pha
        lda fvq+1,y
        pha
        lda fvq,y
        tay
        pla
        sta tmp
        pla
        cpy #$ff
        beq :+
        sta WREG+6,y
:       ldy tmp
        bmi @no
        pha
        txa
        bne :+
        lda fk
        lsr
        bcs :+
        pla
        lda fvb              ; two streams: the second voice has a loudness of its own
        sta WREG+6,y
@no:    rts
:       pla
        sta WREG+6,y
        rts
@back:  jsr bwback
        lda #$ff
        sta fvo,x
        sta fvq,x
        rts
fxplay:
.endif
.ifdef FXWORK
        lda #N_WAVE-1
        sta fdry
        lda #0               ; FXWORK for every effect that plays, FXNEW for one that begins
        ldy fph
        beq :+
        lda #FXWORK
:       ldy fph+1
        beq :+
        clc
        adc #FXWORK
:       sta bwork
        ldy bsq
        bmi :++
        tay                  ; an effect that begins while another plays waits a picture if the music gets a waveform now
        beq :+
        ldx wtim
        dex
        beq :++
:       clc
        adc #FXNEW
        sta bwork
        ldy bsq
.else
        ldy bsq
        bmi :+
.endif
        jsr fxnew
        lda bsq+1
        sta bsq
        lda #$ff
        sta bsq+1
:       lda fph
        jeq @p1
        ldx #0
        jsr fxnext
        jcs @p1
.ifdef TONES
        lda fton
        beq :+
        jsr fxtone
        jmp @p1
:
.endif
        ldy fk
        dey
        jne @two
.ifdef FXSAFE
        TABLE 0, 2, 0, 6
.else
        TABLE 0, 2, 0, 7
.endif
        lda fb+1
        sta fva
.ifdef FXHELP
        ldx #0
        jsr hhalf
        lda #FXSLOT
        tay
        jsr hregs
        lda fb+1
.endif
.ifdef FX4
        ldy #1               ; half a step apart: rounder
.else
        ldy #0
.endif
        jmp @reg
@two:   TABLE 0, 2, 0, 6     ; the last four values come last: the voices still stand there
        TABLE 1, FX1ST+1, 0, 6
.ifndef FXSAFE
        TABLE 0, 2, 7, 7
        TABLE 1, FX1ST+1, 7, 7
.endif
        lda fb+1
        sta fva
.ifdef FXHELP
        lda fb+FX1ST
        sta fvb
        ldx #0
        jsr hhalf
        beq :+               ; (Z = 1: no helpers)
        lda fb+FX1ST
        lsr
        sta hv2
        adc #0
        sta fb+FX1ST
        lda #FXSLOT
        ldy #FXSLOT+1
        jsr hregs
:
.endif
        lda fb+FX1ST
        ldy #1               ; half a step further
@reg:   sty tmp
        ldx #0
        jsr fxregs
.ifdef FXSAFE                 ; TAILS: the last four values of a table are still being played, with the old loudness, until fxregs has put the voices back to its beginning.  Written before that they were heard as a click
        TABLE 0, 2, 7, 7
        lda fk
        lsr
        bcs @p1
        TABLE 1, FX1ST+1, 7, 7
.endif
@p1:    lda fph+1
        jeq fxnone
        ldx #1
        jsr fxnext
        jcs fxnone
.ifdef TONES
        lda fton+1
        beq :+
        ldx #1
        jmp fxtone
:
.endif
.ifdef FX4                    ; the cymbals keep their table: the second player has the middle place, unless the first one plays two streams
        ldx fk
        dex
        beq :+
        jmp @far
:
.ifdef FXSAFE
        TABLE 1, 2, 0, 6
.else
        TABLE 1, 2, 0, 7
.endif
        lda #FXSLOT+1
        jmp @near
.ifdef FXSAFE
@far:   TABLE 2, 2, 0, 6
.else
@far:       TABLE 2, 2, 0, 7
.endif
        lda #FXSLOT+2
@near:  ldy fvq+3
        bmi :+
        sta WREG+5,y
:       ldy fvq+4
        bmi :+
        sta WREG+5,y
:       lda #1
.else
        TABLE 2, 2, 0, 7
        lda #0
.endif
        sta tmp
        lda fb+1
        sta fva+1
.ifdef FXHELP
        ldx #1
        jsr hhalf
        lda #FXSLOT+1
        ldy fk
        dey
        beq :+
        lda #FXSLOT+2
:       tay
        jsr hregs
        lda #1
        sta tmp
        lda fb+1
.endif
        ldx #3
.ifdef FXSAFE
        jsr fxregs
        lda fk
        lsr
        bcc @t2
        TABLE 1, 2, 7, 7
        rts
@t2:    TABLE 2, 2, 7, 7
        rts
.endif
fxregs: ldy fvq+1,x          ; A: loudness of the second voice, tmp: its place in the table
        bmi :+
        sta WREG+6,y
        lda #0
        sta WREG+3,y
        lda tmp
        sta WREG+4,y
:       ldy fvq,x
        bmi :+
        lda #0
        sta WREG+3,y
        sta WREG+4,y
        lda fb+1
        sta WREG+6,y
:
fxhiss: ldy fvq+2,x
        bmi fxnone
        lda fb
        and #15
        tax
        lda fxnl,x
        sta WREG,y
        lda fxnh,x
        sta WREG+1,y
        lda fb
        lsr
        lsr
        lsr
        lsr
        tax
        lda fxnv,x
        sta WREG+6,y
fxnone: rts
.ifdef TONES
; An effect of clear tones (bs_k = 129) has no recorded values: a picture is noise, loudness and pitch (low, high) of one voice, the same of the other, 3 bytes free.  Both play the soft table fxsoft.
fxtone: lda fton,x           ; player X
        cmp #1
        bne @there
        inc fton,x
        ldy #31
        txa
        bne @other
:       lda fxsoft,y
        sta WAVES+32*FXSLOT,y
        dey
        bpl :-
        bmi @there
@other: lda fxsoft,y
        sta WAVES+32*(FXSLOT+2),y
        dey
        bpl @other
@there: lda fb+1
        sta fva,x
        txa
        beq :+
        ldx #3
:       ldy fvq,x
        bmi :+
        lda fb+2
        sta WREG,y
        lda fb+3
        sta WREG+1,y
        lda fb+1
        sta WREG+6,y
:       ldy fvq+1,x
        bmi :+
        lda fb+5
        sta WREG,y
        lda fb+6
        sta WREG+1,y
        lda fb+4
        sta WREG+6,y
:       jmp fxhiss
.endif
fxnext: lda fpn,x            ; next picture of player X into fb; C = 1: it has ended
        beq fxend
        dec fpn,x
        lda fpl,x
        sta src
        lda fph,x
        sta src+1
        lda src
        clc
        adc fst,x
        sta fpl,x
        bcc :+
        inc fph,x
:       ldy #FX1ST-1
        lda fk,x
        lsr
        bcs :+
        ldy #FX2ST-1
:       lda fpb,x
        jsr fxcopy
        clc
        rts
fxend:
.ifdef FXHELP
        jsr hoff
.endif
        lda #0               ; player X is free, its voices go back to the music
        sta fph,x
.ifdef FX4
        txa
        bne :+
        lda #1               ; the middle table is free again
        sta fk
:
.endif
.ifdef FXWORK
        lda #N_WAVE-1
        sta fdry             ; its voices may be silent ones
.endif
        txa
        beq :+
        lda #3
:       tax
        jsr @v
        inx
        jsr @v
        inx
@v:     jsr bwback
        lda #$ff
        sta fvo,x
        sta fvq,x
        sec
        rts
fxnew:
.ifdef FXHELP
        sty sy
        jsr hdrop
        ldy sy
.endif
        lda fph              ; effect Y begins
        beq @p0
        lda fph+1
        beq @p1
        lda fpp              ; both play: the less important one gives way, if the new one is not less important still
        cmp fpp+1
        lda bs_prio,y
        bcc @v0
        cmp fpp+1
        bcc @drop
        sty sy
        ldx #1
        jsr fxend
        ldy sy
        jmp @p1
@v0:    cmp fpp
        bcc @drop
        sty sy
        ldx #0
        jsr fxend
        ldy sy
@p0:    ldx #0
        lda bs_k,y
        cmp #2
        bne @go
        lda fxlean
        beq @two
        lda #2
        bne @one
@drop:  rts
@p1:    ldx #1
        lda bs_k,y
        cmp #2
        bne @go
        lda fxlean
        bne @one
        lda bs_prio,y
        cmp fpp
        bcc @one
        jsr fxmove           ; two streams need the first player: what plays there goes on with one table
        ldx #0
@two:   lda #2
        sta fk,x
        bne @s2
@go:    lda #1               ; one stream in the data
        sta fk,x
        lda #FX1ST
        bne @set
@one:   lda #1               ; only the first of two
        sta fk,x
@s2:    lda #FX2ST
@set:   sta fst,x
        lda bs_l,y
        sta fpl,x
        lda bs_h,y
        sta fph,x
        lda bs_b,y
        sta fpb,x
        lda bs_n,y
        sta fpn,x
        lda bs_prio,y
        sta fpp,x
.ifdef TONES
        lda bs_k,y
        asl
        lda #0
        rol
        sta fton,x
.endif
        lda #0
        sta fva,x
        txa
        beq :+
        ldx #3
:       jsr fxfind
        inx
        jsr fxfind
        inx
        jmp fxfind
fxmove:
.ifdef TONES
        lda fton
        beq :+
        lda #1               ; its table is needed in the other place
:       sta fton+1
.endif
        lda fpl
        sta fpl+1
        lda fph
        sta fph+1
        lda fpb
        sta fpb+1
        lda fpn
        sta fpn+1
        lda fpp
        sta fpp+1
        lda fst
        sta fst+1
        lda #1
        sta fk+1
        sty sy
        ldx #2
:       lda fvo,x
        sta fvo+3,x
        lda fvq,x
        sta fvq+3,x
        lda #$ff
        sta fvo,x
        sta fvq,x
        dex
        bpl :-
        lda #FXSLOT+2
        ldy fvq+3
        bmi :+
        sta WREG+5,y
:       ldy fvq+4
        bmi :+
        sta WREG+5,y
:       ldy sy
        rts
fxcheck:
.ifdef FXWORK
        lda #N_WAVE-1        ; the music has moved on since
        sta fdry
.endif
        lda fph
        beq :+
        ldx #2
        jsr @v
        jsr @v
        jsr @v
:       lda fph+1
        beq @out
        ldx #5
        jsr @v
        jsr @v
.ifdef FXWORK
@v:     ldy fvo,x
        bpl :+
        lda bwork            ; it was looked for already when an effect began in this picture
        cmp #FXNEW
        bcs @ok
        bcc @need
:
.else
@v:     ldy fvo,x
        bmi @need
.endif
        lda cur,y
        cmp #96
        bcs @ok              ; the music is still silent there
@need:  jsr fxfind
@ok:    dex
@out:   rts
fxfind:                      ; a voice whose sound has ended and that no effect uses, for place X
.ifdef FXWORK                ; the quick form: all searches of a picture together go through the voices once
        ldy fdry
        bmi @none
@s:     lda cur,y
        cmp #96
        bcs @quiet
@no:    dey
        bpl @s
        sty fdry
        bmi @none
@quiet: cpy fvo
        beq @no
        cpy fvo+1
        beq @no
        cpy fvo+2
        beq @no
        cpy fvo+3
        beq @no
        cpy fvo+4
        beq @no
        cpy fvo+5
        beq @no
.ifdef ENGINE
        cpy #EV1             ; nor may it take the voices of the engine
        beq @no
        cpy #EV2
        beq @no
.endif
        tya
        sta fdry
        dec fdry
        jmp fxtake
@none:
.else
        ldy #N_WAVE-1
@s:     lda cur,y
        cmp #96
        bcs @quiet
@no:    dey
        bpl @s
.endif
        txa                  ; none
        beq @first
        cmp #3
        beq @first
        jsr bwback           ; second voices and noise wait
        lda #$ff
        sta fvo,x
        sta fvq,x
        rts
@first: ldy fvo,x            ; the first voice stays where it is, a new one covers the quietest
        bpl fxagain
        lda #0
        sta tmp
        sta bso
        ldy #N_WAVE-1
@q:     jsr fxused
        beq :+
        lda cur,y
        cmp tmp
        bcc :+
        sta tmp
        sty bso
:       dey
        bpl @q
        ldy bso
        tya
        jmp fxput
.ifndef FXWORK
@quiet: jsr fxused
        beq @no
.endif
fxtake: tya
        pha
        jsr bwback           ; the voice that the music needs now
        pla
fxput:  sta fvo,x
        asl
        asl
        asl
        sta fvq,x
        tay
        lda #0
        beq fxreg1            ; it sounds from the next picture on, or at once if the effect begins now
fxagain: ldy #0
        txa
        beq :+
        iny
:       lda fva,y
        ldy fvq,x
fxreg1:  sta WREG+6,y
        lda #<FXINC
        sta WREG,y
        lda #>FXINC
        sta WREG+1,y
        lda #0
        sta WREG+2,y
        stx tmp
        txa
        ldx fk
        dex
        beq :+
        clc
        adc #6
:       tax
        lda fxslots,x
        sta WREG+5,y
        ldx tmp
        rts
.ifdef FX4
FXALONE = FXSLOT+1
.else
FXALONE = FXSLOT+2
.endif
fxslots: .byte FXSLOT,FXSLOT,15, FXALONE,FXALONE,15, FXSLOT,FXSLOT+1,15, FXSLOT+2,FXSLOT+2,15
fxused: tya                  ; Z = 1: voice Y belongs to an effect
        cmp fvo
        beq @y
        cmp fvo+1
        beq @y
        cmp fvo+2
        beq @y
        cmp fvo+3
        beq @y
        cmp fvo+4
        beq @y
        cmp fvo+5
.ifdef ENGINE
        beq @y
        cmp #EV1             ; nor may it take the voices of the engine
        beq @y
        cmp #EV2
.endif
@y:     rts
bwback: ldy fvo,x            ; the voice of place X as the music has it now
        bmi @no
        stx bso
        ldx cur,y
        lda exp6,x
        pha
        lda vsl,y
        pha
        ldx row,y            ; the pitch with what the instrument adds to it: a fixed displacement in this row (the beginning of a drum), or vibrato
        lda mvib,x
        beq @vib
        clc
        adc nlv,y
        bcc :+
        ora #$100-PHASES
:       tax
        and #PHASES-1
        bne @add
@vib:   lda vib,y
        beq @plain
        ora phase
        tax
@add:   clc
        lda viblo,x
        adc flo,y
        sta tmp
        lda vibhi,x
        adc fhi,y
        jmp @on
@plain: lda flo,y
        sta tmp
        lda fhi,y
@on:    ldx bso
        ldy fvq,x
        sta WREG+1,y
        lda tmp
        sta WREG,y
        pla
        sta WREG+5,y
        pla
        sta WREG+6,y
@no:    rts
