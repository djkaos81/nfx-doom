; SPDX-License-Identifier: GPL-2.0-or-later
; Music and effects for the console's own five channels (no sound chip in the cartridge).  GPL-2.0-or-later
; Program, tables and one piece lie together at $6000 in work memory; the effects' data in a switched bank.  Work memory from $7E20, zero page: two pointers.
;   $6000 music_play   $6003 music_tick, once a picture   $6006 music_fx, A = effect   $6009 music_stop: silence at once, music_tick may go on being called
; A piece: five lists (pulse 1, pulse 2, triangle, noise, samples) of patterns.  Order list: 0-190 pattern, 191 lo hi = go on there, 192-255 = transpose by n-224 half steps.
; A pattern: 0-95 note, 96 rest, 97 the note goes on, 98 n = bend by n a picture, 99 n = length n, 127 end, 128-191 length 1-64, 192-255 instrument with its loudness; for the noise a note is a stroke from a table of its own
; An effect takes pulse 2 and the noise and never the melody (pulse 1), the bass (triangle) or the drum samples.
.include "conf.inc"
.segment "ZEROPAGE"
p:      .res 2
q:      .res 2
.segment "BSS"
kitdry: .res 1               ; not 0: no samples (for screens that count cycles)
still:  .res 1
acc:    .res 3
nt:     .res 1
tc:     .res 1
ty:     .res 1
ctl:    .res 1
pl:     .res 1
ph:     .res 1
ordl:   .res 5
ordh:   .res 5
patl:   .res 5
path:   .res 5
wait:   .res 5
trn:    .res 5
dur:    .res 5
ins:    .res 5
vol:    .res 5
note:   .res 5
ei:     .res 5
hold:   .res 5
cur:    .res 5
ai:     .res 5
vd:     .res 5
vp:     .res 5
rel:    .res 5
sl:     .res 5
ofl:    .res 5
ofh:    .res 5
last:   .res 5
fpp:    .res 2               ; effect on pulse 2: place in its list (high byte 0: none), pictures left, importance
fpn:    .res 1
fpi:    .res 1
fnp:    .res 2               ; the same on the noise
fnn:    .res 1
fni:    .res 1
f7:     .res 1
bssend:
.exportzp p
.export kitdry, music_play, music_tick, music_fx, music_stop, bssend
.segment "CODE"
        jmp music_play
        jmp music_tick
        jmp music_fx
        jmp music_stop
music_play:
        ldx #4
@c:     lda s_ordl,x
        sta ordl,x
        lda s_ordh,x
        sta ordh,x
        lda #<endpat
        sta patl,x
        lda #>endpat
        sta path,x
        lda #1
        sta wait,x
        lda #0
        sta trn,x
        sta cur,x
        sta sl,x
        sta ofl,x
        sta ofh,x
        sta ins,x
        sta vd,x
        sta vp,x
        sta hold,x
        sta note,x
        sta vol,x            ; silent until the first note
        sta ei,x
        lda #255
        sta rel,x
        sta last,x
        sta ai,x
        dex
        bpl @c
        lda #0
        sta kitdry
        sta still
        sta fpp+1
        sta fnp+1
        lda s_acc
        sta acc
        lda s_acc+1
        sta acc+1
        jsr quiet
        lda #$1f
        sta $4015
        lda #$08
        sta $4001
        sta $4005
        sta $4003
        sta $4007
        sta $400b
        sta $400f
        lda #DLEVEL
        sta $4011
        rts
music_stop:
        lda #1
        sta still
        lda #$0f
        sta $4015
quiet:  lda #$30
        sta $4000
        ldx fpp+1
        bne :+
        sta $4004
:       ldx fnp+1
        bne :+
        sta $400c
:       lda #$80
        sta $4008
        rts
music_tick:
        lda still
        beq :+
        jmp effects
:       lda acc
        clc
        adc s_rate
        sta acc
        lda acc+1
        adc s_rate+1
        sta acc+1
        lda #0
        adc s_rate+2
        sta nt
        ldx #4
chan:   lda nt
        beq sound
        sta tc
@s:     dec wait,x
        bne :+
        jsr next
:       dec tc
        bne @s
sound:  cpx #4
        beq chnext
        lda rel,x
        beq @env
        bmi @have            ; silent already
        dec hold,x           ; the note was let go: it dies away
        bpl @have
        lda rel,x
        sta hold,x
        lda cur,x
        and #15
        beq @gone
        dec cur,x
        jmp @have
@gone:  lda #255
        sta rel,x
        bne @have
@env:   dec hold,x
        bpl @have
        ldy ei,x
        lda env,y
        cmp #$30
        bne :+
        lda env+1,y
        tay
        lda env,y
:       sta cur,x
        iny
        tya
        sta ei,x
        lda cur,x
        lsr
        lsr
        lsr
        lsr
        and #3
        sta hold,x
@have:  lda cur,x
        asl
        asl
        asl
        asl
        ora vol,x
        tay
        lda cur,x
        and #$c0
        ora #$30
        ora voltab,y
        sta ctl
        cpx #3
        beq noise
        jmp tone
chnext: dex
        bmi :+
        jmp chan
:       jmp effects
noise:  lda ctl
        and #$3f
        ldy fnp+1
        bne chnext
        sta $400c
        jsr arpn
        cmp #16              ; 16 and up: the short, ringing noise
        bcc :+
        ora #$80
:       sta $400e
        jmp chnext
arpn:   ldy ai,x             ; note with its arpeggio
        cpy #255
        beq @n
        lda arp,y
        cmp #$80
        bne :+
        lda arp+1,y
        tay
        lda arp,y
:       iny
        pha
        tya
        sta ai,x
        pla
        clc
        adc note,x
        rts
@n:     lda note,x
        rts
tone:   jsr arpn
        tay
        lda perl,y
        sta pl
        lda perh,y
        sta ph
        lda sl,x             ; bend
        beq @nb
        ldy #0
        cmp #0
        bpl :+
        dey
:       clc
        adc ofl,x
        sta ofl,x
        tya
        adc ofh,x
        sta ofh,x
@nb:    lda ofl,x
        clc
        adc pl
        sta pl
        lda ofh,x
        adc ph
        sta ph
        ldy ins,x
        lda in_det,y
        beq @nd
        bmi @m
        clc
        adc pl
        sta pl
        bcc @nd
        inc ph
        bcs @nd
@m:     clc
        adc pl
        sta pl
        bcs @nd
        dec ph
@nd:    lda in_vib,y         ; vibrato: high part depth, begins after the delay
        beq @nv
        lda vd,x
        beq :+
        dec vd,x
        jmp @nv
:       lda vp,x
        clc
        adc #1
        cmp #10
        bcc :+
        lda #0
:       sta vp,x
        ora in_vib,y
        tay
        lda ph
        cmp #2               ; low notes need the double step
        lda vibt,y
        bcc :+
        asl
:       cmp #0
        bmi @vm
        clc
        adc pl
        sta pl
        bcc @nv
        inc ph
        bcs @nv
@vm:    clc
        adc pl
        sta pl
        bcs @nv
        dec ph
@nv:    lda ctl
        cpx #1
        beq @two
        bcs @tri
        sta $4000
        lda pl
        sta $4002
        lda ph
        ora #8
        cmp last
        beq @x
        sta last
        sta $4003
@x:     jmp chnext
@two:   ldy fpp+1
        bne @x
        sta $4004
        lda pl
        sta $4006
        lda ph
        ora #8
        cmp last+1
        beq @x
        sta last+1
        sta $4007
        jmp chnext
@tri:   and #15
        beq :+
        lda #$7f
:       ora #$80
        sta $4008
        lda pl
        sta $400a
        lda ph
        ora #8
        cmp last+2
        beq @x
        sta last+2
        sta $400b
        jmp chnext
; ---- the next event of channel X
next:   lda patl,x
        sta p
        lda path,x
        sta p+1
        ldy #0
rd:     lda (p),y
        iny
        cmp #$80
        bcs @hi
        cmp #$60
        bcc @note
        beq @rest
        cmp #$61
        beq @done
        cmp #$62
        beq @bend
        cmp #$63
        beq @long
        jmp order
@long:  lda (p),y
        iny
@d:     sta dur,x
        jmp rd
@bend:  lda (p),y
        iny
        sta sl,x
        jmp rd
@hi:    cmp #$c0
        bcs :+
        sbc #$7e             ; (carry clear: one more) 1 to 64
        jmp @d
:       sbc #$c0             ; an instrument with its loudness
        sta ins,x
        jmp rd
@rest:  tya
        pha
        ldy ins,x
        lda in_rel,y
        cpx #2
        bne :+
        lda #0               ; the triangle has no loudness: off at once
        sta cur,x
        lda #255
:       sta rel,x
        lda #0
        sta hold,x
        pla
        tay
@done:  lda dur,x
        sta wait,x
        tya
        clc
        adc p
        sta patl,x
        lda p+1
        adc #0
        sta path,x
        rts
@note:  cpx #4
        beq @smp
        cpx #3
        bne :+
        sty ty               ; a stroke: speed of the noise and instrument
        tay
        lda ns_ins,y
        sta ins+3
        lda ns_per,y
        ldy ty
:       clc
        adc trn,x
        sta note,x
        tya
        pha
        ldy ins,x
        lda in_vol,y
        sta vol,x
        lda in_env,y
        sta ei,x
        lda in_arp,y
        sta ai,x
        lda in_vdl,y
        sta vd,x
        lda #0
        sta hold,x
        sta rel,x
        sta sl,x
        sta ofl,x
        sta ofh,x
        sta vp,x
        pla
        tay
        jmp @done
@smp:   sty ty               ; a drum sample
        tay
        lda kitdry
        bne :+
        lda #$0f
        sta $4015
        lda #DLEVEL
        sta $4011
        lda d_rate,y
        sta $4010
        lda d_adr,y
        sta $4012
        lda d_len,y
        sta $4013
        lda #$1f
        sta $4015
:       ldy ty
        jmp @done
order:  lda ordl,x
        sta q
        lda ordh,x
        sta q+1
        ldy #0
@o:     lda (q),y
        iny
        cmp #$bf
        bcc @pat
        beq @jump
        sbc #$e0
        sta trn,x
        jmp @o
@jump:  lda (q),y
        pha
        iny
        lda (q),y
        sta q+1
        pla
        sta q
        ldy #0
        beq @o
@pat:   pha
        tya
        clc
        adc q
        sta ordl,x
        lda q+1
        adc #0
        sta ordh,x
        pla
        tay
        lda patpl,y
        sta p
        lda patph,y
        sta p+1
        ldy #0
        jmp rd
; ---- effects
music_fx:
        tay
        BANK BANKF
        lda fx_ph,y
        beq @n
        lda fpp+1
        beq :+
        lda fx_im,y
        cmp fpi
        bcc @n
:       lda fx_pl,y
        sta fpp
        lda fx_ph,y
        sta fpp+1
        lda fx_im,y
        sta fpi
        lda #1
        sta fpn
        lda #255
        sta f7
@n:     lda fx_nh,y
        beq @x
        lda fnp+1
        beq :+
        lda fx_im,y
        cmp fni
        bcc @x
:       lda fx_nl,y
        sta fnp
        lda fx_nh,y
        sta fnp+1
        lda fx_im,y
        sta fni
        lda #1
        sta fnn
@x:     rts
effects:
        lda fpp+1
        ora fnp+1
        bne :+
        rts
:       BANK BANKF
        lda fpp+1
        beq fxn
        dec fpn
        bne fxn
        sta p+1
        lda fpp
        sta p
        ldy #0
        lda (p),y            ; duty 2, length 2, loudness 4; then the period: exponent 3, mantissa 5
        cmp #$30
        bne :+
        sty fpp+1            ; the end: the music has the channel again
        lda #$30
        sta $4004
        lda #255
        sta last+1
        bne fxn
:       pha
        and #$cf
        ora #$30
        sta $4004
        pla
        lsr
        lsr
        lsr
        lsr
        and #3
        clc
        adc #1
        sta fpn
        iny
        lda (p),y
        pha
        and #31
        ora #32
        sta pl
        lda #0
        sta ph
        pla
        lsr
        lsr
        lsr
        lsr
        lsr
        tay
        beq @e
@s:     asl pl
        rol ph
        dey
        bne @s
@e:     lda pl
        sta $4006
        lda ph
        ora #8
        cmp f7
        beq :+
        sta f7
        sta $4007
:       lda fpp
        clc
        adc #2
        sta fpp
        bcc fxn
        inc fpp+1
fxn:    lda fnp+1
        beq @x
        dec fnn
        bne @x
        sta p+1
        lda fnp
        sta p
        ldy #0
        lda (p),y            ; length 4 (0: the end), loudness 4; then the noise's speed
        cmp #$10
        bcs :+
        sty fnp+1
        lda #$30
        sta $400c
        rts
:       pha
        and #15
        ora #$30
        sta $400c
        pla
        lsr
        lsr
        lsr
        lsr
        sta fnn
        iny
        lda (p),y
        sta $400e
        lda fnp
        clc
        adc #2
        sta fnp
        bcc @x
        inc fnp+1
@x:     rts
endpat: .byte $7f
.include "tables.inc"
.segment "SONG"
.include "song.inc"
