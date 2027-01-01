; walls.s: makes the walls of a level from the corners, lines and areas of its map and writes them into the picture memory, while the screen is off.  SPDX-License-Identifier: GPL-2.0-or-later
; The streams are described in wad2nes/walls.py.  They and the map lie unpacked in three banks of the work memory; every column begins at a page.
; Call `walls` with the screen off, no interrupts that use $2006/$2007, wo_x and wo_z = origin of the map in units, wo_n = number of walls.
; Leaves the work memory bank and R_CHRW as it sets them.  Zero page: W, 64 bytes, free again afterwards.
.ifndef W_BANKA
W_BANKA = $A3                   ; corners, cut points, looks
W_BANKB = $A4                   ; lines
W_BANKC = $A5                   ; walls, areas
.endif
R_CHRWR = $5F39
R_RAMB  = $5F3A
CX_L = $6000                    ; corners, up to 1,280: x low, high, y low, high
CX_H = $6500
CY_L = $6A00
CY_H = $6F00
PT   = $7400                    ; points, 4 columns: x low, high, z low, high
LK   = $7800                    ; looks, 3 columns
CUTS = $7B00
ENDS = $7D00                    ; 128 low parts, then 128 high parts
WST  = $7C00                    ; written here: sizes of the trees that wait, two bytes each, as many as walls may lie on one way down
LN_A = $6000                    ; lines, up to 1,536: first corner low, second low, high parts (first | second << 4), area in front, area behind
LN_B = $6600
LN_H = $6C00
LN_F = $7200
LN_G = $7800
WL_L = $6000                    ; walls, up to 1,536, in reverse order
WL_F = $6600
WL_K = $6C00
AR   = $7200                    ; areas, 4 columns: height of the floor, of the ceiling, texture of the floor, of the ceiling

.macro SETW                    ; the copy first, for an interrupt that needs another window
.ifdef W_COPY
        sta cr
.endif
        sta R_RAMB
.endmacro

.ifndef W
W = $60
.endif
wo_x = W                        ; origin
wo_z = W+2
wo_n = W+4                      ; number of the wall under way, counts down
p1   = W+6                      ; pointers with low byte 0
p2   = W+8
p3   = W+10
p4   = W+12
s    = W+14                     ; place in the streams, 16 bits
cu   = W+16                     ; place in the cuts
fl   = W+17
lk   = W+18
lnl  = W+19
chi  = W+20                     ; high parts of the corners' numbers
ca   = W+21                     ; number of the first corner, low
ar   = W+22                     ; area in front, behind
sm   = W+24                     ; the smaller length of the line, along x or z
la   = W+26                     ; the larger one
xneg = W+28                     ; bit 0: x falls
zneg = W+29                     ; bit 0: z rises, which is south
q    = W+30                     ; smaller / larger, 0.16
ln   = W+32                     ; stretch - 128
vert = W+33                     ; 1: z changes more than x
oct  = W+34
off  = W+35
en   = W+43                     ; place in ENDS
t    = W+36
u    = W+38
f    = W+40                     ; walls in front of this one
wsp  = W+42
rec  = W+44                     ; the record, 20 bytes
.segment "WALLS"
walls:  lda #0
        sta p1
        sta p2
        sta p3
        sta p4
        sta s
        sta s+1
        sta cu
        sta en
        sta wsp
wall:   lda wo_n
        bne :+
        dec wo_n+1
        bpl :+
        rts
:       dec wo_n
; ---- the streams
        lda #W_BANKC
        SETW
        lda s+1
        clc
        adc #>WL_L
        sta p1+1
        adc #>(WL_F - WL_L)
        sta p2+1
        adc #>(WL_K - WL_F)
        sta p3+1
        ldy s
        lda (p1),y
        sta lnl
        lda (p2),y
        sta fl
        lda (p3),y
        sta lk
        inc s
        bne :+
        inc s+1
; ---- its line
:       lda #W_BANKB
        SETW
        ldy lnl
        lda fl
        and #7
        clc
        adc #>LN_A
        sta p1+1
        adc #>(LN_B - LN_A)
        sta p2+1
        adc #>(LN_H - LN_B)
        sta p3+1
        adc #>(LN_F - LN_H)
        sta p4+1
        lda (p1),y
        sta ca
        lda (p3),y
        sta chi
        lda (p4),y
        sta ar
        lda p4+1
        adc #>(LN_G - LN_F)
        sta p4+1
        lda (p4),y
        sta ar+1
        lda (p2),y
        tay
; ---- its corners, in units from the origin: words 0 to 3
        lda #W_BANKA
        SETW
        lda chi
        lsr a
        lsr a
        lsr a
        lsr a
        ldx fl
        bpl :+
        ldx en                  ; the wall goes on to another corner
        inc en
        ldy ENDS,x
        lda ENDS+$80,x
:       ldx #4
        jsr corner
        lda chi
        and #15
        ldy ca
        ldx #0
        jsr corner
        jsr shape
        jsr place
        ldx #6                  ; in 1/256 m, or where the wall was cut
:       asl rec,x
        rol rec+1,x
        asl rec,x
        rol rec+1,x
        dex
        dex
        bpl :-
        ldx #0
        lda #8
        jsr cutat
        ldx #4
        lda #16
        jsr cutat
; ---- the walls in front of it, and behind
        lda #0
        sta f
        sta f+1
        sta u
        sta u+1
        ldx wsp
        lda fl
        and #32
        beq :+
        dex
        dex
        lda WST,x
        sta f
        lda WST+1,x
        sta f+1
:       bit fl
        bvc :+
        dex
        dex
        lda WST,x
        sta u
        lda WST+1,x
        sta u+1
:       sec                     ; with this one
        lda f
        adc u
        sta WST,x
        lda f+1
        adc u+1
        sta WST+1,x
        inx
        inx
        stx wsp
        lda f+1                 ; bit 10 of the number: bit 15 of word 3
        and #4
        beq :+
        lda rec+7
        ora #$80
        sta rec+7
; ---- word 4: number << 6 | walls behind << 5 | way << 2 | along z << 1 | solid
:       lda oct
        asl a
        ora vert
        sta t
        lda ar+1
        cmp #255                ; carry: solid
        rol t
        lda f
        sta rec+9
        lda f+1
        lsr a
        ror rec+9
        ror u
        lsr a
        ror rec+9
        ror u
        lda u
        and #$C0
        ora t
        bit fl
        bvc :+
        ora #32
:       sta rec+8
; ---- words 5 to 9: heights and textures
        ldx lk
        lda LK,x
.ifdef LINES
        and #$3F
.endif
        sta rec+16
        lda LK+$100,x
        sta rec+18
        lda LK+$200,x
        and #$80
        asl a
        lda #0
        rol a                   ; middle
        asl a
        asl a
        sta rec+12
        lda off
        and #16
        lsr a
        ora rec+12
        sta rec+12
        lda ln
        lsr a
        lsr a
        lsr a
        lsr a
        ora rec+12
        sta rec+12
        lda off
        and #15
        sta rec+10
        lda ln
        and #15
        ora #$F0                ; no third height
.ifdef LINES
        sta rec+14
        lda LK,x                ; the marks
        asl a
        rol a
        rol a
        and #3
        ora rec+14
.endif
        sta rec+14
        lda #$FF
        sta rec+15
        lda #W_BANKC
        SETW
        ldy ar
        lda AR,y
        asl a
        asl a
        sta rec+11
        lda AR+$100,y
        asl a
        asl a
        sta rec+13
        ldx #0
        jsr two
        ldy ar+1
        cpy #255
        bne :+
        ldy ar                  ; solid: both heights behind are the floor's
        lda AR,y
        jmp :++
:       lda AR+$100,y
:       ldx #2
        jsr four
        lda AR,y
        ldx #0
        jsr four
        ldx #2
        jsr two
; ---- into the picture memory: 32 walls in 8 KB, from 256 KB on
        lda wo_n+1
        cmp #4
        bcs more
        lsr a
        sta t+1
        lda wo_n
        ror a
        lsr t+1
        ror a
        lsr a
        lsr a
        lsr a
        ora #$A0
        sta R_CHRWR
        lda wo_n
        and #7
        lsr a
        sta t+1
        lda #0
        ror a
        sta t
        lda wo_n
        and #$18
        ora t+1
        sta t+1
        ldx #0
        jsr first
        lda t+1
        ora #4
        ldx #1
        jsr all
        jmp wall
; from wall 1,024 on: 16 in 8 KB, in what the others leave free: words 0 to 5 at $50, words 6 to 9 at $250 of a quarter of 2 KB
more:   lda wo_n
        lsr a
        lsr a
        lsr a
        lsr a
        ora #$A0
        ldy wo_n+1
        cpy #5
        bcc :+
        ora #$10                ; walls from 1,280 on
:       sta R_CHRWR
        lda wo_n
        and #3
        lsr a
        sta t+1
        lda #$50
        bcc :+
        lda #$D0
:       sta t
        lda wo_n
        and #12
        asl a
        ora t+1
        sta t+1
        ldx #0
        jsr part1
        ldx #12
        jsr part2
        lda t+1
        ora #4
        sta t+1
        ldx #1
        jsr part1
        ldx #13
        jsr part2
        jmp wall

part1:  ldy #12
        lda t+1                 ; may be 0
        jmp send
part2:  ldy #20
        lda t+1
        ora #2
        jmp send
first:  lda t+1
all:    ldy #20
; bytes X, X + 2 ... below Y of the record to address A, t: each for the eight lines of a tile
send:   sty u
        sta $2006
        lda t
        sta $2006
:       lda rec,x
        .repeat 8
        sta $2007
        .endrepeat
        inx
        inx
        cpx u
        bcc :-
        rts

; textures of area Y into word 8 + X / 2: floor << 11 | ceiling << 6
two:    lda #0
        sta t
        lda AR+$300,y
        lsr a
        ror t
        lsr a
        ror t
        sta rec+17,x
        lda t
        ora rec+16,x
        sta rec+16,x
        lda AR+$200,y
        asl a
        asl a
        asl a
        ora rec+17,x
        sta rec+17,x
        rts

; height A behind the wall into word 5 + X / 2: << 4
four:   sta t
        lsr a
        lsr a
        lsr a
        lsr a
        ora rec+11,x
        sta rec+11,x
        lda t
        asl a
        asl a
        asl a
        asl a
        ora rec+10,x
        sta rec+10,x
        rts

; corner with number A, Y into word X / 2 and the next: x from the origin, z = - y
corner: clc
        adc #>CX_L
        sta p1+1
        adc #>(CX_H - CX_L)
        sta p2+1
        adc #>(CY_L - CX_H)
        sta p3+1
        adc #>(CY_H - CY_L)
        sta p4+1
        sec
        lda (p1),y
        sbc wo_x
        sta rec,x
        lda (p2),y
        sbc wo_x+1
        sta rec+1,x
        sec
        lda wo_z
        sbc (p3),y
        sta rec+2,x
        lda wo_z+1
        sbc (p4),y
        sta rec+3,x
        rts

; bit A of fl set: the corner at word X / 2 is the next cut
cutat:  and fl
        beq :+
        ldy cu
        inc cu
        lda CUTS,y
        tay
        lda PT,y
        sta rec,x
        lda PT+$100,y
        sta rec+1,x
        lda PT+$200,y
        sta rec+2,x
        lda PT+$300,y
        sta rec+3,x
:       rts

; the way the line runs: vert, oct, and ln = 128 * length / larger side - 128, rounded
shape:  ldx #0
        stx vert
        stx xneg
        stx zneg
        stx ln
        sec
        lda rec+4
        sbc rec
        sta la
        lda rec+5
        sbc rec+1
        sta la+1
        bpl :+
        inc xneg
        txa
        sec
        sbc la
        sta la
        txa
        sbc la+1
        sta la+1
:       sec
        lda rec+6
        sbc rec+2
        sta sm
        lda rec+7
        sbc rec+3
        sta sm+1
        bmi :+
        inc zneg
        bpl :++
:       txa
        sec
        sbc sm
        sta sm
        txa
        sbc sm+1
        sta sm+1
:       lda la                  ; x less than z?
        cmp sm
        lda la+1
        sbc sm+1
        bcs :+
        inc vert
        ldx sm
        lda la
        stx la
        sta sm
        ldx sm+1
        lda la+1
        stx la+1
        sta sm+1
:       lda sm
        ora sm+1
        beq along               ; along an axis, as most are
        ldx #53
        lda sm
        cmp la
        bne :+
        lda sm+1
        cmp la+1
        beq slant               ; just 45 degrees
:       ldx #16
@div:   asl sm
        rol sm+1
        sec
        lda sm
        sbc la
        tay
        lda sm+1
        sbc la+1
        bcc :+
        sta sm+1
        sty sm
:       rol q
        rol q+1
        dex
        bne @div
        ldx #54
:       dex
        lda q
        cmp st_l,x
        lda q+1
        sbc st_h,x
        bcc :-
        stx ln
        lda q                   ; more than 22.5 degrees off an axis?
        cmp #<27146
        lda q+1
        sbc #>27146
        bcc along
slant:  stx ln
        lda xneg                ; 1 north-east, 3 north-west, 5 south-west, 7 south-east
        eor zneg
        lsr a
        lda zneg
        rol a
        rol a
        ora #1
        sta oct
        rts
along:  lda vert
        bne :+
        lda xneg                ; 0 east, 4 west
        asl a
        asl a
        sta oct
        rts
:       lda zneg                ; 2 north, 6 south
        asl a
        asl a
        ora #2
        sta oct
        rts

; off: where the texture begins, so that it follows the first corner: (way of the texture * 4 - or + larger coordinate * stretch) / 16
place:
.ifdef LINES                    ; the chip's black lines: the stretch in steps of 4, rounded, for two marks lie in its lowest bits
        lda ln
        clc
        adc #2
        and #$FC
        sta ln
.endif
        lda vert
        asl a
        tax
        lda rec,x
        sta u
        lda rec+1,x
        sta u+1
        lda ln
        bne :+
        asl u
        rol u+1
        asl u
        rol u+1
        jmp @have
:       lda #0                  ; u * (128 + ln) / 32
        sta t
        sta t+1
        lda ln
        ora #128
        ldx #8
@mul:   asl t
        rol t+1
        asl a
        bcc :+
        tay
        clc
        lda t
        adc u
        sta t
        lda t+1
        adc u+1
        sta t+1
        tya
:       dex
        bne @mul
        ldx #5
        lda t
:       lsr t+1
        ror a
        dex
        bne :-
        sta u
        lda t+1
        sta u+1
@have:  ldx lk
        lda LK+$200,x
        asl a                   ; bit 7 is the middle
        ldx #0
        stx t+1
        asl a
        rol t+1
        sta t
        ldy vert
        ldx oct
        lda bits,x
        and signs,y
        beq :+
        sec
        lda t
        adc u
        sta t
        lda t+1
        adc u+1
        jmp :++
:       sec
        lda t
        sbc u
        sta t
        lda t+1
        sbc u+1
:       sta t+1
        clc                     ; rounded; just half: to the even one
        lda t
        adc #8
        sta t
        bcc :+
        inc t+1
:       ldy #0
        and #15
        bne :+
        iny                     ; half
:       lda t+1
        ldx #4
:       lsr a
        ror t
        dex
        bne :-
        cpy #0
        beq :+
        lda t
        and #$FE
        sta t
:       lda t
        sta off
        rts
bits:   .byte 1,2,4,8,16,32,64,128
signs:  .byte $38,$0E           ; ways in which the texture runs against the coordinate
st_l:                           ; smallest smaller / larger length of each stretch
        .byte $00,$A7,$4F,$D8,$47,$7A,$DA,$9E,$E9,$D5,$72,$CD,$EE,$DE,$A3,$42,$BE,$1C
        .byte $5E,$87,$98,$94,$7C,$52,$17,$CD,$73,$0C,$98,$18,$8C,$F6,$55,$AA,$F6,$39
        .byte $74,$A7,$D3,$F7,$14,$2B,$3B,$45,$49,$47,$40,$34,$23,$0D,$F2,$D3,$B0,$88
st_h:
        .byte $00,$16,$27,$32,$3C,$44,$4B,$52,$58,$5E,$64,$69,$6E,$73,$78,$7D,$81,$86
        .byte $8A,$8E,$92,$96,$9A,$9E,$A2,$A5,$A9,$AD,$B0,$B4,$B7,$BA,$BE,$C1,$C4,$C8
        .byte $CB,$CE,$D1,$D4,$D8,$DB,$DE,$E1,$E4,$E7,$EA,$ED,$F0,$F3,$F5,$F8,$FB,$FE
