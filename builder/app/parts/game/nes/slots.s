; slots.s: SAVE GAME and LOAD GAME: six places in the cartridge's battery memory for a level in progress.  Part of the bank of the menus.  SPDX-License-Identifier: GPL-2.0-or-later
; The record of nes/save.s holds a directory behind its first 20 bytes: for each place seven bytes: how many chunks (bit 7: which of its two names they bear, 0: empty), checksum, level, time (35 a second), health.
; The rest of the memory is a pool of chunks of 64 bytes: name (place + 1, and bit 7), number, 62 bytes of a saved game.  A chunk whose name the directory does not know is free.  A new game goes into free chunks;
; then the directory is written, which the library does twice over: until that moment the old game of that place counts, whatever happens to the power.
; What is saved: what differs from the level's first contents, each byte exclusive-or that, zeros counted; things one by one, but not those that still sleep as the map says; bits for the numbers of the map.
; One walk through all of it (`walk`) serves both ways.
POOL    = $60C0
CHUNKS  = 119                     ; to $7E7F
SCRATCH = $7E80                 ; behind the pool: what console RAM holds at WORK while menus use it
WORK    = $0580                 ; 384 bytes: the loader's unpacker, else the game's; here:
CHB     = WORK                  ; a chunk
; (sym, the record, nes/save.s: 62 bytes at $05C0)
BITS    = $0600                 ; a bit for each living thing of the map: gone; then for each place 128 to 255: something lies there
KBITS   = BITS + 32 - 16
GONEB   = BITS + 48             ; the rules' `gone` and `have`
HAVEB   = GONEB + 32
ids     = $0660                 ; names of the places' chunks
sok     = $0666                 ; 1: a game that can be loaded
smode   = $066C                 ; 0 save, 1 load, 2 save, there was no room
prow    = $066D                 ; printing: row, column, sprite
pcol    = $066E
pspr    = $066F
zfull   = $0670                 ; something went wrong
zcnt    = $0671
; zero page of the rules, free between their calls
zmem    = $E0
zlen    = $E2
zrun    = $E4
zpos    = $E5
zid     = $E6
zidx    = $E7
zcp     = $E8
zbank   = $EA                   ; window of the walk
zraw    = $EB                   ; not 0: not compared with the first contents
zref    = $EC
zdir    = $ED                   ; bit 7: loading
zplace  = $EE
zt      = $EF
zend    = $F0
zx      = $F1
zy      = $F2
zown    = $F3
zslot   = $F4
zent    = $F5
R_LIV   = $A7                   ; the map's list of the living
R_MSLOT = $6B00
R_CORP  = $6C00
PARKED  = $80
GONE    = $FF
.import svpend, keep, farcall, divide

; ---- the game's console RAM aside, and back
stash:  lda     #SV_WRITE
        SV_WIN
        ldx     #0
:       lda     WORK,x
        sta     SCRATCH,x
        lda     WORK + 128,x
        sta     SCRATCH + 128,x
        inx
        bne     :-
rwin:   lda     #$A2
        jmp     setram
unstash:lda     #SV_READ
        SV_WIN
        ldx     #0
:       lda     SCRATCH,x
        sta     WORK,x
        lda     SCRATCH + 128,x
        sta     WORK + 128,x
        inx
        bne     :-
        beq     rwin

; ---- the directory
dirload:jsr     svload
        bcc     :++
        ldx     #SV_LEN - 1
        lda     #0
:       sta     sym,x
        dex
        bpl     :-
:       ldx     #5
@l:     ldy     by7,x
        lda     DIR,y
        beq     :+
        and     #$80
        sta     t0
        inx
        txa
        dex
        ora     t0
:       sta     ids,x
        dex
        bpl     @l
        rts
by7:    .byte   0, 7, 14, 21, 28, 35

; ---- chunks.  A, X, Y stay in putb
putb:   stx     zx
        sty     zy
        ldx     zpos
        sta     CHB + 2,x
        inx
        cpx     #62
        bne     :+
        jsr     flush
        ldx     #0
:       stx     zpos
        ldx     zx
        ldy     zy
        rts
flush:  lda     zfull
        bne     fc                      ; full: only counts how much it would be
        lda     zid
        sta     CHB
        lda     zidx
        sta     CHB + 1
        inc     zidx
        lda     #SV_WRITE
        SV_WIN
@f:     jsr     nextc
        bcs     zbad
        ldy     #0
        lda     (zcp),y
        beq     @free
        ldx     #5
:       cmp     ids,x
        beq     @f
        dex
        bpl     :-
@free:  lda     CHB,y
        sta     (zcp),y
        jsr     sv_crc
        iny
        cpy     #64
        bne     @free
        beq     zwin
zbad:   inc     zfull
zwin:   lda     zbank
        jmp     setram
fc:     inc     zidx
fr:     rts
nextc:  lda     zcp                     ; carry set: that was the last
        clc
        adc     #64
        sta     zcp
        bcc     :+
        inc     zcp+1
:       lda     zcp
        cmp     #<SCRATCH
        lda     zcp+1
        sbc     #>SCRATCH
        rts
pfirst:  lda     #<(POOL - 64)
        sta     zcp
        lda     #>(POOL - 64)
        sta     zcp+1
        rts
; from the first byte on, chunks named zid
open:   jsr     pfirst
        ldx     #0
        stx     zidx
        stx     zrun
        stx     zfull
        stx     zpos
        dex
        stx     sv_c
        stx     sv_c+1
        rts
; the next chunk into CHB
fill:   lda     #SV_READ
        SV_WIN
        jsr     pfirst
@f:     jsr     nextc
        bcs     zbad
        ldy     #0
        lda     (zcp),y
        cmp     zid
        bne     @f
        iny
        lda     (zcp),y
        cmp     zidx
        bne     @f
        dey
:       lda     (zcp),y
        sta     CHB,y
        jsr     sv_crc
        iny
        cpy     #64
        bne     :-
        inc     zidx
        bne     zwin
getb:   stx     zx
        sty     zy
        ldx     zpos
        cpx     #62
        bcc     :+
        jsr     fill
        ldx     #0
:       lda     CHB + 2,x
        inx
        stx     zpos
        ldx     zx
        ldy     zy
        rts
; the game of entry zent, chunks zid: carry clear: all there and right
verify: jsr     rwinz
        jsr     open
        ldx     zent
        lda     DIR,x
        and     #$7F
        sta     zcnt
:       jsr     fill
        lda     zfull
        bne     @no
        dec     zcnt
        bne     :-
        ldx     zent
        lda     DIR+1,x
        eor     sv_c
        bne     @no
        lda     DIR+2,x
        eor     sv_c+1
@no:    cmp     #1
        rts
rwinz:  lda     #$A2
        sta     zbank
        jmp     setram
; zeros are counted: a 0, then how many.  X, Y stay
zput:   cmp     #0
        beq     @z
        pha
        jsr     zflush
        pla
        jmp     putb
@z:     inc     zrun
        lda     zrun
        cmp     #255
        bcc     zr
zflush: lda     zrun
        beq     zr
        lda     #0
        jsr     putb
        lda     zrun
        jsr     putb
        lda     #0
        sta     zrun
zr:     rts
zget:   lda     zrun
        beq     @n
@z:     dec     zrun
        lda     #0
        rts
@n:     jsr     getb
        cmp     #0
        bne     zr
        jsr     getb
        sta     zrun
        jmp     @z

; ---- the walk.  A byte at (zmem),y against zref, there or back
cell:   bit     zdir
        bmi     :+
        lda     (zmem),y
        eor     zref
        jmp     zput
:       jsr     zget
        eor     zref
        sta     (zmem),y
        rts
; entries zt to A of the table
runs:   sta     zend
@e:     ldx     zt
        ldy     #0
:       lda     wt,x
        sta     zmem,y                  ; zmem, zlen
        inx
        iny
        cpy     #4
        bne     :-
        lda     wt,x
        inx
        stx     zt
        jsr     run
        lda     zt
        cmp     zend
        bcc     @e
        rts
; zlen bytes at zmem, A = window, bit 6: as they are
run:    pha
        and     #$BF
        sta     zbank
        pla
        and     #$40
        sta     zraw
        jsr     zwin
        ldy     #0
        sty     zref
@b:     lda     zraw
        bne     :+
        lda     #$A4
        jsr     setram
        lda     (zmem),y
        sta     zref
        jsr     zwin
:       jsr     cell
        inc     zmem
        bne     :+
        inc     zmem+1
:       lda     zlen
        bne     :+
        dec     zlen+1
:       dec     zlen
        lda     zlen
        ora     zlen+1
        bne     @b
        rts
.macro  RUN     from, to, bank
        .addr   from
        .word   to - from
        .byte   bank
.endmacro
wt:     RUN     KEEP, KEEP + 14, $E2
        RUN     KEEP + 16, KEEP + 25, $E2
        RUN     secret, secret + 1, $E2
        RUN     level, level + 1, $E2
        RUN     v_skill, v_skill + 1, $E2
WT_HEAD = * - wt
        RUN     BITS, BITS + 48 + 33, $E2
        RUN     CH_VIS, CH_VIS + 104, $E0 + (COLOURS & 7)
        RUN     Q_SECF, Q_NLINK, $A2
        RUN     Q_VSEC, Q_NWAKE, $A2
        RUN     Q_SHOTP, Q_FXK, $A2
        RUN     Q_NLOOSE, Q_CID, $A2
        RUN     Q_STILL, Q_NMTR, $A2
        RUN     Q_POWT, Q_HLATE, $A2
        RUN     Q_MDBL, Q_DPK, $A2
        RUN     Q_NCORP, Q_CN, $E2      ; ncorp, loosep
WT_END  = * - wt
.assert WT_END < 256, error
; fields of a thing at zplace, X to A - 1
fields: sta     zend
@l:     lda     tb_lo,x
        sta     zmem
        lda     tb_hi,x
        sta     zmem+1
        ldy     zplace
        jsr     cell
        inx
        cpx     zend
        bcc     @l
        ldy     zplace
        rts
.define TABLES Q_MFLAG, Q_MST, Q_MNUM, Q_TKIND, Q_TXL, Q_TXH, Q_TYL, Q_TYH, Q_TSEC, Q_TZ, Q_MHP, Q_MTIC, Q_MDIR, Q_MCNT, Q_MREA, Q_MANG, Q_MTGT
tb_lo:  .lobytes TABLES
tb_hi:  .hibytes TABLES
; carry clear: nobody at place X, or somebody who still sleeps as the map says
moved:  lda     Q_TKIND,x
        beq     @no
        lda     Q_MFLAG,x
        bpl     @yes
        ldy     Q_TKIND,x
        cpy     #8
        bcs     @no
        lda     hpq,y
        cmp     Q_MHP,x
        beq     @no
@yes:   sec
        rts
@no:    clc
        rts
bitof:  txa                             ; bit X: Y = byte, A = bit
        and     #7
        tay
        lda     sl_bit,y
        pha
        txa
        lsr
        lsr
        lsr
        tay
        pla
        rts
; number X of the map: its place; A = R_LIV's value, window back
slotof: lda     #R_LIV
        jsr     setram
        ldy     R_MSLOT,x
rwin2:  lda     #$A2
        jmp     setram
walk:   lda     #WT_HEAD
        sta     zt
        bit     zdir
        bmi     @go
        jsr     prep
@go:    lda     #WT_END
        jsr     runs
        jsr     rwinz
        lda     Q_NCORP                 ; the dead out of sight
        beq     @live
        sta     zown
        lda     #<R_CORP
        ldx     #>R_CORP
@c:     sta     zmem
        stx     zmem+1
        pha
        txa
        pha
        lda     zown
        sta     zlen
        lda     #0
        sta     zlen+1
        lda     #R_LIV | $40
        jsr     run
        pla
        tax
        pla
        eor     #$80
        bmi     @c
        inx
        cpx     #(>R_CORP) + 4
        bne     @c
        jsr     rwinz
@live:  bit     zdir
        bmi     @load
        ldx     #0                      ; who has moved
@s:     jsr     moved
        bcc     @n
        stx     zplace
        ldy     Q_MNUM,x
        tya
        tax
        jsr     slotof
        ldx     zplace
        inx
        txa
        cpy     zplace                  ; its number still belongs to it: bit 7
        bne     :+
        ora     #$80
:       jsr     zput
        jsr     rec1
        ldx     zplace
@n:     inx
        cpx     #127
        bne     @s
        lda     #0
        jsr     zput
        jmp     @drops
@load:  jsr     nobody
@l:     jsr     zget
        beq     @drops
        sta     zown
        and     #$7F
        tax
        dex
        stx     zplace
        jsr     rec1
        lda     zown
        bpl     @l
        ldx     Q_MNUM,y
        lda     #R_LIV
        jsr     setram
        tya
        sta     R_MSLOT,x
        jsr     rwin2
        jmp     @l
@drops: ldx     #248                    ; what was dropped
@d:     stx     zplace
        ldx     #3
        txa
        clc
        adc     #1
        jsr     fields
        lda     Q_TKIND,y
        beq     :+
        lda     #10
        jsr     fields
:       ldx     zplace
        inx
        bne     @d
        rts
; one of the living, or the dead: those have fewer fields
rec1:   ldx     #0
        lda     #9
        jsr     fields
        lda     Q_MFLAG,y
        and     #$E0
        beq     @dead
        lda     #17
        jmp     fields
@dead:  ldx     Q_TSEC,y
        lda     Q_SECF,x
        sta     Q_TZ,y
        rts
; before the walk of a save: the bits
prep:   ldx     #80
        lda     #0
:       sta     BITS,x
        dex
        bpl     :-
        ldx     #32                     ; (gone and have)
:       lda     Q_GONE - 1,x
        sta     GONEB - 1,x
        dex
        bne     :-
        lda     Q_HAVE
        sta     HAVEB
        ldx     #128
@k:     lda     Q_TKIND,x
        beq     :+
        jsr     bitof
        ora     KBITS,y
        sta     KBITS,y
:       inx
        bne     @k
@m:     cpx     Q_NLIV
        beq     @r
        jsr     slotof
        cpy     #PARKED
        beq     @n
        bcs     @gone
        stx     zplace
        tya
        tax
        jsr     moved
        ldx     zplace
        bcc     @n
@gone:  jsr     bitof
        ora     BITS,y
        sta     BITS,y
@n:     inx
        bne     @m
@r:     rts
; before the living are loaded: nobody is anywhere, and who is not in the bits sleeps
nobody: ldx     #126
        lda     #0
:       sta     Q_TKIND,x
        sta     Q_MFLAG,x
        dex
        bpl     :-
        inx
        ldy     Q_NLIV
        sty     zown
@m:     cpx     zown
        beq     @r
        jsr     bitof
        and     BITS,y
        beq     :+
        lda     #GONE ^ PARKED
:       eor     #PARKED
        pha
        lda     #R_LIV
        jsr     setram
        pla
        sta     R_MSLOT,x
        jsr     rwin2
        inx
        bne     @m
@r:     rts
; the level's first contents into $A4 (lists of tools/flag.py), and the directory again, whose place that takes
image:  lda     level
        clc
        adc     #L_IMG
        jsr     kload
        jmp     dirload

; ---- place zslot: the game of this moment.  Carry set: no room
dosave: jsr     image
        ldx     zslot
        lda     by7,x
        sta     zent
        inx
        txa
        cmp     ids-1,x
        bne     :+
        ora     #$80
:       sta     zid
        lda     #SV_WRITE               ; chunks of that name, left by a save that was broken off
        SV_WIN
        jsr     pfirst
@w:     jsr     nextc
        bcs     @wd
        ldy     #0
        lda     (zcp),y
        cmp     zid
        bne     @w
        tya
        sta     (zcp),y
        beq     @w
@wd:    jsr     open
        lda     #0
        sta     zdir
        sta     zt
        lda     #WT_HEAD
        jsr     runs
        jsr     walk
        jsr     zflush
        lda     zpos
        beq     :+
        jsr     flush
:       lda     #$80                    ; the game's lists are gone
        sta     svpend
        lda     zfull
        bne     @no
        ldx     zent
        lda     zid
        and     #$80
        ora     zidx
        sta     DIR,x
        lda     sv_c
        sta     DIR+1,x
        lda     sv_c+1
        sta     DIR+2,x
        lda     level
        sta     DIR+3,x
        lda     v_time
        sta     DIR+4,x
        lda     v_time+1
        sta     DIR+5,x
        lda     v_health
        sta     DIR+6,x
        jsr     verify                  ; read back
        bcs     @no
        jmp     svstore
@no:    sec
        rts

; ---- place zslot is wanted: what the player had at the start of that level, level and difficulty; the rest when the level is loaded (`restore`)
begin:  jsr     entry
        jsr     open
        lda     #62                     ; nothing in the buffer
        sta     zpos
        lda     #$80
        sta     zdir
        lda     #0
        sta     zt
        lda     #WT_HEAD
        jmp     runs
entry:  ldx     zslot
        lda     by7,x
        sta     zent
        lda     ids,x
        sta     zid
        rts
doload: jsr     begin
        ldx     zslot
        inx
        stx     svpend
        rts
; the level has been loaded and has begun: now as it was
restore:dex
        stx     zslot
        jsr     image
        jsr     begin
        jsr     walk
        lda     Q_LHEAD + 6             ; lying things in groups: those that were there
        ora     Q_LHEAD + 7
        beq     @kinds
        lda     HAVEB
        pha
        eor     #15
        sta     Q_HAVE
        pla
        ldy     #CALL_PAGE
        jsr     call
        ldx     #32
:       lda     GONEB - 1,x
        sta     Q_GONE - 1,x
        dex
        bne     :-
@kinds: ldx     #128
@k:     jsr     bitof
        and     KBITS,y
        bne     :+
        sta     Q_TKIND,x
:       inx
        bne     @k
        lda     Q_NLIV                  ; few living things: all of them have places
        bmi     @r
@p:     cpx     Q_NLIV
        bcs     @r
        stx     zplace
        jsr     slotof
        cpy     #PARKED
        bne     :+
        txa
        ldy     #CALL_IN
        jsr     call
:       ldx     zplace
        inx
        bne     @p
@r:     rts
; what follows from it, with the game's memory back in its place
follow: lda     #0
        sta     svpend
        sta     frames
        sta     new                     ; (the button that chose it is no shot)
        sta     pad
        lda     #$FF
        sta     Q_LASTSEC
        sta     Q_NKEY
        sta     Q_NKALL
        sta     Q_PREG + 1
        lda     Q_PX + 2
        and     #$FC
        sta     Q_LASTSQ
        lda     Q_PY + 2
        and     #$FC
        sta     Q_LASTSQ + 1
        lda     #1
        sta     Q_SDIRTY
        sta     Q_SVIEW
        sta     Q_GATECH
        sta     swq
        ldy     #CALL_FORGET
        jsr     call
        ldy     #CALL_VIEW
        jsr     call
        jsr     switch
; the kernel's start of a picture sends the heights as the level begins: the rules tell them all again
heights:ldx     #39
        lda     #255
        sta     Q_HLATE
:       sta     Q_VMOLD,x
        dex
        bpl     :-
        rts
; routine Y of the rules' banks, with A in A and X
call:   pha
        lda     c_lo,y
        sta     ptr
        lda     c_hi,y
        sta     ptr+1
        ldx     c_bank,y
        pla
        tay
        txa
        jmp     farcall
CALL_PAGE = 0
CALL_IN = 1
CALL_FORGET = 2
CALL_VIEW = 3
c_bank: .byte   B_Q, B_Q, B_GAME, B_GAME
c_lo:   .byte   <Q_PAGE, <Q_CALLIN, $0C, $03
c_hi:   .byte   >Q_PAGE, >Q_CALLIN, $80, $80
sl_bit: .byte   $80, $40, $20, $10, 8, 4, 2, 1
hpq:    .byte   Q_HPQ

; ---- the page with the six places.  A = 0 to save, 1 to load -> carry set: back; clear: the game of place svpend - 1 is to be loaded
ROW1    = 7
slots:  sta     smode
        lda     #0
@again: ldx     #3
        jsr     menu
        bcs     @r
        sta     zslot
        tax
        lda     smode
        lsr
        bcc     @save
        lda     sok,x
        bne     @load
        txa                             ; nothing there
        bpl     @again
@save:  jsr     dosave
        bcc     :+
        ldx     zent                    ; full: is there room without the old game of this place?
        lda     #0
        sta     DIR,x
        ldy     #5
@o:     ldx     by7,y
        lda     DIR,x
        asl
        lsr
        adc     zidx
        sta     zidx
        dey
        bpl     @o
        cmp     #CHUNKS + 1
        bcs     :+                      ; (no: nothing is written, the page reads the directory again)
        jsr     svstore
        jsr     dosave
:       lda     #0
        rol
        asl
        sta     smode
        lda     zslot
        bpl     @again
@load:  jsr     doload
        clc
@r:     rts
; what `menu` calls for it, screen off
slotpg: jsr     dirload
        lda     #32
        sta     pspr
        lda     #4
        jsr     at
        ldy     smode
        ldx     sl_head,y
        jsr     text
        lda     #5
@s:     sta     zslot
        jsr     entry
        beq     :+
        jsr     verify
        lda     #0
        rol
        eor     #1
:       ldx     zslot
        sta     sok,x
        txa
        asl
        adc     zslot
        adc     #ROW1
        pha
        jsr     at
        ldx     zslot
        lda     sok,x
        bne     @name
        ldx     #tx_empty - tx
        lda     zid
        beq     :+
        ldx     #tx_bad - tx
:       jsr     text
        pla
        jmp     @n
@name:  ldx     #tx_e1m - tx
        jsr     text
        ldx     zent
        lda     DIR+3,x
        sta     zcnt
        clc
        adc     #'1'
        jsr     putc
        lda     #' '
        jsr     putc
        ldy     zcnt
        ldx     tx_map,y
        jsr     text
        pla
        clc
        adc     #1
        jsr     at
        ldx     zent
        lda     DIR+4,x                 ; 35 a second -> minutes and seconds
        sta     t0
        lda     DIR+5,x
        sta     t0+1
        lda     #35
        sta     t0+2
        jsr     divide
        sty     t0
        lda     t0+4
        sta     t0+1
        lda     #60
        sta     t0+2
        jsr     divide
        tya
        jsr     two
        lda     #':'
        jsr     putc
        lda     t0
        jsr     two
        ldx     #tx_hp - tx
        jsr     text
        ldx     zent
        lda     DIR+6,x
        jsr     three
@n:     ldx     zslot
        dex
        txa
        jpl     @s
        rts
; printing into the second name table, screen off.  Some letters are sprites: their tiles are always there, those of the background are walls now
at:     sta     prow
        ldx     #8
        stx     pcol
        lsr
        lsr
        lsr
        ora     #$24
        sta     $2006
        lda     prow
        asl
        asl
        asl
        asl
        asl
        ora     pcol
        sta     $2006
        rts
text:   lda     tx,x
        beq     tr
        jsr     putc
        inx
        bne     text
tr:     rts
putc:   stx     zx
        ldx     #3
:       cmp     sprc,x
        beq     @spr
        dex
        bpl     :-
        tax
        lda     m_font - 32,x
        jmp     @w
@spr:   lda     m_spr,x
        ldx     pspr
        sta     oam+1,x
        lda     #1
        sta     oam+2,x
        lda     prow
        asl
        asl
        asl
        sbc     #0                      ; (carry clear: one line up)
        sta     oam,x
        lda     pcol
        asl
        asl
        asl
        sta     oam+3,x
        txa
        clc
        adc     #4
        sta     pspr
        lda     m_font
@w:     sta     $2007
        inc     pcol
        ldx     zx
        rts
sprc:   .byte   "FXY:"
; number A, with three digits if it needs them, or with two, always
three:  cmp     #100
        bcc     two
        ldy     #'0'
:       iny
        sbc     #100
        cmp     #100
        bcs     :-
        pha
        tya
        jsr     putc
        pla
two:    ldx     #'0' - 1
        sec
:       inx
        sbc     #10
        bcs     :-
        adc     #10
        pha
        txa
        jsr     putc
        pla
        clc
        adc     #'0'
        jmp     putc
tx:
tx_save:.byte   "SAVE GAME", 0
tx_load:.byte   "LOAD GAME", 0
tx_full:.byte   "NO ROOM LEFT", 0
tx_empty:.byte  "EMPTY", 0
tx_bad: .byte   "DAMAGED", 0
tx_e1m: .byte   "E1M", 0
tx_hp:  .byte   "  HEALTH ", 0
tx_m1:  .byte   "HANGAR", 0
tx_m2:  .byte   "NUCLEAR PLANT", 0
tx_m3:  .byte   "TOXIN REFINERY", 0
tx_m4:  .byte   "COMMAND CONTROL", 0
tx_m5:  .byte   "PHOBOS LAB", 0
tx_m6:  .byte   "CENTRAL PROCESSING", 0
tx_m7:  .byte   "COMPUTER STATION", 0
tx_m8:  .byte   "PHOBOS ANOMALY", 0
tx_m9:  .byte   "MILITARY BASE", 0
.assert * - tx < 256, error
sl_head:.byte   tx_save - tx, tx_load - tx, tx_full - tx
tx_map: .byte   tx_m1 - tx, tx_m2 - tx, tx_m3 - tx, tx_m4 - tx, tx_m5 - tx, tx_m6 - tx, tx_m7 - tx, tx_m8 - tx, tx_m9 - tx
