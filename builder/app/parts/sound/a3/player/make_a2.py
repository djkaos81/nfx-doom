# SPDX-License-Identifier: GPL-2.0-or-later
"""The first ROM of the player: the nine own pieces of milestone A2 and all instruments.  make_a2.py OUT.NES [cache.pkl]"""
import sys, json, pathlib, pickle; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent)); from cart import *; import sounds
ALBUM = ("first", "cape", "lanterns", "moss", "vault", "tidewatch", "pagoda", "meridian", "showcase"); LIBRARY = pathlib.Path("library.json")
def instruments():
    O = json.load(open(LIBRARY)); O = O if isinstance(O, list) else O["instruments"]; O = O if isinstance(O, list) else list(O.values()); O = [dict(I, layers=[dict(L, ratio=1.5) if L.get("ratio") == 1.4142 else L for L in I["layers"]], about="Two bell-like voices a fifth apart that beat slowly.") if I["key"] == "ring" else I for I in O]; return sounds.instruments() + O
def info(build): return lambda total, used: [f"BUILD {build}", f"{total * 8} KB ROM, {used * 8} KB USED"]
if __name__ == "__main__":
    out = sys.argv[1]; cache = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
    if cache and cache.exists(): U = pickle.load(open(cache, "rb"))
    else:
        U = pack_units([json.load(open(f"/tmp/album/{n}.json")) for n in ALBUM]); cache and pickle.dump(U, open(cache, "wb"))
    tr = sorted([(i, k) for i, u in enumerate(U) for k in range(len(u.ids))], key=lambda x: U[x[0]].ids[x[1]]); r = link(U, browser(instruments()), tr, out, info(sys.argv[3] if len(sys.argv) > 3 else "A3-01"))
    print({k: v for k, v in r.items() if k != "labels"})
