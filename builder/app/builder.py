#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""WAD Cartridge Builder: makes an NES cartridge file from the player's own copy of DOOM1.WAD (shareware, version 1.9).
  builder.py                             the window
  builder.py DOOM1.WAD [OUT.nes]         the same in a terminal;  --workers N: programs at the same time;  --keep DIR: work there and leave everything
Nothing is sent anywhere.  The file that is made holds the player's own data and is for their own use."""
import argparse, hashlib, json, os, platform, shutil, subprocess, sys, tempfile, threading, time, zipfile
H = os.path.dirname(os.path.abspath(__file__)); NAME = 'WAD Cartridge Builder'; VERSION = '1.0'; EXPECT = json.load(open(H + '/choices/expected.json')); MAPS = ['E1M%d' % k for k in range(1, 10)]; SAVE = 'Doom.nes'
WARNING = 'Doom has flashing light. Firing the pistol without a break lights up to three quarters of the screen two to three times a second. Hits turn the whole picture red for a moment, some rooms flicker, and close fireballs fill the screen with bright red.'
class Trouble(Exception): pass
class Stopped(Exception): pass
def read_wad(f):
    """the file itself, or inside a zip -> bytes; says what is wrong with another one"""
    try: b = open(f, 'rb').read()
    except OSError as e: raise Trouble('This file cannot be read: %s' % (e.strerror or e))
    if b[:2] == b'PK':
        with zipfile.ZipFile(f) as z: n = next((n for n in z.namelist() if os.path.basename(n).upper() == 'DOOM1.WAD'), None); b = z.read(n) if n and z.getinfo(n).file_size < 1 << 26 else b''
        if not b: raise Trouble('There is no DOOM1.WAD in this zip file.')
    if hashlib.md5(b).hexdigest() == EXPECT['wad_md5']: return b
    if b[:4] not in (b'IWAD', b'PWAD'): raise Trouble('This is not a WAD file. The builder needs DOOM1.WAD from the shareware version 1.9 of the game.')
    raise Trouble('This is a WAD file, but not the right one. The builder needs DOOM1.WAD from the shareware version 1.9 of the game: 4,196,020 bytes, MD5 %s. This one has %s bytes.' % (EXPECT['wad_md5'], format(len(b), ',')))
class Build:
    """say(text), step(share 0 to 1); stop() from another thread"""
    def __init__(s, wad, out, say=print, step=lambda v: None, workers=0, keep=None): s.wad, s.out, s.say, s.step, s.keep = wad, out, say, step, keep; s.workers = workers or max(1, min(8, os.cpu_count() or 2)); s.running = []; s.stopped = False; s.done = 0; s.lock = threading.Lock()
    def stop(s):
        s.stopped = True
        with s.lock:
            for p in s.running: kill(p)
    def start(s, name, *a, plain=False):
        # one way of calculating for all processors: the special ones of the newest were seen to give wrong sums in an emulator
        env = dict(os.environ, PYTHONUTF8='1', PYTHONHASHSEED='0', PYTHONNOUSERSITE='1', PYTHONPYCACHEPREFIX=s.work + '/pyc', OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1', OPENBLAS_CORETYPE='ARMV8' if platform.machine().lower() in ('arm64', 'aarch64') else 'Nehalem', TMPDIR=s.work, TEMP=s.work, TMP=s.work, W2N_TMP=s.work, M20_TMP=s.work); [env.pop(k, None) for k in ('PYTHONPATH', 'PYTHONHOME', 'WIDE', 'TIGHT', 'SKILL', 'STATE', 'MAPPER', 'N8SOUNDS')]; env.update(EXPECT.get('settings', {}))
        k = dict(creationflags=0x08000000) if os.name == 'nt' else dict(start_new_session=True); log = open(s.work + '/%s.log' % name, 'w', encoding='utf-8')
        with s.lock:
            if s.stopped: raise Stopped
            p = subprocess.Popen([python(), *([] if plain else [H + '/portable.py']), *map(str, a)], env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=s.work, **k); p.name = name; s.running.append(p); return p
    def wait(s, P):
        """until all have ended; the lines '@ text' of their logs are shown"""
        at = {p.name: 0 for p in P}; end = False
        while not end:
            end = all([p.poll() is not None for p in P])
            for p in P:
                L = [l for l in open(s.work + '/%s.log' % p.name, encoding='utf-8', errors='replace').read().split('\n')[:-1] if l.startswith('@ ')]
                for l in L[at[p.name]:]: s.say(l[2:]); s.done += 1; s.step(min(.99, s.done / STEPS))
                at[p.name] = len(L)
            if s.stopped: raise Stopped
            bad = next((p for p in P if p.poll()), None)
            if bad:
                s.stop(); t = open(s.work + '/%s.log' % bad.name, encoding='utf-8', errors='replace').read(); raise Trouble('The step "%s" ended with an error:\n%s' % (bad.name, t[-1500:]))
            if not end: time.sleep(.1)
        with s.lock: [s.running.remove(p) for p in P]
    def run(s):
        t = time.time(); b = read_wad(s.wad)
        s.work = s.keep or tempfile.mkdtemp(prefix='wadcart-'); os.makedirs(s.work, exist_ok=True); j = lambda *a: os.path.join(s.work, *a).replace('\\', '/')
        try:
            w = j('DOOM1.WAD'); open(w, 'wb').write(b); s.say('The file is the right one. Making the cartridge takes two to ten minutes.'); os.makedirs(j('sight'), exist_ok=True)
            s.wait([s.start('sight %s' % m, H + '/parts/rules/comp/level.py', 'sight', w, m, j('sight', m + '.json')) for m in MAPS]); s.say('What can be seen from where'); s.done = 1; half = max(1, s.workers // 2)
            s.wait([s.start('maps', H + '/maps.py', w, j('sight'), j('maps'), H + '/choices', s.workers, plain=True), s.start('sound', H + '/sound.py', w, j('sound'), j('soundparts'), half, plain=True)])
            s.wait([s.start('cartridge', H + '/linker.py', j('maps'), j('soundparts'), w, j('link'), j('out.nes'), plain=True)]); r = open(j('out.nes'), 'rb').read(); same = hashlib.sha256(r).hexdigest() == EXPECT['rom_sha256']
            try: open(s.out + '.new', 'wb').write(r); os.replace(s.out + '.new', s.out)
            except OSError as e: raise Trouble('The cartridge is made, but cannot be saved there: %s' % (e.strerror or e))
            s.step(1); s.say('Saved: %s (%s bytes, %d seconds).' % (s.out, format(len(r), ','), time.time() - t)); s.say('It is the same as the tested one, byte for byte.' if same else 'This is a preview: there is no tested file to compare with yet.' if not EXPECT['rom_sha256'] else 'WARNING: it is not the same as the tested one. It may still work, but please report it with the name of your computer\'s system and processor.'); return same or not EXPECT['rom_sha256']
        finally:
            for p in s.running: kill(p); p.wait()
            if not s.keep: shutil.rmtree(s.work, ignore_errors=True)
STEPS = 32; on_window = None
def kill(p):
    """a program and those it has started"""
    if p.poll() is not None: return
    if os.name == 'nt': subprocess.run(['taskkill', '/T', '/F', '/PID', str(p.pid)], capture_output=True, creationflags=0x08000000)
    else:
        import signal
        try: os.killpg(p.pid, signal.SIGKILL)
        except OSError: p.kill()
def python():
    """the one without a black window has no place to write to"""
    f = sys.executable; g = os.path.join(os.path.dirname(f), 'python.exe'); return g if os.path.basename(f).lower() == 'pythonw.exe' and os.path.exists(g) else f
def terminal(a):
    last = [None]
    def say(t): print(t, flush=True)
    b = Build(a.wad, os.path.abspath(a.out or SAVE), say, workers=a.workers, keep=a.keep and os.path.abspath(a.keep))
    say('WARNING: ' + WARNING + '\n')
    try: r = b.run(); say('\nWARNING, before you play: ' + WARNING); return 0 if r else 3
    except Trouble as e: print(e, file=sys.stderr); return 1
    except (KeyboardInterrupt, Stopped): b.stop(); print('Stopped.', file=sys.stderr); return 2
def main():
    p = argparse.ArgumentParser(description=__doc__.split('\n')[0], epilog='Without a file name the window opens.'); p.add_argument('wad', nargs='?'); p.add_argument('out', nargs='?'); p.add_argument('--workers', type=int, default=0); p.add_argument('--keep'); p.add_argument('--version', action='version', version='%s, %s' % (NAME, VERSION)); a = p.parse_args()
    if a.wad: sys.exit(terminal(a))
    try: import window
    except ImportError as e: sys.exit('The window cannot open (%s). In a terminal: give the path of DOOM1.WAD.' % e)
    window.show(sys.modules['__main__'])
if __name__ == '__main__': main()
