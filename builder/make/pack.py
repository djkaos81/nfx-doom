#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""pack.py SYSTEM [ADD] : one folder with everything, and its archive -> build/out/.  After native.py.  Needs zstd.
runtime.json: the Python of conda-forge, numpy and mido, with their checksums.  ADD: a folder whose files are laid over app/ (for tests)."""
import hashlib, io, json, os, re, shutil, stat, subprocess, sys, tarfile, time, zipfile
HERE=os.path.dirname(os.path.abspath(__file__)); TREE=os.path.dirname(HERE); W=TREE+'/build'; V='1.0'
t=sys.argv[1]; win='windows' in t; mac='macos' in t; NAME='WAD Cartridge Builder'; base=W+'/out/'+time.strftime('%H%M%S')+'-'+t; top='wad-cartridge-builder-%s-%s'%(V,t); root=base+'/'+top; os.makedirs(root)
inner=root+('/%s.app/Contents/Resources'%NAME if mac else ''); R=inner+'/runtime'; A=inner+'/app'; os.makedirs(R); N=inner+'/licenses'; os.makedirs(N)
# ---- Python: only what is needed, nothing changed inside the files
lib='Lib' if win else 'lib/python3.13'
NO=re.compile(r'(^|/)(test|tests|idlelib|ensurepip|turtledemo|lib2to3|pydoc_data|__pycache__|config-3\.13[^/]*|include|Include|share|conda-meta|etc|venv|unittest|sqlite3|curses|dbm|demos|images|msgs|tzdata|pkgconfig|cmake|man|Scripts|site-packages|ssl|site|_pyrepl|wsgiref|xmlrpc|nmakehlp)(/|$)|\.(a|la|lib|h|pdb|pc)$|(_sqlite3|_ssl|_hashlib|_curses|_curses_panel|readline|_dbm|_gdbm|_uuid|_test\w*|_ctypes_test|_xxtest\w*|xx\w*|sqlite3)\.(cpython|pyd|cp313)|turtle\.py$|^bin/(?!python3)|sqlite3\.dll|Library/bin/(wish|tclsh)|lib(tclstub|tkstub)|tclConfig|tkConfig|libasan|libubsan|libtsan|liblsan|libhwasan|libquadmath|libitm|libssp|libatomic|venv(launcher|wlauncher)|(^|/)py(3)?\.exe|(vcamp140|vccorlib140|concrt140|vcruntime140_threads|msvcp140_\w+)\.dll')
KEEPD=re.compile(r'(^|/)(lib|Library|Library/lib|Library/bin|bin|DLLs)/|^[^/]+$|^Lib/')
def member(m):
    n=m.name.lstrip('./')
    if NO.search(n) or not KEEPD.search(n) or '..' in n.split('/') or n.startswith('/'): return None
    return n
def get(v):
    f=W+'/downloads/'+v['sha256'][:12]+'-'+os.path.basename(v['url'])
    if not os.path.exists(f):
        os.makedirs(W+'/downloads',exist_ok=True); q=f+'.%d'%os.getpid(); subprocess.run(['curl','-sSfL','--retry','3','-m','200','-o',q,v['url']],check=True); os.replace(q,f)
    assert hashlib.sha256(open(f,'rb').read()).hexdigest()==v['sha256'],f; return f
def conda(f):
    with zipfile.ZipFile(f) as z:
        b=z.read(next(n for n in z.namelist() if n.startswith('pkg-'))); i=z.read(next(n for n in z.namelist() if n.startswith('info-')))
    un=lambda b: tarfile.open(fileobj=io.BytesIO(subprocess.run(['zstd','-dc'],input=b,capture_output=True,check=True).stdout))
    with un(b) as T:
        for m in T.getmembers():
            n=member(m)
            if not n or m.isdir(): continue
            p=R+'/'+n; os.makedirs(os.path.dirname(p),exist_ok=True)
            if m.issym():
                assert not m.linkname.startswith('/') and '..' not in m.linkname.split('/')[1:],m.linkname; os.symlink(m.linkname,p)
            else:
                q=m if m.isfile() else T.getmember(m.linkname); open(p,'wb').write(T.extractfile(q).read()); os.chmod(p,0o755 if m.mode&0o111 else 0o644)
    q=os.path.basename(f)[13:].rsplit('-',2)[0]
    with un(i) as T:
        for m in T.getmembers():
            if m.isfile() and '/licenses/' in m.name: open(N+'/'+q+'--'+os.path.basename(m.name),'wb').write(T.extractfile(m).read())
S=[(v,get(v)) for v in json.load(open(HERE+'/runtime.json'))[t]]
for v,f in S:
    if f.endswith('.conda'): conda(f)
# ---- numpy and mido
sp=R+'/'+lib+'/site-packages'; os.makedirs(sp,exist_ok=True); import glob
for f in [f for _,f in S if f.endswith('.whl')]:
    with zipfile.ZipFile(f) as z:
        for i in z.infolist():
            n=i.filename; q=os.path.basename(f)[13:].split('-')[0]
            if '/licenses/' in n.lower() or os.path.basename(n).startswith('LICENSE'): open(N+'/'+q+'--'+n.split('licenses/')[-1].replace('/','_'),'wb').write(z.read(i)); continue
            if n.endswith('/') or re.search(r'(^|/)(tests?|include|f2py|distutils|_pyinstaller|testing|doc|typing/tests)/|^mido/scripts/|\.(a|lib|pyi|h|c)$|_tests\.|simd_tests|^[^/]*\.data/',n) and not re.search(r'numpy/(testing/|f2py/__init__|typing/)',n): continue
            if '..' in n.split('/') or n.startswith('/'): raise SystemExit(n)
            p=sp+'/'+n; os.makedirs(os.path.dirname(p),exist_ok=True); open(p,'wb').write(z.read(i))
# ---- our program
shutil.copytree(TREE+'/app',A,ignore=shutil.ignore_patterns('__pycache__')); shutil.copytree(W+'/native/'+t,A+'/bin',ignore=shutil.ignore_patterns('*.pdb'))
if len(sys.argv)>2: shutil.copytree(sys.argv[2],A,dirs_exist_ok=True)
shutil.copyfile(W+'/cc65/LICENSE',N+'/cc65--LICENSE')
shutil.copyfile(TREE+'/SOUND-LICENSES.md',N+'/SOUND-LICENSES.md')
for f in ('README.md','LICENSE','LICENSES-THIRD-PARTY.md'): os.path.exists(TREE+'/'+f) and shutil.copyfile(TREE+'/'+f,root+'/'+f)
def script(p,s): open(p,'w',newline='\r\n' if win else '\n').write(s); os.chmod(p,0o755)
SH='#!/bin/sh\n# SPDX-License-Identifier: GPL-2.0-or-later\n# without a file: the window; with one: DOOM1.WAD [OUT.nes]\n'
if win:
    subprocess.run([sys.executable,'-m','ziglang','cc','-target','x86_64-windows-gnu','-O2','-s','-municode','-Wl,--subsystem,windows',TREE+'/native/start.c','-o',root+'/%s.exe'%NAME],check=True); script(root+'/wadcart.cmd','@"%~dp0runtime\\python.exe" "%~dp0app\\builder.py" %*\n')
    for f in glob.glob(root+'/*.pdb'): os.unlink(f)
elif mac:
    M=root+'/%s.app/Contents/MacOS'%NAME; os.makedirs(M); script(M+'/wadcart',SH+'d=$(cd "$(dirname "$0")/../Resources" && pwd)\nexport TCL_LIBRARY="$d/runtime/lib/tcl8.6" TK_LIBRARY="$d/runtime/lib/tk8.6" PYTHONDONTWRITEBYTECODE=1\nexec "$d/runtime/bin/python3.13" -s "$d/app/builder.py" "$@"\n')
    open(M+'/../Info.plist','w').write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">\n<plist version="1.0"><dict><key>CFBundleName</key><string>%s</string><key>CFBundleIdentifier</key><string>io.github.djkaos81.wadcart</string><key>CFBundleExecutable</key><string>wadcart</string><key>CFBundlePackageType</key><string>APPL</string><key>CFBundleShortVersionString</key><string>1.0</string><key>CFBundleVersion</key><string>1</string><key>LSMinimumSystemVersion</key><string>11.0</string><key>NSHighResolutionCapable</key><true/><key>LSArchitecturePriority</key><array><string>%s</string></array></dict></plist>\n'%(NAME,'arm64' if 'arm64' in t else 'x86_64'))
else: script(root+'/wadcart',SH+'d=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)\nexport TCL_LIBRARY="$d/runtime/lib/tcl8.6" TK_LIBRARY="$d/runtime/lib/tk8.6" PYTHONDONTWRITEBYTECODE=1\nexec "$d/runtime/bin/python3.13" -s "$d/app/builder.py" "$@"\n')
# ---- archive
size=sum(os.lstat(os.path.join(d,f)).st_size for d,_,F in os.walk(root) for f in F)
if win or mac:
    a=base+'/'+top+'.zip'
    with zipfile.ZipFile(a,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for d,D,F in os.walk(root):
            for f in sorted(F+[x for x in D if os.path.islink(d+'/'+x)]):
                p=d+'/'+f; s=os.lstat(p); i=zipfile.ZipInfo(os.path.relpath(p,base),(2026,12,28,0,0,0)); i.create_system=3; i.external_attr=(s.st_mode&0xffff)<<16; i.compress_type=zipfile.ZIP_DEFLATED; z.writestr(i,os.readlink(p) if stat.S_ISLNK(s.st_mode) else open(p,'rb').read())
else:
    a=base+'/'+top+'.tar.gz'
    with tarfile.open(a,'w:gz') as T: T.add(root,top,filter=lambda m:(setattr(m,'uid',0),setattr(m,'gid',0),setattr(m,'uname',''),setattr(m,'gname',''),m)[-1])
print(a,'%.1f MB unpacked, %.1f MB'%(size/1e6,os.path.getsize(a)/1e6))
