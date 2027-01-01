# WAD Cartridge Builder 1.0

Makes an NES cartridge file from **your own copy** of `DOOM1.WAD` (the free shareware version 1.9 of the game). The file runs on an original NES with an EverDrive N8 and the matching chip file (NX-FPS, mapper 753, file `173.RBF`; it is not in this package, see below), or in my emulator [MesenCE-NFX](https://github.com/djkaos81/MesenCE-NFX), which knows this chip.

> **Warning, before you play:** Doom has flashing light. Firing the pistol without a break lights up to three quarters of the screen two to three times a second. Hits turn the whole picture red for a moment, some rooms flicker, and close fireballs fill the screen with bright red.

**Where everything is:** https://github.com/djkaos81/nfx-doom
- `sd-card/EDFC/`: the chip file `MAPS/173.RBF` and my table `MAPROUT.BIN`, both for the cartridge
- `builder/`: the source of this builder
- `chips/nx-fps/`: the source of the chip

For the cartridge:
- Requires OpenFirmware, tested with 1.3.0.91 (Beta 6).
- The right chip file `EDFC/MAPS/173.RBF` has the SHA-256 `2c88a3c05c6437a4ce1c9da297eba27dd0b23f264c61e8f7672a8a236c31a934`. A `173.RBF` from an older test package is a different file and does not fit.
- An update of OpenFirmware replaces `EDFC/MAPROUT.BIN`; copy the one from the NFX Doom repository back afterwards.

The builder holds no maps, pictures, sounds or music of the game, and it does not download them. It needs no internet, no Python and no compiler. It sends nothing anywhere. **The cartridge file it makes holds data from your WAD. Keep it for yourself; the license of the WAD does not allow to pass it on.**

This project has no connection with id Software or its owners.

## Use it
| System | Start |
|---|---|
| Windows 10 and 11 | Unpack the whole zip file, then start `WAD Cartridge Builder.exe` |
| macOS 11 or newer | Unpack, then open `WAD Cartridge Builder` (one download for Apple chips, one for Intel) |
| Linux (glibc 2.28 or newer) | Unpack, then start `./wadcart`. The window needs the usual X11 library, which every desktop has |

Choose your `DOOM1.WAD` (or a zip file with it inside), choose where to save, press **Build**. It takes two to ten minutes and about 200 MB of space for a while. At the end the builder compares the result with the tested one.

**Saved games.** START pauses the game: **SAVE GAME** has six slots, **LOAD GAME** is there and in the title menu. A saved game is the map as it stands. The six slots share 7 KB; if they are full, the page says NO ROOM LEFT and the older games stay. The game also saves by itself at the start of every map, and **CONTINUE**, the first line of the title menu, goes there. There are no passwords. Press RESET before you go back to the cartridge's menu or switch to another game, so that the cartridge keeps the saves.

The cartridge keeps the saved games under the name of the file, so do not rename the file afterwards. Saved games of older test builds are not taken over.

**SCREEN**, in the title menu and in the pause: TV for a tube television, LCD/EMU for flat screens and emulators. **SOUND**, in the title menu: the music for the added sound chip (EXPANSION) or for the console's own voices (NES ONLY).

Your file must be the shareware version 1.9: 4,196,020 bytes, MD5 `f0cefca49926d00903cf57551d901abe`. Other versions are refused with a message.

**The programs are not signed.** Windows may say "Windows protected your PC": press *More info*, then *Run anyway*. macOS may refuse the first start: open *System Settings, Privacy & Security* and press *Open Anyway*. If it still refuses, type in Terminal `xattr -dr com.apple.quarantine` and a space, drag the program into the window and press Enter.

## Known limits
- A shotgun hit on a demon right in front of you can show stripes for about a tenth of a second. I found this in a simulation of the chip. It will be cured in a later version.
- In crowded fights, part of a monster or effect can be missing for a fraction of a second.

## In a terminal
    wadcart DOOM1.WAD [OUT.nes]        (Windows: wadcart.cmd; macOS: "WAD Cartridge Builder.app/Contents/MacOS/wadcart")
    --workers N    how many programs at the same time
    --keep DIR     work in this folder and leave everything there
Leaves with 0 if the result is the tested one, 3 if a file was made that differs, 1 after an error, 2 when stopped.

## Make the packages yourself
In the folder `builder/` of the repository: Python 3, `pip install ziglang==0.17.1`, git, curl, zstd. Then `python3 make/native.py SYSTEM` and `python3 make/pack.py SYSTEM`. SYSTEM: `windows-x86_64`, `macos-arm64`, `macos-x86_64`, `linux-x86_64`, `linux-aarch64`.

`app/` is the program: `builder.py`, `window.py`, and in `parts/` the tools that made the game. `app/choices/` holds my settings, see `WHAT-IT-MAKES.md`. `native/` holds the parts in C.

License: GPL-2.0-or-later, credit djkaos81. Parts of others: `LICENSES-THIRD-PARTY.md`.
