# SPDX-License-Identifier: GPL-2.0-or-later
"""Tiles, colours and the six screens of the N8 sound module.  Text tiles are ASCII - 32: plain, + $40 black on the orange display, + $80 black on grey (cursor)."""
FONT = """ 00000000 !00005F0000 "0007000700 #147F147F14 &3649552250 *14083E0814 ;0056360000 <0814224100 =1414141414 >0041221408 ?0201510906 -0808080808 .0060600000 ,0050300000 :0036360000 /2010080402 %2313086462 '0005030000 +08083E0808 (001C224100 )0041221C00
03E5149453E 100427F4000 24261514946 32141454B31 41814127F10 52745454539 63C4A494930 70171090503 83649494936 9064949291E
A7E1111117E B7F49494936 C3E41414122 D7F4141221C E7F49494941 F7F09090901 G3E4149497A H7F0808087F I00417F4100 J2040413F01 K7F08142241 L7F40404040 M7F020C027F N7F0408107F O3E4141413E P7F09090906 Q3E4151215E R7F09192946 S4649494931 T01017F0101 U3F4040403F V1F2040201F W3F4038403F X6314081463 Y0708700807 Z6151494543"""
LCD, GREY, MET0, BAR0, PRG0, PRG1 = 0x40, 0x80, 0xC0, 0xC5, 0xCA, 0xCB; LISTLEN = 7
at = lambda r, c: 0x2000 + 32 * r + c
POS = dict(NUMAT=at(6, 3), SRCAT=at(7, 6), STATEAT=at(8, 3), TIMEAT=at(8, 18), LENAT=at(8, 24), PROGAT=at(9, 3), PLAYMET=at(10, 5), LISTAT=at(19, 2), CHANAT=at(5, 2), INSTAT=at(6, 3), PHRAT=at(12, 3), KEYAT=at(13, 7), INSTMET=at(15, 5), MIXAT=at(6, 3), MIXMET=at(18, 5), DIAGAT=at(6, 23), CALAT=at(6, 3), CALVAL=at(15, 13))
PAL = [0x0F, 0x10, 0x27, 0x17, 0x0F, 0x30, 0x2C, 0x1C, 0x0F, 0x10, 0x27, 0x17, 0x0F, 0x10, 0x27, 0x17] * 2
def glyphs():
    G = {}
    for x in FONT.split():
        if len(x) == 11: h = bytes.fromhex(x[1:]); G[x[0]] = [sum(((h[c] >> y) & 1) << (7 - c) for c in range(5)) for y in range(7)] + [0]
    for k, v in G.items():
        thin = k in "MW#&%*"; G[k] = [(r | (r >> 1)) if not thin else r for r in v]                                                # two dots wide, so that a television shows full strokes
    return G
def tile(px): return bytes(sum((px[y][x] & 1) << (7 - x) for x in range(8)) for y in range(8)) + bytes(sum((px[y][x] >> 1) << (7 - x) for x in range(8)) for y in range(8))
def chr_rom():
    G = glyphs(); T = [bytes(16)] * 512
    for i in range(64):
        g = G.get(chr(32 + i), [0] * 8); bit = [[g[y] >> (7 - x) & 1 for x in range(8)] for y in range(8)]; T[i] = tile(bit); T[LCD + i] = tile([[0 if b else 2 for b in r] for r in bit]); T[GREY + i] = tile([[0 if b else 1 for b in r] for r in bit])
    for n in range(5): T[MET0 + n] = tile([[2 if x == 7 else 0 if y >= 8 - 2 * n else (3 if y & 1 else 2) for x in range(8)] for y in range(8)]); T[BAR0 + n] = tile([[2 if y in (0, 7) else 0 if x < 2 * n else (3 if x & 1 == 0 else 2) for x in range(8)] for y in range(8)])
    for k, c in ((PRG0, 3), (PRG1, 0)): T[k] = tile([[c if 2 <= y <= 5 and x < 7 else 2 for x in range(8)] for y in range(8)])
    r = [2, 1, 0, 0, 0, 0, 0, 0]; r = [4, 2, 1, 1, 0, 0, 0, 0]
    corner = [[2 if x >= r[y] else 0 for x in range(8)] for y in range(8)]; T[0xCC] = tile(corner); T[0xCD] = tile([q[::-1] for q in corner]); T[0xCE] = tile(corner[::-1]); T[0xCF] = tile([q[::-1] for q in corner[::-1]])
    T[0xD0] = tile([[1 if y == 3 else 0 for x in range(8)] for y in range(8)])
    return b"".join(T)
class Screen:
    def __init__(s, page, lcd): s.t = [[0] * 32 for _ in range(30)]; s.a = [[0] * 16 for _ in range(15)]; s.page = page; s.lcd(*lcd); s.head()
    def text(s, r, c, x, off=0):
        for i, ch in enumerate(x): s.t[r][c + i] = ord(ch) - 32 + off
        assert c + len(x) <= 31, x
    def lcd(s, r0, r1):
        for r in range(r0, r1 + 1):
            for c in range(1, 31): s.t[r][c] = LCD
        s.t[r0][1], s.t[r0][30], s.t[r1][1], s.t[r1][30] = 0xCC, 0xCD, 0xCE, 0xCF
    def head(s):
        s.text(2, 2, "N8 SOUND MODULE"); s.text(2, 21, "16+5 VOICE"); c = 2
        for i, n in enumerate(("PLAY", "CHAN", "INST", "MIX", "DIAG", "CAL")): s.text(3, c, n, LCD if i == s.page else 0); c += len(n) + 1
        for x in range(16): s.a[1][x] = 1
    def legend(s, r): s.text(r, 5, "1234567890123456 SSTD", LCD)
    def bytes(s):
        a = bytes(sum((s.a[min(14, 2 * y + (q >> 1))][2 * x + (q & 1)]) << (2 * q) for q in range(4)) for y in range(8) for x in range(8)); return bytes(x for r in s.t for x in r) + a
def screens(info):
    P = []; s = Screen(0, (5, 17)); s.text(8, 23, "/", LCD); s.legend(16); s.text(26, 2, "A PLAY  B REPEAT  START PAUSE"); s.text(27, 2, "SELECT NEXT PAGE"); P.append(s)
    s = Screen(1, (4, 25)); [s.text(5 + i, 2, f"{i % 16 + 1:02d}" if i < 16 else ["S1", "S2", "TR", "DR"][i - 16], LCD) for i in range(20)]; s.text(26, 2, "A MUTE  B SOLO  START PAUSE"); s.text(27, 2, "SELECT NEXT PAGE"); P.append(s)
    s = Screen(2, (5, 22)); s.text(13, 3, "KEY", LCD); s.legend(21); s.text(24, 2, "LEFT/RIGHT INSTRUMENT, B +8"); s.text(25, 2, "UP/DOWN PHRASE, B OCTAVE"); s.text(26, 2, "A PLAY  START STOP"); s.text(27, 2, "SELECT NEXT PAGE"); P.append(s)
    s = Screen(3, (5, 25)); [s.text(6 + 2 * i, 5, x, LCD) for i, x in enumerate(("CARTRIDGE", "CONSOLE", "DRUMS", "CARTRIDGE LEVEL", "CONSOLE LEVEL", "RESET ALL"))]; s.legend(24); s.text(26, 2, "ARROWS OR A CHANGE"); s.text(27, 2, "START PAUSE  SELECT NEXT PAGE"); P.append(s)
    s = Screen(4, (5, 24)); [s.text(6 + i, 3, x, LCD) for i, x in enumerate(("PROCESSOR NOW", "PROCESSOR AVERAGE", "PROCESSOR MOST", "LATE PICTURES", "VOICES NOW", "VOICES MOST", "WAVEFORMS USED", "MEMORY CHECKS", "MEMORY ERRORS", "RUNNING", "FPGA FILE"))]; [s.text(18 + i, 3, x[:27], LCD) for i, x in enumerate(info)]; s.text(26, 2, "A CLEARS  START PAUSE"); s.text(27, 2, "SELECT NEXT PAGE"); P.append(s)
    s = Screen(5, (5, 23)); [s.text(6 + i, 5, x, LCD) for i, x in enumerate(("CONSOLE AND CARTRIDGE", "CARTRIDGE 440 HZ", "CONSOLE 440 HZ", "VOLUME STEPS", "SWEEP 55 HZ TO 3 KHZ", "ALL 16 VOICES", "NOISE", "TONE WHILE LOADING"))]; s.text(15, 3, "VALUE", LCD)
    [s.text(17 + i, 3, x, LCD) for i, x in enumerate(("TEST 1: CHANGE THE VALUE", "UNTIL BOTH ARE EQUALLY LOUD", "A CONSOLE, B CARTRIDGE", "TEST 4: A HOLDS THE STEP", "TEST 6: A FULL, B NORMAL"))]; s.text(25, 2, "UP/DOWN TEST"); s.text(26, 2, "LEFT/RIGHT VALUE"); s.text(27, 2, "SELECT NEXT PAGE"); P.append(s)
    return b"".join(x.bytes() for x in P)
