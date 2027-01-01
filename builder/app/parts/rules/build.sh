#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# NAMES="-D GBANK=11 ..." build.sh : assembles the rules into raw banks (build/*.bin) and the list of names (build/q.lab).  GPL-2.0-or-later
cd "$(dirname "$0")"; mkdir -p build; python3 comp/rules.py build || exit 1
for f in testfix q game fix; do ca65 -g $NAMES -I src -I build -o build/$f.o src/$f.s || exit 1; done
ld65 -C src/test.cfg -Ln build/q.lab -m build/q.map -o /dev/null build/testfix.o build/q.o build/game.o build/fix.o
