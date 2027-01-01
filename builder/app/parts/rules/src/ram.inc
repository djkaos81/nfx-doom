; SPDX-License-Identifier: GPL-2.0-or-later
; ram.inc: names of the rules' memory.  .define MAIN in the file that reserves it.  GPL-2.0-or-later
.ifdef MAIN
 .macro ZP name, n
 name: .res n
 .exportzp name
 .endmacro
 .macro RAM name, n
 name: .res n
 .export name
 .endmacro
.else
 .macro ZP name, n
 .importzp name
 .endmacro
 .macro RAM name, n
 .import name
 .endmacro
.endif
MO = 128                ; things that live: monsters, barrels, decorations that can be hit
.segment "ZEROPAGE"
; ---- arithmetic and the place asked about; free between calls
ZP pa, 2                ; a*b: address of the table of squares, low bytes
ZP pb, 2                ;                                      high bytes
ZP cp, 2                ; list of the square
ZP rp, 2                ; row of squares
ZP nx, 3                ; place: fraction (1/2048 unit), low, high (1/8 unit)
ZP ny, 3
ZP u, 1                 ; place inside the square, whole units, 32..159
ZP v, 1
ZP cx, 1
ZP rec, 1               ; record at hand
ZP s0, 2
ZP s1, 2
ZP zfl, 1               ; floor and ceiling under the body, lowest floor touched
ZP zce, 1
ZP zlo, 1
ZP z8, 1                ; height of the body's feet, 2 units
ZP step, 1              ; how high it can climb
ZP tall, 1              ; how much room it needs
ZP t0, 1
ZP t1, 1
ZP t2, 1
ZP t3, 1
ZP t4, 1
ZP t5, 1
ZP ox, 3                ; where the body was
ZP oy, 3
ZP ou, 1
ZP ov, 1
ZP vx, 2                ; speed a picture, 1/2048 unit
ZP vy, 2
ZP tries, 1
ZP hitl, 1              ; special line that stopped the body or the ray
ZP ntouch, 1
ZP ntrig, 1
ZP touch, 4             ; things to pick up, lines walked over
ZP trigs, 2
ZP asec, 1              ; area under the centre
.segment "WRAM"
RAM secf, 256           ; floor and ceiling of every area, 2 units
RAM secc, 256
RAM nlink, 256          ; near.s: things of the same distance hang together, first of each
RAM nhead, 42
RAM nkey, 3             ; square and area it stands for
RAM nphase, 1           ; 1: under way
RAM nscan, 1            ; thing that comes next
RAM nkall, 1            ; the whole at once: start of a level, teleporter
NIT = 24
RAM nit, 1              ; things to take not far from the player
RAM items, NIT
RAM shotw, 1            ; 1: a shot waits for the map
RAM ngrp, 1             ; lying things come in groups (from the compiler)
RAM nasks, 1            ; the player has moved, or there is something new about: does it touch things?
RAM needsq, 2           ; square that `need` belongs to
RAM mflag, MO           ; what a living thing is: see game.inc
.segment "ZEROPAGE"
ZP pp, 2
ZP pq, 2
ZP dir, 1
ZP depth, 1
ZP mapnx, 1            ; squares in a row of the map
; ---- rays
ZP rmode, 1             ; 0 sight, $40 shot, $80 hand (doors, switches)
ZP ax, 2                ; start and end, half units (high byte = square)
ZP ay, 2
ZP bx, 2
ZP by, 2
ZP z0, 1                ; height of the eye, 2 units
ZP lo, 1                ; what of the target is still in sight: its lowest and highest height against z0, signed
ZP hi, 1
ZP ex0, 1               ; the ray inside one square
ZP ey0, 1
ZP ex1, 1
ZP ey1, 1
ZP ccx, 1               ; square
ZP ccy, 1
ZP slope, 1
ZP sgp, 1               ; direction along the long axis, along the short one: 0 up, $FF down
ZP sgv, 1
ZP vfr, 1
ZP dc, 2                ; way along the long axis up to the point ex0, ey0
ZP du, 1
ZP kk, 1                ; shifts that bring the whole way below 256
ZP dt8, 1               ; the whole way, shifted
ZP ymaj, 1              ; $FF: y is the long axis
ZP last, 1
ZP hitd, 2              ; nearest thing hit: way along the long axis; $FFFF nothing
ZP w0, 1
ZP w1, 1
ZP frac, 1
ZP vv, 1
ZP endc, 1
ZP bn, 1
ZP hd, 1
ZP aim, 1
ZP rrule, 1
; ---- rules of the game
ZP pad, 1               ; A B select start up down left right (bit 7 .. 0)
ZP cur, 1               ; living thing at hand
ZP oth, 1
ZP dx, 2                ; from it to its target, 1/8 unit, signed; without sign; far = about how far, units
ZP dy, 2
ZP adx, 2
ZP ady, 2
ZP far, 2
ZP m0, 1
ZP m1, 1
ZP m2, 1
ZP m3, 1
ZP ptr, 2
ZP sl, 1
.segment "WRAM"
; things: 0..127 live or can be hit, 128..255 lie about
RAM txl, 256            ; place 1/8 unit, foot 2 units, kind
RAM txh, 256
RAM tyl, 256
RAM tyh, 256
RAM tz, 256
RAM tkind, 256          ; 0 = not there
RAM mhp, MO
RAM mst, MO             ; state, tics left in it
RAM mtic, MO
RAM mdir, MO            ; way it walks, 0 east .. 7, 8 none
RAM mcnt, MO            ; steps left on that way
RAM mrea, MO            ; reaction time, low 4 bits; threshold of anger
RAM mang, MO            ; direction it looks, 32 a eighth turn
RAM mtgt, MO            ; whom it hunts: $FF the player, else a thing
RAM mnum, MO            ; its number in the map (crowd.s)
; movers
NMV = 16                ; (the stairs of E1M8 move 14 floors at once)
RAM vsec, NMV           ; $FF free
RAM vwhat, NMV          ; 0 floor, 1 ceiling
RAM vkind, NMV
RAM vdir, NMV           ; 0 waits, 1 up, $FF down
RAM vlow, NMV
RAM vhigh, NMV
RAM vspd, NMV           ; 1/16 of a step of 2 units, a tic
RAM vfrc, NMV
RAM vwt, NMV
RAM vend, NMV           ; tics to wait
; rules of lines, movers of rules: filled by the compiler
RAM rtrig, 64           ; 1 hand, 2 walk, 4 shot, 8 monsters too, 16 again and again, 32..: key
RAM rwhat, 64           ; 1 mover, 2 exit, 3 light, 4 secret exit, 5 teleport
RAM rfrom, 64           ; first entry in the d-tables, number of them
RAM rnum, 64
RAM dsec, 56
RAM dkind, 56
RAM dlow, 56
RAM dhigh, 56
RAM dspd, 56
RAM dwait, 56
RAM dbox, 224           ; box of the area: x0, x1, y0, y1 in 32 units
RAM dboxl, 224           ; the same, low bytes (1/8 unit)
RAM sspec, 256          ; what is special about an area: Doom's number; secrets are cleared when found
RAM slight, 256         ; light of an area now
RAM nzone, 1
RAM pzone, 256          ; area -> part of the map for noise
RAM gatea, 64           ; doors between two parts: part, part, area of the door
RAM gateb, 64
RAM gates, 64
RAM ngate, 1
RAM zheard, 64
; the player
RAM px, 3
RAM py, 3
RAM pz, 2               ; fraction, 2 units
RAM pvx, 2
RAM pvy, 2
RAM pvz, 2
RAM yaw, 2
RAM pfl, 1
RAM pce, 1
RAM psec, 1
RAM vh, 2               ; height of the eye over the feet, 1/256 unit, units
RAM hp, 1
RAM armor, 1
RAM atype, 1
RAM ammo, 4             ; bullets, shells, rockets, cells
RAM ammox, 4
RAM keys, 1
RAM owned, 1            ; weapons, bit n
RAM weapon, 1           ; 0 fist, 1 pistol, 2 shotgun, 3 chaingun, 4 rocket launcher, 5 plasma, 6 BFG, 7 saw
RAM wnext, 1
RAM wst, 1              ; state of the weapon, tics
RAM wtic, 1
RAM wy, 1               ; lowered by, units
RAM wfl, 1              ; flash: tics left
RAM refire, 1
RAM hurt, 1
RAM bonus, 1
RAM attack, 1           ; who hurt the player last
RAM dead, 1
RAM done, 1             ; level finished: 1 exit, 2 secret exit
RAM kills, 1
RAM itemsn, 1
RAM secrets, 1
RAM tics, 2
RAM acc, 1
RAM npic, 1
RAM opad, 1
RAM hands, 1            ; pad edges not yet used
RAM turn, 1             ; pictures the turn key is held
RAM rni, 1
RAM skill, 1
RAM msg, 1
; angle of the player, prepared
RAM isin, 1
RAM icos, 1
RAM gsin, 1             ; signs
RAM gcos, 1
; lists
NACT = 48
RAM nact, 1
RAM act, NACT           ; awake
RAM nmo, 1              ; living things in the map
RAM nwake, 1            ; who asleep could see this square
RAM wakes, 32
RAM wakei, 1
RAM lastsq, 2
RAM rbud, 1             ; squares that rays may still cross in this call
mbud = rbud             ; (one budget for rays and steps)
RAM shotp, 1            ; 1 a shot is to be worked out, 2 its mark on the wall
RAM mrot, 1             ; who comes first in the list of those awake
RAM mnow, 1
NMIS = 8
RAM iskind, NMIS        ; missiles: 0 none, 1 imp, 2 baron, 3 rocket; place 1/8 unit and fraction, speed, height, tics to go, damage, shooter
RAM isxf, NMIS
RAM isxl, NMIS
RAM isxh, NMIS
RAM isyf, NMIS
RAM isyl, NMIS
RAM isyh, NMIS
RAM isvxl, NMIS
RAM isvxh, NMIS
RAM isvyl, NMIS
RAM isvyh, NMIS
RAM iszf, NMIS
RAM isz, NMIS
RAM isvzl, NMIS
RAM isvzh, NMIS
RAM istic, NMIS
RAM isdmg, NMIS
RAM iswho, NMIS
RAM isend, NMIS         ; 1: istic ends at a wall, 0: look again then
NFX = 8
RAM fxk, NFX            ; short pictures: 0 none, 1 puff, 2 blood, 3 fireball bursts, 4 teleport, 5 baron's fireball, 7 rocket
RAM fxt, NFX
RAM fxxl, NFX
RAM fxxh, NFX
RAM fxyl, NFX
RAM fxyh, NFX
RAM fxz, NFX
RAM fxn, 1
RAM snds, 8             ; sounds asked for in this call
RAM nsnd, 1
RAM moved, 1            ; a height changed
RAM tflag, 256          ; when it is there: 1 easy, 2 medium, 4 hard; 8 deaf
RAM nlie, 1
RAM gridx, 2            ; squares of the map
RAM nvis, 1             ; lying things that may be seen from this square
NVIS = 96
RAM visl, NVIS
RAM nloose, 1           ; living and dead things that left their first place
NLOOSE = 96
RAM loose, NLOOSE

.segment "WRAM"
NCAN = 6
RAM cid, NCAN           ; whom it may hit: nearest first
RAM cfar, NCAN          ; 8 units
RAM cang, NCAN          ; beside the line of fire, 1/256 radian, signed
RAM cwid, NCAN
RAM csee, NCAN          ; 0 not asked, 1 seen, $FF hidden
RAM ncan, 1
RAM pell, 1
RAM pmiss, 1
RAM pdmg, 1
RAM ai, 1
RAM nold, 1
RAM nback, 1
RAM ntry, 1
RAM nd1, 1
RAM nd2, 1
RAM npel, 1
RAM isd, 1
RAM mi, 1
RAM zdif, 1
RAM hdm, 1
RAM hwho, 1
RAM hwho2, 1
RAM bi, 1
RAM bme, 1
RAM zmark, 64
; ---- what is in sight (scene.s)
RAM tsec, 256           ; area a thing is in
RAM mbear, MO           ; from the player to it, 256 a turn, odd; 0 not known
RAM lvx, 2              ; map x of the local 0, 1/8 unit; y; height of 0 in units
RAM lvy, 2
RAM lvz, 2
RAM vmn, 1              ; heights that move, as the drawing chip counts them: how many, area, 0 floor 1 ceiling
RAM vmsec, 40
RAM vmwhat, 40
RAM vmold, 40           ; more than 16: what was sent last
RAM lastsec, 1
RAM kfr, 8              ; monsters: first entry of a kind in frp
RAM frp, 128             ; picture of a frame ($FF none), 1: five sides follow each other
RAM frr, 128
RAM kpl, 96             ; things of kind 32..127: first entry in plist, number of pictures ($FF: none)
RAM kpn, 96
RAM plst, 64
RAM epl, 7              ; short pictures and fireballs: entry in plist
RAM scn, 1
RAM scp, 1              ; phase of the round of bearings
RAM bobt, 1
secvis = tflag          ; areas in sight from the player's (tflag is only read at the start)
RAM nleft, 1
RAM bobo, 1
RAM gatech, 1           ; a door has moved since the last noise
RAM nray, 1             ; rays of this shot
RAM nstat, 1            ; lying things kept at the start of the drawing list, their numbers
RAM sall, 1              ; all that can be seen from here is in the list
RAM calm, 1              ; 0: the player turns fast
RAM yawold, 1            ; its direction a view ago
RAM repn, 1              ; how many records the drawing reports (repwho, repdot in cache.inc); set to 0 when the next view begins
RAM sid, 24              ; the thing in every place, NOBODY: none
RAM sdirty, 1
RAM swait, 1
RAM car, 1               ; area + 1 whose floor has moved in this call: who stands there goes with it at the end (carryup)
RAM strain, 1            ; dear work has been done in this view: what can wait does
RAM nwait, 1             ; near.s: views it has waited
RAM sview, 1            ; the player has moved or turned: others may be in the picture
RAM spos, 2             ; where it was
RAM nadd, 1
RAM kpic, 20            ; pictures of what stands still
RAM tfar, 1
RAM edge, 4             ; borders of the picture
RAM sdist, 24            ; how far each is, 64 units
RAM dfar, 1              ; the farthest, when the list is full, and its place
RAM sfar, 1
RAM fd, 1
RAM sless, 1              ; fewer of them than there could be, because others were nearer
RAM squart, 1
RAM sanim, 1
RAM tkcnt, 1
RAM totk, 1             ; how many monsters, items, secrets the level has
RAM toti, 1
RAM tots, 1
RAM ssin, 2             ; direction of the shot
RAM snsin, 2
RAM scos, 2
RAM still, 1            ; the player stands and the floor rests: no walk needed
NK = 3
RAM kid, NK             ; pushed things: which, way 0..7, units left
RAM kdir, NK
RAM kdist, NK
RAM kslot, 1
RAM ksrc, 1             ; barrel that does the harm, $FF none
RAM kdm, 1
RAM kold, 1
RAM rby, 1              ; who set off a rule: 0 the player
RAM nmtr, 1             ; lines that monsters set off by walking over: the areas on both sides, rule
RAM mtra, 8
RAM mtrb, 8
RAM mtrr, 8
RAM powt, 4             ; protective suit, invisible, lamp: 32 tics each count; map of the level
RAM ptele, 1            ; tics the player stands after a teleport
RAM brule, 1            ; rule that the death of the last baron sets off, 0 none
RAM hlate, 1            ; heights still to be sent
RAM need, 1             ; lying things come in groups of 32, two for each quarter of the places 128..255.  Bits 0..3: which of the two this square needs, bits 4..7: does it need any
RAM have, 1             ; bits 0..3: which are here
RAM gone, 32            ; a bit for each thing of a group: taken
RAM xtoti, 3            ; items that count, in the whole level: easy, medium, hard
RAM rbmax, 1            ; budget this call began with
RAM mdbl, 1             ; steps twice as long
RAM rtgt, 1             ; whom a rocket is meant for, $FF nobody
RAM dpk, 1              ; heights below this one (0: none) are deeper than they seem, by dpt units (compiler: squeeze)
RAM dpt, 32
RAM tbank, 1            ; what is read in place for this level: program bank and address of the file, its first 10 bytes (lev.s)
RAM tbase, 2
RAM nliv, 1             ; living things of the map, on all difficulties
RAM wlen, 1
RAM slotp, 1            ; crowd.s: where the last free place was, dead out of sight, turn of the sweep, number at hand, noise: next number
RAM ncorp, 1
RAM loosep, 1
RAM cn, 1
RAM hrd, 1
RAM lhead, 10
RAM preg, 2             ; region of the player (lev.s), and its place / 256 when it was looked for
RAM lcell, 2
RAM tptr, 1             ; monster.s, turns: whose turn; other areas are in sight
RAM lptr, 1
RAM rscan, 1
RAM nmore, 1            ; bit 7: more have heard the noise than could wake at once
RAM tbuf, 64
ROCK    = 127           ; place in the tables of living things that bursts and flashes borrow; the compiler leaves it empty
