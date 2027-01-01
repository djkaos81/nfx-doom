# Parts of others in the packages
Their full license texts lie in the folder `licenses` of each package.

| Part | What for | License |
|---|---|---|
| Python 3.13, as built by conda-forge | runs the builder | PSF License |
| Tcl/Tk 8.6 | the window | Tcl/Tk License (BSD-like) |
| NumPy 2.6, with OpenBLAS and GCC's runtime libraries | calculations | BSD-3-Clause; BSD-3-Clause; GPL-3.0 with the GCC Runtime Library Exception |
| mido 1.3 | reads notes | MIT |
| packaging 26 | needed by mido | BSD-2-Clause (chosen; also offered as Apache-2.0) |
| ca65, ld65, od65 and `longbranch.mac` of cc65 2.19 | turn my NES program into bytes | zlib License |
| bzip2, expat, libffi, liblzma, libmpdec, zlib | needed by Python | bzip2 License, MIT, MIT, 0BSD, BSD-2-Clause, zlib License |
| libgcc, libstdc++ (Linux only) | needed by Python and NumPy | GPL-3.0 with the GCC Runtime Library Exception |
| Visual C++ runtime files (Windows only) | needed by Python | Microsoft's terms for redistributable files, unchanged |

Sounds, fitted into waveforms of 32 values. Full texts: `SOUND-LICENSES.md`, also in the folder `licenses` of each package.
- Instruments and small percussion (`app/choices/music.json`, `app/parts/sound/a2/library/gs-instruments.json`, `app/parts/sound/instruments/kits.json`): made from GeneralUser GS 2.0.3, S. Christian Collins, own free license 2.0. The sound font itself is not in here.
- Loudness of the instruments (`app/parts/sound/a2/importers/`): measured on FluidR3 GM, MIT, (C) 2000-2002, 2008 Frank Wen, (C) 2008 Toby Smithe, and on GeneralUser GS.
- Drums (`app/choices/drums.json`): Big Rusty Drums, Karoryfer Samples, CC0.

The rules of the game follow id Software's published source code (GPL-2.0-or-later). They are written anew for the NES.
