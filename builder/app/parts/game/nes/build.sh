#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# build.sh DATADIR OUT.NES CHR.bin [GAMEDIR|walk] [MUSICDIR] : assembles the kernel, joins the data banks of wad2nes.rom, the game's banks and the music.  Needs cc65 and Python 3.  RATE=2: 30 views a second.  MAPPER=751: for the chip shared with the Citadel.  CHECK=1 with walk: the self-test, needs DATADIR/sums.bin (emu/record.py)
set -e
strict() { e=$("$@" 2>&1) || { echo "$e" >&2; exit 1; }; case $e in *Warning*) echo "$e" >&2; echo 'a warning counts as a fault here' >&2; exit 1;; esac; }     # a nameless label that hit the wrong place showed only as a warning
here=$(cd "$(dirname "$0")" && pwd); d=$1; b=$(mktemp -d); G=${4:-walk}; M=$5; D="-D RATE=${RATE:-2}"
[ "${MAPPER:-759}" = 759 ] || D="$D -D COMMON"
[ -n "$CHECK" ] && D="$D -D CHECK"
[ -n "$M" ] && D="$D -D MUSIC"
[ -n "$ONEPIECE" ] && D="$D -D ONEPIECE"
[ -n "$M" ] && awk '$3 ~ /^\.music_(play|state|fx|tick|stop)$/ && !x[$3]++ || $3 == ".musbank" && !x[$3]++ { print substr($3, 2) " = $" substr($2, 3) }' "$M/o.lbl" > "$b/music.inc"
# MENUS=DIR: menus in bank 3, DIR has the output of wad2nes.shell and of tools/looks.py
[ -n "$MENUS" ] && D="$D -D SHELL -I $MENUS"
# LOADS=DIR: the walls are made from the map while a level loads, DIR has the output of wad2nes.loads
[ -n "$LOADS" ] && D="$D -D LOADS"
[ "$G" = walk ] && D="$D -D WALK"
[ -f "$d/levels.bin" ] || python3 "$here/levels.py" "$b" "$d"
for f in kernel fixed; do strict ca65 $D -g -I "$b" -I "$here" -I "$d" --bin-include-dir "$b" --bin-include-dir "$d" ${M:+--bin-include-dir "$M"} -o "$b/$f.o" "$here/$f.s"; done
if [ "$G" = walk ]; then strict ca65 $D -g -I "$b" -I "$here" -I "$d" --bin-include-dir "$d" -o "$b/walk.o" "$here/walk.s"; sed -e 's/^MEMORY {/MEMORY { G: start=$8000, size=$4000, fill=yes, file="%O.g";/; s/^SEGMENTS {/SEGMENTS { GAME: load=G, type=ro;/' "$here/rom.cfg" > "$b/rom.cfg"; W=$b/walk.o; else cp "$here/rom.cfg" "$b/rom.cfg"; W=; fi
[ -n "$MENUS" ] && { strict ca65 $D -g -I "$b" -I "$here" -I "$d" -o "$b/shell.o" "$here/shell.s"; W="$W $b/shell.o"; sed -i -e 's/^MEMORY {/MEMORY { SH: start=$8000, size=$4000, file="%O.s";/; s/^SEGMENTS {/SEGMENTS { SHELL: load=SH, type=ro;/' "$b/rom.cfg"; }
[ -n "$LOADS" ] && { strict ca65 $D -D B_DATA=18 -D W_COPY -g -I "$b" -I "$LOADS" -I "$here" --bin-include-dir "$LOADS" -o "$b/load.o" "$here/load.s"; strict ca65 -g -I "$here" -o "$b/rz.o" "$here/rz.s"; W="$W $b/load.o $b/rz.o"; sed -i -e 's/^MEMORY {/MEMORY { ZL: start=$00, size=$0F, type=rw; LD: start=$8000, size=$4000, file="%O.l"; LR: start=$0580, size=$0180, type=rw;/; s/^SEGMENTS {/SEGMENTS { RZZP: load=ZL, type=zp; LOADER: load=LD, type=ro; WALLS: load=LD, type=ro; RZCOPY: load=LD, type=ro; RZ: load=LD, run=LR, type=ro, define=yes;/' "$b/rom.cfg"; }
grep -q "^music_stop" "$b/music.inc" 2>/dev/null && sed -i "s/RAM:  start=\$0345, size=\$01BB/RAM:  start=\$0347, size=\$01B9/" "$b/rom.cfg"     # the driver of 28 December, 15:05 UTC, takes two bytes more
ld65 -C "$b/rom.cfg" -Ln "${2%.*}.lab" -m "${2%.*}.map" -o "$b/fix" "$b/kernel.o" "$b/fixed.o" $W
python3 "$here/join.py" "$b/fix" "$d" "$3" "$2" "$G" "$M"; rm -rf "$b"
