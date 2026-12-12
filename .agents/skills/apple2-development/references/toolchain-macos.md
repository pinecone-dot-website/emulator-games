# Toolchain on macOS (Apple Silicon)

Status checked 2026-12-11. Re-check versions before giving install instructions.

## What runs natively

| Tool                                 | Purpose                                                     | State on this Mac (Dec 2026)                                                        | Get it                                                           |
| ------------------------------------ | ----------------------------------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| **cc65** (cc65, ca65, ld65, cl65)    | C compiler, assembler, linker; `apple2`/`apple2enh` targets | Installed, 2.19 from Homebrew. Template verified                                    | `brew install cc65`                                              |
| **py65** + `scripts/headless-run.py` | ROM-free headless smoke tests                               | Installed in `~/.cache/apple2-headless/venv`. Verified                              | See below                                                        |
| **AppleCommander** (`ac`)            | Create disk images, put and get files, AppleSingle import   | Built from the checkout at `~/Documents/dev/AppleCommander` (16.1-SNAPSHOT jar); no `ac` on the PATH | https://github.com/AppleCommander/AppleCommander/releases        |
| **MAME**                             | Accurate emulator with a debugger and Lua scripting         | Installed, 0.289 from Homebrew. ROMs in `appleii/roms/` (git-ignored): `apple2ee`, plus the Disk II (`a2diskiing`, `d2fdc`). Verified, disk booting included | `brew install mame`; ROM sets come from the user                 |
| **Virtual ][**                       | Mac-native Apple II emulator with a debugger                | Not installed                                                                       | https://www.virtualii.com/ (shareware)                           |
| **Mariani**                          | Mac port of AppleWin (the reference Windows emulator)       | Not installed                                                                       | https://github.com/sh95014/AppleWin (Mariani builds in Releases) |
| **Clock Signal (CLK)**               | Multi-system emulator, Apple II/IIe among them              | Not installed; needs ROMs                                                           | https://github.com/TomHarte/CLK                                  |
| **Java**                             | Only for AppleCommander (building it, and running the jar)  | `openjdk@25` 25.0.5 from Homebrew, keg-only: `/opt/homebrew/opt/openjdk@25/bin/java` (`/usr/bin/java` is still the stub) | `brew install openjdk@25` (the build wants exactly Java 25) |

OpenEmu has no Apple II core.

Art: draw at 280x192 (or 140x192 for color art) in Aseprite with a 6-color palette, then convert with your own script to the HGR byte layout in `graphics.md`. Hand-drawn sprites as `.byte` tables (as in the template) are often quicker.

Music: the speaker needs code, not a tracker. For Mockingboard music, Arkos Tracker 2 (native macOS) exports AY-3-8910 data that a player routine can feed to the Mockingboard; this has not been tried here.

## Path A: assembly template (native, fast)

```sh
cp -R .agents/skills/apple2-development/templates/hgr-asm appleii/my-game
cd appleii/my-game
make                       # game.bin (raw, loads at $6000), game.labels, game.map, game.dbg
make test SKILL=../../.agents/skills/apple2-development
```

Verified 2026-12-11: `templates/hgr-asm` builds an 839-byte binary with cc65 2.19 (`ca65 --version` says V2.18). Headless, the ground renders solid green, the sprite renders white with no trail across page flips, 30 frames of `L` move `px` by +8 (the key auto-repeats every 4 frames), 20 frames of `I` move `py` by −20, holding `LEFT` against the edge clicks the speaker, and `ESC` returns with `RTS`.

## Path B: C with cc65

```sh
cl65 -t apple2 -O -o game game.c          # AppleSingle file, loads at $0803
cl65 -t apple2enh -O -o game game.c       # enhanced IIe and later: 65C02, lowercase, MouseText
```

The output is an AppleSingle file (header magic `00 05 16 00`), not a raw binary: put it on a ProDOS disk with `ac -as`. See `c-and-cc65.md` and `disks-and-dos.md`. The headless runner parses AppleSingle but **cannot run cc65 C programs**: the runtime banks the language card and calls the ROM on startup (verified: it stops at `$D39A`). Test C in MAME or a GUI emulator.

## Headless runner setup (once)

```sh
python3 -m venv ~/.cache/apple2-headless/venv
~/.cache/apple2-headless/venv/bin/pip install py65
```

Usage is in `debugging.md`. It takes about a second for 300 frames on this Mac.

## AppleCommander

On this Mac it is built from source:

```sh
cd ~/Documents/dev/AppleCommander
JAVA_HOME=/opt/homebrew/opt/openjdk@25 ./gradlew :app:cli-ac:bootJar
/opt/homebrew/opt/openjdk@25/bin/java -jar app/cli-ac/build/libs/AppleCommander-ac-16.1-SNAPSHOT.jar -l some.dsk
```

The template's and the demos' Makefiles use that jar when it exists and fall back to `ac` on the PATH (override with `AC=...`). Careful: macOS has its own `/usr/sbin/ac` (login accounting), so a bare `ac` on this Mac is not AppleCommander. The command-line tool is `ac`. The native arm64 binary from the releases page needs no Java; macOS quarantines downloaded binaries, so the user has to approve it the first time (System Settings, Privacy & Security, or `xattr -d com.apple.quarantine ac`, which is the user's call to make). The jar works with any Java 17+: `java -jar AppleCommander-ac-16.0.jar ...`. Commands are in `disks-and-dos.md`.

## MAME

`mame apple2ee -flop1 game.dsk` runs an enhanced IIe with the disk in drive 1. MAME needs the machine's ROM set (`apple2e.zip`, `apple2ee.zip` and the Disk II controller ROMs `a2diskiing.zip` or similar) in a folder passed with `-rompath`. Apple's ROMs are copyrighted: the user must supply them. MAME prints exactly which files are missing. With ROMs, MAME also does headless runs and has a full debugger (`-debug`); see `debugging.md`.

Machine names: `apple2` (II), `apple2p` (II+), `apple2e`, `apple2ee` (enhanced IIe), `apple2c`, `apple2gs`. Use `apple2p` to prove the game runs on the oldest machine you claim to support.

## Real hardware (optional)

Floppy emulators (FloppyEmu, BMOW) read `.dsk`, `.po` and `.woz` from an SD card. ADTPro sends disk images over a serial or audio cable to a real drive.
