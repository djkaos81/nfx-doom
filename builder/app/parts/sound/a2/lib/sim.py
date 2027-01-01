# SPDX-License-Identifier: GPL-2.0-or-later
"""Assembles the A2 driver with song data and runs it in the C 6502 simulator."""
import ctypes, pathlib, subprocess, tempfile, hashlib, numpy as np
R = pathlib.Path(__file__).resolve().parents[2]; SRC = R / "a2/lib/sim6502.c"; SO = pathlib.Path(tempfile.gettempdir()) / f"sim6502-{hashlib.md5(SRC.read_bytes()).hexdigest()[:10]}.so"
if not SO.exists(): subprocess.run(["gcc", "-O2", "-shared", "-fPIC", "-o", str(SO), str(SRC)], check=True)
lib = ctypes.CDLL(str(SO)); lib.run6502.restype = ctypes.c_long
class CPU:
    def __init__(s): s.m = np.zeros(65536 + 2, np.uint8); s.log = np.zeros(8192, np.uint32); s.n = ctypes.c_int(); s.bad = ctypes.c_int(); s.reg = -1; s.banks = None
    def bank(s, banks, reg): s.banks, s.reg = banks, reg                                                  # 16 KB each at $8000, chosen by a write to reg
    def call(s, pc, a=0, x=0, y=0, limit=2000000):
        lib.set_banks(s.banks.ctypes.data_as(ctypes.c_void_p) if s.banks is not None else None, s.reg)
        c = lib.run6502(s.m.ctypes.data_as(ctypes.c_void_p), pc, a, x, y, ctypes.c_long(limit), s.log.ctypes.data_as(ctypes.c_void_p), len(s.log), ctypes.byref(s.n), ctypes.byref(s.bad))
        if c < 0: raise RuntimeError(f"stopped: {'time limit' if c == -2 else hex(s.bad.value)}")
        l = s.log[:s.n.value]; return c, np.stack([l >> 8, l & 255], 1)
