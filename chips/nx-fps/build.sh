#!/bin/bash
# build.sh OPENFIRMWARE OUT : makes OUT/173.RBF, the chip NX-FPS (mapper 753) for the EverDrive N8.  SPDX-License-Identifier: GPL-3.0-or-later
# OPENFIRMWARE: a checkout of OpenFirmware at tag v1.3.0-beta6 (e5528ef); nothing is written into it.  OUT: an empty or new folder.
# QUARTUS: folder of Quartus II 13.0sp1 (the one with bin/quartus_sh); without it quartus_sh is taken from the PATH.
set -e; [ $# = 2 ] || { sed -n 2,4p "$0"; exit 2; }
N=173; WANT=2c88a3c05c6437a4ce1c9da297eba27dd0b23f264c61e8f7672a8a236c31a934
here=$(cd "$(dirname "$0")" && pwd); of=$(cd "$1" && pwd); mkdir -p "$2"; out=$(cd "$2" && pwd); [ -z "$(ls -A "$out")" ] || { echo "$out is not empty"; exit 2; }
q=${QUARTUS:+$QUARTUS/bin/quartus_sh}; q=${q:-$(command -v quartus_sh || true)}; [ -x "$q" ] || { echo "quartus_sh not found: set QUARTUS"; exit 2; }
w=$out/work; mkdir -p "$w/hdl/quartus"; cp -r "$of/hdl/rtl" "$of/hdl/tools" "$w/hdl/"; cp "$of"/hdl/quartus/n8_nrom.* "$w/hdl/quartus/"; cd "$w"
patch -s -p1 < "$here/openfirmware/n8.patch"
cp "$here"/hdl/*.v "$here"/hdl/front.vh "$here"/nx-audio/*.v hdl/rtl/; cd hdl
N8_MACROS="M19 M19_SEEN M19_IRQ" python3 -I tools/gen_qsf.py $N > /dev/null; p=quartus/rbf$N; cat "$here/settings.qsf" >> $p/n8_$N.qsf; cp "$here"/hdl/{front.hex,recip.hex,front.vh} $p/; cd $p
export QUARTUS_64BIT=1; "$q" --64bit --flow compile n8_$N > build.log 2>&1 || { grep -E "^ *Error" build.log | head; exit 1; }
f=output_files/n8_$N; grep "Total logic elements" $f.fit.summary; echo "smallest reserve: $(grep -oP 'Worst-case (setup|hold) slack is \K\S+' $f.sta.rpt | sort -g | head -1) ns"
cp $f.rbf "$out/$N.RBF"; cd "$out"; sha256sum $N.RBF; [ "$(sha256sum < $N.RBF)" = "$WANT  -" ] && echo "the same file as the release" || { echo "NOT the file of the release ($WANT)"; exit 1; }
