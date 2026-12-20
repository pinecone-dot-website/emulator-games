# Orbit

Move the ship with **left and right on joystick port 2**. Hold **fire** to
turn the ship yellow and gate a SID tone. Release to turn cyan again.
The program takes over the machine. Reset to restart the cartridge.

## Build and play

Run `make` with ca65 and ld65 from cc65. It writes a BASIC-loadable
`build/game.prg`, an 8 KiB cartridge in `build/game.crt`, maps and labels.
On macOS, `make run` opens the cartridge in VirtualC64. To play the PRG,
load it into BASIC and enter `RUN`.

## Test

Run `make test` for PAL and `make test REGION=ntsc` for NTSC. Each builds
the VirtualC64 runner and tests both images. Inspect the PNGs and RAM
dumps under `build/pal/` or `build/ntsc/`. Check sound interactively.

The tests need CMake, a C++20 compiler, Python 3 with Pillow, the VirtualC64
source checkout and your own C64 firmware. From a game in `c64/<name>/`,
see the repository's `.agents/skills/commodore-64-development/references/toolchain-macos.md`
for default paths and overrides. To test a standalone copy, use

```sh
make test SKILL="/path/to/commodore-64-development" \
  VC64="/path/to/virtualc64" ROMS="/path/to/roms"
```

The ROM directory should contain `basic.bin`, `kernal.bin` and `char.bin`.
