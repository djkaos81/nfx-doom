; zp.inc: registers of the chip, names shared by the parts of the kernel.  SPDX-License-Identifier: GPL-2.0-or-later
R       = $5F00
R_ON    = $5F10
.ifdef HIGHBAR                  ; the status bar two rows higher, where a television shows all of it: the chip draws 192 lines instead of 208
; or, chosen in the menu for emulators, where it was, at the very end of the picture.  Values that differ: vset in nes/save.s sets them:
; what switches the chip on (how many lines it draws), last line of the view, line of the interrupt, rows of names, last line in the figures' records, bytes of the bar's names, line of the keys
VL      = 192
v_low   = $04EE                 ; how many lines lower the weapon and the face are: 0 television, 16 emulator.  These nine bytes: free ones of the 32 the rules keep from level to level (KEEP, nes/save.s)
v_hudl  = $04EF                 ; and how much further the names of the bar: 0, 64
v_on    = $04F9
v_last  = $04FA
v_end   = $04FB
v_rows  = $04FC
v_word  = $04FD
v_bar   = $04FE
v_key   = $04FF
.define W_ON    v_on
.define W_LAST  v_last
.define W_END   v_end
.define W_ROWS  v_rows
.define W_WORD  v_word
.define W_BAR   v_bar
.define W_KEY   v_key
.else
VL      = 208
.define W_ON    #$01
.define W_LAST  #VL - 1
.define W_END   #VL + 1
.define W_ROWS  #VL / 8
.define W_WORD  #(VL - 1) / 4
.define W_BAR   #128
.define W_KEY   #VL - 1 + HUD_KEYY
.endif
HUDL    = <(VL * 4)             ; place of the bar's names, lower byte; the upper one is $23.  HIGHBAR: v_hudl more
R_TAB   = $5F12
R_IX    = $5F13
R_IXH   = $5F14
R_D     = $5F15
R_DW    = $5F16
R_SHOW  = $5F17
R_CLR   = $5F18
R_BANK  = $5F19
CALC    = $5F20         ; milestone 18's port: factors A, B, C, D written low byte first, A * B - C * D read at + 12 to + 15.  Not for interrupts
R_CHR   = $5F38
R_CHRW  = $5F39         ; bit 7: $2007 writes picture memory, bits 0 to 5: which 8 KB, while the screen is off
R_RAM   = $5F3A
.ifdef COMMON            ; the chip shared by all sector games (mapper 751): bits 5 to 10 of word 76 ask for Doom's textures, light and sky, here shifted by 6 as the word is sent
KIND    = 19
.ifdef LINES
STYLE   = $3F8                  ; the lowest style bit is bit 5 of word 76; the highest, bit 11, the black lines of chip 755
.else
STYLE   = $1F8
.endif
.else
KIND    = 17
STYLE   = 0
.endif
.ifndef B_TURN
B_TURN  = 2
.endif
.ifndef B_PICS
B_PICS  = 1
.endif
.ifndef B_SHELL
B_SHELL = 3
.endif
.ifndef B_LOAD
B_LOAD  = 6
.endif
.ifndef B_GAME
B_GAME  = 11
.endif
; the music driver of milestone A4: addresses from the o.lbl of the music that is built in (nes/build.sh)
.ifdef MUSIC
.include "music.inc"
.endif
; what the game leaves, see interface/MEMORY.md
v_x     = $0500
v_y     = $0502
v_z     = $0504
v_a     = $0506
v_sec   = $0508
v_n     = $0509
v_weapon= $050A
v_wx    = $050B
v_wy    = $050C
v_flash = $050D
v_tint  = $050E
v_face  = $050F
v_ammo  = $0510
v_health= $0511
v_armor = $0512
v_mode  = $0513
v_skill = $0514
v_count = $0515         ; killed, of, items, of, secrets, of
v_time  = $051B
v_hn    = $051D
v_hl    = $0520
v_hh    = $0530
t_xl    = $0540
t_xh    = $0558
t_yl    = $0570
t_yh    = $0588
t_zl    = $05A0
t_zh    = $05B8
t_pic   = $05D0
t_flag  = $05E8
oam     = $0700
.ifdef LOADS
.include "klev.inc"          ; the level's bank of work memory, from wad2nes/ram.py
.endif
