#!/usr/bin/env python3
"""maprout.py MAPROUT.BIN NEW.BIN : adds this project's mappers to YOUR OWN table of OpenFirmware for the EverDrive N8.  SPDX-License-Identifier: GPL-3.0-or-later
Changes only places that are free (255). Stops, and writes nothing, if a place is used by something else. The input file is never changed. An update of OpenFirmware replaces the table: run this again on the new one."""
import os, sys
OURS = {m: m - 580 for m in (716, 734, 740, 746, 747, 753)}       # mapper: chip file NNN.RBF; keep equal to the games that are released
if len(sys.argv) != 3: sys.exit(__doc__)
b = bytearray(open(sys.argv[1], "rb").read())
if len(b) != 1024: sys.exit(f"{len(b)} bytes: not a table of OpenFirmware 1.3 (1,024 bytes)")
if os.path.exists(sys.argv[2]): sys.exit(sys.argv[2] + " exists; choose a new name")
bad = [m for m, r in OURS.items() if b[256 + m] not in (255, r)]
if bad: sys.exit(f"mapper {bad} is used by something else in your table; nothing written")
for m, r in OURS.items(): b[256 + m] = r
open(sys.argv[2], "wb").write(b); print("written:", ", ".join(f"mapper {m} = {r}.RBF" for m, r in OURS.items()))
