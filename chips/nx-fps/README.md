# NX-FPS

Chip of the NFX NES Enhancement Chip Family for first-person games: mapper 753, chip file `173.RBF`. It runs on the original EverDrive N8 (Cyclone II EP2C5T144) with OpenFirmware, not on the N8 Pro. It finds and draws the walls, floors, ceilings and up to 12 figures of a sector map line by line, 208 or 192 lines high. It also has the 16 wavetable voices of NX-AUDIO, saved games, a line interrupt and a calculator for the program.

## Build

    git clone https://github.com/LuiskAycardi/OpenFirmware-EverDrive-N8-ChinaVersion openfirmware
    git -C openfirmware checkout v1.3.0-beta6
    QUARTUS=/path/to/13.0sp1/quartus ./build.sh openfirmware out

Needs Linux, bash, patch, Python 3 and Quartus II 13.0sp1 (Web Edition, not included). It takes a few minutes and writes `out/173.RBF`. Nothing is written into `openfirmware`. The result is always the same file:

    2c88a3c05c6437a4ce1c9da297eba27dd0b23f264c61e8f7672a8a236c31a934  173.RBF

The script compares the sum and says so if it differs. Size: 4,561 of 4,608 logic elements, all 288 logic blocks, 26 memory blocks, 22 multipliers; smallest setup reserve 1.97 ns, hold 0.22 ns. Every block is in use, so a change of the circuit may not fit.

## What lies where

| Place | Contents |
|---|---|
| `hdl/mapper_m19.v` | the mapper: banks, registers, side reads of picture memory, checks |
| `hdl/pl_front2.v`, `front.py` | the wall finder and its small program; `python3 hdl/front.py` writes `front.hex` and `front.vh` |
| `hdl/pl_walk.v`, `recip.py` | the line unit and its table of 1 / x; `python3 hdl/recip.py` writes `recip.hex` |
| `hdl/pl_runs.v`, `pl_pixel3.v`, `pl_calc.v`, `pl_rd.v`, `pl_mem.v`, `pl_sdpm.v` | figures, choice of the palette, calculator, cleaned read signal, memories |
| `nx-audio/` | the sound engine |
| `openfirmware/n8.patch` | what changes in OpenFirmware: `n8_top.v` (this mapper and NX-AUDIO in 173.RBF, one clock more before the chip answers the processor) and `gen_qsf.py` (pin settings) |
| `settings.qsf` | compiler settings: small area, seed 5 |
| `sim/page.sh` | simulation of the register page |

Pins, clock and the rest of the top level come from OpenFirmware.

## Simulation

`sim/page.sh openfirmware` needs Verilator 5 and about a minute. It checks identification, save window, line interrupt, calculator and reset, and ends with `0 wrong`. It does not draw pictures.

## State

The self-test of this chip passed on an original NES with an EverDrive N8 on 29 December 2026: 2,188 pictures compared, none wrong. It ran there under the trial number 765, with the same bytes.

## License

GPL-3.0-or-later, djkaos81. OpenFirmware belongs to its authors and has its own license file; its text in the patch stays under their terms.
