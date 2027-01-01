#!/bin/bash
# sim/page.sh OPENFIRMWARE : the register page of NX-FPS in simulation (Verilator 5): identification, save window, line interrupt, arithmetic, reset.  SPDX-License-Identifier: GPL-3.0-or-later
set -e; [ $# = 1 ] || { sed -n 2p "$0"; exit 2; }; r=$(cd "$1/hdl/rtl" && pwd); s=$(cd "$(dirname "$0")" && pwd); w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; cd "$s/../hdl"
verilator --cc --exe --build -O3 -Wno-fatal -Wno-lint -Wno-style --x-assign 0 --x-initial 0 -DM19 -DM19_SEEN -DM19_IRQ -CFLAGS "-DVER=47 -O2" -I. --top-module mapper_m19 -Mdir "$w" "$s/middle.vlt" {mapper_m19,pl_front2,pl_walk,pl_sdpm,pl_mem,pl_pixel3,pl_runs,pl_calc,pl_rd}.v "$r/mapper_nrom.v" "$s/tb_page.cpp" > "$w/log" 2>&1 || { grep -i error "$w/log" | head; exit 1; }
"$w/Vmapper_m19"
