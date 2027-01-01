# SPDX-License-Identifier: GPL-2.0-or-later
"""In place of numba, which the builder does without: functions stay Python; the one that would be slow is in C (fast.py)."""
def njit(f=None, **k): return f if callable(f) else (lambda g: g)
