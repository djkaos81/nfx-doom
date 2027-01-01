; SPDX-License-Identifier: GPL-2.0-or-later
; testfix.s: stands in for the fixed bank in the tests: bank change, calls into the map banks, tables of squares.  GPL-2.0-or-later
MAIN = 1
.include "ram.inc"
curbank = $1E
.exportzp curbank
.segment "KERNEL"                       ; what the kernel has at $E200
.export KEEP : absolute
.exportzp GBANK, QBANK, CBANK, LBANK
.include "cfg.inc"
.include "cache.inc"
        jmp     tbank_
        jmp     tram_
        rts                             ; $E206: an effect; silent here
        nop
        nop
tbank_: sta    curbank
        sta     $5F19
        rts
tram_:  sta     $1F
        sta     $5F3A
        rts
.segment "SQUARES"
.repeat 512, I
.byte <((I*I)/4)
.endrepeat
.repeat 512, I
.byte >((I*I)/4)
.endrepeat
