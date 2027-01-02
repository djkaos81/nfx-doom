# NFX Doom
By djkaos81. Makes an NES cartridge file from **your own copy** of `DOOM1.WAD`, the free shareware version 1.9. The file runs on an original NES with an **original EverDrive N8** and my chip NX-FPS, or in my emulator.

<p align="center"><img width="500" alt="NFX Doom on a television, played on an original NES" src="pictures/on-a-real-nes.jpg" /><br /><em>Filmed from the TV: an original NES with an original EverDrive N8</em></p>

<p align="center"><strong>▶ <a href="https://www.youtube.com/watch?v=Pn4c4iMAUBw">Watch the video on YouTube</a></strong></p>

Directed and tested by djkaos81. Code, art, music and texts were made with Claude, an AI by Anthropic.

**There is no game data here**, and I do not offer a finished cartridge file. The file you make holds data from your WAD: keep it for yourself, the license of the WAD does not allow to pass it on.

> **Warning, before you play:** the game has flashing light. Firing the pistol without a break lights up to three quarters of the screen two to three times a second. Hits turn the whole picture red for a moment, some rooms flicker, and close fireballs fill the screen with bright red. If you or somebody in your family has epilepsy, ask a doctor first. Stop at once if you feel dizzy or see strangely.

## Features
- **The whole shareware episode:** all nine maps, E1M1 to E1M9, with the secret level
- **Full-screen 3D:** textured walls, floors and ceilings with about 30 new views a second, a little fewer in crowded fights
- **No second CPU:** the NES runs the game itself, and the chip in the cartridge speeds up the 3D graphics
- **Saved games:** six slots to save anywhere in a map, and an automatic save at the start of every map. They stay when the power is off
- **New arrangements of the music** for 16 added voices, with recorded sound effects. Without expansion audio, the same pieces play on the console's own channels
- **Six weapons and three difficulty settings**
- **Two screen settings:** TV for a tube television, LCD/EMU for flat screens and emulators
- **Builder for Windows, Linux and macOS:** a few clicks, with no Python or compiler to install

## Screenshots
<p align="center">
<img width="32%" alt="NES-colors_title-menu" src="https://github.com/user-attachments/assets/0add0f89-dcf4-47b7-8bc0-ea930dbb4dd6" />
<img width="32%" alt="NES-colors_E1M1-hangar" src="https://github.com/user-attachments/assets/600d2772-e035-412c-9421-10e817ececf3" />
<a href="pictures/E1M2-nuclear-plant.png"><img width="32%" alt="E1M2: Nuclear Plant" src="pictures/E1M2-nuclear-plant.png" /></a>
<a href="pictures/E1M3-toxin-refinery.png"><img width="32%" alt="E1M3: Toxin Refinery" src="pictures/E1M3-toxin-refinery.png" /></a>
<a href="pictures/E1M6-central-processing.png"><img width="32%" alt="E1M6: Central Processing" src="pictures/E1M6-central-processing.png" /></a>
<a href="pictures/E1M7-computer-station.png"><img width="32%" alt="E1M7: Computer Station" src="pictures/E1M7-computer-station.png" /></a>
<a href="pictures/E1M8-phobos-anomaly.png"><img width="32%" alt="E1M8: Phobos Anomaly" src="pictures/E1M8-phobos-anomaly.png" /></a>
<a href="pictures/E1M9-military-base.png"><img width="32%" alt="E1M9: Military Base" src="pictures/E1M9-military-base.png" /></a>
</p>
<p align="center"><em>The title menu, E1M1, E1M2, E1M3, E1M6, E1M7, E1M8 and E1M9, recorded in an emulator. The artwork of DOOM belongs to id Software and is not under the licenses of this repository. Click a picture to enlarge it.</em></p>

## Make the cartridge file
Download the WAD Cartridge Builder for Windows, macOS or Linux from this repository's releases, unpack it, start it and choose your `DOOM1.WAD`. How it works, controls for saving, known limits: [builder/README.md](builder/README.md). The macOS builder was never started on a Mac.

## Put it on the cartridge
**Requires OpenFirmware, tested with 1.3.0.91 (Beta 6).** It does not run on the N8 Pro.
1. Back up your OpenFirmware card, above all `EDFC/`.
2. Download `NFX-Doom-1.0-sd-card.zip` from the releases page, unpack it and drag everything in it onto the root of the card, where `EDFC` already is. Say yes to merging the folders and to replacing `MAPROUT.BIN`. The folder `sd-card/` here has the same two files for the cartridge.
   - **On a Mac**, Finder can replace the whole folder `EDFC` instead of adding to it. Choose Merge, never Replace. If it does not offer Merge, copy the files inside `EDFC` one by one.
3. Copy the cartridge file you made anywhere on the card. Don't rename it afterwards: its saved games belong to its name.
4. Eject the card properly, and switch the console off before you change cards.

**Another version of OpenFirmware:** my `MAPROUT.BIN` is the table of 1.3.0.91 with six places added. It also fits the tables of 1.3.0 Beta 5 and Beta 7, which I compared but did not try. With any other version, or if you added mappers yourself, keep your table and run `python3 maprout.py MAPROUT.BIN NEW.BIN`, then put NEW.BIN in its place under the name MAPROUT.BIN.

An update of OpenFirmware replaces `EDFC/MAPROUT.BIN`: do step 2 again after it. If the menu says "RBF fragmented on the SD", copy the card to a computer, format it as OpenFirmware's instructions say, and copy `EDFC` back first. To undo everything, put your backup of `MAPROUT.BIN` back.

The music comes from the cartridge. An unmodified NES does not connect that sound: it needs the well-known expansion audio change. Without it, choose NES ONLY under SOUND in the title menu.

NX-FPS is one of six chips, the NFX NES Enhancement Chip Family. The other five come later in a repository of their own, with eight games of mine. The table holds the places of all six already.

## Without a cartridge
[MesenCE-NFX](https://github.com/djkaos81/MesenCE-NFX), my independent fork of the emulator MesenCE, knows the chip: for Windows and Linux, and as a core for RetroArch.

## What lies where
| Place | What | License |
|---|---|---|
| `builder/` | the builder, with the program of the game and the tools that made it | GPL-2.0-or-later, [LICENSE](builder/LICENSE) |
| `chips/nx-fps/` | the complete source of `173.RBF`, with one command that builds it | GPL-3.0-or-later, [LICENSE](chips/nx-fps/LICENSE) |
| `sd-card/EDFC/` | the chip file and my mapper table, as they go onto the card | GPL-3.0-or-later |
| `maprout.py` | adds my mappers to your own OpenFirmware table | GPL-3.0-or-later |

The builder and the chip are separate works that lie side by side. Parts of others: [builder/LICENSES-THIRD-PARTY.md](builder/LICENSES-THIRD-PARTY.md) and [builder/SOUND-LICENSES.md](builder/SOUND-LICENSES.md). The chip is built from OpenFirmware for the EverDrive N8.

This is an independent project, not connected with or approved by id Software or its owners, Nintendo, Krikzz or OpenFirmware. Mapper 753 is my own choice and not an official assignment.
