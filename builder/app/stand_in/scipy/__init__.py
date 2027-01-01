# SPDX-License-Identifier: GPL-2.0-or-later
"""In place of SciPy, which the builder does without: the few filters that the sound effects need (signal.py).  Everything else says that it is missing if something asks for it."""
def missing(name):
    def f(*a, **k): raise NotImplementedError('the builder has no ' + name)
    return f
