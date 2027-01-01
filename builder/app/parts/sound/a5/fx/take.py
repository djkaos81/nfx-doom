# SPDX-License-Identifier: GPL-2.0-or-later
"""The recorded effects' program with the cure that the sound thread of the fighter and the racer found: when every voice sounds, the quietest note of the music ends for an effect's second voice or noise (FXTAKE), and the search for silent voices rests (every fourth picture).  Taken from f2r2/sets.py, 28 December 2026.  GPL-2.0-or-later"""
def swap_in(t, *P):
    for a, b in P: assert t.count(a) == 1, (t.count(a), a); t = t.replace(a, b)
    return t
def own_stream(t):
    """stream.s, own form: the quietest voice is found in half the time; an effect that found no free voice for its second voice or its noise looks again in every fourth picture, not in every one"""
    return swap_in(t, (":       lda fph+1\n        beq @out\n        ldx #5\n        jsr @v\n        jsr @v\n.ifdef FXWORK\n@v:     ldy fvo,x\n        bpl :+\n", ":       lda fph+1\n        beq @out\n        ldx #5\n        jsr @v\n        jsr @v\n.ifdef FXWORK\n@v:     ldy fvo,x\n        bpl :+\n        txa                  ; the first voice of an effect at once\n        beq @now\n        cmp #3\n        beq @now\n        lda fagn\n        and #FXAGAIN\n        bne @ok\n@now:\n"),
        ("bwork: .res 1\n", "bwork: .res 1\nftk:   .res 1               ; notes of the music that ended for effects in this picture\n.ifndef FXMOST\nFXMOST = 2\n.endif\nfagn:  .res 1               ; counts pictures\n.ifndef FXAGAIN\nFXAGAIN = 3\n.endif\n.ifndef FXTAKE\nFXTAKE = 20                  ; steps of 0.376 dB below the loudest: from here on a note may end for an effect\n.endif\n"),
        ("        lda #0\n        sta bwork\n.endif\n        lda bsq\n", "        lda #0\n        sta bwork\n        sta ftk\n.endif\n        lda bsq\n"),
        ("fxcheck:\n", "fxcheck: inc fagn\n"),
        ("        jsr bwback           ; second voices and noise wait\n", """        lda ftk              ; not more than FXMOST in a picture, the next one a picture later
        cmp #FXMOST
        bcs @wait
        lda #FXTAKE          ; second voices and noise: the quietest note of the music ends for them, if it is quiet
        sta tmp
        lda #$ff
        sta bso
        ldy #N_WAVE-1
@w:     lda cur,y
        cmp tmp
        bcc :+
        cmp #96              ; (silent ones all belong to effects, or the search above had found one)
        bcs :+
        jsr fxused
        beq :+
        lda cur,y
        sta tmp
        sty bso
:       dey
        bpl @w
        ldy bso
        bmi @wait
        inc ftk
        txa
        pha
        tya
        tax
        jsr silent
        pla
        tax
        ldy bso
        jmp fxtake
@wait:  jsr bwback           ; else they wait
"""),
        ("@need:  jsr fxfind\n", """@need:  lda fvo,x            ; a first voice that covers a sounding one goes on there and looks for a silent one in every fourth picture
        bmi @look
        lda fagn
        and #FXAGAIN
        beq @look
        txa
        beq @same
        cmp #3
        bne @look
@same:  jsr fxagain
        dex
        rts
@look:  jsr fxfind
"""),
        ("@q:     jsr fxused\n        beq :+\n        lda cur,y\n        cmp tmp\n        bcc :+\n        sta tmp\n", "@q:     lda cur,y            ; (loudness first: most voices need no further question)\n        cmp tmp\n        bcc :+\n        cmp #96\n        bcs :+\n        jsr fxused\n        beq :+\n        lda cur,y\n        sta tmp\n"))
