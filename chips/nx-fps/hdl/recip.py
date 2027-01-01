#!/usr/bin/env python3
"""Writes recip.hex, the table of 1 / x for pl_walk.v: 128 words of 29 bits, {step to the next word 11, value 18}.  SPDX-License-Identifier: GPL-3.0-or-later"""
import os
f = lambda i: min(262143, ((1 << 38) // (524288 + i * 4096) + 1) // 2)
open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "recip.hex"), "w").write("".join("%x\n" % (f(i) - f(i + 1) << 18 | f(i)) for i in range(128)))
