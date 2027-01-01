; SPDX-License-Identifier: GPL-2.0-or-later
; n8save.s: saved games for the six chips (ca65).  Include it after setting:
;   SV_ID      = "NAME"   four letters, the mark of your game (.define SV_ID "NAME")
;   SV_LEN     = bytes of one saved game, 1 and up            SV_SLOTS = number of saved games
;   SV_VER     = version of your data, 0 to 255               SV_SHADOW = address of your copy of $5F3A (zero page or console RAM)
;   SV_ROOM    = bytes kept free for one saved game, SV_LEN or more; unset = SV_LEN.  It fixes where the saves lie: NEVER change it after the release,
;                nor SV_ID.  A later version of the game may use more of it (larger SV_LEN, higher SV_VER) and more slots.
;   Segments: SV_CODE, SV_ZP, SV_BSS are names of segments; unset = CODE, ZEROPAGE, BSS.   The code may lie in a switched program bank.
; Needs in the header of the ROM: battery bit (byte 6, bit 1), byte 10 = $79 (8 KB saved, 32 KB work).
; Memory: every saved game lies twice in bank 0; both copies together: SV_SLOTS x 2 x (SV_ROOM + 12) <= 8192.  A save always goes over the older copy, its mark is
; removed first and set last, so an interruption at any moment leaves the newer copy.  Every write is read back and compared by checksum.
;
; Interrupts: an interrupt that uses $6000 (music: bank 1) must write its bank to $5F3A and at the end  LDA SV_SHADOW, STA $5F3A.  Then it may stay on during all calls.
;
;   sv_init                      once at the start: closes the window
;   sv_load   X = slot           sv_p = address, sv_b = where it lies (0 console RAM, $A1-$A7 work bank).  C = 0: loaded, A = version of the data, sv_n = its length; the rest up to SV_LEN is 0
;                                C = 1: nothing, A = 1 never saved, A = 2 damaged (a save of this game was there, but both copies are bad),
;                A = 3 longer than SV_LEN: made by a later version of the game.  sv_store would replace it: ask the player first
;   sv_store  X = slot           sv_p, sv_b as above.  C = 0: saved and read back; C = 1: could not be saved
;   sv_find   X = slot           as sv_load, without loading (for a menu)
;   sv_erase  X = slot           forgets the saved game
; All: the window is closed afterwards (shadow 0; open your own bank again), A, X, Y change.

.ifndef SV_SLOTS
  SV_SLOTS = 1
.endif
.ifndef SV_ROOM
  SV_ROOM = SV_LEN
.endif
.assert SV_ROOM >= SV_LEN, error, "SV_ROOM is smaller than SV_LEN"
SV_REG    = $5F3A
SV_READ   = $A0
SV_WRITE  = $A8
SV_MARK   = $A5
SV_HEAD   = 10                  ; mark, 4 letters, version, counter, slot, length (2); then the data, then the checksum (2)
SV_SIZE   = SV_HEAD + SV_ROOM + 2
.assert SV_SLOTS * 2 * SV_SIZE <= $2000, error, "the saved games are larger than 8 KB"

.ifndef SV_SEGS
  .define SV_CODE "CODE"
  .define SV_ZP "ZEROPAGE"
  .define SV_BSS "BSS"
.endif

.ifdef SV_FIXED                 ; (Doom: borrowed places, nothing of it has to last from one call to the next)
sv_p    = SV_FIXED              ; the program's data
sv_d    = sv_p + 2              ; place in bank 0
sv_n    = sv_p + 4              ; bytes left
sv_c    = sv_p + 6              ; checksum
sv_b    = SV_FIXED2             ; value of $5F3A for the program's data
sv_slot = sv_b + 1
sv_best = sv_b + 2              ; number of the good copy, $FF = none
sv_seq  = sv_b + 3
sv_stat = sv_b + 4
sv_rec  = sv_b + 5
sv_ver  = sv_b + 6
.else
.segment SV_ZP : zeropage
sv_p:    .res 2                 ; the program's data
sv_d:    .res 2                 ; place in bank 0
sv_n:    .res 2                 ; bytes left
sv_c:    .res 2                 ; checksum
.segment SV_BSS
sv_b:    .res 1                 ; value of $5F3A for the program's data
sv_slot: .res 1
sv_best: .res 1                 ; number of the good copy, $FF = none
sv_seq:  .res 1
sv_stat: .res 1
sv_rec:  .res 1
sv_ver:  .res 1

.endif
.segment SV_CODE
.macro SV_WIN                   ; the copy first: an interrupt in between restores the new value
        sta SV_SHADOW
        sta SV_REG
.endmacro

sv_init:
sv_close:
        lda #0
        SV_WIN
        rts

sv_letters: .byte SV_ID
.assert * - sv_letters = 4, error, "SV_ID must have four letters"
sv_lo:  .repeat SV_SLOTS * 2, I
        .byte <($6000 + I * SV_SIZE)
        .endrepeat
sv_hi:  .repeat SV_SLOTS * 2, I
        .byte >($6000 + I * SV_SIZE)
        .endrepeat

; checksum of A (CRC-16, polynomial $1021, begins with $FFFF); A and Y stay, X changes
sv_crc: pha
        eor sv_c+1
        sta sv_c+1
        lsr
        lsr
        lsr
        lsr
        eor sv_c+1
        tax                     ; x = t ^ (t >> 4), t = byte ^ high
        asl
        asl
        asl
        asl
        eor sv_c
        sta sv_c+1              ; high = low ^ (x << 4) ^ (x >> 3)
        txa
        lsr
        lsr
        lsr
        eor sv_c+1
        sta sv_c+1
        txa
        asl
        asl
        asl
        asl
        asl
        sta sv_c                ; low = x ^ (x << 5)
        txa
        eor sv_c
        sta sv_c
        pla
        rts

sv_next:                        ; sv_d + 1, sv_n - 1; Z = 1 when done
        inc sv_d
        bne :+
        inc sv_d+1
:
sv_less:
        lda sv_n
        bne :+
        dec sv_n+1
:       dec sv_n
        lda sv_n
        ora sv_n+1
        rts
sv_nextp:
        inc sv_p
        bne :+
        inc sv_p+1
:       rts

sv_place:                       ; X = copy: its address, a new checksum, Y = 0
        stx sv_rec
        lda sv_lo,x
        sta sv_d
        lda sv_hi,x
        sta sv_d+1
        lda #$FF
        sta sv_c
        sta sv_c+1
        ldy #0
        rts

; X = copy: C = 0 good (sv_ver, A = its counter), C = 1 not (sv_stat = 2 if it has the mark and the letters of this game, 3 if it is too long)
sv_check:
        jsr sv_place
        lda #SV_READ
        SV_WIN
        lda (sv_d),y
        cmp #SV_MARK
        bne @no
:       iny
        lda (sv_d),y
        cmp sv_letters-1,y
        bne @no
        jsr sv_crc
        cpy #4
        bne :-
        lda #2                  ; something of this game is here
        jsr @state
        iny
        lda (sv_d),y
        sta sv_ver
        jsr sv_crc
        iny
        lda (sv_d),y
        pha                     ; counter
        jsr sv_crc
        iny
        lda (sv_d),y
        cmp sv_slot
        bne @nop
        jsr sv_crc
        iny
        lda (sv_d),y
        sta sv_n
        jsr sv_crc
        iny
        lda (sv_d),y
        sta sv_n+1
        jsr sv_crc
        lda #<SV_LEN            ; a length over SV_LEN is not ours
        cmp sv_n
        lda #>SV_LEN
        sbc sv_n+1
        bcc @long
        lda sv_n
        ora sv_n+1
        beq @nop
        jsr sv_data
        ldy #0
:       lda (sv_d),y
        jsr sv_crc
        jsr sv_next
        bne :-
        lda (sv_d),y
        cmp sv_c
        bne @nop
        iny
        lda (sv_d),y
        cmp sv_c+1
        bne @nop
        pla
        clc
        rts
@long:  lda #3
        jsr @state
@nop:   pla
@no:    sec
        rts
@state: cmp sv_stat             ; the higher one stays
        bcc :+
        sta sv_stat
:       rts
sv_data:                        ; sv_d from the head to the data
        lda sv_d
        clc
        adc #SV_HEAD
        sta sv_d
        bcc :+
        inc sv_d+1
:       rts

; X = slot: sv_best = the newer good copy or $FF, sv_seq = its counter
sv_look:
        stx sv_slot
        lda #1
        sta sv_stat
        lda #$FF
        sta sv_best
        txa
        asl
        tax
        jsr sv_check
        bcs :+
        sta sv_seq
        lda sv_rec
        sta sv_best
:       lda sv_slot
        sec
        rol
        tax
        jsr sv_check
        bcs @end
        ldy sv_best
        bmi @take
        tay
        sec
        sbc sv_seq
        beq @end
        bmi @end                ; the first copy is newer (the counter runs round)
        tya
@take:  sta sv_seq
        lda sv_rec
        sta sv_best
@end:   rts

.ifndef SV_SMALL                ; (Doom needs neither sv_find nor sv_erase)
sv_find:
        jsr sv_look
        jsr sv_answer
        php
        pha
        jsr sv_close
        pla
        plp
        rts
.endif
sv_answer:                      ; C and A as sv_load, sv_n = length; the good copy is addressed
        ldx sv_best
        bmi @none
        jsr sv_place
        ldy #5
        lda (sv_d),y
        sta sv_ver
        ldy #8
        lda (sv_d),y
        sta sv_n
        iny
        lda (sv_d),y
        sta sv_n+1
        lda sv_ver
        clc
        rts
@none:  lda sv_stat
        sec
        rts

sv_load:
        jsr sv_look
        jsr sv_answer
        bcc :+
        pha
        jsr sv_close
        pla
        sec
        rts
:       lda sv_n                ; the length for the caller
        pha
        lda sv_n+1
        pha
        lda #<SV_LEN            ; sv_c = bytes to fill with 0
        sec
        sbc sv_n
        sta sv_c
        lda #>SV_LEN
        sbc sv_n+1
        sta sv_c+1
        jsr sv_data
@byte:  ldy #0
        lda #SV_READ
        SV_WIN
        lda (sv_d),y
        tax
        lda sv_b
        SV_WIN
        txa
        sta (sv_p),y
        jsr sv_nextp
        jsr sv_next
        bne @byte
@fill:  lda sv_c
        ora sv_c+1
        beq @end
        lda #0
        tay
        sta (sv_p),y
        jsr sv_nextp
        lda sv_c
        bne :+
        dec sv_c+1
:       dec sv_c
        jmp @fill
@end:   jsr sv_close
        pla
        sta sv_n+1
        pla
        sta sv_n
        lda sv_ver
        clc
        rts

sv_store:
        jsr sv_look
        lda sv_best             ; the other copy; none is good: the first
        bmi @first
        inc sv_seq
        eor #1
        tax
        bpl @go                 ; always
@first: lda #0
        sta sv_seq
        lda sv_slot
        asl
        tax
@go:    jsr sv_place
        lda #SV_WRITE
        SV_WIN
        tya                     ; 0: this copy no longer counts
        sta (sv_d),y
:       lda sv_letters,y
        iny
        sta (sv_d),y
        jsr sv_crc
        cpy #4
        bne :-
        lda #SV_VER
        jsr @head
        lda sv_seq
        jsr @head
        lda sv_slot
        jsr @head
        lda #<SV_LEN
        sta sv_n
        jsr @head
        lda #>SV_LEN
        sta sv_n+1
        jsr @head
        jsr sv_data
@byte:  ldy #0
        lda sv_b
        SV_WIN
        lda (sv_p),y
        tax
        lda #SV_WRITE
        SV_WIN
        txa
        sta (sv_d),y
        jsr sv_crc
        jsr sv_nextp
        jsr sv_next
        bne @byte
        lda sv_c
        sta (sv_d),y
        iny
        lda sv_c+1
        sta (sv_d),y
        ldx sv_rec
        jsr sv_place
        lda #SV_MARK            ; from here on it counts
        sta (sv_d),y
        ldx sv_rec
        jsr sv_check            ; read back
        bcs :+
        eor sv_seq              ; and it is really this one
        cmp #1                  ; C = 1 if not equal
:       php
        jsr sv_close
        plp
        rts
@head:  iny
        sta (sv_d),y
        jmp sv_crc

.ifndef SV_SMALL
sv_erase:
        jsr sv_look
        lda #SV_WRITE
        SV_WIN
        lda sv_best             ; the older copy first
        bpl :+
        lda sv_slot
        asl
:       eor #1
        pha
        tax
        jsr sv_place
        tya
        sta (sv_d),y
        pla
        eor #1
        tax
        jsr sv_place
        tya
        sta (sv_d),y
        jmp sv_close
.endif
