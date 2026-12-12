# Disks, DOS 3.3 and ProDOS

Verified on this Mac (Dec 2026, AppleCommander 16.1-SNAPSHOT built from source): `ac -dos140`, `ac -p ... B 0x6000`, `ac -ll` and `ac -g`. The demo's binary went onto a DOS 3.3 data disk and came back byte-for-byte identical. Also verified: a copy of the DOS 3.3 System Master (`appleii/disks/`, git-ignored) with a B file added boots in MAME (`apple2ee`), and `BRUN` runs the file (`appleii/demo-raycasting`, `make mame-boot`). The ProDOS recipes have not been run yet. The ProDOS commands follow AppleCommander's documentation and cc65's own sample Makefile (`/opt/homebrew/share/cc65/samples/Makefile`, target `samples.dsk`).

## Formats

| Extension      | What it is                                                                            |
| -------------- | ------------------------------------------------------------------------------------- |
| `.dsk`, `.do`  | 140K 5.25" image (35 tracks x 16 sectors x 256 bytes) in DOS 3.3 sector order         |
| `.po`          | Same size, ProDOS block order. Prefer it for ProDOS disks                             |
| `.woz`         | Bit-level image (timing, copy protection). For preserving originals, not for homebrew |
| `.2mg`, `.hdv` | ProDOS volumes up to 32 MB (hard disk / 3.5" images); `.2mg` has a header             |

## DOS 3.3 or ProDOS?

|                  | DOS 3.3                                                                     | ProDOS 8                                                                                                                                                       |
| ---------------- | --------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Machines         | II/II+ and up (48K)                                                         | 64K: II+ with language card, IIe and up                                                                                                                        |
| Program file     | Type `B`: 4-byte header (load address, length) + data. Run with `BRUN GAME` | Type `BIN` (`$06`), load address in the aux type. Run with `-GAME` or `BRUN GAME` from BASIC.SYSTEM. Type `SYS` (`$FF`) loads at `$2000` and can boot directly |
| Memory used      | `$9600-$BFFF` (file buffers + DOS)                                          | Kernel in the language card; BASIC.SYSTEM `$9600-$BFFF` if used                                                                                                |
| Auto-run on boot | The `HELLO` program of an INIT'd disk (needs DOS on tracks 0-2)             | The first `*.SYSTEM` file in the root directory                                                                                                                |
| cc65             | Raw binary with your own cfg (the template)                                 | The default AppleSingle output                                                                                                                                 |
| Get the system   | DOS 3.3 System Master (Apple, copyrighted: user supplies)                   | ProDOS 2.4.x by John Brooks, free to distribute: https://prodos8.com                                                                                           |

For a new game that only needs to load once, ProDOS is the easier modern choice. For a II/II+ 48K target, DOS 3.3.

## AppleCommander (`ac`)

```sh
ac -dos140 game.dsk                      # new blank DOS 3.3 140K image (data disk: not bootable)
ac -pro140 game.po GAME                  # new blank ProDOS 140K volume named GAME (not bootable)
ac -p game.dsk GAME B 0x6000 < game.bin  # put a raw binary as a DOS B file loading at $6000
ac -p game.po GAME BIN 0x6000 < game.bin # same, as a ProDOS BIN file
ac -as game.po GAME < game               # put cc65 AppleSingle output; type and address come from the file
ac -p game.po GAME.SYSTEM SYS < loader.system   # a SYS file
ac -l game.po                            # list
ac -g game.po GAME > out.bin             # get a file back, raw (-e exports a B file as a hex dump)
ac -d game.po GAME                       # delete
```

A blank image made by `-dos140` or `-pro140` has no operating system on it. To make a **bootable** disk, start from a copy of a bootable image and add your files:

- **ProDOS, boots straight into the game:** copy a ProDOS 2.4 boot image that contains only `PRODOS` (delete `BASIC.SYSTEM` and other `.SYSTEM` files, or make sure yours comes first), then add a `SYS` file. Either link the program as a SYS file (`cl65 -t apple2 -C apple2-system.cfg`, loads at `$2000`; mind hi-res page 1), or use cc65's loader: `ac -p game.po GAME.SYSTEM SYS < /opt/homebrew/share/cc65/target/apple2/util/loader.system` plus the program as `GAME`. `LOADER.SYSTEM` loads the file whose name is its own minus `.SYSTEM` and runs it; this is what cc65's sample disk does. When the program exits it should quit through ProDOS (`MLI QUIT`, call `$65`), not `RTS`.
- **ProDOS with BASIC.SYSTEM:** keep `BASIC.SYSTEM`, add a BASIC `STARTUP` program that runs `-GAME`. Our template's `ESC` → `RTS` returns to BASIC cleanly here.
- **DOS 3.3:** boot the System Master in drive 1 and `BRUN GAME,D2`; or INIT a disk in an emulator with a `HELLO` that does `PRINT CHR$(4)"BRUN GAME"` and copy that image as your base.

The template Makefile's `make dsk` makes a DOS 3.3 data disk with the binary as `GAME` at `$6000`.

## Loading data at runtime

- ProDOS: the MLI (`JSR $BF00` followed by a command byte and a parameter-list pointer): `OPEN $C8`, `READ $CA`, `CLOSE $CC`, `QUIT $65`. cc65's `fopen`/`read` use the MLI for you.
- DOS 3.3: from machine code, `BLOAD` through the command hook (print `CHR$(4)"BLOAD FILE,A$4000"` through `COUT` with DOS connected), or use the RWTS (`$03D9` entry; IOB parameter block) to read raw sectors. Many games skip DOS entirely after boot and read sectors with their own fast loader.
- Loading whole hi-res screens (8K, `BLOAD PIC,A$2000`) for title cards is the classic trick: the screen file is just a memory dump of the page, holes included.
