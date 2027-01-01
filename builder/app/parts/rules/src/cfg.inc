; SPDX-License-Identifier: GPL-2.0-or-later
; cfg.inc: what the surroundings fix (mapper of M15, kernel of M17: interface/MEMORY.md).  GPL-2.0-or-later
SQL     = $FA00         ; floor(n*n/4), n = 0..511, low bytes, then high bytes
SQH     = $FC00
setbank = $E200         ; A = program bank at $8000
setram  = $E203         ; A = $A0 + bank of work memory
.ifndef GBANK                           ; build.sh NAMES="-D GBANK=.. -D QBANK=.. -D KEEP=.. -D CBANK=.. -D LBANK=.."
GBANK   = 11            ; this code
.endif
.ifndef QBANK
QBANK   = 12            ; the questions to the map and the maker of its lists
.endif
.ifndef KEEP
KEEP    = $04E0         ; 32 bytes that outlive the change of level
.endif
GRAM    = $A2
kpad    = $1B           ; buttons held, pressed since the last call, pictures since the last call
knew    = $1C
kframes = $1D
music_fx = $E206          ; the kernel keeps the effects for its interrupt, where the music driver has its memory and bank
CALC    = 1             ; the chip has the calculator (M18): signed A * B - C * D
CA      = $5F20         ; low, high byte; a number counts from its high byte on
CB      = $5F22
CC      = $5F24
CD      = $5F26
CR      = $5F2C         ; 32 bits, at once
