# SPDX-License-Identifier: GPL-2.0-or-later
"""linker.py NINE AUDIOPARTS WAD WORK OUT.NES : the last step, tools/flag.py of the game; the rules' maps of the nine levels are made side by side beforehand"""
import json, os, subprocess, sys
import portable
H = portable.H; GAME, RULES = H + '/parts/game', H + '/parts/rules'; MAPS = ['E1M%d' % k for k in range(1, 10)]
def early(m, nine, wad, work, J):
    """flag.py asks rulesfor.files for all maps, one after the other; what it finds in its store it does not make again"""
    import rulesfor; rulesfor.files(RULES, wad, {m: J}, work + '/early/' + m, nine)
def main():
    nine, audio, wad, work, out = map(os.path.abspath, sys.argv[1:6]); os.makedirs(work, exist_ok=True); sys.path[:0] = [GAME, GAME + '/tools']; os.environ.update(M20=H + '/parts/storage', M20_TMP=work, W2N_TMP=work, NESAUDIO=audio + '/nes'); import flag, rulesfor, fast; from wad2nes import page; fast.palettes(page); files = rulesfor.files
    def quick(repo, w, J, d, n):
        json.dump(J, open(work + '/early.json', 'w')); P = [subprocess.Popen([sys.executable, portable.ME, '-c', 'import sys, json; sys.path[:0] = sys.argv[1:4]; import linker; a = sys.argv[4:]; linker.early(a[0], *a[1:4], json.load(open(a[3] + "/early.json"))[a[0]])', H, GAME, GAME + '/tools', m, nine, wad, work], stdout=subprocess.DEVNULL) for m in MAPS]
        if any([p.wait() for p in P]): raise SystemExit('the rules of a level could not be made')
        print('@ Rules of the nine maps', flush=True); return files(repo, w, J, d, n)
    rulesfor.files = quick; sys.argv = ['flag.py', nine, audio, RULES, wad, work, out]; run = subprocess.run
    def told(c, *a, **k):
        r = run(c, *a, **k)
        if any('fit.py' in str(x) for x in c): print('@ Packed and linked', flush=True)
        return r
    subprocess.run = told; flag.main()
if __name__ == '__main__': portable.install(); main()
