#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""native.py SYSTEM ... : the C parts and cc65's three tools for each system -> build/native/SYSTEM.  Needs: pip install ziglang==0.17.1, git"""
import glob, os, subprocess, sys, concurrent.futures as cf
R=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); W=R+'/build'; CC=W+'/cc65'; T={'windows-x86_64':'x86_64-windows-gnu','linux-x86_64':'x86_64-linux-gnu.2.28','linux-aarch64':'aarch64-linux-gnu.2.28','macos-x86_64':'x86_64-macos.10.13','macos-arm64':'aarch64-macos.11.0'}
L={'rz':W+'/sources/rz.c','sees':W+'/sources/sees.c','rays':R+'/native/rays.c','effects':R+'/native/effects.c','sim6502':R+'/app/parts/sound/a2/lib/sim6502.c','deal':R+'/app/parts/game/engine/deal.c','unit':R+'/native/walk.c','unit128':R+'/native/walk.c'}; MORE={'unit':['-I',W+'/sources','-DNH=64'],'unit128':['-I',W+'/sources','-DNH=128']}
def run(c):
    r=subprocess.run(c,capture_output=True,text=True); 
    return ' '.join(c[-3:])[:200]+'\n'+r.stderr[-1500:] if r.returncode else ''
def jobs(t):
    z=[sys.executable,'-m','ziglang','cc','-target',T[t],'-O2','-ffp-contract=off','-ffile-prefix-map='+R+'/=','-fmacro-prefix-map='+R+'/=','-fno-sanitize=all','-w','-s']+(['-mcpu=x86_64_v2'] if 'x86' in t else []); o=W+'/native/'+t; os.makedirs(o,exist_ok=True); J=[]
    for n,f in L.items(): J.append(z+MORE.get(n,[])+['-shared',f,'-o',o+'/'+n+'.lib']+(['-Wl,--export-all-symbols'] if 'win' in t else ['-fPIC','-lm']+(['-Wl,-install_name,@rpath/'+n+'.lib'] if 'macos' in t else [])))
    if 'win' in t:
        open(o+'/../utf8.manifest','w').write('<?xml version="1.0" encoding="UTF-8" standalone="yes"?><assembly manifestVersion="1.0" xmlns="urn:schemas-microsoft-com:asm.v1"><application><windowsSettings><activeCodePage xmlns="http://schemas.microsoft.com/SMI/2019/WindowsSettings">UTF-8</activeCodePage></windowsSettings></application></assembly>'); open(o+'/../utf8.rc','w').write('1 24 "utf8.manifest"\n'); subprocess.run([sys.executable,'-m','ziglang','rc','/fo',W+'/native/utf8.res','utf8.rc'],cwd=o+'/..',check=True)
    for n in ('ca65','ld65','od65'): J.append(z+['-I',CC+'/src/common','-DCA65_INC=""','-DLD65_LIB=""','-DLD65_OBJ=""','-DLD65_CFG=""','-DBUILD_ID="V2.19"']+sorted(glob.glob(CC+'/src/%s/*.c'%n)+glob.glob(CC+'/src/common/*.c'))+([W+'/native/utf8.res'] if 'win' in t else [])+['-o',o+'/'+n+('.exe' if 'win' in t else '')]+([] if 'win' in t else ['-lm']))
    return J
if __name__=='__main__':
    os.makedirs(W,exist_ok=True); os.path.exists(CC) or subprocess.run(['git','clone','-q','--depth','1','--branch','V2.19','https://github.com/cc65/cc65',CC],check=True)
    subprocess.run([sys.executable,R+'/native/authors_native.py',R+'/app/parts',W+'/sources'],check=True)
    with cf.ThreadPoolExecutor(4) as X:
        for r in X.map(run,[j for t in sys.argv[1:] for j in jobs(t)]): r and print(r)
    for t in sys.argv[1:]: f=W+'/native/'+t+'/walk.lib'; os.path.exists(f) and os.unlink(f)      # a by-product of the Windows linker
