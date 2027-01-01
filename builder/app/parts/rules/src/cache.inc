; SPDX-License-Identifier: GPL-2.0-or-later
; cache.inc: the lists of squares in work memory, and the few variables in the page $0600 (the game's, touched by nobody else).  GPL-2.0-or-later
.ifndef CBANK
CBANK   = $A4                           ; made lists
.endif
.ifndef LBANK
LBANK   = $A5                           ; map: this bank and up to two more
.endif
LIVB    = LBANK + 2                     ; the last of them: all living things of the map (crowd.s), from $6AC0 on; lines before that
; ---- LIVB
hcnt    = $6A40                 ; by the low 7 bits of a thing's number: how many answers in a row found no dot of it (pick.s, report); what stands there at the start does no harm
nrow    = $6AC0                 ; things that can be seen from the player's area, a bit each: living ones by their numbers (wlen bytes), then what lies about
mslot   = $6B00                 ; number in the map -> place
c_xl    = $6C00                 ; the dead out of sight, NCORP of them
c_xh    = $6C80
c_yl    = $6D00
c_yh    = $6D80
c_kind  = $6E00
c_st    = $6E80
c_sec   = $6F00
c_flag  = $6F80
r_xl    = $7000                 ; as the map has them, sorted by rows of squares: place in 1/8 unit, high byte
r_xh    = $7100
r_yl    = $7200
r_yh    = $7300
r_flag  = $7400                 ; bits 0..2 difficulties, 3 deaf, 4..6 kind; kind 0: a thing that only lies there, its kind is r_ang
r_ang   = $7500
r_sec   = $7600
r_zone  = $7700
; ---- CBANK
ctag    = $6000                 ; for a place (y & 15) * 16 + (x & 15): the rest of x and y, $FF nobody
clo     = $6100                 ; its list
chi     = $6200
RING    = $6300
RINGEND = $8000
MAXB    = 480                   ; no list is longer (the compiler looks)
BV      = $0600                 ; the rest of its variables: page of the game
wp      = BV + 0                ; ring: where the next list goes, the oldest one
rtail   = BV + 2
bcx     = BV + 4
bcy     = BV + 5
bslot   = BV + 6
btag    = BV + 7
rn      = BV + 8                ; bytes since the last mark MORE
rff     = BV + 9
rbb     = BV + 10
hx0     = BV + 11               ; high bits of long lines
hx1     = BV + 12
hy0     = BV + 13
hy1     = BV + 14
gxk     = BV + 15
gyk     = BV + 16
rowi    = BV + 17
gcnt    = BV + 18
c0      = BV + 19
c1      = BV + 20
c2      = BV + 21
lbk     = BV + 22
lsz     = BV + 23
rrul    = BV + 24
nbuilt  = BV + 25               ; lists made since the counter was cleared
cx4     = BV + 26
cy4     = BV + 27
bend    = BV + 28
nskip   = BV + 29
rshp    = BV + 30
cst     = BV + 31
csth    = BV + 32
nd0     = BV + 33
unk     = BV + 35                       ; 1: a question that could not be answered yet, for want of a list
sqb     = BV + 36                       ; 1: every question is answered at once
nempty  = BV + 34                       ; 1: the ring is empty
rmust   = BV + 37
job     = BV + 38                       ; a list is half made: 1 for anybody, 2 for the player's way
work    = BV + 39                       ; what may still be spent on lists in this view, about 200 cycles each
jmust   = BV + 40                       ; $80: no pause
sbase   = BV + 41
jlen    = BV + 42
jwin    = BV + 43
ahd     = BV + 44
jsav    = BV + 176                      ; the maker's zero page and stack in a pause
MAXST   = 60
jstk    = BV + 192
WORKV   = 36
MONV    = 24                            ; so much of it for monsters and shots
MINW    = 4
srow    = BV + 48                       ; areas in sight from the player's, a bit each (32 bytes)
srow2   = BV + 80                       ; the row being read (64 bytes)
BLOCKT  = 8 * 3 + 1                     ; first type of record that no ray minds
.ifdef  QLISTS
; edges of a body in its square, and other things that live only between two makings of lists (the zero page of the maker)
uq      = x0
ul      = x0+1
vq      = x1
vl      = x1+1
pv      = yy0
ouq     = yy1
oul     = yy1+1
ovq     = bax
ovl     = bax+1
; a ray's piece in whole units, 32 .. 160
lu0     = sqx
lu1     = sqx+1
lv0     = sqy
lv1     = sqy+1
lc      = bay                           ; a line: where, from, to
lf      = bay+1
lt      = yy0+1
umin    = x0
umax    = x0+1
vmin    = x1
vmax    = x1+1
.endif
.macro  ANY tab, n              ; Z: all n bytes of tab are 0
        lda     tab
        .repeat n-1, I
        ora     tab+1+I
        .endrepeat
.endmacro
.macro  WIN b                   ; work memory window
        lda     b
        sta     $1F
        sta     $5F3A
.endmacro
; ---- things that stand still in the list of things to draw (scene.s, pick.s)
NS      = 20
NEARB   = 10                            ; dead ones less than 640 units away come before all else, the others last
cand    = tbuf                          ; 64 bytes, free there
marks   = tbuf + 24
adds    = tbuf + 44
t_flag  = $05E8                         ; bits of a place in the list: $80 mirrored,
DARKER  = 1
LIES    = 2                             ; item, decoration, barrel or body
HID     = 4                             ; no dot of it came through when it was drawn last
TRIAL   = $40                           ; in sdist, cdis: shown to see whether it is still hidden: does not count among the nearest, and is not refused
.ifndef OUT
OUT     = 4                             ; so many answers in a row without a dot, and it counts as hidden
NEARW   = 10                            ; who is awake and nearer than this, 64 units each, is always shown
TRY     = 3                             ; a hidden one is shown in so many views of 8: the first answer is here before they are over
.endif
F_HID   = 1                             ; the same in mflag, of those that move
NOBODY  = 127                           ; sid of shots and bursts
repwho  = tbuf                          ; repn records that were drawn in the picture shown last: things (as in sid)
repdot  = tbuf + 12                     ; and 0: no dot of it came through
MANY    = 18                            ; more in the picture: only the nearest are prepared (it shows 10)
cdis    = srow2                         ; how far, beside cand; free here as well
HBIN    = 24
hist    = tbuf + 40                     ; how many in every 64 units
t_pic   = $05D0
NDROP   = 8                             ; places for dropped things, the last of all
