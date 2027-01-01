#!/usr/bin/env python3
"""Assembler for the program of pl_front2.v.  Writes hdl/front.hex: 256 words of 18 bits, program and constants first, registers from 192.
Word: operation 17-13 | wait 12-11 | which corner or side 10-9 | drop low six bits 8 | address 7-0.
Jump: 17-13 | condition 12-8 | target 7-0.   DO: 17-13 | order 12-8 | address 7-0.   EMIT: 17-13 | word 1-0, or 1 in 12, word 6 or 7 by 11, side 10-9, address."""
import os, sys
OPS = "ROT LD ADD SUB LDM MUL MAC MACS MULS NEG DBL DBLE NORM DIVI DIVS DIVZ STL STH STX BR MULH MULH2 HST DO EMIT".split()
CONDS = "ALWAYS NEG POS BACK NOTNEAR SKIP WASNEG MORE NEARC SECOND REJECT DIR AGAIN NONE LAST FRONT NOTFRONT NOTFAR FULLUP".split()
DO = "FLAG SIDE WAY FETCH FETCHB REST PUSH POP SEC1 SEC0 COUNT START STEP LDA COLS CLEAR TAKEN DONE NEXTH HIDH HIDL HIDX NIB FLAGS ROT4 ROT3 ROT5 LIFT CAPS ZEROH BEGINV".split()
STACK, REC = 224, 208; R = {f"R{i}": REC + i for i in range(10)}; free = [207] + list(range(218, 224)) + [246, 247, 253, 255]
CAM = "EX EZ EY SN CS SX SZ DXH DZH".split(); TMP = "AX AZ BX BZ DX DZ ZA XA CN L H T P D0X D0Z XC".split()
# the camera lies at 198 to 206 and the record at 208 to 217 for the loader (mapper_m19.v); AX AZ BX BZ and L H lie so that one address bit chooses the second one
fixed = {"AX": 248, "AZ": 249, "BX": 250, "BZ": 251, "L": 252, "H": 254, "EX": 198, "EZ": 199, "EY": 200, "SN": 201, "CS": 202, "SX": 203, "SZ": 204, "DXH": 205, "DZH": 206, "DX": 196, "DZ": 197}; used = set(fixed.values()); it = (a for a in free if a not in used)
SYM = dict(R); SYM.update(fixed)
for n in CAM + TMP:
    if n not in SYM: SYM[n] = next(it)
SRC = r"""
        DO ZEROH
; 1/height for the picture whose walls are ready
RH:     MULH K1
        DO FLAG
        BR POS a1
        NEG
a1:     STL T
        LD K65536
        DBL 19
        DIVI T
        BR BIG a2
        DBL 5
a2:     DBL 7
        HST 1
        DO NEXTH
        BR MORE RH
        DO TAKEN
        DO CLEAR
; heights above the eye, 3/128 m pushed away from it, times 183 / 16
        DO ZEROH
HK:     MULH2 K1
        SUB EY
        BR NEG b1
        ADD K96
        BR ALWAYS b2
b1:     SUB K96
b2:     DBL 7
        STH T
        LDM T
        MUL K183
        DBL 8
        HST 3
        DO NEXTH
        BR MORE HK
        LD K0
        STL P
        DO FETCH
; a node: its corners against the eye, twice the area between it and the eye tells the side
NODE:   DO SEC0
n1:     LD R0+z s
        SUB EX+z
        STL AX+z
        LD R2+z s
        SUB EX+z
        STL BX+z
        SUB AX+z
        STL DX+z
        BR SECOND n2
        DO SEC1
        BR ALWAYS n1
n2:     LDM DZ
        MUL AX
        LDM DX
        MACS AZ
        BR POS c1
        DO SIDE
        BR ALWAYS NODE
c1:     NORM
        STH CN
        DO FLAGS R4
        BR BACK PROC
        BR NOTNEAR PROC
        LD P
        DO PUSH
        ADD K64
        BR FRONT c2
        ADD R4 mask
c2:     STL P
        DO FETCH
        BR ALWAYS NODE
; project
PROC:   BR SKIP FAR
        DO SEC0
CORNER: LDM SN
        MULS AX+c
        LDM CS
        MACS AZ+c
        STH ZA
        LDM CS
        MUL AX+c
        LDM SN
        MACS AZ+c
        STH XA
        LD ZA
        SUB K25
        DO FLAG
        LD XA
        DO FLAG
        BR NEARC d1
        LDM XA
        MUL K320
        LDM ZA
        MAC K257
        BR NEG d2
        MACS K512
        BR POS d3
        MAC K512
        DBL 8
        DIVI ZA
        BR ALWAYS d4
d1:     BR SECOND d3
d2:     LD K0
        BR ALWAYS d4
d3:     LD K256
d4:     STL L+c
        BR SECOND d5
        DO SEC1
        BR ALWAYS CORNER
d5:     BR REJECT FAR
        LD H
        SUB L
        SUB K1
        BR NEG FAR
        DO COUNT
; now it needs heights and textures too
        DO REST
; step of 1/distance a column
        LDM DZ
        MUL SX
        LDM DX
        MACS SZ
        DO WAY
        BR POS e1
        NEG
e1:     DIVS CN
        EMIT 3
        DBLE
        DO STEP
        LD L
        BR DIR e2
        BR ALWAYS e3
e2:     LD H
        SUB K1
e3:     STL XC
        DO START
; 1/distance at column XC
VALUE:  LDM XC
        LD DXH
        DBL 5
        MAC SX
        DBL 6
        STH D0X
        LD DZH
        DBL 5
        MAC SZ
        DBL 6
        STH D0Z
        LDM DZ
        MUL D0X
        LDM DX
        MACS D0Z
        BR POS f1
        LD K0
f1:     DIVZ CN
        BR AGAIN OUT
        DBLE
        DBL 4
        DO LDA
        DO HIDH R5
        DO HIDL R5
        DO HIDH R6
        DO HIDH R7
        DO HIDL R6
        DO HIDL R7
        DO COLS
        BR NONE FAR
        STX XC
        BR ALWAYS VALUE
OUT:    ROT 4
        DO LIFT
        ROT 3
        DO LIFT
        ROT 5
        EMIT 2
        EMIT 6 R8+f
        EMIT 7 R9+f
        EMIT 0
FAR:    BR LAST END
        BR NOTFAR UP
        LD P
        ADD K64
        BR NOTFRONT g1
        ADD R4 mask
g1:     STL P
        DO FETCH
        BR ALWAYS NODE
UP:     BR EMPTY END
        DO POP
        STL P
        DO FETCHB
        BR ALWAYS NODE
END:    DO DONE
"""
CONDS += ["EMPTY", "BIG"]; CONST = {"K0": 0, "K1": 1, "K96": 96, "K25": 25, "K64": 64, "K183": 183, "K256": 256, "K257": 257, "K320": 320, "K512": 512, "K65536": 65536}
def build():
    L, lab = [], {}
    for s in SRC.split("\n"):
        s = s.split(";")[0].rstrip()
        if not s: continue
        if ":" in s: n, s = s.split(":"); lab[n.strip()] = len(L)
        if s.split(): L.append(s.split())
    n = len(L); sym = dict(SYM)
    for i, k in enumerate(CONST): sym[k] = n + i
    assert n + len(CONST) <= 196, n + len(CONST)
    names = [c for c in dict.fromkeys(CONDS) if any(l[0] == "BR" and l[1] == c for l in L)]; assert len(names) <= 32, len(names)
    dos = [d for d in DO if any(l[0] == "DO" and l[1] == d for l in L)]; assert len(dos) <= 32; out = []; assert len(set(sym[k] for k in list(SYM))) == len(SYM)
    q1 = ("LD", "ADD", "SUB"); prod = ("MUL", "MAC", "MACS", "MULS", "MULH", "MULH2"); now = ("NEG", "DBL", "DBLE", "NORM", "DIVI", "DIVS", "DIVZ", "STL", "STH", "HST", "EMIT", "BR", "DO", "ROT")
    for i, l in enumerate(L):
        op = l[0]; nx = L[i + 1][0] if i + 1 < n else "DO"; w = 0; o = OPS.index(op) << 13        # operations with a register change the sum a clock later, products two; `now` looks at it at once
        if op in q1 and nx in now: w = 1
        if op in prod: w = 2 if nx in now else 1 if nx in q1 else 0
        o |= w << 11; arg = []
        if op == "BR": o |= names.index(l[1]) << 8 | lab[l[2]]
        elif op == "DO": o |= dos.index(l[1]) << 8 | (sym[l[2]] if len(l) > 2 else 0)
        elif op == "EMIT": arg = l[2:]; o |= 4096 | (int(l[1]) & 1) << 11 if arg else int(l[1])
        elif op in ("DBL", "ROT"): o |= int(l[1]) - 1
        elif op == "HST": o |= int(l[1])
        else: arg = l[1:]
        if arg:
            m = arg[-1] in ("mask", "s"); q = arg[0].split("+"); s = {"z": 1, "f": 2, "c": 3}[q[1]] if len(q) > 1 else 0; o |= m << 8 | s << 9 | sym[q[0]]
        out.append(o)
    return L, out + [v & 0x3FFFF for v in CONST.values()], sym, names, dos, lab
if __name__ == "__main__":
    L, out, sym, names, dos, lab = build(); here = os.path.dirname(os.path.abspath(__file__))
    open(os.path.join(here, "front.hex"), "w").write("\n".join("%05x" % v for v in out + [0] * (256 - len(out))) + "\n")
    print(len(L), "instructions,", len(CONST), "constants;", len(names), "conditions", names, len(dos), "orders", dos)
    with open(os.path.join(here, "front.vh"), "w") as f:
        f.write("// written by front.py\n")
        for i, o in enumerate(OPS): f.write("localparam [4:0] O_%s = %d;\n" % (o, i))
        for i, o in enumerate(names): f.write("localparam [4:0] C_%s = %d;\n" % (o, i))
        for i, o in enumerate(dos): f.write("localparam [4:0] D_%s = %d;\n" % (o, i))
    import json; json.dump({k: v for k, v in sym.items() if k not in CONST}, open(os.path.join(here, "front.json"), "w"))
