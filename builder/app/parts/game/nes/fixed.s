; fixed.s: what else lies in the fixed bank.  SPDX-License-Identifier: GPL-2.0-or-later
.segment "MUSICF"
.ifdef MUSIC
        .incbin "fixed.bin"
.endif
.segment "SQUARES"
        .repeat 512, n
        .byte   <(n * n / 4)
        .endrepeat
        .repeat 512, n
        .byte   >(n * n / 4)
        .endrepeat
