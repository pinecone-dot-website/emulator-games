# Build and run on macOS

## Start a project

From the repo root, choose an unused project name. Copy the starter into a
writable game directory so the skill stays free of generated files.

```sh
mkdir -p c64
cp -R .agents/skills/commodore-64-development/templates/ca65 c64/orbit
cd c64/orbit
make
make test
make test REGION=ntsc
make run
```

Rename the project in the README and change the CRT name field when adapting
the starter. Keep it padded to 32 bytes. The two linker configs deliberately
limit the PRG below the sprite data and the cartridge to a single ROM chip.

## Tools and dependencies

- `brew install cc65` supplies `ca65`, `ld65`, `cc65` and `cl65`. Building
  the images only needs the assembler, linker and Make.
- `make run` opens the CRT with VirtualC64.app. Configure the machine ROMs
  in the app and map a joystick to port 2. For a PRG, load it into BASIC and
  enter `RUN` if the emulator leaves you at READY.
- `make test` uses a separate [headless executable](../scripts/vc64-run.cpp)
  linked to VirtualC64's C++20 core. It needs Xcode command line tools, CMake,
  a compatible VirtualC64 source checkout, Python 3 and Pillow. The GUI bundle
  alone doesn't provide the build target.
- The Makefile looks for the source at `../commodore64/src/virtualc64`
  relative to the **repo root**. Tested with local revision `30b42f3af`.
  The CMake entry point is `Core/CMakeLists.txt`. Set `VC64` to the directory
  containing `Core`. Keep the build out of the emulator checkout.
- The runner reads `basic.bin` (8192 bytes), `char.bin` (4096 bytes) and
  `kernal.bin` (8192 bytes) from `~/Library/Application Support/VirtualC64/Roms`.
  Use your own matching firmware. Keep these files outside the project.
  Neither boot path needs drive firmware.

For a copy elsewhere, override the paths. Use absolute paths for the source
checkout and the skill. If Pillow is missing, use a local virtual environment.

```sh
mkdir -p build
python3 -m venv build/venv
build/venv/bin/python -m pip install Pillow
make test SKILL="/path/to/.agents/skills/commodore-64-development" \
  VC64="/path/to/virtualc64" ROMS="/path/to/roms" PYTHON=build/venv/bin/python
```

`make runner` builds only the test executable. The initial CMake build
compiles the emulator. Subsequent tests reuse `build/runner/`. For automation,
see [debugging.md](debugging.md).

## Cross-check in another emulator

If VICE is installed, try `x64sc -pal -autostart build/game.prg` or
`x64sc -ntsc -cartcrt build/game.crt`. Select the joystick device for port
2 in VICE. For MAME, check `mame -listmedia c64p` and `mame -verifyroms c64p`
before using `mame c64p -cart build/game.crt`. The installed MAME identifies
`c64p` as PAL and `c64` as NTSC. It requires its own machine ROM set.
