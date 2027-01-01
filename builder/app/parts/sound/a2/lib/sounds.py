# SPDX-License-Identifier: GPL-2.0-or-later
"""Which General MIDI set the tools use.  N8SOUNDS=free in the environment takes the set for public releases (a4/library/free: samples documented as MIT, CC0 or public domain);
otherwise the internal set, whose samples come from GeneralUser GS (its author allows any use but cannot vouch for the origin of every sample)."""
import os, json, pathlib; R = pathlib.Path(__file__).resolve().parents[2]; FREE = os.environ.get("N8SOUNDS", "") == "free"; F = R / "a4/library/free"
INSTRUMENTS, LEVELS, KITS = (F / "gs-instruments.json", F / "gs-levels.json", F / "kits.json") if FREE else (R / "a2/library/gs-instruments.json", R / "a2/importers/gs-levels.json", R / "instruments/kits.json")
MISSING = "gs027v8 gs038v1 gs056v1 gs057v1 gs060v1 gs075v24 gs080v1 gs081v1 gs081v8 gs098v1".split()                  # variations that the free soundfont does not have: the main sound of the program stands in
def instruments():
    """List of instruments; with the free set, every key of the internal one exists too."""
    L = json.load(open(INSTRUMENTS)); B = {I["key"]: I for I in L}
    return L + [dict(B[k.split("v")[0]], key=k, about="stands in for a variation that the free set does not have") for k in MISSING if k not in B] if FREE else L
def bank(): return {I["key"]: I for I in instruments()}
def levels():
    J = json.load(open(LEVELS))
    for d in J.values():
        if FREE and isinstance(d, dict): d.update({k: d[k.split("v")[0]] for k in MISSING if k not in d and k.split("v")[0] in d})
    return J
