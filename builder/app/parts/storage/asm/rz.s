; rz.s : unpacks "rz" streams (pack/rz.c) from program memory into cartridge work memory.   SPDX-License-Identifier: GPL-2.0-or-later
; The program is copied to console RAM first (rz_install, or any copy of RZLOAD to RZRUN), so it takes nothing from the fixed bank and the caller may stand in any switched bank.
; It changes its own operands and must therefore run from RAM.  It is needed only while something is loaded.
;
; A stream may lie across banks.  The room for packed data ("ribbon") is a chain of pieces, each reaching to the end of its bank; the first three bytes of a piece name the next one: address (low, high), bank.
; Interrupts may change both windows if they put cb and cr back, as the Doom kernel does: cb and cr are always written before the registers.
;
; Before the call:  rz_src  address of the stream ($8000 to $BFFF)     rz_bank  its program bank
;                   rz_next address, bank of the piece after the one it begins in (from the directory; anything if the stream ends in this piece)
;                   rz_dst  target ($6000 to $7FFF)                     rz_ram   value for $5F3A: $A0 + bank of work memory
; jsr rz_unpack.    After it: both windows as before.  A, X, Y changed; rz_dst holds the first byte after the data; rz_src, rz_bank, rz_next point behind the stream, ready for the next one.
.include "rzcfg.inc"            ; cb, cr: copies of the bank registers in the zero page; R_BANK, R_RAM
.exportzp rz_src, rz_bank, rz_next, rz_dst, rz_ram
.export rz_unpack, rz_install, rz_show, rz_end
.import __RZ_LOAD__, __RZ_RUN__, __RZ_SIZE__

.segment "RZZP": zeropage       ; 15 bytes, free again after the call
rz_src:  .res 2
rz_bank: .res 1
rz_next: .res 3
rz_dst:  .res 2
rz_ram:  .res 1
bits:    .res 1                 ; bits still to come, a 1 marks the end
cl:      .res 1                 ; bytes to go, whole pages after them
ch:      .res 1
dm:      .res 1                 ; page of the target, less 1
xs:      .res 1
tmp:     .res 1

.segment "RZCOPY"               ; may stand in the caller's switched bank
rz_install:                     ; first of all, and again after anything else has used the page
        ldx     #0
:       lda     __RZ_LOAD__,x
        sta     __RZ_RUN__,x
        lda     __RZ_LOAD__ + 128,x      ; it is up to 384 bytes long
        sta     __RZ_RUN__ + 128,x
        inx
        bne     :-
        rts
.assert __RZ_SIZE__ <= 384, lderror, "the unpacker is longer than its room"

rz_unpack:
        lda     cr
        pha
        lda     rz_ram
        sta     cr
        sta     R_RAM
        lda     rz_src+1
        sta     s1+2
        sta     s2+2
        sta     s3+2
        ldy     rz_dst+1
        sty     d1+2
        sty     d2+2
        dey                             ; distance 1
        sty     dm
        sty     c1+2
        lda     #$FF
        sta     c1+1
        lda     #$80
        sta     bits
        asl     a
        sta     ch
        ldx     rz_src
        ldy     rz_dst
        jsr     rz_go
        stx     rz_src
        lda     s2+2
        sta     rz_src+1
        sty     rz_dst
        lda     d1+2
        sta     rz_dst+1
        pla
        sta     cr
        sta     R_RAM
        rts

; a bank of work memory on into picture memory, only with the screen off: Y pages from $6000 of bank rz_ram, to $2006 = X * 256 of the 8 KB block A ($80 + number).  11.6 cycles a byte.
; An interrupt must leave $2006 and $2007 alone.  Afterwards picture memory is closed for writing.  Needs R_CHRW, and rz_dst, cl as scratch
rz_show:sta     R_CHRW
        sty     cl
        stx     $2006
        lda     cr
        pha
        lda     rz_ram
        sta     cr
        sta     R_RAM
        ldy     #0
        sty     $2006
        sty     rz_dst
        lda     #$60
        sta     rz_dst+1
@l:     .repeat 8
        lda     (rz_dst),y
        sta     $2007
        iny
        .endrepeat
        bne     @l
        inc     rz_dst+1
        dec     cl
        bne     @l
        sty     R_CHRW
        pla
        sta     cr
        sta     R_RAM
        rts

.macro GETBIT                      ; next bit into C, A stays
        .local  ok
        asl     bits
        bne     ok
        jsr     refill
ok:
.endmacro

.segment "RZ"
rz_go:  lda     cb
        pha
        lda     rz_bank
        sta     cb
        sta     R_BANK
        jmp     run
p1:     jsr     page
        jmp     d1
q1:     jsr     dpage
        jmp     r1
q2:     jsr     dpage
        jmp     r2
m1:     dec     ch
        jmp     s1
m2:     dec     ch
        jmp     c1
run:    GETBIT                             ; a run of bytes
        lda     #1
        bcs     :+
        jsr     gamma
:       sta     cl
s1:     lda     $8000,x
        inx
        beq     p1
d1:     sta     $6000,y
        iny
        beq     q1
r1:     dec     cl
        bne     s1
        lda     ch
        bne     m1
        GETBIT
        bcs     new
        GETBIT                             ; once more from the last distance
        lda     #1
        bcs     copy
        jsr     gamma
copy:   stx     xs
        tax
c1:     lda     $6000,y                 ; always the target less the last distance
d2:     sta     $6000,y
        iny
        beq     q2
r2:     dex
        bne     c1
        lda     ch
        bne     m2
        ldx     xs
        GETBIT
        bcc     run
new:    GETBIT
        bcc     far
        jsr     byte                    ; distance 1 to 128
        lsr     a                       ; C: first control bit of the length
        ora     #$80
        sta     c1+1
        lda     dm
        sta     c1+2
len:    lda     #1
        bcs     :+
        jsr     gamma
        cmp     #0                      ; 256 and its multiples: one more page
        bne     :+
        inc     ch
:       clc                             ; one more than the number
        adc     #1
        jmp     copy                    ; 255 becomes 0, that is 256
far:    lda     #1
        jsr     gamma
        cmp     #0
        beq     done                    ; 256
        lsr     a                       ; distance 128 A - s
        sta     tmp
        lda     #0
        ror     a
        sta     c1+1
        asl     a
        lda     tmp
        adc     #0
        eor     #$FF
        clc
        adc     dm
        clc
        adc     #2
        sta     c1+2
        jsr     byte
        lsr     a
        ora     c1+1
        sta     c1+1
        jmp     len

dpage:  inc     d1+2
        inc     d2+2
        inc     c1+2
        inc     dm
        rts

done:   lda     cb                      ; may be another one by now
        sta     rz_bank
        pla
        sta     cb
        sta     R_BANK
        rts

; the rest of a number after its first control bit was 0.  A = 1 -> A low byte; ch: whole pages after the first A bytes (0 counts as 256)
gamma:  GETBIT
        rol     a
        bcs     g2
        GETBIT
        bcc     gamma
        rts
g1:     GETBIT
        rol     a
g2:     rol     ch
        GETBIT
        bcc     g1
        cmp     #0
        bne     :+
        dec     ch
:       rts

refill: sta     tmp                     ; eight more bits, the first one in C; A stays
s3:     lda     $8000,x
        inx
        bne     :+
        jsr     page
:       sec
        rol     a
        sta     bits
        lda     tmp
        rts

byte:
s2:     lda     $8000,x
        inx
        beq     page
        rts

page:   pha                             ; the source goes on in the next page, or in the next piece
        inc     s1+2
        inc     s2+2
        inc     s3+2
        lda     s2+2
        cmp     #$C0
        bne     :+
        lda     rz_next+2
        sta     cb
        sta     R_BANK
        ldx     rz_next
        lda     rz_next+1
        sta     s1+2
        sta     s2+2
        sta     s3+2
        jsr     byte
        sta     rz_next
        jsr     byte
        sta     rz_next+1
        jsr     byte
        sta     rz_next+2
:       pla
        rts
rz_end:
