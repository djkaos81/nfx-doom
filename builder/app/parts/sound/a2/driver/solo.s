; SPDX-License-Identifier: GPL-2.0-or-later
; The smallest driver for a game: pieces that repeat or end, and sounds of the game (borrow.s).  Assembled with SOLO = 1 in place of ADAPT.
; It has no director: no changes on a beat, no layer, no signals, no sounds of a place, no forecast.  A game changes the piece with music_play, at once.
;   music_play  A = piece of the set whose page and bank are in place.  Nothing may change these banks while it runs
;   music_tick  once a picture
;   music_fx    A = effect
;   music_stop  silence at once; music_tick may go on being called, effects still play
.segment "CODE"
.export music_play, music_tick, music_stop
music_play: pha
        lda #0
        sta still
        ldx #63              ; no waveform is in any slot yet (work RAM may hold anything)
        lda #$f0
:       sta slot,x
        dex
        bpl :-
        ldx #N_WAVE-1        ; nor is one in use: an effect may end on a voice that the piece has not used yet
        lda #0
:       sta vsl,x
        dex
        bpl :-
        pla
        jsr init
        jsr load             ; the waveforms of the beginning are there before the first picture
        inc wtim
        rts
music_stop: ldx #NV-1
        stx still
        lda #255             ; for effects that end now: the voice goes back to silence
:       sta cur,x
        dex
        bpl :-
        ldx #8*N_WAVE-8
        lda #0
:       sta WREG+6,x
        dex
        dex
        dex
        dex
        dex
        dex
        dex
        dex
        bpl :-
        lda #$30
        sta $4000
        sta $4004
        sta $400c
        lda #$80
        sta $4008
.ifdef KIT
        jsr kitstop
.endif
        rts
music_tick:
.ifdef STREAM
        jsr fxbegin          ; the recorded sounds first: their moment must not depend on the music
.endif
        lda still
        bne :+
        jmp play
:
.ifdef STREAM
        jmp fxafter
.else
.ifdef BANKE
        BANK BANKE
.endif
        jsr borrow
        BANK BANKM
        rts
.endif
.segment "BSS"
still:  .res 1               ; not 0: the music has been stopped, only effects are left
.segment "CODE"

; ---- waveform list.  An entry is due when the wait of the one before it is over; a wait of 0 follows at once.
;   $sw n            waveform n into slot s (0-13), then wait w pictures (0-14); w = 15: one more byte holds the wait
;   $E0 w            only wait
;   $F0 n s w        waveform n needs no loading (noise) or takes the place of the one that is in slot s
;   $FF lo hi        go on there
load:   lda wptr
        sta ptr
        lda wptr+1
        sta ptr+1
        ldy #0
        lda (ptr),y
        cmp #$e0
        bcs @odd
        sta tmp
        iny
        lda (ptr),y
        sta vx
        lda tmp
        and #15
        cmp #15
        bne :+
        iny
        lda (ptr),y
:       sta sy
        jsr @on
        lda load_
        clc
        adc #WWAVE
        sta load_
        lda tmp
        lsr
        lsr
        lsr
        lsr
        ldy vx
        sta slot,y
        jsr copy
@wait:  lda sy
        beq load
        sta wtim
        rts
@on:    tya                  ; behind this entry
        sec
        adc ptr
        sta wptr
        lda ptr+1
        adc #0
        sta wptr+1
        rts
@odd:   cmp #$f0
        bcs :+
        iny
        lda (ptr),y
        sta sy
        jsr @on
        jmp @wait
:       cmp #$ff
        beq :+
        iny
        lda (ptr),y
        sta vx
        iny
        lda (ptr),y
        sta tmp
        iny
        lda (ptr),y
        sta sy
        jsr @on
        ldy vx
        lda tmp
        sta slot,y
        jmp @wait
:       iny
        lda (ptr),y
        sta wptr
        iny
        lda (ptr),y
        sta wptr+1
        jmp load
