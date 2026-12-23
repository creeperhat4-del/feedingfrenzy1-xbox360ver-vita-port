# Feeding Frenzy for PS Vita (from the Xbox 360 version)

An unofficial port of the Xbox 360 (XBLA) release of Feeding Frenzy to the PlayStation Vita. It uses static
recompilation. The game's PowerPC code is translated to C++ ahead of time and built for the Vita's ARM CPU. It is not
emulation.

It is based on [feedingfrenzy-nx](https://github.com/ChanseyIsTheBest/feedingfrenzy-nx), the Nintendo Switch port by
ChanseyIsTheBest and contributors. Its renderer comes from [reNut](https://github.com/masterspike52/reNut) by
masterspike52. The Vita parts come from my
[Bejeweled 3 Vita port](https://github.com/creeperhat4-del/bejeweled3-xbox360ver-vita-port), which is built on the
same base. This port would not exist without their work. This repository is not a GitHub fork because it holds only the
changes for the Vita, as a patch against a fixed commit of feedingfrenzy-nx. All projects used are listed under
[Credits](#credits).

The whole game plays and progress saves. Some busy moments still slow down, and there may be bugs. See
[Status](#status).

## Please read first: this port is vibecoded

Almost all of the Vita port's code and documentation was written by an AI coding assistant. I directed the work, tested it
on a real Vita and made the decisions, but I did not write or review the code line by line.

I did it this way because I have a full-time job. I don't have the time to reverse engineer and port a game by hand,
and I just want to play Feeding Frenzy on the go. If you would rather not use or support AI-assisted software, that is a
fair position. Please don't download it, and no hard feelings.

## About this account

The account hosting this repository is a throwaway account, created only for these releases.

- **Please do not send direct messages to this account** in any form. They will not be read or answered.
- **If you find a problem, open an issue in the [Issues](../../issues) tab** of this repository. Include your Vita
  model, firmware, plugins and what you did when it went wrong. Logs help (see [Logs](#logs)).

## Why the Xbox 360 version

The port starts from the Xbox 360 version because a Nintendo Switch port of it already exists:
[feedingfrenzy-nx](https://github.com/ChanseyIsTheBest/feedingfrenzy-nx). That project already recompiles the 360 game
with the ReXGlue SDK and solves most of the hard problems, such as the renderer, audio, file formats and save data. This
port builds on it and replaces the Switch parts with Vita ones.

The PC version would have meant recompiling a different executable for a different CPU and graphics API from scratch.
That would take far more time than adapting an existing, working port.

## No game files included

This repository does **not** contain the game: no executable, no code generated from it, no data files, no textures and
no sounds. You need your own legally obtained copy of Feeding Frenzy for Xbox 360 (XBLA).

One small thing in it does come from the game: `port/vita/vita_shaders.pack` (14 KB), a translation of the game's 5
small shaders. The game creates them while it runs, so the build script can't get them from its program file.

The VPK on the Releases page contains the program: the port's own code and the game's program, translated to C++ and
compiled for the Vita. Two more things in it are made from the game's art: the LiveArea pictures (icon and background)
and the trophy pack (the trophies' names, descriptions and icons). Apart from these it contains no pictures, sounds,
music or data files of the game and not the original executable, and it does not run without them. The build script
makes those files from your copy. They go into `ux0:data/feedingfrenzy/` on your Vita.

The program never downloads anything, and neither it nor the build script tells you where to get the game. Please do not
ask for game files, prebuilt game data or links to them in the issues, and don't post any.

## Screenshots

| | |
|---|---|
| ![Main menu](docs/screenshots/menu.png) | ![Stage map](docs/screenshots/stage_map.png) |
| ![Playing a stage](docs/screenshots/gameplay.png) | ![The Shark King stage](docs/screenshots/shark_king.png) |
| ![Pause menu](docs/screenshots/pause.png) | ![Achievements box](docs/screenshots/achievements.png) |
| ![Controls screen with the Vita layout](docs/screenshots/controls.png) | ![Options with the 60 FPS box](docs/screenshots/options.png) |

The screenshots show the running game on a PS Vita at its native 960x544 resolution. They are for illustration only.
The game's art belongs to its owners.

## Status

Working:

- Boots to the menus and plays every stage of the main game, and Time Attack.
- Saves and progress, with automatic save backups (see [Save backups](#save-backups)).
- Sound effects and music, played by a sound engine written for the Vita.
- A screen that shows the progress while the shaders are prepared on the first launch.
- PS Vita button prompts, and a Controls screen with a Vita drawn in the game's style.
- A 60 FPS box in Help & Options (see [Performance](#performance)).
- The Achievements button, on the main menu and on the pause screen, opens a box in the style of the game's own windows
  with all 12 achievements.
- Achievements as Vita trophies: the 12 achievements and a platinum trophy. This needs the NoTrpDrm plugin, see
  [Trophies](#trophies).
- Leaderboards opens the game's own high score screen. The Vita system username replaces the Xbox profile.
- The Exit button on the main menu goes back to the LiveArea.
- Your fish moves at the same speed at 30 and at 60 fps. The Xbox 360 game assumed 60 fps.

While the game starts, the PS button and the quick menu are locked, because leaving at that moment could freeze the
console. They work again when the title screen appears.

Not included:

- Touch controls for playing. They were tried, but steering the fish by touch was harder than with the stick, so play
  uses the buttons only. The touch screen still works in the menus.
- Xbox LIVE features (online leaderboards). The game has no multiplayer.

Known issues:

- The frame rate can still drop for a moment in busy scenes, mostly when large fish or many small ones appear for the
  first time in a stage.
- Crashes have happened during testing, and long sessions are not tested enough yet.

Button mapping:

| Action | Vita |
|---|---|
| Move the fish | Left stick, D-pad or right stick |
| Dash | Cross or L |
| Special ability | Square or R |
| Pause | START |
| Select (menus) | Cross |
| Back (menus) | Circle |

The game's own help texts are changed to match, for example "Press Cross to start".

## Performance

The game runs at 30 fps by default. The **60 FPS** box in Help & Options switches to 60 fps at once, and the choice is
saved.

| Setting | What you get | Recommended clocks |
|---|---|---|
| 30 fps (default) | 30 fps in most play | CPU 444 MHz, GPU and bus at their default |
| 60 fps | 60 fps early on, 49 to 60 in the late stages | CPU 500 MHz at most, with your own overclocking plugin |

The game sets the CPU to 444 MHz by itself. The GPU and the buses stay at 111 MHz. The game runs at the same speed with
both settings.

Measured on a PS Vita at 444 MHz, each figure an average over 10 seconds of play:

| Setting | Frames per second |
|---|---|
| 30 fps | 29 to 30 in play over many stages, about 28 in the busiest moments |
| 60 fps, Time Attack and early stages | 60 |
| 60 fps, late stages (33 and 34) | 49 to 60 |

Single frames can still take longer, mostly the first time a large fish or a group of fish appears in a stage.

### How it works

The recompiled Xbox 360 code is too slow for the Vita on its own, so the parts that cost the most were rewritten.

- **Native code.** The busiest functions of the game, such as the sprite and fish drawing, the particle updates and
  the loading code, were rewritten as native C++. The game's rules are kept exactly: the same fish, scores and
  stages as on the Xbox 360.
- **Textures made for the Vita.** The build script shrinks the game's textures to what the Vita's screen can show and
  compresses them in a format the Vita's GPU reads directly. They load faster and use far less memory.
- **Sound.** The sounds are converted once, on the first launch, and mixed by a small engine, which replaced the
  recompiled audio library.
- **Loading ahead.** The pictures a stage needs are loaded when the stage starts, so they don't stop the game when a
  fish first appears.
- **Fewer particles where you won't notice.** Some bubble and sparkle effects use fewer particles than on the Xbox 360.

Some visual details therefore differ slightly from the Xbox 360: particles and texture sharpness.

## Requirements

To play:

- A PS Vita or PS TV on HENkaku/Ensō.
- [kubridge](https://github.com/bythos14/kubridge), the stock release, loaded as a kernel plugin.
- `libshacccg.suprx` at `ur0:data/libshacccg.suprx`. The port uses it once, on the first launch, to prepare the game's
  shaders. It is a Sony module, so it is not included here. You have to extract it on your own console.
- Your own copy of Feeding Frenzy (Xbox 360, XBLA). The build script needs the game's content package, the file in
  `Content/0000000000000000/584107F1/000D0000/` on the Xbox 360.
- About 100 MB of free space on `ux0:`.
- [NoTrpDrm](https://github.com/Rinnegatamante/NoTrpDrm), only for trophies.

To make the game data: a Linux PC with Python 3 (with NumPy, Pillow, xxhash and lz4), a C compiler, curl and
`rsvg-convert` (from librsvg).

To build the VPK yourself as well: also git, CMake, Ninja, clang, zstd and the Python module zstandard.

## Installing

1. Download `feedingfrenzy.vpk` from the [Releases](../../releases) page and install it with VitaShell.
2. Make the game data from your own copy of the game on a Linux PC:

   ```
   git clone <this repository> && cd <the folder>
   ./build.sh --data-only "/path/to/your/Feeding Frenzy XBLA package"
   ```

3. Copy the folder `release/feedingfrenzy/` to `ux0:data/` on the Vita. Never share it: it is made from your copy of
   the game.
4. Start the game. The first launch prepares the shaders and converts the sounds, so it takes longer. A screen shows the
   progress of the shaders.

To get trophies too, see [Trophies](#trophies).

To update, install the new VPK over the old one. Your saves and the game data in `ux0:data/feedingfrenzy/` stay.

## Building

You only need this to build the VPK yourself. One command does everything: it downloads the sources, translates your
copy of the game, builds the VPK and converts the game's data for the Vita.

```
git clone <this repository> && cd <the folder>
./build.sh "/path/to/your/Feeding Frenzy XBLA package"
```

The result is in `release/`:

| Result | What to do with it |
|---|---|
| `release/feedingfrenzy.vpk` | Install it with VitaShell |
| `release/feedingfrenzy/` | Copy this folder to `ux0:data/` on the Vita |

- The VPK you build has the LiveArea pictures and the trophy pack in it, made from your copy of the game. Like the
  data folder, don't share it.
- VitaSDK is installed to `~/vitasdk` if you don't have it.
- The first build takes a long time. If a step fails, the script shows the end of its log. Fix the cause and run the same
  command again; finished steps are not repeated.

### Trophies

Trophies need the [NoTrpDrm](https://github.com/Rinnegatamante/NoTrpDrm) plugin. The VPK has the trophy pack in it:

1. Install NoTrpDrm and restart the Vita.
2. Start the game and wait on the main menu. The Vita installs the trophies once.

Achievements you already earned unlock after that.

### What is in `port/`

- `ff1vita.patch`: the port's changes to the sources of feedingfrenzy-nx, at upstream commit `e819f90`. It contains no
  generated game code.
- `codegen_state.patch`: the sources as they were when the port's translated code was last made. `build.sh` translates
  the game with them, so your translated code is the same as the one in the VPK.
- `codegen.partition.json.zst`: which function goes into which generated file. The port's changes need the same layout
  every time.
- `generated/hot/`: the port's list of its hand-written functions in the translated code. It holds no game code.
- `patches/`: changes to the generated code, and the step that turns off the test switches used while the port was made.
- `hot_order.ld`: the order of the busiest functions in the program, so they share the CPU's caches better.
- `thirdparty/`: the port's changes to third-party files that `build.sh` downloads.
- `vita/`: the license texts that go into the VPK, and the translated shaders for the data folder.
- `assets/buttons/`: the PlayStation button symbols. They are drawn by `tools/make_button_symbols.py`.
- `tools/`: set-up, conversion and packing scripts. The scripts that make pictures draw them from the game's own art or
  from code. No image generator was used.

## Save backups

After every save the game keeps a copy of all save files in `ux0:data/feedingfrenzy/savebackup/` (the last three
copies). The copy is made about 10 seconds after the last save, in the background. Each copy has a list of its files'
sizes and checksums. If a save was cut short, for example by closing the game or a flat battery while it was saving, the
next start puts back the newest copy that matches its list. Otherwise nothing is touched, so a save you copy in by hand
stays.

## Logs

The port writes logs to `ux0:data/feedingfrenzy/logs/`, a new one at every start. Attach the latest one to bug reports,
after removing anything personal. Old logs are not deleted: you can remove them at any time.

## License

GPL-3.0. See [LICENSE](LICENSE) and [NOTICE.md](NOTICE.md). feedingfrenzy-nx is GPL-3.0, so this port is too. The
ReXGlue SDK parts stay under BSD-3-Clause.

**Source code.** All of the port's source is here: `port/ff1vita.patch` and the other files in `port/` hold every change
to feedingfrenzy-nx, and `build.sh` builds the same program as the VPK in the releases. The one part that can't be
published is the C++ code translated from the game's program, because it belongs to the game's owners. Your PC makes it
from your own copy during the build.

**Libraries under the LGPL.** The program contains vitaShaRK (LGPL-3.0), SceShaccCgExt (LGPL-2.1), FFmpeg
(LGPL-2.1-or-later) and libmspack (LGPL-2.1). You can replace any of them by your own version and build the program again:
the first two are taken from your VitaSDK, the sources of the other two are in `work/sdk/thirdparty/` after the first
build. All license texts are in `LICENSES.txt` in the VPK and in
[port/vita/licenses/LICENSES.txt](port/vita/licenses/LICENSES.txt).

The license allows you to study, change and share this code. If you share it, or anything built from it, such as a
VPK or a fork, you must:

- publish the full source under the same license;
- keep the license and the notices;
- credit the original work as described in [NOTICE.md](NOTICE.md);
- mark your changes.

Re-uploading this work without its source, without the license or with the credits removed violates the license.

**reNut.** Its author allows forks for non-commercial use and asks that the
[reNut repository](https://github.com/masterspike52/reNut) is mentioned wherever a fork is advertised. This port is free and
will stay free. If you share it or write about it, please mention reNut too.

## Credits

This port would not exist without:

- [feedingfrenzy-nx](https://github.com/ChanseyIsTheBest/feedingfrenzy-nx) by ChanseyIsTheBest, and the ReXGlue Switch
  ports it comes from ([bejeweled3-nx](https://github.com/ChanseyIsTheBest/bejeweled3-nx) and the Peggle ports), by
  ChanseyIsTheBest, NebadasSwifty, StevenSND and contributors;
- the [ReXGlue SDK](https://github.com/rexglue/rexglue-sdk), by Tom Clay;
- [Xenia](https://xenia.jp);
- [reNut](https://github.com/masterspike52/reNut), by masterspike52, whose renderer this port draws with, in the version of
  ChanseyIsTheBest's ports;
- [plume](https://github.com/renderbag/plume);
- [XenosRecomp](https://github.com/hedge-dev/XenosRecomp);
- [VitaSDK](https://vitasdk.org);
- [kubridge](https://github.com/bythos14/kubridge) and SceShaccCgExt, by bythos14;
- [vitaShaRK](https://github.com/Rinnegatamante/vitaShaRK) and [NoTrpDrm](https://github.com/Rinnegatamante/NoTrpDrm), by
  Rinnegatamante;
- [FFmpeg](https://ffmpeg.org), [libmspack](https://www.cabextract.org.uk/libmspack/) and
  [libjpeg-turbo](https://libjpeg-turbo.org);
- [stb_dxt](https://github.com/nothings/stb), by Sean Barrett and contributors, which compresses the textures on the PC;
- [Vita3K](https://vita3k.org).

The full list is in [NOTICE.md](NOTICE.md).

## Disclaimer

Feeding Frenzy and PopCap are trademarks of Electronic Arts Inc. Feeding Frenzy was made by Sprout Games and PopCap
Games. PlayStation and PS Vita are trademarks of Sony Interactive Entertainment Inc. Xbox and Xbox 360 are trademarks of
Microsoft Corporation. This is a fan project. It is not affiliated with, endorsed by or sponsored by any of them. It is
provided as is, without warranty. Use it at your own risk.
