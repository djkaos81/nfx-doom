; SPDX-License-Identifier: GPL-2.0-or-later
; many.s: which things are in the picture of this very view, how far they are, and which are the nearest: the first half of the list of things to draw (scene.s, things).  Beside the questions (q.s).
; The borders are asked in turns: every loop is there twice, for either border set, so who is beside the picture costs no change of border.  GPL-2.0-or-later
; in: edge = the borders.  out: sdist, t_pic of those that stand still; cand, cdis, scn = the others in the picture; tfar = who is farther is not shown
.export sieve
; roughly how far thing X is, 64 units -> A
.macro  WAY
        lda     txh,x
        sec
        sbc     px+2
        bcs     :+
        eor     #$FF
:       sta     m0
        lda     tyh,x
        sec
        sbc     py+2
        bcs     :+
        eor     #$FF
:       clc
        adc     m0
        ror
.endmacro
; those that stand still, from place Y down; border e is set.  They keep their places: what is beside the picture has no picture for this view, and gives up its place first
.macro  STILLS  e, f, me, other, end
        .local  see, kx, kv, ke, kh, ks, in
me:     lda     t_flag-1,y              ; hidden behind a wall in the last answers: only now and then, near ones more often
        and     #HID
        beq     kv
        lda     sdist-1,y               ; TRY views of eight, far away of 16, others in other views
        and     #TRIAL - 1
        cmp     #NEARB                  ; (carry: far)
        lda     #7
        bcc     :+
        lda     #15
:       sta     m0
        tya
        clc
        adc     scp
        and     m0
        cmp     #TRY
        bcc     ke
kx:     lda     sdist-1,y
        ora     #$80
        sta     sdist-1,y
        lda     #$FF
        sta     t_pic-1,y
        dey
        bne     me
        jmp     end
kv:     tya                             ; asked every second time; what is shown every time when the player turns fast
        eor     scp
        lsr
        bcs     ke
        lda     sdist-1,y
        cmp     #$FF
        beq     ks
        lda     calm
        beq     ke
        lda     kpic-1,y
        sta     t_pic-1,y
        inc     nleft
ks:     dey
        jne     me
        jmp     end
kh:     lda     t_flag-1,y              ; (beside the picture: when it comes back it counts as seen)
        and     #<~HID
        sta     t_flag-1,y
        lda     #$FF
        sta     t_pic-1,y
        sta     sdist-1,y
        bne     ks
ke:     ldx     sid-1,y
        BEFORE  kh, $FF
        BORDER  f
        INSIDE  in, $FF
        WAY
        sta     sdist-1,y
        lda     t_flag-1,y
        and     #HID
        beq     see
        lda     sdist-1,y
        ora     #TRIAL
        sta     sdist-1,y
see:    lda     kpic-1,y
        sta     t_pic-1,y
        inc     nleft
        dey
        jne     other
        jmp     end
in:     lda     t_flag-1,y
        and     #<~HID
        sta     t_flag-1,y
        lda     #$FF
        sta     t_pic-1,y
        sta     sdist-1,y
        dey
        jne     other
        jmp     end
.endmacro
; those that walk or are falling, from entry Y down
.macro  MOVERS  e, f, me, other, end
        .local  see, lo, lh, ln, l2, put, tr
me:     ldx     act-1,y
        lda     tkind,x
        beq     ln
        sty     m3
        ldy     tsec,x
        lda     secvis,y
        beq     lo
        lda     mflag,x                 ; hidden: TRY views of eight; who is awake and near always, and counts as seen
        lsr
        bcc     see
        and     #F_AWAKE / 2
        beq     tr
        WAY
        cmp     #NEARW
        bcs     tr
        lda     mflag,x
        and     #<~F_HID
        sta     mflag,x
        bcc     see
tr:     txa
        clc
        adc     scp
        and     #7
        cmp     #TRY
        bcc     see
lh:     ldy     m3
ln:     dey
        jne     me
        jmp     end
lo:     jsr     away
        jmp     lh
see:    BEFORE  lo, $FF
        BORDER  f
        INSIDE  l2, $FF
        WAY
        lsr                             ; (before what lies about, up to twice as far)
        sta     m0
        lda     mflag,x
        lsr
        lda     m0
        bcc     put
        ora     #TRIAL
put:    jsr     noted
        ldy     m3
        dey
        jne     other
        jmp     end
l2:     jsr     away
        ldy     m3
        dey
        jne     other
        jmp     end
.endmacro
sieve:  lda     px+1
        sta     P0
        lda     px+2                    ; (top bit turned over: see BEFORE in pick.s)
        eor     #$80
        sta     P1
        lda     py+1
        sta     P2
        lda     py+2
        eor     #$80
        sta     P3
        BORDER  0
        lda     #0
        sta     scn                     ; how many of the others are in the picture,
        sta     nleft                   ; how many of those that stand still are shown
        ldy     nstat
        jeq     sv_mv
        STILLS  0, 2, sv_a, sv_b, sv_mv
        STILLS  2, 0, sv_b, sv_a, sv_mv
sv_mv:  BORDER  0
        ldy     nact
        jeq     sv_dr
        MOVERS  0, 2, sv_c, sv_d, sv_dr
        MOVERS  2, 0, sv_d, sv_c, sv_dr
sv_dr:  ANY     tkind+256-NDROP, NDROP
        jeq     @cnt
        BORDER  0
        ldx     #256-NDROP              ; dropped things
@d:     lda     tkind,x
        beq     @dn
        ldy     tsec,x
        lda     secvis,y
        beq     @dn
        BEFORE  @dn, $FF
        BORDER  2
        INSIDE  @di, $FF
        WAY
        jsr     noted
@di:    BORDER  0
@dn:    inx
        bne     @d
@cnt:   lda     scn                     ; ---- too many?
        clc
        adc     nleft
        ldy     #$FE
        sty     tfar
        cmp     #MANY + 1
        bcc     @few
        lda     #0
        ldx     #HBIN/3-1
:       sta     hist,x
        sta     hist+HBIN/3,x
        sta     hist+2*HBIN/3,x
        dex
        bpl     :-
        ldy     nstat
        beq     @h1
@h0:    ldx     sdist-1,y
        cpx     #HBIN
        bcs     :+                      ; (farther ones do not count)
        inc     hist,x
:       dey
        bne     @h0
@h1:    ldy     scn
        beq     @h3
@h2:    ldx     cdis-1,y
        cpx     #HBIN
        bcs     :+
        inc     hist,x
:       dey
        bne     @h2
@h3:    ldx     #0
        txa
        clc
@h4:    adc     hist,x
        cmp     #MANY
        bcs     @h5
        inx
        cpx     #HBIN
        bne     @h4
@h5:    stx     tfar
        ldy     nstat
        beq     @few
@h6:    txa
        cmp     sdist-1,y
        bcs     :+
        lda     sdist-1,y               ; (hidden ones keep theirs, and a trial is not refused)
        cmp     #TRIAL
        bcs     :+
        lda     #$FF
        sta     sdist-1,y
        sta     t_pic-1,y
:       dey
        bne     @h6
@few:   rts
; X is in the picture, at the distance A
noted:  ldy     scn
        cpy     #40                     ; (where hist begins)
        bcs     @r
        sta     cdis,y
        txa
        sta     cand,y
        inc     scn
@r:     rts
; X is not in the picture: its bearing anew when it comes in sight, and it counts as visible then
away:   lda     #0
        sta     mbear,x
        lda     mflag,x
        and     #<~F_HID
        sta     mflag,x
        rts
