; SPDX-License-Identifier: GPL-2.0-or-later
; N8 wavetable music driver, second generation (A2).  Every voice has its own copy of the per-picture code, as in A1's lean driver: a steady voice costs about 25 cycles.
; New: music is stored as patterns and phrases that are shared and transposed; the next event of every voice is decoded ahead of time, a few voices a picture,
; so that a bar line on which every voice starts a note costs hardly more than the notes themselves.
; Song data (see docs/FORMAT.md)
;   order list of a voice   $00-$BF pattern | $FA n: pattern 192+n | $FB n: play the next pattern n times more | $FC i: instrument offset | $FD t: transpose | $FF lo hi: go on at this address
;   pattern                 $00-$5F note | $60 rest | $61 hold | $62 i instrument | $63 a attenuation | $64 lo hi pitch tie | $65 a attenuation tie | $66 n legato note | $67 d length | $68 p phrase
;                           $6A d small pitch tie | $6C n d0 .. dn: n+1 of them | $69 lo hi note at a pitch of its own | $6B cut | $70-$7F attenuation from table | $80-$BF length from table | $C0-$DF instrument | $E0-$FE phrase | $FF end
.setcpu "6502"
.macpack longbranch
.include "song.inc"          ; N_WAVE, WREG, WAVES, PHASES, PHSHIFT, VSPEED, PREFETCH
NV = N_WAVE + 4              ; + two console pulses, triangle, noise and samples
.ifndef MAXLOAD
MAXLOAD = 8                  ; from here on the other voices begin one picture later (not the effects, not the drums)
WLATE = 2
WWAVE = 3
.ifdef ADAPT
WDEC = 3                     ; (an adaptive piece also prepares changes)
.else
WDEC = 2
.endif
MAXDEC = 6                   ; no decoding ahead from here on
.endif
.ifndef EWORK
EWORK = 0                    ; 1: effects on borrowed voices are counted, too (lower peaks, more notes late by 17 to 67 ms)
.endif
.ifndef LAG
LAG = 4                      ; pictures by which a note may be late at most
.endif
; Two banks at $8000 (BANKREG = the register that chooses, BANKCOPY = where the game keeps a copy of it): the patterns, orders and waveforms
; in bank BANKM, the bodies of the voices in bank BANKV; the tables that both need lie in the page at $6000.  Without BANKREG nothing changes.
.macro BANK n
.ifdef BANKREG
.if .defined(SETS) .and .xmatch({n}, {BANKM})
        lda musbank          ; several sets of music, each with its own page and bank, use the same program
.else
        lda #n
.endif
.ifdef BANKCOPY
        sta BANKCOPY
.endif
        sta BANKREG
.endif
.endmacro
.ifndef BANKREG
BANKM = 0
BANKV = 0
.endif
.macro LOOKUP lo, hi, k      ; address Y of a table of the music: low byte into ptr, high byte into A.  In a small driver (solo.s) the tables lie anywhere: mptr knows where
.ifdef SOLO
        lda mptr+4*k
        sta src
        lda mptr+4*k+1
        sta src+1
        lda (src),y
        sta ptr
        lda mptr+4*k+2
        sta src
        lda mptr+4*k+3
        sta src+1
        lda (src),y
.else
        lda lo,y
        sta ptr
        lda hi,y
.endif
.endmacro
.segment "ZEROPAGE"
ptr: .res 2
src: .res 2
phase: .res 1
tmp: .res 1
ph: .res 1
vx: .res 1
sy: .res 1
qn: .res 1                   ; how many voices have nothing decoded for later (nk = 0)
load_: .res 1                ; work of this picture: 1 for every event that begins, more for decoding it and for a waveform
.segment "BSS"
tim: .res NV                 ; pictures until the next event
cnt: .res NV                 ; pictures until the next macro step
att: .res NV
cur: .res NV
vib: .res NV
flo: .res NV
fhi: .res NV
nlv: .res NV
ins: .res NV
inq: .res NV                 ; pictures by which the voice is behind
qv: .res 1                   ; the voice that was decoded last: the search goes on from there
nk: .res NV                  ; the next event, 0 = not decoded yet: 1 rest, 2 note, 3 pitch, 4 hold, 5 attenuation, 6 cut
nlo: .res NV
nhi: .res NV
nll: .res NV
row: .res NV                 ; envelope row that is playing (0 = releasing, its successor is 0), and how many of its small steps are left
rem: .res NV
wtim: .res 1
wptr: .res 2
duty: .res 2
; state of the decoder: used only when an event begins or is decoded. It may lie in the RAM of a cartridge; the speed is the same.
.segment "BSS2"
din: .res NV                 ; its instrument and length stay valid until something else is said
dur: .res NV
dat: .res NV
ol: .res NV                  ; order list
oh: .res NV
pl: .res NV                  ; pattern or phrase; high byte 0 = take the next one
pgh: .res NV
rl: .res NV                  ; where a phrase returns to; high byte 0 = not in a phrase
rh: .res NV
trn: .res NV
iofs: .res NV
rep: .res NV
run: .res NV
.ifdef SAMEPLACE
        .res 21              ; free: the games find music_ahead and the others where they were
.endif
slot: .res 64
.segment "CODE"
.export init, play, sfx, stopv
; ---- start of song A (the bank that holds it is already switched in, or BANKREG is set)
init:   pha
.ifdef BORROW
        jsr soundstart
.endif
        BANK BANKM           ; the console's channels: on, and their length counters loaded once. Without the write to $400F the noise
        lda #$0f             ; channel stays silent on a real console (pulses and triangle get theirs with the first note)
        sta $4015
        lda #$30
        sta $400c
        lda #$08
        sta $400f
.ifdef KIT
        jsr kitstart
.else
        lda #40              ; the level at which the one-bit samples begin and end
        sta $4011
.endif
        pla
        asl
        tay
        lda songs,y
        sta ptr
        lda songs+1,y
        sta ptr+1
        ldy #0
        lda (ptr),y
        sta wptr
        iny
        lda (ptr),y
        sta wptr+1
        iny
        ldx #0
@a:     lda (ptr),y
        sta ol,x
        iny
        lda (ptr),y
        sta oh,x
        iny
        lda late0,x          ; some voices start a picture or two later, so that a chord is not all work in one picture
        sta tim,x
        lda #0
        sta cnt,x
        sta vib,x
        sta row,x
        sta ins,x
        sta nk,x
        sta inq,x
        sta pgh,x
        sta rh,x
        sta trn,x
        sta iofs,x
        sta rep,x
        sta run,x
        sta rem,x
        sta nlv,x
        sta din,x            ; also what the song before this one has left behind
        sta dat,x
        sta dur,x
        sta nlo,x
        sta nhi,x
        sta nll,x
        sta att,x
        sta flo,x
        lda #255
        sta cur,x
        sta fhi,x
        inx
        cpx #NV
        bne @a
        lda #0
        sta qn
        sta ph
        sta qv
        lda #1
        sta wtim
        ldx #NV-1            ; the first events are decoded now, not in the first picture
@b:     txa
        pha
        jsr decode
        pla
        tax
        dex
        bpl @b
        rts
; ---- effect: voice X plays the order list at A (low), Y (high) from the next picture on
sfx:    sta ol,x
        tya
        sta oh,x
        lda nk,x
        beq :+
        inc qn
:       lda #0
        sta nk,x
        sta pgh,x
        sta rh,x
        sta rep,x
        sta run,x
        sta trn,x
        sta iofs,x
        lda #1
        sta tim,x
        rts
stopv:  lda #<silence
        ldy #>silence
        jmp sfx
silence: .byte 0, $ff, <silence, >silence

.ifdef BANKREG
banked: BANK BANKM           ; a voice needs its event now: the decoder reads the music
        jsr decode
        BANK BANKV
        rts
.endif
; ---- decoder: next event of voice X into nk, nlo, nhi, nat, din, dur
endpat: lda rh,x
        beq order
        sta ptr+1            ; end of a phrase
        lda rl,x
        sta ptr
        ldy #0
        tya
        sta rh,x
        jmp token
order:  lda ol,x
        sta ptr
        lda oh,x
        sta ptr+1
        ldy #0
oread:  lda (ptr),y
        cmp #$c0
        bcs ocmd
        stx vx               ; a pattern
        sta tmp
        lda rep,x
        beq @go
        dec rep,x
        beq @go
        dey                  ; again next time: the list stays at this entry
@go:    tya
        sec
        adc ptr
        sta ol,x
        lda ptr+1
        adc #0
        cpy #$ff
        bne :+
        lda ptr+1            ; (y was 0: the entry itself)
:       sta oh,x
        ldy tmp
        LOOKUP patl, path, 0
patin:  sta ptr+1
        ldx vx
        lda iofs,x
        sta din,x
        ldy #0
        tya
        sta dat,x
        jmp token
ocmd:   iny
        cmp #$ff
        beq ojump
        sta tmp
        lda (ptr),y
        iny
        lsr tmp              ; $FD, $FC, $FB, $FA -> bits
        bcs @odd
        lsr tmp
        bcs @hipat           ; $FA
        sta iofs,x           ; $FC
        jmp oread
@odd:   lsr tmp
        bcs @rep             ; $FB
        sta trn,x            ; $FD
        jmp oread
@rep:   sta rep,x
        inc rep,x
        jmp oread
@hipat: stx vx               ; long pattern numbers are never repeated with $FB
        sta tmp
        tya
        clc
        adc ptr
        sta ol,x
        lda ptr+1
        adc #0
        sta oh,x
        ldy tmp
        LOOKUP patl+192, path+192, 2
        jmp patin
ojump:  lda (ptr),y
        sta tmp
        iny
        lda (ptr),y
        sta ptr+1
        lda tmp
        sta ptr
        ldy #0
        jmp oread

decode: lda run,x
        bne step
        lda pgh,x
        jeq order
        sta ptr+1
        lda pl,x
        sta ptr
        ldy #0
token:  lda (ptr),y
        iny
        cmp #$60
        bcc t_note
        cmp #$80
        bcc t_ctl
        cmp #$c0
        bcs t_ins
        sty sy               ; $80-$BF: length
        tay
        lda durtab-$80,y
        sta dur,x
        ldy sy
        jmp token
t_ins:  cmp #$e0
        jcs t_phr
        and #$1f             ; $C0-$DF: instrument
        clc
        adc iofs,x
        sta din,x
        jmp token
t_ctl:  sty sy
        tay
        lda ctlh-$60,y
        pha
        lda ctll-$60,y
        pha
        ldy sy
        rts
step:   dec run,x            ; inside a row of small pitch changes
        lda pgh,x
        sta ptr+1
        lda pl,x
        sta ptr
        inc pl,x
        bne :+
        inc pgh,x
:       ldy #0
        lda (ptr),y
        cmp #$80
        bcc :+
        dec nhi,x
:       clc
        adc nlo,x
        sta nlo,x
        bcc :+
        inc nhi,x
:       lda #3
        sta nk,x
        rts
t_note: clc
        adc trn,x
        cpx #N_WAVE
        bcs n_cons
        sty sy
        tay
        lda nlevel,y
        sta nll,x
        lda frlo,y
        sta nlo,x
        lda frhi,y
        sta nhi,x
        ldy din,x
        lda idet,y
        bne special
n_lev:  ldy sy
n_kind: lda #2
ready:  sta nk,x
        tya                  ; the place after this event
        clc
        adc ptr
        sta pl,x
        lda ptr+1
        adc #0
        sta pgh,x
        rts
n_cons: jsr conpit
        jmp n_kind
special: jsr detun2
        jmp n_lev
; instrument Y has a pitch displacement, or (flag) a pitch of its own
detun2: lda iflag,y
        bmi @fixed
        lda idet,y
        clc                  ; a second oscillator slightly out of tune
        adc nll,x
        tay
        lda viblo,y
        clc
        adc nlo,x
        sta nlo,x
        lda vibhi,y
        adc nhi,x
        sta nhi,x
        rts
@fixed: lda idet,y           ; noise and drums
        tay
        lda fixlo-1,y
        sta nlo,x
        lda fixhi-1,y
        sta nhi,x
level:  lda #0               ; how strongly bends act at this pitch: half octaves above note 0, times 8 (as in nlevel)
        sta nll,x
        lda nhi,x
@oct:   cmp #3
        bcc @half
        lsr
        pha
        lda nll,x
        clc
        adc #16
        sta nll,x
        pla
        bpl @oct
@half:  cmp #2
        bcc @rts
        lda nll,x
        adc #7
        sta nll,x
@rts:   rts
conpit: cpx #NV-1            ; note A of a console channel
        beq @drum
        sty sy
        tay
        lda alevel,y
        sta nll,x
        lda aplo,y
        sta nlo,x
        lda aphi,y
        sta nhi,x
        ldy sy
        rts
@drum:  sta nlo,x
        rts
ctll:   .byte <(c_rest-1), <(c_hold-1), <(c_ins-1), <(c_att-1), <(c_tie-1), <(c_atie-1), <(c_leg-1), <(c_len-1), <(c_phr-1), <(c_raw-1), <(c_small-1), <(c_cut-1), <(c_run-1), <(c_rest-1), <(c_rest-1), <(c_rest-1)
        .repeat 16
        .byte <(c_atab-1)
        .endrepeat
ctlh:   .byte >(c_rest-1), >(c_hold-1), >(c_ins-1), >(c_att-1), >(c_tie-1), >(c_atie-1), >(c_leg-1), >(c_len-1), >(c_phr-1), >(c_raw-1), >(c_small-1), >(c_cut-1), >(c_run-1), >(c_rest-1), >(c_rest-1), >(c_rest-1)
        .repeat 16
        .byte >(c_atab-1)
        .endrepeat
c_rest: lda #1
        jmp ready
c_hold: lda #4
        jmp ready
c_cut:  lda #6
        jmp ready
c_run:  lda (ptr),y          ; $6C n d0 d1 ... : n more small pitch ties of the same length after the first
        iny
        sta run,x
c_small: lda (ptr),y         ; $6A d: small pitch tie
        iny
        cmp #$80
        bcc :+
        dec nhi,x
:       clc
        adc nlo,x
        sta nlo,x
        bcc :+
        inc nhi,x
:       lda #3
        jmp ready
c_tie:  jsr rawp
        lda #3
        jmp ready
c_raw:  jsr rawp             ; note with a pitch of its own
        jsr level
        lda #2
        jmp ready
rawp:   lda (ptr),y
        iny
        sta nlo,x
        lda (ptr),y
        iny
        sta nhi,x
        rts
c_ins:  lda (ptr),y
        iny
        clc
        adc iofs,x
        sta din,x
        jmp token
c_att:  lda (ptr),y
        iny
        sta dat,x
        jmp token
c_atab: dey                  ; $70-$7F
        lda (ptr),y
        iny
        sty sy
        tay
        lda atttab-$70,y
        sta dat,x
        ldy sy
        jmp token
c_len:  lda (ptr),y
        iny
        sta dur,x
        jmp token
c_atie: lda (ptr),y
        iny
        sta dat,x
        lda #5
        jmp ready
c_leg:  lda (ptr),y          ; legato note
        iny
        clc
        adc trn,x
        cpx #N_WAVE
        bcs @cons
        sty sy
        tay
        lda nlevel,y
        sta nll,x
        lda frlo,y
        sta nlo,x
        lda frhi,y
        sta nhi,x
        ldy ins,x
        lda idet,y
        beq :+
        jsr detun2
:       ldy sy
        lda #3
        jmp ready
@cons:  jsr conpit
        lda #3
        jmp ready
c_phr:  lda (ptr),y
        iny
        jmp phrase
t_phr:  cmp #$ff
        jeq endpat
        sec
        sbc #$e0
phrase: sta tmp
        tya
        clc
        adc ptr
        sta rl,x
        lda ptr+1
        adc #0
        sta rh,x
        ldy tmp
        LOOKUP phrl, phrh, 1
        sta ptr+1
        ldy #0
        jmp token
; second voice of a locked pair, X = 8 * voice: both voices start at fixed places, half a step apart
lock:   lda #0
        sta WREG-8,x
        sta WREG-7,x
        sta WREG,x
        sta WREG+1,x
        sta WREG-6,x
        sta WREG+2,x
        sta WREG-5,x
        sta WREG+3,x
        sta WREG-4,x
        sta WREG-5,x         ; twice: the engine writes the same places back once per sample
        sta WREG+3,x
        sta WREG-4,x
        lda #1
        sta WREG+4,x
        sta WREG+4,x
        lda nhi,y
        sta WREG-7,x
        sta WREG+1,x
        lda nlo,y
        sta WREG-8,x
        sta WREG,x
        rts

; voice X is behind and begins an event of Y pictures: the time is taken off the event, as far as it goes
settle: cpy #2
        bcc @on
        dey
        dec inq,x
        bne settle
@on:    tya
        sta tim,x
        rts
; voice X stops: 256 pictures of nothing
silent: lda #0
        sta rem,x
        sta row,x
        sta cnt,x
        sta vib,x
        lda #255
        sta cur,x
        txa
        cpx #N_WAVE
        bcs @cons
        asl
        asl
        asl
        tay
        lda #0
        sta WREG+6,y
        rts
@cons:  sbc #N_WAVE
        asl
        asl
        tay
        lda #$b0
        cpx #N_WAVE+2
        bcc :+
        lda #$80             ; triangle
        cpx #N_WAVE+3
        bne :+
        lda #$30             ; noise
:       sta $4000,y
        rts
; voice X goes to pitch nlo, nhi, the envelope goes on
dobend: txa
        cpx #N_WAVE
        bcs @cons
        asl
        asl
        asl
        tay
        lda nhi,x
        sta fhi,x
        pha
        lda nlo,x
        sta flo,x
        sta WREG,y
        pla
        sta WREG+1,y
        rts
@cons:  sbc #N_WAVE
        asl
        asl
        tay
        lda nlo,x
        sta flo,x
        sta $4002,y
        lda nhi,x
        cmp fhi,x
        beq @out
        sta fhi,x
        sta $4003,y
@out:   rts
; loudness changes, the envelope goes on
attie:  ldy ins,x            ; the instrument that sounds: a pattern that begins inside a note does not say it again
        lda dat,x
        clc
        adc ibase,y
        bcc :+
        lda #255
:       sta tmp
        sec
        sbc att,x
        bcc @up
        clc
        adc cur,x
        bcc :+
        lda #255             ; a voice that has died away stays silent (without this it began again at full loudness)
        bcs :+
@up:    clc
        adc cur,x
        bcs :+
        lda #0
:       pha
        lda tmp
        sta att,x
        ldy row,x
        lda mnxt,y
        cpx #EFFECTV
        bcc :+
        lda mnxt+PAGE2,y
:       tay
        pla
        cpy #0
        beq @out             ; the release is not changed any more
        sta cur,x
        tay
        cpx #N_WAVE
        bcs @cons
        lda exp6,y
        tay
        txa
        asl
        asl
        asl
        tax
        tya
        sta WREG+6,x
@out:   rts
@cons:  beq @p1
        cpx #N_WAVE+2
        bcs @out             ; triangle and noise: at the next macro step
        lda exp4,y
        ora duty+1
        sta $4004
        rts
@p1:    lda exp4,y
        ora duty
        sta $4000
        rts

.macro VOICE V, KIND         ; KIND 0 wavetable, 1 console pulse, 2 triangle, 3 noise
.local later, begin, owing, wait, event, release, off, vibrato, next, new, tie, set, body, fetched, queue, other, static, atie, clamped, hold, late, bendto, steady, newrow
.if KIND > 0 || V >= EFFECTV  ; envelope steps come in two sets of 256: one for the music's wavetable voices, one for effects and the console's channels
PG .set PAGE2
.else
PG .set 0
.endif
        dec tim+V
        bne :+
        jmp new
:
wait:   dec cnt+V
        bne :+
        jmp event
:
steady:
.if KIND < 2
        lda vib+V
        beq next
        jmp vibrato
.endif
next:
.pushseg
.segment "BODY"
.if KIND < 2
vibrato: ora phase
        tax
        clc
.if KIND = 0
        lda viblo,x
        adc flo+V
        sta WREG+8*V
        lda vibhi,x
        adc fhi+V
        sta WREG+8*V+1
.else
        lda vibp,x           ; periods move by a few steps only: the high byte stays
        adc flo+V
        sta $4002+4*(V-N_WAVE)
.endif
        jmp next
.endif
event:  lda rem+V
        beq newrow
        dec rem+V            ; one more small step of a decay
        ldy row+V
        lda mfrm+PG,y
        sta cnt+V
        lda mstp+PG,y
        clc
        adc cur+V
        sta cur+V
        tax
.if KIND = 0
        lda exp6,x
        sta WREG+8*V+6
        jmp steady
.elseif KIND = 1
        lda exp4,x
        ora duty+V-N_WAVE
        sta $4000+4*(V-N_WAVE)
        jmp steady
.else
        jmp next
.endif
newrow: ldy row+V
        lda mnxt+PG,y
        tay
        bne set
        jmp release
set:    lda mfrm+PG,y
        sta cnt+V
        sty row+V
        lda mrep+PG,y
        sta rem+V
        lda matt+PG,y
        clc
        adc att+V
        bcc :+
        lda #255
:       sta cur+V
        tax
        bpl :+
        lda #0               ; far below hearing: no more steps
        sta rem+V
:
.if KIND = 0
        lda exp6,x
        sta WREG+8*V+6
        ldx ins+V
        lda iwav,x
        clc
        adc mwav+PG,y
        tax
.ifdef CHECKWAVES
        stx $4100+V          ; for a3/tests/test_waves.py only
.endif
        lda slot,x
        sta WREG+8*V+5
.if .defined(ADAPT) .or .defined(BORROW)
        sta vsl+V
.endif
.elseif KIND = 1
        lda mwav+PG,y
        sta duty+V-N_WAVE
        ora exp4,x
        sta $4000+4*(V-N_WAVE)
.elseif KIND = 2
        lda exptri,x
        sta $4008
.else
        lda exp4,x
        ora #$30
        sta $400c
        lda mwav+PG,y
        sta $400e
.endif
.if KIND < 2
        lda mvib+PG,y
        beq static
        clc
        adc nlv+V
        bcc clamped
        ora #$100-PHASES
clamped:
.if KIND = 0
        tax
        and #PHASES-1
        beq :+
        clc                  ; a fixed displacement
        lda viblo,x
        adc flo+V
        sta WREG+8*V
        lda vibhi,x
        adc fhi+V
        sta WREG+8*V+1
        lda #0
        beq static
:       txa
.endif
static: sta vib+V
.endif
        jmp next
release: lda cur+V
        ldx ins+V
        clc
        adc rstep,x
        bcs off
        cmp #96
        bcs off
        sta cur+V
        ldy rfrm,x
        sty cnt+V
        tax
.if KIND = 0
        lda exp6,x
        sta WREG+8*V+6
.elseif KIND = 1
        lda exp4,x
        ora #$b0
        sta $4000+4*(V-N_WAVE)
.elseif KIND = 2
        lda exptri,x
        sta $4008
.endif
        jmp next
off:    ldx #V
        jsr silent
        jmp next
late:   ldx #V               ; not decoded in time: now
        lda load_
        clc
        adc #WLATE
        sta load_
.ifdef BANKREG
        jsr banked
.else
        jsr decode
.endif
        dec qn
        jmp fetched
later:  lda inq+V            ; enough work in this picture: one later
        cmp #LAG
        bcs begin            ; but never more than LAG pictures late
        inc inq+V
        inc tim+V
        jmp wait
begin:  lda nk+V
        beq late
        jmp fetched
owing:  ldx #V
        jsr settle           ; Y: length
        jmp queue
new:
.if KIND < 3 && V < EFFECTV || KIND > 0 && KIND < 3
        lda load_
        cmp #MAXLOAD
        bcs later
        inc load_
.endif
        lda nk+V
        beq late
fetched: ldy dur+V
        lda inq+V
        bne owing
        sty tim+V
queue:  inc qn
        ldy nk+V
        lda #0
        sta nk+V
        dey
        dey
        bne other
        ldy din+V            ; a note
        sty ins+V
        lda dat+V
        clc
        adc ibase,y
        bcc :+
        lda #255
:
.ifdef ADAPT
.if KIND = 0 && V >= LAYERV && V < EFFECTV
        clc                  ; a layer that the game fades
        adc gatt
        bcc :+
        lda #255
:
.endif
.endif
        sta att+V
.if KIND = 0
        lda nll+V
        sta nlv+V
        lda nlo+V
        sta flo+V
        ldx nhi+V
        stx fhi+V
.if (V & 1)
        lda iflag,y
        lsr
        bcc :+
        ldy #V
        ldx #8*V
        jsr lock
        ldy ins+V
        jmp body
:       lda nlo+V
.endif
        sta WREG+8*V
        stx WREG+8*V+1
.elseif KIND < 3
.if KIND = 1
        lda nll+V
        sta nlv+V
.endif
        lda nlo+V
        sta flo+V
        sta $4002+4*(V-N_WAVE)
        lda nhi+V
        cmp fhi+V
        beq :+
        sta fhi+V
        sta $4003+4*(V-N_WAVE)
:
.else
        ldx nlo+V            ; pitch number = drum; some start a one-bit sample
        lda dmcrate,x
        beq :+
.ifdef KIT
        sta kq               ; a combination of strokes of the kit (drum.s): the noise is its own
        lda #0
        sta row+V
        sta rem+V
        sta cnt+V
        lda #255
        sta cur+V
        jmp next
:       lda #0               ; a drum of the old kind: the kit's noise stops
        sta kzn
.else
        sta $4010
        lda dmcaddr,x
        sta $4012
        lda dmclen,x
        sta $4013
        lda #$0f
        sta $4015
        lda #$1f
        sta $4015
:
.endif
.endif
body:   lda mstart,y
        tay
        jmp set
other:  iny
        beq tie              ; (y was 255 after the dey: kind 0)
        cpy #2
        beq bendto
        cpy #4
        beq atie
        bcc hold
        jmp off              ; cut
tie:    lda #0               ; rest: the release starts now
        sta rem+V
        sta row+V
        jmp release
bendto: ldx #V
        jsr dobend
        dec cnt+V
        beq :+
        jmp next
hold:   dec cnt+V
        beq :+
        jmp steady
:       jmp event
atie:   ldx #V
        jsr attie
        jmp hold
.popseg
.endmacro
play:                        ; vibrato position for this picture
.ifndef ADAPT
        BANK BANKM
.endif
        lda ph
        clc
        adc #VSPEED
        sta ph
.repeat PHSHIFT
        lsr
.endrepeat
        sta phase
.ifdef ADAPT
        lda xtra             ; what the director did in this picture
.if .defined(BORROW) .and EWORK > 0
        clc
        adc bwork            ; and the effects that play
.endif
        sta load_
        lda #0
        sta xtra
.else
        lda #0
        sta load_
.endif
.ifdef KIT
        ldx tim+N_WAVE+3     ; a stroke of the drum kit comes in this picture: notes of the music that can wait a picture give way to it
        dex
        bne :+
        lda load_
        clc
        adc #KWORK
        sta load_
:
.endif
        dec wtim
        bne voices
.ifdef SOLO
        jsr load
.else
        jmp load
.endif
voices: BANK BANKV
.repeat N_WAVE, I
        VOICE I, 0
.endrepeat
        VOICE N_WAVE, 1
        VOICE N_WAVE+1, 1
        VOICE N_WAVE+2, 2
        VOICE N_WAVE+3, 3
        BANK BANKM
.ifdef ROOMS
        jsr room
.endif
.ifdef KIT
        jsr kitmark
.endif
.ifdef STREAM
        jsr fxafter
.elseif .defined(BORROW)
.ifdef BANKE
        BANK BANKE           ; the lists of the effects have a bank of their own
.endif
        jsr borrow
.ifdef BANKE
        BANK BANKM
.endif
.endif
.ifdef KIT
        jsr kitplay
.endif
.ifdef FXWORK                ; recorded effects count like notes here: what can be decoded later waits (nothing is late by it)
.if EWORK = 0                ; (else counted already)
        lda bwork
        clc
        adc load_
        sta load_
.endif
.endif
        ldx qv               ; decode some of the events that come next, as much as this picture still allows
@l:     lda qn
        beq @done
        lda load_
        cmp #MAXDEC
        bcs @done            ; (a voice whose event is needed before a quiet picture comes reads it by itself)
@s:     dex
        bpl :+
        ldx #NV-1
:       lda nk,x
        bne @s
        stx qv
        jsr decode
        dec qn
        ldx qv
        lda load_
        clc
        adc #WDEC
        sta load_
        bcc @l               ; (always)
@done:  rts

; waveform loader: list of (pictures to wait before the next entry, waveform, slot); waits of 0 follow at once, slot $FF: end, go back to the start of the loop
; bit 6 of the slot: nothing to load, only a longer wait; bit 5: nothing to load, the waveform takes the place of the one that is in that slot
.ifndef SOLO                 ; (solo.s has its own, with shorter lists)
load:   lda wptr
        sta ptr
        lda wptr+1
        sta ptr+1
        ldy #2
        lda (ptr),y
        bpl :+
        ldy #0               ; $FF: address of the next entry
        lda (ptr),y
        sta wptr
        iny
        lda (ptr),y
        sta wptr+1
        jmp load
:       sta tmp
        dey
        lda (ptr),y
        tay
        lda tmp
        and #$40
        bne @far
        lda tmp
        and #$1f
        sta slot,y
        cmp tmp
        bne @far
.ifdef ADAPT
        tax                  ; it may still be there from another arrangement
        tya
        cmp have,x
        beq @far
        sta have,x
.endif
        lda load_
        clc
        adc #WWAVE
        sta load_
        lda tmp
        jsr copy
@far:
wait:   ldy #0
        lda (ptr),y
        pha
        lda wptr
        clc
        adc #3
        sta wptr
        bcc :+
        inc wptr+1
:       pla
.ifdef ADAPT
        beq more             ; two waveforms a picture are enough; the time is taken off the next wait
        cmp owe
        beq more1
        bcc more1
        sbc owe
        ldy #0
        sty owe
        jmp waits
more1:  sta tmp              ; owes at least as much as this wait: next picture
        lda owe
        sec
        sbc tmp
        sta owe
        inc owe
        jmp one_
more:   lda load_
        cmp #2*WWAVE
        bcs :+
        jmp load
:       inc owe
one_:   lda #1
waits:
.else
        bne :+
        jmp load
:
.endif
        sta wtim
        jmp voices
.endif
; ---- waveform Y into slot A
copy:   asl                  ; slot * 32 = address in the engine
        asl
        asl
        asl
        asl
        sta tmp
        php
        lda wavel,y          ; the same index for both sides
        sec
        sbc tmp
        sta src
        lda waveh,y
        sbc #0
        sta src+1
        ldy tmp
        plp
        bcs @hi
@a:     .repeat 8
        lda (src),y
        sta WAVES,y
        iny
        .endrepeat
        tya
        and #31
        bne @a
        rts
@hi:    .repeat 8
        lda (src),y
        sta WAVES+256,y
        iny
        .endrepeat
        tya
        and #31
        bne @hi
        rts
.ifdef ADAPT
.include "adapt.s"
.endif
.ifdef SOLO
.include "solo.s"
.endif
.ifdef ROOMS
.include "room.s"
.endif
.ifdef KIT
.include "drum.s"
.endif
.ifdef BORROW
.ifndef ADAPT
.segment "BSS2"
vsl:    .res N_WAVE          ; slot that every voice plays
.endif
.ifdef STREAM
.include "stream.s"
.else
.include "borrow.s"
.endif
.endif
