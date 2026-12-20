# Build and run on macOS

## Start a project

From the repo root, pick an unused directory and copy the template including
its dotfiles. The relative path lets Make locate the shared runner.

```sh
mkdir -p zxspectrum
cp -R .agents/skills/zx-spectrum-development/templates/sjasmplus zxspectrum/flight
cd zxspectrum/flight
```

Use existing tools where available. The tested combination was SjASMPlus
1.24.1, Python 3.13, SkoolKit 10.2, Pillow 13 and MAME 0.289 with Lua.
With Apple's command-line tools and Homebrew, install missing pieces as needed.

```sh
brew install mame python@3.13
python3.13 -m venv build/venv
source build/venv/bin/activate
python3 -m pip install 'skoolkit==10.2' Pillow
```

If SjASMPlus is missing, build a project-local executable. This starter
uses no assembler Lua directives, so a shallow checkout suffices.

```sh
git clone --depth 1 --branch v1.24.1 https://github.com/z00m128/sjasmplus.git build/sjasmplus
make -C build/sjasmplus -j4 USE_LUA=0
export PATH="$PWD/build/sjasmplus:$PATH"
```

```sh
sjasmplus --version
tap2sna.py -V
mame -version
make
make test
make test128
make run
```

In a new shell, reactivate the environment and restore the assembler path.
Make also accepts `SJASMPLUS=/absolute/path/to/sjasmplus` and `MAME=/absolute/path/to/mame`.
Keep SkoolKit's command-line tools and the Python interpreter in the same
environment. For a copy outside this layout, pass `SKILL=/absolute/path/to/zx-spectrum-development`.

## Follow the bytes

1. SjASMPlus emits `build/game.bin`, `game.lst` and `game.sym`. The
   [source](../templates/sjasmplus/main.asm) places the first byte at $8000.
   A raw binary has no address or loader.
2. `bin2tap.py -c 32767 -o 32768 -s 32768` builds an auto-start BASIC
   program and a CODE block. Check `tapinfo.py build/game.tap` for four
   blocks, LINE 10 and CODE 32768 with the same length as the binary.
3. `tap2sna.py -c fast-load=0 -s 32768` simulates the load through the 48K
   ROM with the fast-load shortcut disabled. It writes `build/game.z80`.
   Check `snapinfo.py build/game.z80` for PC $8000. The test compares
   the loaded bytes with the assembled binary.
4. The [runner](../scripts/mame-run.py) starts MAME's `spectrum` driver
   with that snapshot and a Kempston expansion. It symlinks the appropriate
   installed SkoolKit ROMs into a temporary MAME directory. No firmware is packed
   into the game. Headless tests use SDL dummy video and the companion Lua script.

The optional `make test128` assembles [ay128.asm](../templates/sjasmplus/ay128.asm)
directly into a 128K SNA via DEVICE and SAVESNA. It exercises bank 7 and
AY output in MAME's `spec128`. It bypasses the tape loader.

For a separate tape check mount `game.tap` in a 48K emulator, type `LOAD ""`
(J, Symbol Shift+P twice, Enter) and start the tape. Check the BASIC line,
the CODE load and the first moving frame. A physical tape transfer also
depends on audio levels and transport.
