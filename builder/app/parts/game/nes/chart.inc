; chart.inc: where the map's screen keeps what it needs.  SPDX-License-Identifier: GPL-2.0-or-later
; Work memory, bank COLOURS, behind the level's colours: written when a level is loaded, asked for in play and by the pause.
CH_VIS  = $7F30                 ; 26 rows of 32 squares of 8 x 8 dots, a bit each: the player was near
CH_K    = $7F98                 ; dots for a unit * 65,536
CH_OX   = $7F9A                 ; where the map's corner lies on the picture
CH_OY   = $7F9B
CH_AT   = $7F9C                 ; the player's square at the last look
; Picture memory: a table of 256 tiles for each row, tile 8 c + 5 is square c, tile 253 of each table stays empty.  Which tables: tools/chartmap.py, because walls from number 1,024 on take the same places
.include "chartmap.inc"
CH_ROWS = 25
CH_TOP  = 3                     ; row of the screen on which the map begins
.ifndef CALC
CALC    = $5F20
.endif
