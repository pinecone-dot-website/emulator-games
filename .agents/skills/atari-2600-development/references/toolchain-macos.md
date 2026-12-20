# Build and run on macOS

## Start a project

From the repo root, choose an unused name and copy the entire template,
including `.gitignore`. The Makefile locates the skill from this layout.

```sh
mkdir -p atari2600
cp -R .agents/skills/atari-2600-development/templates/ca65 atari2600/skimmer
cd atari2600/skimmer
make
make test
make test REGION=pal
make run
```

The Makefile defaults to NTSC. Set `REGION=pal` for any target. The build
uses Make plus ca65 and ld65 from cc65. MAME runs the raw cartridge without
a BIOS. Headless tests use Python 3, Pillow and MAME with Lua support.
The runner alone uses only Python's standard library and MAME.

```sh
brew install cc65 mame
ca65 -V
mame -version
mame -listmedia a2600
mame -listfull 'a2600*'
```

If Pillow is missing, keep the environment local to the project.

```sh
python3 -m venv build/venv
build/venv/bin/python -m pip install Pillow
make test PYTHON=build/venv/bin/python
```

For a copy outside the repo, pass `SKILL=/absolute/path/to/atari-2600-development`.
The automated path was checked with Homebrew cc65 2.19 and MAME 0.289.
MAME's machine names are `a2600` (NTSC) and `a2600p` (PAL). The runner
uses SDL's dummy video driver, a private working directory and an emulation
timeout. See [debugging](debugging.md) for custom input sequences.

## What the build uses

- `ca65 -t atari2600 -g` assembles [main.s](../templates/ca65/main.s).
  `atari2600.inc` supplies TIA and RIOT symbols. Check access direction
  against the hardware manual. Some releases swap the read/write comments.
- `ld65 -t atari2600` selects the stock configuration. Inspect it with
  `cat "$(cl65 --print-target-path)/../cfg/atari2600.cfg"`. The assembly
  starter supplies STARTUP and VECTORS itself, without a C runtime.
- `game.lst` gives instructions and segment offsets. `game.map` gives the
  segment bases. `game.lbl` contains linked addresses for the tests.
  `game.bin` is the headerless image. For the stock 4 KiB layout, run
  `wc -c build/ntsc/game.bin` and `od -Ax -tx1 -j 4090 build/ntsc/game.bin`.
  The middle pair of the six final bytes is the little-endian reset address.

## Existing DASM sources

Keep the project's `vcs.h`, `macro.h` and build flags together. For a flat
source that sets its own `processor 6502`, origin and vectors, a typical
invocation from the game directory is

```sh
mkdir -p build
dasm main.asm -f3 -Iinclude -obuild/game.bin -lbuild/game.lst -sbuild/game.sym
```

Adjust the include directory to the project. `-f3` requests raw bytes.
Keep the DASM `.sym` beside the ROM for Stella. The ca65 starter uses ld65
labels in a different format. A banked DASM project may rely on distinct
file and runtime origins (`ORG` and `RORG`). Preserve both when porting.
See [hardware](hardware.md) before changing image size.
