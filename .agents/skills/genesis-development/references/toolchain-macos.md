# Toolchain on macOS (Apple Silicon)

Status checked 2026-12-11. Re-check versions before giving install instructions.

## What runs natively

| Tool                                                 | Purpose                                                             | State on this Mac (Dec 2026)                                 | Get it                                |
| ---------------------------------------------------- | ------------------------------------------------------------------- | ------------------------------------------------------------ | ------------------------------------- |
| **m68k-elf-binutils** (as, ld, objcopy, nm, objdump) | Assembler and linker                                                | Installed, 2.47. Template verified                           | `brew install m68k-elf-binutils`      |
| **m68k-elf-gcc**                                     | C compiler; also the preprocessor for `.S` files                    | Installed, 16.2.0                                            | `brew install m68k-elf-gcc`           |
| **MAME**                                             | Emulator: headless runs with Lua, debugger. `genesis` needs no BIOS | Installed, 0.289. Verified with the template                 | `brew install mame`                   |
| **SGDK**                                             | C dev kit: library, `rescomp`, XGM2 driver                          | Not installed. Upstream targets Windows; use Docker on macOS | https://github.com/Stephane-D/SGDK    |
| **Docker Desktop**                                   | Runs the SGDK image                                                 | Installed (`/usr/local/bin/docker`)                          |                                       |
| **BlastEm**                                          | Very accurate emulator with a built-in debugger and GDB stub        | Not installed                                                | https://www.retrodev.com/blastem/     |
| **OpenEmu** (Genesis Plus GX core)                   | Play-testing                                                        | Not installed                                                | https://openemu.org/                  |
| **Furnace**                                          | Tracker for YM2612 + PSG; exports VGM and ROM-ready data            | Not installed                                                | https://github.com/tildearrow/furnace |
| **Aseprite** / any indexed-PNG editor                | Tiles and sprites as 16-color indexed PNGs (what rescomp wants)     | Not checked                                                  |                                       |
| **Tiled**                                            | Map editor; SGDK's rescomp reads `.tmx` for `TILEMAP`/`MAP`         | Not checked                                                  | https://www.mapeditor.org/            |
| **Java**                                             | SGDK's rescomp is a Java program                                    | Not installed (the Docker image has its own)                 |                                       |

The `Exodus.app` in `/Applications` on this Mac is a crypto wallet, not the Exodus Genesis emulator (which is Windows-only).

## Path A: assembly template (native, fast)

```sh
cp -R .agents/skills/genesis-development/templates/asm-gas genesis/my-game
cd genesis/my-game
make SKILL=../../.agents/skills/genesis-development        # game.bin, game.sym, game.map
make test SKILL=../../.agents/skills/genesis-development   # headless MAME run, PNGs in out/
make run                                                   # MAME in a window
```

Verified 2026-12-11 (binutils 2.47, MAME 0.289): the template builds a 1,292-byte ROM with a valid header and checksum. In MAME the brick plane and the yellow face sprite render at 320x224; `frame_count` advances once per frame; 60 frames of Right+Down move the sprite +60/+60; holding Left into the edge clamps x at 0 and the PSG beep shows up in the recorded audio at the right moment.

Template build details that matter:

- The source is `main.S` (capital S): it goes through the C preprocessor, so `#define` macros and `//` comments work.
- `-Wa,--register-prefix-optional` lets you write `d0` instead of `%d0`.
- `-Wa,--bitwise-or`: **without it, `|` starts a comment in m68k GAS** and `0x8200 | X` silently becomes `0x8200`. The build fails with "Missing )" if you are lucky.
- `-m68000` stops the assembler accepting 68020+ instructions the console doesn't have.
- Local labels are `1:` ... `bra 1b` / `bne 1f`.

Other assemblers people use: **vasm** (`vasmm68k_mot`, Motorola syntax like the old Sega docs; build from source with `make CPU=m68k SYNTAX=mot`), **asm68k** (Windows, used by the Sonic disassemblies), **clownassembler** (asm68k-compatible, portable). Not installed here.

## Path B: SGDK in Docker

Not yet verified on this Mac. SGDK publishes a container image; the usual call from a project folder is:

```sh
docker run --rm -v "$PWD":/m68k -t ghcr.io/stephane-d/sgdk:latest
```

It builds `out/rom.bin`. If the image has no arm64 variant, add `--platform linux/amd64` (Docker Desktop runs it under Rosetta). The first verified run should record here: the image tag, the time a clean build takes, and whether `--platform` was needed.

Alternatives: **marsdev** (https://github.com/andwn/marsdev) builds a full m68k toolchain plus SGDK natively on macOS/Linux; or build SGDK's library yourself with Homebrew's `m68k-elf-gcc` and run rescomp with a local Java. Both are more setup than Docker.

## Testing in MAME

- `mame genesis -cart game.bin` (US, NTSC 60 Hz), `megadriv` (Europe, PAL 50 Hz), `megadrij` (Japan). Run all three if you read the version register or care about PAL timing.
- No BIOS is needed for these. `genesis_tmss` runs the TMSS boot ROM if the user has it, which checks that the cart writes TMSS correctly.
- `-window` for a window, `-debug` for the debugger. MAME writes `cfg/`, `nvram/` and `snap/` into the current directory; `scripts/mame-run.py` points them at a temp folder.

## Real hardware (optional)

Flash carts: Mega EverDrive (Pro, X7, X5), Mega Sg (FPGA console) also takes ROMs. Pad the ROM to a power of two (`fix-checksum.py --pad=131072`) for older flash carts.
