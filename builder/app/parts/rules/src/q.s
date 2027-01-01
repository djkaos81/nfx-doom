; SPDX-License-Identifier: GPL-2.0-or-later
; q.s: questions to the map.  One program bank; the lists of the squares are made when they are needed (build.s) and stay in the bank CBANK of work memory.
; walk (the player: slides along walls, picks up, notices lines), mtry (a monster's step: yes or no), area (which area is a point in).  GPL-2.0-or-later
.macpack longbranch
.include "ram.inc"
.include "cfg.inc"
QLISTS  = 1
.include "cache.inc"
.importzp curbank
.export walk, mtry, area, ray
.segment "QCODE"
F_LIVE  = $40
F_AWAKE = $20
; s0 = a * b, a at (cp),y offset set by the caller
.macro  MUL aa, bb, res                 ; 16 bits; changes A X Y
        lda     aa
        sta     pa
        sta     pb
        sec
        sbc     bb
        bcs     :+
        eor     #$FF
        adc     #1
:       tax
        ldy     bb
        sec
        lda     (pa),y
        sbc     SQL,x
        sta     res
        lda     (pb),y
        sbc     SQH,x
        sta     res+1
.endmacro
base:   .byte   32, 64, 96, 128
.macro  LOCAL p, l                      ; whole units inside the square
        lda     p+2
        and     #3
        tax
        lda     p+1
        lsr
        lsr
        lsr
        clc
        adc     base,x
        sta     l
.endmacro
; the list of the square of nx, ny: cp, window on the lists; u, v; uq .. vl: the edges of a body of half width R there
.macro  SQUARE get
        lda     nx+2
        lsr
        lsr
        tax
        lda     ny+2
        lsr
        lsr
        tay
        jsr     get
.endmacro
.macro  PLACE
        LOCAL   nx, u
        LOCAL   ny, v
        sta     pv
.endmacro
.macro  EDGES R
        lda     u
        clc
        adc     #R
        sta     uq
        sbc     #2*R-1                  ; (carry clear: one more)
        sta     ul
        lda     v
        clc
        adc     #R
        sta     vq
        sbc     #2*R-1
        sta     vl
.endmacro
; the small tree at cp+1: sec = area
.macro  TREE
        .local  node, less, far, leaf, slant, isy, plain, over
        ldy     #1
node:   lda     (cp),y
        beq     leaf
        iny
        cmp     #2
        beq     isy
        bcs     slant
        lda     u
        cmp     (cp),y
        jmp     plain
isy:    lda     v
        cmp     (cp),y
plain:  iny
        bcs     far
less:   iny
        bne     node
far:    tya
        sec                             ; behind the skip byte
        adc     (cp),y
        tay
        bcc     node
slant:  jsr     strip
        bcs     far
        iny
        bne     node
leaf:   iny
        lda     (cp),y
        sta     asec
.endmacro
; slanted: A = 3 or 4 (4: x mirrored), y at the first of a, b, c lo, c hi.  s0 = a u' + b v - c; carry set when not negative; y then at the byte behind c
strip:  lsr
        lda     u
        bcs     :+                      ; 3: carry set, 4: carry clear
        eor     #$FF
:
strip1: sta     CA                      ; A * a - (-v) * b - c
        lda     #0
        sta     CA+1
        lda     (cp),y
        sta     CB
        lda     #0
        sta     CB+1
        iny
        lda     (cp),y
        sta     CC
        lda     #0
        sta     CC+1
        sec
        sbc     pv
        sta     CD
        lda     #0
        sbc     #0
        sta     CD+1
        iny
        sec
        lda     CR
        sbc     (cp),y
        sta     s0
        iny
        lda     CR+1
        sbc     (cp),y
        sta     s0+1
        iny
        rts

area:   SQUARE  sq_find
        PLACE
        TREE
        WIN     #GRAM
        rts

; ------------------------------------------------------------------ the list of a square
; HEAD: cp = list.  NEXT: walks over records until one's rectangle holds u, v; then jumps through `tab` with y at the first byte behind the rectangle
; record: type = kind * 3 + shape + 1, x0, x1, y0, y1 (bare), slanted: a, b, c lo, c hi, then what belongs to it: see build.s
.macro  HEAD
        ldy     #0
        lda     (cp),y
        clc
        adc     cp
        sta     cp
        bcc     :+
        inc     cp+1
:
.endmacro
.macro  LIST tabl, tabh, done
        .local  look, nextrec, more
        ldy     #0
        beq     look
nextrec:
        lda     rec
        clc
        adc     reclen,x
        tay
look:   lda     (cp),y
        beq     done
        tax
        bmi     more                    ; ($FF)
        sty     rec
        iny
        lda     uq
        cmp     (cp),y
        bcc     nextrec
        iny
        lda     ul
        cmp     (cp),y
        bcs     nextrec
        iny
        lda     vq
        cmp     (cp),y
        bcc     nextrec
        iny
        lda     vl
        cmp     (cp),y
        bcs     nextrec
        iny
        lda     tabh,x
        pha
        lda     tabl,x
        pha
        rts
more:   tya                             ; list goes on: new base
        sec
        adc     cp
        sta     cp
        bcc     :+
        inc     cp+1
:       ldy     #0
        beq     look
.endmacro

; ------------------------------------------------------------------ the player
; in: ox, oy = place, vx, vy = speed, z8.  out: nx, ny = new place, vx, vy, sec, zfl, zce, touch, trigs; carry set: could not move at all
walk:   lda     #5
        sta     tries
        .repeat 2, I
        lda     ox+I*3                  ; new place
        clc
        adc     vx+I*2
        sta     nx+I*3
        lda     ox+1+I*3
        adc     vx+1+I*2
        sta     nx+1+I*3
        lda     vx+1+I*2
        bmi     :+
        lda     #0
        beq     :++
:       lda     #$FF
:       adc     ox+2+I*3
        sta     nx+2+I*3
        .endrepeat
again:  SQUARE  sq_find
        PLACE
        EDGES   16
        TREE
        HEAD
        jsr     ground
        lda     #0
        sta     ntouch
        sta     ntrig
plist:  LIST    pl, ph, pdone
pdone:  WIN     #GRAM
        lda     nx+2
        and     #$FC
        cmp     lastsq
        bne     @new
        lda     ny+2
        and     #$FC
        cmp     lastsq+1
        beq     @old
@new:   lda     nx+2
        and     #$FC
        sta     lastsq
        lda     ny+2
        and     #$FC
        sta     lastsq+1
        inc     sview
@old:   clc
        rts
; floor and ceiling of the area under the centre
ground: WIN     #GRAM
        ldx     asec
        lda     secf,x
        sta     zfl
        sta     zlo
        lda     secc,x
        sta     zce
        WIN     #CBANK
        rts
pl:     .lobytes nothing, pwall-1, pwalls-1, pwalls-1, pwall-1, pwalls-1, pwalls-1, popen-1, popens-1, popens-1, pwall-1, pwalls-1, pwalls-1, popen-1, popens-1, popens-1
        .lobytes pdyn-1, pdyns-1, pdyns-1, pwall-1, pwalls-1, pwalls-1, pdyn-1, pdyns-1, pdyns-1, pwall-1, pwall-1, pwall-1, pthing-1
ph:     .hibytes nothing, pwall-1, pwalls-1, pwalls-1, pwall-1, pwalls-1, pwalls-1, popen-1, popens-1, popens-1, pwall-1, pwalls-1, pwalls-1, popen-1, popens-1, popens-1
        .hibytes pdyn-1, pdyns-1, pdyns-1, pwall-1, pwalls-1, pwalls-1, pdyn-1, pdyns-1, pdyns-1, pwall-1, pwall-1, pwall-1, pthing-1
nothing = 0
pnext:  ldy     rec                     ; the type again, then on (`nextrec` of LIST)
        lda     (cp),y
        tax
        jmp     plist+4
; a line with a rule that is set off by walking over it: noticed when the centre changes sides between its ends.  y stays at the two areas
trigger:sty     t5
        iny
        iny
        lda     (cp),y
        beq     @out
        sta     t2
        tax
        WIN     #GRAM
        lda     rtrig,x
        tay
        WIN     #CBANK
        tya
        and     #2
        beq     @out
        ldx     ntrig
        cpx     #2
        bcs     @out
        jsr     oldloc
        ldy     rec
        lda     (cp),y
        tax
        lda     tshape,x
        bne     @slant
        iny
        lda     (cp),y
        iny
        cmp     (cp),y
        bne     @level
        iny                             ; upright: between the ends?
        lda     v
        cmp     (cp),y
        bcc     @out
        iny
        cmp     (cp),y
        bcs     @out
        ldy     rec
        iny
        lda     u
        ldx     ou
        jmp     @two
@level: ldy     rec
        iny
        lda     u
        cmp     (cp),y
        bcc     @out
        iny
        cmp     (cp),y
        bcs     @out
        iny
        lda     v
        ldx     ov
@two:   cmp     (cp),y
        lda     #0
        rol
        sta     t0
        txa
        cmp     (cp),y
        lda     #0
        rol
@cmp:   cmp     t0
        beq     @out
        ldx     ntrig
        lda     t2
        sta     trigs,x
        inc     ntrig
@out:   ldy     t5
        rts
@slant: iny
        lda     u
        cmp     (cp),y
        bcc     @out
        iny
        cmp     (cp),y
        bcs     @out
        iny
        lda     v
        sta     pv
        cmp     (cp),y
        bcc     @out
        iny
        cmp     (cp),y
        bcs     @out
        iny
        sty     t3
        lda     kindm,x
        sta     t4
        eor     u
        jsr     strip1
        lda     #0
        rol
        sta     t0
        lda     ov
        sta     pv
        lda     ou
        eor     t4
        ldy     t3
        jsr     strip1
        lda     #0
        rol
        jmp     @cmp
pthing: lda     (cp),y
        tax
        jsr     there
        jpl     pnext                   ; dead or gone
        jmp     pwall
there:  WIN     #LIVB                   ; N set: number X of the map still stands where that put it
        ldy     mslot,x
        cpy     #GONE
        beq     @no
        cpy     #0
        bmi     @r                      ; asleep, far away
        WIN     #GRAM
        ldx     mflag,y
        WIN     #CBANK
        txa
        rts
@no:    ldy     #0
@r:     WIN     #CBANK
        tya
        rts
pdyn:   jsr     trigger
        jsr     dynheights
        jmp     :+
popen:  jsr     openheights
:       jcc     pnext
; an upright shape is in the way: back over the side from which the body came
pwall:  jsr     sides
        lda     t4
        jmi     pnext                   ; it was inside already: let it go
pushbox:
        lsr                             ; 0 low x, 1 high x, 2 low y, 3 high y
        bne     @y
        bcs     @hx
        lda     nx+1                    ; x = side - 1/2048
        and     #$F8
        sta     nx+1
        lda     t5                      ; how deep, whole units
        jsr     times8
        clc                             ; one step more: just outside
        lda     nx+1
        sbc     t0
        sta     nx+1
        lda     nx+2
        sbc     t1
        sta     nx+2
        lda     #$FF
        sta     nx
        bne     @xdone
@hx:    lda     nx+1
        and     #$F8
        sta     nx+1
        lda     t5
        jsr     times8
        clc
        lda     nx+1
        adc     t0
        sta     nx+1
        lda     nx+2
        adc     t1
        sta     nx+2
        lda     #0
        sta     nx
@xdone: lda     #0
        sta     vx
        sta     vx+1
        jmp     pushed
@y:     bcs     @hy
        lda     ny+1
        and     #$F8
        sta     ny+1
        lda     t5
        jsr     times8
        clc                             ; one step more: just outside
        lda     ny+1
        sbc     t0
        sta     ny+1
        lda     ny+2
        sbc     t1
        sta     ny+2
        lda     #$FF
        sta     ny
        bne     @ydone
@hy:    lda     ny+1
        and     #$F8
        sta     ny+1
        lda     t5
        jsr     times8
        clc
        lda     ny+1
        adc     t0
        sta     ny+1
        lda     ny+2
        adc     t1
        sta     ny+2
        lda     #0
        sta     ny
@ydone: lda     #0
        sta     vy
        sta     vy+1
pushed: dec     tries
        beq     stuck
        jmp     again
stuck:  .repeat 6, I
        lda     ox+I
        sta     nx+I
        .endrepeat
        WIN     #GRAM
        lda     #0
        sta     vx
        sta     vx+1
        sta     vy
        sta     vy+1
        sta     ntouch
        sta     ntrig
        sec
        rts
oldloc: ; where the body was, in the units of this square: ou, ov.  uses t0, t1
        lda     ox+1
        sta     t0
        lda     ox+2
        lsr
        ror     t0
        lsr
        ror     t0
        lsr
        ror     t0
        lda     nx+1
        sta     t1
        lda     nx+2
        lsr
        ror     t1
        lsr
        ror     t1
        lsr
        ror     t1
        lda     u
        clc
        adc     t0
        sec
        sbc     t1
        sta     ou
        lda     oy+1
        sta     t0
        lda     oy+2
        lsr
        ror     t0
        lsr
        ror     t0
        lsr
        ror     t0
        lda     ny+1
        sta     t1
        lda     ny+2
        lsr
        ror     t1
        lsr
        ror     t1
        lsr
        ror     t1
        lda     v
        clc
        adc     t0
        sec
        sbc     t1
        sta     ov
        rts
times8: ldx     #0                      ; t1 t0 = A * 8
        stx     t1
        asl
        rol     t1
        asl
        rol     t1
        asl
        rol     t1
        sta     t0
        rts
; which side did the body come over?  t4 = side ($FF none), t5 = how far back, whole units; the least deep of them
sides:  lda     t1                      ; (t1 belongs to the caller)
        pha
        jsr     oldloc
        pla
        sta     t1
        lda     #$FF
        sta     t4
        sta     t5
        clc                             ; edges of the body then
        lda     ou
        adc     #16
        sta     ouq
        sbc     #31
        sta     oul
        clc
        lda     ov
        adc     #16
        sta     ovq
        sbc     #31
        sta     ovl
        ldy     rec
        iny
        lda     ouq
        cmp     (cp),y                  ; was left of it
        bcs     :+
        lda     uq
        sbc     (cp),y                  ; carry is clear: one less
        clc
        adc     #1
        sta     t5                      ; uq - x0
        lda     #0
        sta     t4
:       iny
        lda     oul
        cmp     (cp),y
        bcc     :+
        lda     (cp),y
        sbc     ul                      ; x1 - ul
        cmp     t5
        bcs     :+
        sta     t5
        lda     #1
        sta     t4
:       iny
        lda     ovq
        cmp     (cp),y
        bcs     :+
        lda     vq
        sbc     (cp),y
        clc
        adc     #1
        cmp     t5
        bcs     :+
        sta     t5
        lda     #2
        sta     t4
:       iny
        lda     ovl
        cmp     (cp),y
        bcc     :+
        lda     (cp),y
        sbc     vl
        cmp     t5
        bcs     :+
        sta     t5
        lda     #3
        sta     t4
:       rts
; opening: y at floor, ceiling.  Carry set: the body cannot pass; else its floor and ceiling are taken over
openheights:
        lda     (cp),y
        sta     t0
        iny
        lda     (cp),y
        sta     t1
fits:   lda     t1                      ; room between them?
        sec
        sbc     t0
        bcc     @no
        cmp     tall
        bcc     @no
        lda     t1                      ; room above the feet?
        sec
        sbc     z8
        bcc     @no
        cmp     tall
        bcc     @no
        lda     t0                      ; a step it can climb?
        sec
        sbc     z8
        bcc     :+
        cmp     step
        bcs     @no
:       lda     t0
        cmp     zfl
        bcc     :+
        sta     zfl
:       lda     t1
        cmp     zce
        bcs     :+
        sta     zce
:       clc
        rts
@no:    sec
        rts
dynheights:
        jsr     dynpair
        jmp     fits
; moving opening: y at two areas and the number of the line's rule.  t0 higher floor, t1 lower ceiling, t2 lower floor
dynpair:
        lda     (cp),y
        tax
        iny
        lda     (cp),y
        sty     t2
        tay
        WIN     #GRAM
        lda     secf,x
        cmp     secf,y
        bcs     :+
        sta     s0                      ; (the lower one)
        lda     secf,y
        bcc     :++
:       pha
        lda     secf,y
        sta     s0
        pla
:       sta     t0
        lda     secc,x
        cmp     secc,y
        bcc     :+
        lda     secc,y
:       sta     t1
        WIN     #CBANK
        ldy     t2
        lda     s0
        sta     t2
        rts
; slanted shapes: y at a, b, c
pwalls: jsr     inside
        bcs     tonext
        jmp     pslant
popens: jsr     inside
        bcs     tonext
        jsr     openheights
        bcs     pslant
tonext: jmp     pnext
pdyns:  lda     rec                     ; (what belongs to it stands behind c)
        clc
        adc     #9
        tay
        jsr     trigger
        jsr     inside
        bcs     tonext
        jsr     dynheights
        bcc     tonext
pslant: ; how deep to either side of the strip?  s0 = depth from the low side, s1 = from the high side
        ldy     rec
        lda     (cp),y
        tax
        iny
        iny
        iny
        iny
        iny
        lda     (cp),y
        sta     t1                      ; a
        iny
        lda     (cp),y
        sta     t2                      ; b
        lda     kindm,x
        sta     t3                      ; $FF: x mirrored
        ; the parts of the place below one unit: (a fu +- b fv) / 8
        lda     nx+1
        and     #7
        sta     t0
        MUL     t1, t0, pp
        lda     ny+1
        and     #7
        sta     t0
        MUL     t2, t0, pq
        lda     t3
        bmi     @mi
        clc
        lda     pq
        adc     pp
        sta     pq
        lda     pq+1
        adc     pp+1
        jmp     @sh
@mi:    sec
        lda     pq
        sbc     pp
        sta     pq
        lda     pq+1
        sbc     pp+1
@sh:    cmp     #$80
        ror
        ror     pq
        cmp     #$80
        ror
        ror     pq
        cmp     #$80
        ror
        ror     pq
        sta     pq+1
        clc                             ; depth from the low side
        lda     s0
        adc     pq
        sta     s0
        lda     s0+1
        adc     pq+1
        sta     s0+1
        jmi     tonex2
        sec                             ; what is left to the high side
        lda     s1
        sbc     pq
        sta     s1
        lda     s1+1
        sbc     pq+1
        sta     s1+1
        bmi     tonex2
        lda     s0+1                    ; nearer side; t0 = 0 low side, $FF high side
        cmp     s1+1
        bne     :+
        lda     s0
        cmp     s1
:       lda     #0
        bcc     :+
        lda     s1
        sta     s0
        lda     s1+1
        sta     s0+1
        lda     #$FF
:       sta     dir
        lda     s0+1                    ; whole units, roughly: hi * 1.4
        lsr
        lsr
        sta     t0
        lsr
        clc
        adc     t0
        adc     s0+1
        sta     depth
        jsr     sides                   ; came it over the end of the wall?
        lda     t4
        bmi     @strip
        lda     t5
        cmp     depth
        bcs     @strip
        lda     t4
        jmp     pushbox
@strip: lda     s0                      ; a little more than needed
        clc
        adc     #24
        sta     s0
        bcc     :+
        inc     s0+1
:       ; move by n * depth, n = (a, b) / 181: a * depth / 16 in 1/2048 unit
        lda     t1
        jsr     tim                     ; t4 t5 pq = a * depth / 16
        lda     t3
        eor     dir                     ; low side: against n; mirrored turns x
        bmi     @xp
        jsr     subx
        jmp     @yy
@xp:    jsr     addx
@yy:    lda     t2
        jsr     tim
        lda     dir
        bmi     @yp
        ldx     #3
        jsr     sub3
        jmp     pushed
@yp:    ldx     #3
        jsr     add3
        jmp     pushed
tonex2: jmp     pnext
kindm:  .byte   0                       ; $FF: x mirrored
        .repeat 10
        .byte   0, 0, $FF
        .endrepeat
; s0 * A / 16 -> t4, t5, pq (24 bits).  keeps t1, t2, t3
tim:    sta     t0
        MUL     t0, s0, pp
        MUL     t0, s0+1, t4            ; t4, t5
        clc
        lda     pp+1
        adc     t4
        sta     pp+1
        lda     t5
        adc     #0
        ldx     #4
:       lsr
        ror     pp+1
        ror     pp
        dex
        bne     :-
        sta     pq
        lda     pp
        sta     t4
        lda     pp+1
        sta     t5
        rts
addx:   ldx     #0
add3:   clc
        lda     nx,x
        adc     t4
        sta     nx,x
        lda     nx+1,x
        adc     t5
        sta     nx+1,x
        lda     nx+2,x
        adc     pq
        sta     nx+2,x
        txa
        beq     :+
        ldx     #2
:       clc
        lda     vx,x
        adc     t4
        sta     vx,x
        lda     vx+1,x
        adc     t5
        sta     vx+1,x
        rts
subx:   ldx     #0
sub3:   sec
        lda     nx,x
        sbc     t4
        sta     nx,x
        lda     nx+1,x
        sbc     t5
        sta     nx+1,x
        lda     nx+2,x
        sbc     pq
        sta     nx+2,x
        txa
        beq     :+
        ldx     #2
:       sec
        lda     vx,x
        sbc     t4
        sta     vx,x
        lda     vx+1,x
        sbc     t5
        sta     vx+1,x
        rts
; does the body touch the line itself?  carry clear: yes, s0 = depth from the low side, s1 = from the high side, y behind c
inside: ldy     rec
        lda     (cp),y
        tax
        lda     vl
        sta     pv
        tya
        clc
        adc     #5
        tay
        lda     tshape,x
        lsr
        bcc     @up
        lda     ul                      ; its near corner below the line?
        jsr     strip1
        bcs     @out
        jsr     @far
        lda     uq
        jmp     :+
@up:    lda     uq
        eor     #$FF
        jsr     strip1
        bcs     @out
        jsr     @far
        lda     ul
        eor     #$FF
:       jsr     strip1
        bcc     @no
        clc
        rts
@far:   sec                             ; and the far one above it?
        lda     #0
        sbc     s0
        sta     s1
        lda     #0
        sbc     s0+1
        sta     s1+1
        dey
        dey
        dey
        dey
        lda     vq
        sta     pv
        rts
@no:    sec
@out:   rts

; ------------------------------------------------------------------ a monster's step
; in: nx+1..2, ny+1..2, z8, step, tall.  out: carry clear = free, zfl, zce, sec; carry set = blocked, hit = number of the rule of a moving line in the way (0 none)
mtry:   lda     #0
        sta     unk
        sta     hitl
        SQUARE  sq_opt
        bcc     :+
        rts                             ; (unk set: nobody knows yet)
:       PLACE
        EDGES   20
        TREE
        HEAD
        jsr     ground
mlist:  LIST    ml, mh, mdone
mdone:  lda     zfl                     ; the place itself: room and step
        sta     t0
        lda     zce
        sta     t1
        jsr     fits
        bcs     mno
        lda     zfl                     ; not over an edge
        sec
        sbc     zlo
        cmp     step
        bcs     mno
        WIN     #GRAM
        clc
        rts
mno:    WIN     #GRAM
        sec
        rts
ml:     .lobytes nothing, mno-1, mwalls-1, mwalls-1, mno-1, mwalls-1, mwalls-1, mopen-1, mopens-1, mopens-1, mno-1, mwalls-1, mwalls-1, mno-1, mwalls-1, mwalls-1
        .lobytes mdyn-1, mdyns-1, mdyns-1, mno-1, mwalls-1, mwalls-1, mno-1, mwalls-1, mwalls-1, mno-1, mno-1, mno-1, mthing-1
mh:     .hibytes nothing, mno-1, mwalls-1, mwalls-1, mno-1, mwalls-1, mwalls-1, mopen-1, mopens-1, mopens-1, mno-1, mwalls-1, mwalls-1, mno-1, mwalls-1, mwalls-1
        .hibytes mdyn-1, mdyns-1, mdyns-1, mno-1, mwalls-1, mwalls-1, mno-1, mwalls-1, mwalls-1, mno-1, mno-1, mno-1, mthing-1
mnext:  ldy     rec
        lda     (cp),y
        tax
        jmp     mlist+4
mthing: lda     (cp),y
        tax
        jsr     there
        bpl     mnext
        jmp     mno
mwalls: jsr     inside
        bcs     mnext
        jmp     mno
mopens: jsr     inside
        bcs     mnext
mopen:  jsr     openheights
        jcs     mno
        iny
        lda     (cp),y
        cmp     zlo
        bcs     mnext
        sta     zlo
        bcc     mnext
mdyns:  jsr     inside
        bcs     mnext
mdyn:   jsr     dynheights
        bcs     @no
        lda     t2
        cmp     zlo
        bcs     mnext
        sta     zlo
        bcc     mnext
@no:    iny
        lda     (cp),y
        sta     hitl
        jmp     mno
.include "ray.s"
.include "build.s"
.include "near.s"
.import fetch : absolute
.include "crowd.s"
.include "lev.s"
.include "eye.s"
.include "pick.s"
.include "many.s"
.include "board.s"
