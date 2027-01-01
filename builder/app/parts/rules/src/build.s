; SPDX-License-Identifier: GPL-2.0-or-later
; build.s: the list of a square, made from the small form of the level when somebody first asks for it.  Stands beside the questions (q.s) in one program bank.
; Work memory: LBANK = tables of the level (tree, cells, directions), lines in banks named by the rows, CBANK = made lists in a ring with a table of 256 places.  Written for this project.  GPL-2.0-or-later
; ---- LBANK: fixed places, written by the loader
rwb     = $6000                 ; rows of cells, all four sizes: bank ($A0 + n) of its lines, 0 none; first line; its table of cells
rwl     = $6080
rwh     = $6100
ril     = $6180
rih     = $6200
pdir    = $6280                 ; slanted lines with a rule: direction, rule
prul    = $62C0
mrow    = $6300                 ; first living thing of a row of squares (they are sorted), 66 rows
rbase   = $6342                 ; first row of each size
tree0   = $6346                 ; address of the tree
DIRS    = $6348                 ; directions, 14 bytes each: a, b, a * 128, b * 128 fine (2, 2), (a + b) * 84, (a + b) * 64, middle of the square falling, rising
.segment "ZEROPAGE"
jzp:                                    ; what outlives a pause (16 bytes)
np:     .res 2                  ; tree
lp:     .res 2                  ; line
op:     .res 2                  ; list being made
bax:    .res 2                  ; corner of the cell in the square
bay:    .res 2
sqx:    .res 2                  ; corner of the square, units: x and y must stand together
sqy:    .res 2
bk:     .res 1                  ; size of cells
ti:     .res 1
dp:     .res 2                  ; direction
qx:     .res 2                  ; point of a line from the middle of the square
qy:     .res 2
qq:     .res 2                  ; how far the middle is over the line, 1/181
x0:     .res 2
x1:     .res 2
yy0:    .res 2
yy1:    .res 2
bn2:    .res 1
rty:    .res 1                  ; line at hand
rdd:    .res 1
.exportzp np, lp, op, sqx, sqy
.exportzp ti
.exportzp uq
.export sq_reset, sq_find, sq_opt, sq_ahead, work, job, wp, rtail, nbuilt, bcx, bcy, nempty, unk, sqb
.segment "QCODE"
.define pays(k) ((k > 1) * 3 + (k = 1))
sq_reset:
        WIN     #CBANK
        ldx     #0
        lda     #$FF
:       sta     ctag,x
        inx
        bne     :-
        lda     #<RING
        sta     wp
        sta     rtail
        lda     #>RING
        sta     wp+1
        sta     rtail+1
        lda     #0
        sta     job
        lda     #1
        sta     nempty
        WIN     #GRAM
        rts
; X, Y = square -> cp = its list, window CBANK
; sq_find always answers; sq_opt makes a new one only while `work` lasts (sqb: always), in parts, one after the other: carry set = not known yet, unk = 1, window back on the game's tables
sq_opt: lda     sqb
        eor     #1
        and     #1
        .byte   $2C
sq_find:lda     #0
        sta     rmust
        WIN     #CBANK
        jsr     place
        bne     @miss
@hit:   lda     clo,x
        sta     cp
        lda     chi,x
        sta     cp+1
        clc
        rts
@miss:  lda     rmust
        beq     @must
        lda     work
        bmi     @late
        cmp     #MINW
        bcc     @late
        lda     job
        beq     @new
        jsr     same                    ; another one is being made: that first
        bne     @late
        jsr     resume
        jmp     :+
@new:   lda     #1
        jsr     start
:       bcs     @late
        rts
@late:  inc     unk
        WIN     #GRAM
        sec
        rts
@must:  lda     #$80
        sta     jmust
        lda     job
        beq     :+
        jsr     same
        bne     :+                      ; (what is half made of another one is lost)
        jsr     resume
        jmp     :++
:       lda     #1
        jsr     start
:       lda     #0                      ; the others wait for the next view
        sta     jmust
        sta     work
        clc
        rts
; X, Y = square -> X = its place in the table (it has two), cp+1 = mark for the first; Z: it is there.  Not there: X = the first.  Window CBANK
place:  stx     cp
        tya
        and     #$30
        sta     cp+1
        txa
        lsr
        lsr
        lsr
        lsr
        ora     cp+1
        sta     cp+1
        tya
        asl
        asl
        asl
        asl
        sta     op
        lda     cp
        and     #$0F
        ora     op
        tax
        lda     cp+1
        cmp     ctag,x
        beq     @r
        ora     #$40
        sta     op
        txa
        eor     #$88
        tax
        lda     op
        cmp     ctag,x
        beq     @r
        txa
        eor     #$88
        tax
        lda     #1
@r:     rts
same:   cpx     bslot
        bne     :+
        lda     cp+1
        cmp     btag
:       rts
; begin a list: A = for whom (1 anybody, 2 the player's way), X, cp, cp+1 from `place`.  Carry clear: ready, cp = list.  Set: paused
start:  sta     job
        stx     bslot
        lda     cp+1
        sta     btag
        lda     cp
        sta     bcx
        txa                             ; y again: four bits of the place, two of the mark
        lsr
        lsr
        lsr
        lsr
        sta     bcy
        lda     btag
        and     #$30
        ora     bcy
        sta     bcy
        tsx
        stx     sbase
        jmp     sq_make
; the maker has no work left: put aside its part of the stack, the zero page and the window, back to whom called start or resume
pause:  bit     jmust
        bmi     @on
        tsx
        stx     jlen
        sec
        lda     sbase
        sbc     jlen
        cmp     #MAXST + 1
        bcs     @few                    ; deep in the tree: a little further
        sta     jlen
        tay
:       pla
        sta     jstk-1,y
        dey
        bne     :-
        ldx     #15
:       lda     jzp,x
        sta     jsav,x
        dex
        bpl     :-
        lda     $1F
        sta     jwin
        WIN     #GRAM
        sec
        rts
@few:   lda     #2
        .byte   $2C
@on:    lda     #127
        sta     work
        rts
resume: tsx
        stx     sbase
        ldx     #15
:       lda     jsav,x
        sta     jzp,x
        dex
        bpl     :-
        ldy     #1
:       lda     jstk-1,y
        pha
        iny
        cpy     jlen
        bcc     :-
        beq     :-
        WIN     jwin
        rts
; begin of a view: the squares where the player will be soon, if it goes on like this.  Then whatever is half made.  Window GRAM before and after
sq_ahead:
        lda     job
        cmp     #2
        jeq     @on
        lda     pvx+1
        ora     pvy+1
        jeq     @on
        ldx     ahd                     ; 4, 8, 16 pictures from now, in turn
        inx
        cpx     #4
        bcc     :+
        ldx     #1
:       stx     ahd
        stx     hx0
        .repeat 2, I
        ldy     #0
        lda     pvx+1+I*2               ; 1/8 units a picture
        sta     cp
        bpl     :+
        dey
:       sty     cp+1
        ldy     hx0
        asl     cp
        rol     cp+1
:       asl     cp
        rol     cp+1
        dey
        bne     :-
        clc
        lda     cp
        adc     px+1+I*3
        lda     cp+1
        adc     px+2+I*3
        bmi     @off
        lsr
        lsr
        cmp     gridx+I
        bcs     @off
        sta     hy0+I
        .endrepeat
        ldx     hy0
        ldy     hy1
        WIN     #CBANK
        jsr     place
        beq     @have
        lda     job                     ; (half made for a monster?  Then this is its end, or it begins anew)
        beq     :+
        jsr     same
        beq     @res
:       lda     #2
        jsr     start
        jmp     @done
@have:  WIN     #GRAM
@off:
@on:    lda     job
        beq     @r
@res:   jsr     resume
@done:  WIN     #GRAM
@r:     rts
sq_make:                                ; bcx, bcy, bslot, btag are set
        inc     nbuilt
; room for the longest list: the oldest ones go
        lda     wp+1
        cmp     #>(RINGEND - MAXB)
        bcc     @room
        bne     @wrap
        lda     wp
        cmp     #<(RINGEND - MAXB) + 1
        bcc     @room
@wrap:  lda     rtail+1                 ; everything between here and the end goes, then on at the beginning
        cmp     wp+1
        bcc     @begin
        bne     @kill
        lda     rtail
        cmp     wp
        bcc     @begin
@kill:  lda     nempty
        bne     @empty
        jsr     drop
        jmp     @wrap
@empty: lda     #<RING
        sta     rtail
        lda     #>RING
        sta     rtail+1
@begin: lda     #<RING
        sta     wp
        lda     #>RING
        sta     wp+1
        jmp     @clear
@room:
@clear: ; the oldest list must not begin in wp .. wp + MAXB
        lda     rtail
        sec
        sbc     wp
        sta     op
        lda     rtail+1
        sbc     wp+1
        bcc     @free                   ; it is behind us
        bne     :+
        ldx     op
        bne     :+
        ldx     nempty                  ; same place: nothing there yet, or full
        bne     @free
:       cmp     #>MAXB
        bcc     @k2
        bne     @free
        ldx     op
        cpx     #<MAXB
        bcs     @free
@k2:    jsr     drop
        jmp     @clear
@free:  jmp     make
; the oldest list goes: header = place in the table, address of the next one
drop:   lda     rtail
        sta     op
        lda     rtail+1
        sta     op+1
        cmp     #>(RINGEND - MAXB)      ; no list begins behind this place: on at the beginning
        bcc     :+
        bne     @first
        lda     op
        cmp     #<(RINGEND - MAXB) + 1
        bcs     @first
:       ldy     #2
        lda     (op),y
        sta     rtail+1
        dey
        lda     (op),y
        sta     rtail
        dey
        lda     (op),y
        tax
        lda     clo,x                   ; does the table still mean this one?
        sec
        sbc     op
        tay
        lda     chi,x
        sbc     op+1
        bne     @o
        cpy     #3
        bne     @o
        lda     #$FF
        sta     ctag,x
@o:     lda     rtail                   ; that was the last one?
        cmp     wp
        bne     :+
        lda     rtail+1
        cmp     wp+1
        bne     :+
        inc     nempty
:       rts
@first: lda     #<RING
        sta     rtail
        lda     #>RING
        sta     rtail+1
        rts

; ------------------------------------------------------------------ the list itself
make:   lda     #0
        sta     nempty
        sta     sqx
        sta     sqy
        lda     bcx                     ; corner of the square in units
        lsr
        sta     sqx+1
        ror     sqx
        lda     bcy
        lsr
        sta     sqy+1
        ror     sqy
        clc                             ; op = the list, behind its header
        lda     wp
        adc     #3
        sta     op
        lda     wp+1
        adc     #0
        sta     op+1
        lda     #1
        sta     ti
        WIN     #LBANK
        lda     tree0
        sta     np
        lda     tree0+1
        sta     np+1
        jsr     beam
        WIN     #CBANK
        ldy     #0
        lda     ti
        sta     (op),y
        clc
        adc     op
        sta     op
        bcc     :+
        inc     op+1
:       sty     rn
        jsr     cells
        jsr     bodies_
        WIN     #CBANK
        ldy     #0                      ; end of the list; header
        tya
        sta     (op),y
        sec                             ; next = op + 1
        lda     op
        adc     #0
        sta     x0
        lda     op+1
        adc     #0
        sta     x0+1
        lda     wp
        sta     op
        lda     wp+1
        sta     op+1
        ldx     bslot                   ; the first place, or the second when only that one is free
        lda     ctag,x
        cmp     #$FF
        beq     :+
        txa
        eor     #$88
        tax
        lda     ctag,x
        cmp     #$FF
        bne     @first
        lda     btag
        ora     #$40
        sta     btag
        bne     :+
@first: ldx     bslot
:       txa
        sta     (op),y
        iny
        lda     x0
        sta     (op),y
        sta     wp
        iny
        lda     x0+1
        sta     (op),y
        sta     wp+1
        clc
        lda     op
        adc     #3
        sta     cp
        sta     clo,x
        lda     op+1
        adc     #0
        sta     cp+1
        sta     chi,x
        lda     btag
        sta     ctag,x
        lda     #0
        sta     job
        clc
        rts

; ------------------------------------------------------------------ the tree: only what runs through the square
; np = node, LBANK in the window; writes at op + ti
bleaf:  iny
        lda     (np),y
        tax
        WIN     #CBANK
        ldy     ti
        lda     #0
        sta     (op),y
        iny
        txa
        sta     (op),y
        iny
        sty     ti
        WIN     #LBANK
        rts
beam:   dec     work
        bpl     :+
        jsr     pause
:       ldy     #0
        lda     (np),y
        beq     bleaf
        tax
        cpx     #3
        bcs     bslant
        cpx     #2                      ; line of the grid: place against the square
        bne     :+
        inx                             ; (y stands two bytes further)
:       iny
        sec
        lda     (np),y
        sbc     sqx-1,x
        sta     nd0
        iny
        lda     (np),y
        sbc     sqx,x
        beq     bin
        bmi     brest                   ; before it
bless:  clc                             ; behind it: the less side follows
        lda     np
        adc     #5
        sta     np
        bcc     beam
        inc     np+1
        bne     beam
bin:    lda     nd0
        beq     brest
        bmi     bless
        clc
        adc     #32
        sta     nd0
        ldy     #0
        lda     (np),y                  ; it runs through: header, less side, rest
        tax
        lda     ti
        pha
        WIN     #CBANK
        ldy     ti
        txa
        sta     (op),y
        iny
        lda     nd0
        sta     (op),y
        iny
        sty     ti
        WIN     #LBANK
        ldx     #5
        ldy     #3
        jmp     both
brest:  ldy     #3
brest2: lda     (np),y
        tax
        iny
        lda     (np),y
        sta     np+1
        stx     np
        jmp     beam
bslant: ldy     #2                      ; point from the middle of the square: p - corner - 64
        .repeat 2, I
        sec
        lda     (np),y
        sbc     sqx+I*2
        tax
        iny
        lda     (np),y
        sbc     sqx+1+I*2
        sta     qx+1+I*2
        iny
        txa
        sec
        sbc     #64
        sta     qx+I*2
        bcs     :+
        dec     qx+1+I*2
:
        .endrepeat
        ldy     #0
        lda     (np),y
        tax                             ; 3 falling, 4 rising
        dex
        dex
        stx     rshp
        iny
        lda     (np),y
        ldx     rshp
        jsr     dist
        bcs     @far
        ldy     #8                      ; against (a + b) * 64
        lda     qq+1
        bmi     @neg
        lda     qq
        cmp     (dp),y
        iny
        lda     qq+1
        sbc     (dp),y
        bcs     @rest
        bcc     @both
@neg:   clc
        lda     qq
        adc     (dp),y
        iny
        lda     qq+1
        adc     (dp),y
        bmi     @less
@both:  lda     ti
        pha
        jsr     middle                  ; c -> qx
        ldy     #0
        lda     (dp),y
        sta     x0
        iny
        lda     (dp),y
        sta     x1
        WIN     #CBANK
        ldy     ti
        lda     rshp
        clc
        adc     #2
        sta     (op),y
        iny
        lda     x0
        sta     (op),y
        iny
        lda     x1
        sta     (op),y
        iny
        lda     qx
        sta     (op),y
        iny
        lda     qx+1
        sta     (op),y
        iny
        sty     ti
        WIN     #LBANK
        ldx     #8
        ldy     #6
        jmp     both
@far:   bmi     @less                   ; far off: only the sign counts
@rest:  ldy     #6
        jmp     brest2
@less:  clc
        lda     np
        adc     #8
        sta     np
        bcc     :+
        inc     np+1
:       jmp     beam
; both sides: the place of the header is on the stack.  X = way to the less side, Y = where the address of the rest stands
both:   lda     ti                      ; place of the skip byte
        inc     ti
        pha
        lda     (np),y
        pha
        iny
        lda     (np),y
        pha
        txa
        clc
        adc     np
        sta     np
        bcc     :+
        inc     np+1
:       jsr     beam
        pla
        sta     np+1
        pla
        sta     np
        WIN     #CBANK
        pla
        tay
        pha
        eor     #$FF                    ; ti - place - 1
        clc
        adc     ti
        sta     (op),y
        WIN     #LBANK
        jsr     beam
        pla                             ; both an area, and the same: one
        tay
        pla
        tax
        WIN     #CBANK
        lda     (op),y
        cmp     #2
        bne     @o
        iny
        lda     (op),y
        bne     @o
        iny
        iny
        lda     (op),y
        bne     @o
        iny
        lda     (op),y
        dey
        dey
        cmp     (op),y
        bne     @o
        stx     ti
        ldy     ti
        tax
        lda     #0
        sta     (op),y
        iny
        txa
        sta     (op),y
        iny
        sty     ti
@o:     WIN     #LBANK
        rts

; A = direction, X = 1 falling, 2 rising, qx, qy = point from the middle -> qq = how far the middle is over the line; carry set: more than 16 bits, sign in N.  dp = direction
dist:   dec     work
        dec     work
        asl                             ; * 14
        sta     dp
        lda     #0
        sta     dp+1
        lda     dp
        asl
        rol     dp+1
        asl
        rol     dp+1
        asl
        rol     dp+1                    ; * 16
        sec
        sbc     dp
        bcs     :+
        dec     dp+1
        clc
:       clc
        adc     #<DIRS
        sta     dp
        lda     dp+1
        adc     #>DIRS
        sta     dp+1
        ldy     #2
        lda     (dp),y
        sta     CA
        iny
        lda     (dp),y
        sta     CA+1
        iny
        lda     (dp),y
        sta     CC
        iny
        lda     (dp),y
        sta     CC+1
        dex
        bne     @up
        sec                             ; falling: middle - p
        lda     #0
        sbc     qx
        sta     CB
        lda     #0
        sbc     qx+1
        sta     CB+1
        jmp     :+
@up:    lda     qx
        sta     CB
        lda     qx+1
        sta     CB+1
:       lda     qy
        sta     CD
        lda     qy+1
        sta     CD+1
        lda     CR                      ; / 128
        asl
        lda     CR+1
        rol
        sta     qq
        lda     CR+2
        rol
        sta     qq+1
        lda     CR+3
        rol
        tax
        beq     @p
        cpx     #$FF
        bne     @far
        lda     qq+1
        bpl     @far
        clc
        rts
@p:     lda     qq+1
        bmi     @far
        clc
        rts
@far:   sec
        txa
        rts
; the constant of the line in this square -> qx: middle - qq
middle: lda     rshp
        lsr
        ldy     #10
        bcs     :+                      ; 1 falling
        ldy     #12
:       sec
        lda     (dp),y
        sbc     qq
        sta     qx
        iny
        lda     (dp),y
        sbc     qq+1
        sta     qx+1
        rts

; ------------------------------------------------------------------ the lines: four sizes of cells, for each the square's own and the ones before it
cells:  WIN     #LBANK
        ldx     #0
@size:  stx     bk
        lda     bcx                     ; own cell of this size; corner of the cell from the square, + 52
        jsr     shr
        sta     gxk
        lda     bcy
        jsr     shr
        sta     gyk
        ldx     bk
        lda     bcy
        jsr     corner
        sta     bay
        sty     bay+1
        lda     lsizes,x
        sta     lsz
        lda     rbase,x
        clc
        adc     gyk
        sta     rowi
        tax
        lda     rwb,x
        beq     :+
        jsr     row
:       lda     gyk                     ; the row before
        beq     @next
        ldx     bk
        sec                             ; 128 << k further away
        lda     bay
        sbc     celll,x
        sta     bay
        lda     bay+1
        sbc     cellh,x
        sta     bay+1
        dec     rowi
        ldx     rowi
        lda     rwb,x
        beq     @next
        jsr     row
@next:  ldx     bk
        inx
        cpx     #4
        bne     @size
        rts
lsizes: .byte   8, 8, 9, 9
celll:  .byte   128, 0, 0, 0
cellh:  .byte   0, 1, 2, 4
masks:  .byte   0, 1, 3, 7
shr:    ldx     bk
        beq     :++
:       lsr
        dex
        bne     :-
:       rts
; A = square, X = size -> A low, Y high: corner of its cell from the square + 52
corner: and     masks,x
        lsr
        eor     #$FF
        tay                             ; - (n * 128): high = -(n >> 1), low 0 or 128
        lda     #52
        bcs     :+
        iny
        rts
:       lda     #180
        rts
; row rowi (X): the lines of the cell before and of the own one
row:    sta     lbk
        dec     work
        lda     ril,x
        sta     lp
        lda     rih,x
        sta     lp+1
        ldy     gxk
        iny
        lda     (lp),y
        sta     c2
        dey
        lda     (lp),y
        sta     c1
        tya
        beq     :+
        dey
        lda     (lp),y
        jmp     :++
:       lda     c1
:       sta     c0
        cmp     c2
        beq     @o
        ; first line: row + c0 * 8 or 9
        ldy     #0
        sty     lp+1
        asl
        rol     lp+1
        asl
        rol     lp+1
        asl
        rol     lp+1
        clc
        adc     rwl,x
        sta     lp
        lda     lp+1
        adc     rwh,x
        sta     lp+1
        lda     lsz
        lsr
        bcc     :+
        clc
        lda     lp
        adc     c0
        sta     lp
        bcc     :+
        inc     lp+1
:       ldx     bk
        lda     bcx
        jsr     corner
        sta     bax
        sty     bax+1
        sec                             ; own cell last: first the one before
        lda     c1
        sbc     c0
        beq     @own
        sta     gcnt
        sec
        lda     bax
        sbc     celll,x
        sta     bax
        lda     bax+1
        sbc     cellh,x
        sta     bax+1
        jsr     run
        ldx     bk
        clc
        lda     bax
        adc     celll,x
        sta     bax
        lda     bax+1
        adc     cellh,x
        sta     bax+1
@own:   sec
        lda     c2
        sbc     c1
        beq     @o
        sta     gcnt
        jsr     run
@o:     rts

; gcnt lines from lp on, all of one cell
run:    WIN     lbk
        ldx     lsz                     ; long lines have a byte of high bits
        cpx     #9
        jeq     @long
@line:  dec     work
        bpl     :+
        jsr     pause
:       ldy     #0
        lda     (lp),y                  ; x0
        clc
        adc     bax
        sta     x0
        lda     #0
        adc     bax+1
        sta     x0+1
        bmi     :+
        bne     @no
        lda     x0
        cmp     #180
        bcs     @no
:       iny
        lda     (lp),y
        clc
        adc     x0
        sta     x1
        lda     x0+1
        adc     #0
        sta     x1+1
        bmi     @no
        bne     :+
        lda     x1
        cmp     #13
        bcc     @no
:       iny
        lda     (lp),y
        clc
        adc     bay
        sta     yy0
        lda     #0
        adc     bay+1
        sta     yy0+1
        bmi     :+
        bne     @no
        lda     yy0
        cmp     #180
        bcs     @no
:       iny
        lda     (lp),y
        clc
        adc     yy0
        sta     yy1
        lda     yy0+1
        adc     #0
        sta     yy1+1
        bmi     @no
        bne     :+
        lda     yy1
        cmp     #13
        bcc     @no
:       jsr     take
@no:    clc
        lda     lp
        adc     #8
        sta     lp
        bcc     :+
        inc     lp+1
:       dec     gcnt
        bne     @line
        WIN     #LBANK
        rts
@long:  dec     work
        bpl     :+
        jsr     pause
:       ldy     #8
        lda     (lp),y
        tax
        and     #3
        sta     hx0
        txa
        lsr
        lsr
        tax
        and     #3
        sta     hx1
        txa
        lsr
        lsr
        tax
        and     #3
        sta     hy0
        txa
        lsr
        lsr
        sta     hy1
        ldy     #0
        lda     (lp),y
        clc
        adc     bax
        sta     x0
        lda     hx0
        adc     bax+1
        sta     x0+1
        bmi     :+
        bne     @ln
        lda     x0
        cmp     #180
        bcs     @ln
:       iny
        lda     (lp),y
        clc
        adc     x0
        sta     x1
        lda     x0+1
        adc     hx1
        sta     x1+1
        bmi     @ln
        bne     :+
        lda     x1
        cmp     #13
        bcc     @ln
:       iny
        lda     (lp),y
        clc
        adc     bay
        sta     yy0
        lda     hy0
        adc     bay+1
        sta     yy0+1
        bmi     :+
        bne     @ln
        lda     yy0
        cmp     #180
        bcs     @ln
:       iny
        lda     (lp),y
        clc
        adc     yy0
        sta     yy1
        lda     yy0+1
        adc     hy1
        sta     yy1+1
        bmi     @ln
        bne     :+
        lda     yy1
        cmp     #13
        bcc     @ln
:       jsr     take
@ln:    clc
        lda     lp
        adc     #9
        sta     lp
        bcc     :+
        inc     lp+1
:       dec     gcnt
        jne     @long
        WIN     #LBANK
        rts

; the line at lp comes near enough: x0, x1, yy0, yy1.  Its record
reclen: .byte   0                       ; by type byte: shape and what belongs to it
        .repeat 8, K
        .byte   5 + pays(K), 9 + pays(K), 9 + pays(K)
        .endrepeat
        .byte   5, 0, 0, 6
take:   dec     work
        dec     work
        iny                             ; y = 4
        lda     (lp),y
        sta     rty
        iny
        lda     (lp),y
        sta     rff
        iny
        lda     (lp),y
        sta     rbb
        iny
        lda     (lp),y
        sta     rdd
        ldx     rty
        lda     tshape,x
        sta     rshp
        jeq     @flat
        WIN     #LBANK
        lda     rdd
        ldy     tclass,x                ; with a rule: direction and rule stand together
        beq     :+
        cpy     #2
        beq     :+
        tay
        lda     prul,y
        sta     rdd
        lda     pdir,y
:       tay
        sec                             ; its point from the middle
        lda     x0
        sbc     #96
        sta     qx
        lda     x0+1
        sbc     #0
        sta     qx+1
        ldx     rshp
        dex
        bne     @ry
        sec
        lda     yy1
        sbc     #96
        sta     qy
        lda     yy1+1
        sbc     #0
        jmp     :+
@ry:    sec
        lda     yy0
        sbc     #96
        sta     qy
        lda     yy0+1
        sbc     #0
:       sta     qy+1
        tya
        ldx     rshp
        jsr     dist
        bcs     @away
        ldy     #6                      ; against (a + b) * 84
        lda     qq+1
        bmi     @neg
        lda     qq
        cmp     (dp),y
        iny
        lda     qq+1
        sbc     (dp),y
        bcc     @near
@away:  WIN     lbk
        rts
@neg:   clc
        lda     qq
        adc     (dp),y
        iny
        lda     qq+1
        adc     (dp),y
        bmi     @away
@near:  jsr     middle
        ldy     #0
        lda     (dp),y
        sta     qy
        iny
        lda     (dp),y
        sta     qy+1
@flat:  ldx     rty
        lda     tclass,x
        cmp     #2
        bne     @write
        WIN     #GRAM                   ; heights of the opening
        ldx     rff
        ldy     rbb
        lda     secf,x                  ; higher floor, lower one
        cmp     secf,y
        bcs     :+
        sta     rrul
        lda     secf,y
        jmp     :++
:       pha
        lda     secf,y
        sta     rrul
        pla
:       sta     cst
        lda     secc,x
        cmp     secc,y
        bcc     :+
        lda     secc,y
:       sta     rbb
        lda     cst
        sta     rff
        lda     rrul
        sta     rdd
@write: WIN     #CBANK
        ldx     rty                     ; does it fit before the next mark?
        lda     reclen,x
        clc
        adc     rn
        bcs     @more
        cmp     #231
        bcc     @fits
@more:  ldy     #0
        lda     #$FF
        sta     (op),y
        inc     op
        bne     :+
        inc     op+1
:       lda     reclen,x
@fits:  sta     rn
        ldy     #0
        txa
        sta     (op),y
        iny
        lda     x0+1                    ; box, cut at 0 and 255
        bpl     :+
        lda     #0
        .byte   $2C
:       lda     x0
        sta     (op),y
        iny
        lda     x1+1
        beq     :+
        lda     #$FF
        .byte   $2C
:       lda     x1
        sta     (op),y
        iny
        lda     yy0+1
        bpl     :+
        lda     #0
        .byte   $2C
:       lda     yy0
        sta     (op),y
        iny
        lda     yy1+1
        beq     :+
        lda     #$FF
        .byte   $2C
:       lda     yy1
        sta     (op),y
        iny
        lda     rshp
        beq     :+
        lda     qy
        sta     (op),y
        iny
        lda     qy+1
        sta     (op),y
        iny
        lda     qx
        sta     (op),y
        iny
        lda     qx+1
        sta     (op),y
        iny
:       lda     tclass,x
        beq     @e
        cmp     #1
        beq     @r
        lda     rff
        sta     (op),y
        iny
        lda     rbb
        sta     (op),y
        iny
@r:     lda     rdd
        sta     (op),y
        iny
@e:     tya
        clc
        adc     op
        sta     op
        bcc     :+
        inc     op+1
:       WIN     lbk
        rts
tshape: .byte   0
        .repeat 9
        .byte   0, 1, 2
        .endrepeat
tpay0:  .byte   0                       ; where what belongs to it stands
        .repeat 9
        .byte   5, 9, 9
        .endrepeat
tclass: .byte   0, 0, 0, 0, 1, 1, 1     ; 0 nothing, 1 rule, 2 heights, 3 areas and rule
        .res    9, 2
        .res    9, 3
        .res    3, 0

; ------------------------------------------------------------------ who still stands where the map put them
bodies_:
        ldy     bcy                     ; three rows of squares
        WIN     #LBANK
        lda     mrow+2,y
        sta     bend
        lda     mrow-1+0,y              ; (row 0 has none before it: the byte before is 0)
        tax
        lda     bcx
        asl
        asl
        sta     cx4
        lda     bcy
        asl
        asl
        sta     cy4
        WIN     #LIVB
        cpx     bend
        bcs     @out
@t:     lda     r_xh,x                  ; 32 units each
        sec
        sbc     cx4
        clc
        adc     #2
        cmp     #8
        bcs     @n
        lda     r_yh,x
        sec
        sbc     cy4
        clc
        adc     #2
        cmp     #8
        bcs     @n
        lda     r_flag,x                ; what only lies there is in nobody's way
        cmp     #$10
        bcc     @n
        ldy     mslot,x
        bmi     :+
        WIN     #GRAM                   ; has a place: does it still stand there?
        lda     mflag,y
        tay
        WIN     #LIVB
        tya
        bpl     @n
        bmi     @one
:       iny                             ; (GONE)
        beq     @n
@one:   jsr     one
@n:     inx
        cpx     bend
        bcc     @t
@out:   WIN     #GRAM
        rts
one:    ldy     #20                     ; half width: barrels 10
        lda     r_flag,x
        cmp     #$70
        bcc     :+
        ldy     #10
:       sty     rbb
        lda     r_xh,x
        sec
        sbc     cx4
        sta     x0+1
        lda     r_xl,x
        jsr     span
        bcs     @no
        lda     x0
        sta     x1
        lda     yy0
        sta     x1+1
        lda     r_yh,x
        sec
        sbc     cy4
        sta     x0+1
        lda     r_yl,x
        jsr     span
        bcs     @no
        stx     bn2
        WIN     #CBANK
        lda     rn
        clc
        adc     #6
        cmp     #231
        bcc     @f
        ldy     #0
        lda     #$FF
        sta     (op),y
        inc     op
        bne     :+
        inc     op+1
:       lda     #6
@f:     sta     rn
        ldy     #0
        lda     #28
        sta     (op),y
        iny
        lda     x1
        sta     (op),y
        iny
        lda     x1+1
        sta     (op),y
        iny
        lda     x0
        sta     (op),y
        iny
        lda     yy0
        sta     (op),y
        iny
        lda     bn2
        sta     (op),y
        clc
        lda     op
        adc     #6
        sta     op
        bcc     :+
        inc     op+1
:       WIN     #LIVB
        ldx     bn2
@no:    rts
; A = low byte of a place, x0+1 = high byte from the square's (-2 .. 5) -> x0 = place - half width, yy0 = place + it, cut; carry set: too far
span:   sta     x0
        lda     x0+1
        lsr     x0                      ; / 8: three bits of the high byte come down
        lsr     x0
        lsr     x0
        asl
        asl
        asl
        asl
        asl
        ora     x0
        ldy     x0+1
        bmi     @below
        clc
        adc     #32                     ; 32 .. 223
        sta     x0
        sec                             ; place - 96 < 84 + half width
        sbc     #180
        bcc     @ok
        cmp     rbb
        bcs     @no
@ok:    clc
        lda     x0
        adc     rbb
        bcc     :+
        lda     #$FF
:       sta     yy0
        lda     x0
        sec
        sbc     rbb
        bcs     :+
        lda     #0
:       sta     x0
        clc
        rts
@below: ; -64 .. -1: + 32
        clc
        adc     #32
        sta     x0                      ; signed, -32 .. 31
        bmi     @neg
        lda     x0                      ; 12 - place < half width
        clc
        adc     rbb
        cmp     #13
        bcs     @ok
@no:    sec
        rts
@neg:   clc                             ; place + half width > 12?
        adc     rbb
        bmi     @no
        cmp     #13
        bcc     @no
        sta     yy0
        lda     #0
        sta     x0
        clc
        rts
