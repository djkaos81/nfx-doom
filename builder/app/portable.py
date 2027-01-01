# SPDX-License-Identifier: GPL-2.0-or-later
"""portable.py SCRIPT ARGS / -c TEXT ARGS / -m MODULE ARGS : runs one of the tools in parts/ on a computer that has neither a shell nor a compiler.
The tools were written for Linux: they call `gcc`, `sh`, `rm`, `ca65`, `ld65`, `od65` and Python itself.  Here these calls go to the programs that come with the builder; the tools themselves stay as they are."""
import builtins, concurrent.futures, multiprocessing, os, pathlib, runpy, shutil, subprocess, sys, threading
H = os.path.dirname(os.path.abspath(__file__)); BIN = os.environ.get('BUILDER_BIN') or os.path.join(H, 'bin'); EXE = '.exe' if os.name == 'nt' else ''; ME = os.path.abspath(__file__)
os.environ['CA65_INC'] = os.path.join(H, 'asminc')
if not hasattr(os, 'getuid'): os.getuid = lambda: 0
_open, _run, _popen = builtins.open, subprocess.run, subprocess.Popen
def plain_open(f, mode='r', buffering=-1, encoding=None, errors=None, newline=None, *a, **k):
    if 'b' not in mode: encoding = encoding or 'utf-8'; newline = '\n' if newline is None and mode[0] in 'wax' else newline
    return _open(f, mode, buffering, encoding, errors, newline, *a, **k)
if os.name == 'nt': shutil._winapi = None                                           # plain copying, which older Windows-like systems know too
_replace = os.replace
def replace(a, b, **k):
    """Windows does not replace a library that another program of ours has open; it is the same one"""
    try: _replace(a, b, **k)
    except PermissionError:
        if not str(b).endswith('.so') or not os.path.exists(b): raise
        os.unlink(a)
os.replace = replace
def library(c):
    """a call of the C compiler -> the library made beforehand is put where the tool wants it"""
    to = c[c.index('-o') + 1]; src = next(x for x in c if str(x).endswith('.c')); f = os.path.join(BIN, os.path.basename(str(src))[:-2] + '.lib'); t = '%s.%d-%d.so' % (to, os.getpid(), threading.get_ident()); shutil.copyfile(f, t); replace(t, to); return subprocess.CompletedProcess(c, 0, '', '')     # first under another name: a second program must never meet half a file
def rules(cwd, env):
    """build.sh of the game's rules"""
    b = os.path.join(cwd, 'build'); os.makedirs(b, exist_ok=True); k = dict(cwd=cwd, check=True, stdout=subprocess.DEVNULL); run([sys.executable, 'comp/rules.py', 'build'], **k)
    for f in ('testfix', 'q', 'game', 'fix'): run(['ca65', '-g', *env['NAMES'].split(), '-I', 'src', '-I', 'build', '-o', 'build/%s.o' % f, 'src/%s.s' % f], **k)
    run(['ld65', '-C', 'src/test.cfg', '-Ln', 'build/q.lab', '-m', 'build/q.map', '-o', os.devnull, *('build/%s.o' % f for f in ('testfix', 'q', 'game', 'fix'))], **k); return subprocess.CompletedProcess('build.sh', 0, '', '')
def run(c, *a, **k):
    if isinstance(c, str): raise SystemExit('a tool wants a shell: ' + c)
    c = [str(x) for x in c]; n = os.path.basename(c[0])
    if n in ('gcc', 'cc'): return library(c)
    if n == 'rm': [shutil.rmtree(x, ignore_errors=True) for x in c[1:] if x[0] != '-']; return subprocess.CompletedProcess(c, 0, '', '')
    if c[:2] == ['sh', 'build.sh']: return rules(k['cwd'], k['env'])
    if n in ('ca65', 'ld65', 'od65'): c[0] = os.path.join(BIN, n + EXE)
    elif c[0] == sys.executable: c[1:1] = [ME]
    if k.get('text') or k.get('universal_newlines'): k.setdefault('encoding', 'utf-8'); k.setdefault('errors', 'replace')
    if os.name == 'nt': k.setdefault('creationflags', 0x08000000)                      # no black windows
    return _run(c, *a, **k)
def check_call(c, *a, **k): return run(c, *a, check=True, **k).returncode
class Threads(concurrent.futures.ThreadPoolExecutor):
    def __init__(s, n=None, *a, **k): super().__init__(n or os.cpu_count())
    def map(s, f, *q, timeout=None, chunksize=1): return list(super().map(f, *q))
    def starmap(s, f, q, chunksize=1): return list(super().map(lambda x: f(*x), q))
def install():
    pathlib.Path.write_text = lambda s, t, *a, **k: s.write_bytes(t.encode('utf-8')); builtins.open = plain_open; subprocess.run = run; subprocess.check_call = check_call; multiprocessing.Pool = concurrent.futures.ProcessPoolExecutor = Threads
if __name__ == '__main__':
    install(); a = sys.argv[1:]; sys.path.append(H)
    if a[0] == '-c': sys.argv = ['-c'] + a[2:]; sys.path[0] = ''; exec(compile(a[1], '<text>', 'exec'), {'__name__': '__main__'})
    elif a[0] == '-m': sys.argv = a[1:]; sys.path[0] = os.getcwd(); runpy.run_module(a[1], run_name='__main__', alter_sys=True)
    else: sys.argv = a; sys.path[0] = os.path.dirname(os.path.abspath(a[0])); runpy.run_path(a[0], run_name='__main__')
