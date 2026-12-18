# C on the Apple II with cc65

Everything in `nes-development/references/c-and-cc65.md` about writing fast 6502 C applies unchanged: prefer `unsigned char`, globals over locals, no recursion, no `struct` arrays indexed by `int`, `-O` (or `-Oirs`), `__fastcall__` for asm helpers, and look at the generated asm (`cl65 -S`) for anything hot. This file covers what is Apple-specific.

## Targets

| Target      | Machines                                    | CPU   | Notes                                                                 |
| ----------- | ------------------------------------------- | ----- | --------------------------------------------------------------------- |
| `apple2`    | II+, IIe, IIc, IIgs (and II with Applesoft) | 6502  | Uppercase-only conio output on II+; works everywhere                  |
| `apple2enh` | Enhanced IIe, IIc, IIgs                     | 65C02 | Lowercase, MouseText (`CH_` box-drawing characters become real lines) |

Both need DOS 3.3 or ProDOS to load the program; the runtime returns to it on exit. `get_ostype()` (from `apple2.h`) returns `APPLE_IIPLUS`, `APPLE_IIE`, `APPLE_IIEENH`, `APPLE_IIC`, `APPLE_IIGS`, ...; `_dos_type` is 0 for DOS 3.3, `$10`+ for ProDOS.

## Build

```sh
cl65 -t apple2 -O -o game game.c util.s            # AppleSingle, loads at $0803
cl65 -t apple2 -O -C apple2-hgr.cfg -o game game.c # leaves hi-res page 1 free (below)
cl65 -t apple2 -O -Ln game.labels -m game.map -o game game.c
```

Output is AppleSingle (magic `00 05 16 00`): the ProDOS file type (`$06` BIN) and load address are inside it, and `ac -as` reads them when copying to a ProDOS disk. For a raw headerless binary (DOS 3.3 `BRUN`), write your own cfg like the template's.

Configs shipped with cc65 (`/opt/homebrew/share/cc65/cfg/`):

| Config               | Use                                                                                                                                                                                                            |
| -------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `apple2.cfg`         | Default. Program from `$0803` up to `HIMEM` `$9600`, stack 2K below it                                                                                                                                         |
| `apple2-hgr.cfg`     | Hi-res games. `STARTUP` and `LOWCODE` (max ~6K) sit at `$0803-$1FFF`; a `HGR` segment pads `$2000-$3FFF` in the file; `CODE` starts at `$4000`. The file is 8K bigger, but page 1 is never overwritten by code |
| `apple2-system.cfg`  | A ProDOS `SYS` file (type `$FF`, loads at `$2000`), which ProDOS can boot directly                                                                                                                             |
| `apple2-overlay.cfg` | Overlays loaded from disk at runtime                                                                                                                                                                           |
| `apple2-asm.cfg`     | Assembly programs with the AppleSingle header and no C runtime                                                                                                                                                 |

The `apple2enh-*.cfg` versions are the same for the enhanced target. Override symbols with `-D`: `-D __HIMEM__=0xBF00` (ProDOS without BASIC.SYSTEM, using the `LOADER.SYSTEM` from `target/apple2/util/`), `--start-addr 0x4000` (put the whole program above hi-res page 1, as cc65's own `tgidemo` and `mandelbrot` samples do).

The C runtime's zero page is `$80-$99` (26 bytes). Your asm may use the free locations listed in `hardware.md`; declare extra ZP in asm with `.segment "ZEROPAGE"` and the linker places it in that range if it fits.

## conio (text)

`conio.h`: `clrscr()`, `gotoxy(x, y)`, `cputc`, `cputs`, `cprintf`, `kbhit()`, `cgetc()`, `revers(1)` (inverse), `cursor(1)`, `screensize(&w, &h)`, `chline`/`cvline` (MouseText on apple2enh). `textcolor`/`bgcolor` are macros that do nothing. `printf` works but pulls in a lot of code: prefer `cputs` and a small number-to-text routine.

## TGI (graphics)

```c
#include <tgi.h>
#include <apple2.h>
tgi_install(a2_hi_tgi);      /* static driver: no file on disk. a2_lo_tgi for lo-res */
tgi_init();
tgi_clear();
tgi_setcolor(TGI_COLOR_WHITE);
tgi_line(0, 0, 279, 191);
tgi_apple2_mix(1);           /* 4 text lines at the bottom */
tgi_uninstall();             /* back to text */
```

On the enhanced target the static driver symbols are `a2e_hi_tgi` / `a2e_lo_tgi` (and `a2e_stdjoy_joy` below). TGI is convenient and slow: fine for setup screens, line art and turn-based games, too slow to animate sprites every frame. For action games, keep TGI for the backdrop and draw sprites with an assembly routine (see `graphics.md`) called through `__fastcall__`.

Builds verified 2026-12-11: a TGI + joystick test program links with both `apple2.cfg` and `apple2-hgr.cfg` (cc65 2.19).

## Joystick

```c
#include <joystick.h>
joy_install(a2_stdjoy_joy);
j = joy_read(JOY_1);
if (JOY_LEFT(j)) ...; if (JOY_BTN_1(j)) ...;
```

The driver reads the analog paddles (slow: up to ~3 ms per read; see `hardware.md`) and thresholds them into 8 directions. Keyboard control is often the better default on the Apple II; offer both.

## Apple-specific library calls

From the cc65 function reference (https://cc65.github.io/doc/funcref.html). It documents a cc65 newer than the installed Homebrew 2.19 (which prints `V2.18`). Each call below was checked by linking against the installed version: `cl65 -t apple2enh` links a program using all the "Installed" rows. They were not run, because the headless runner can't run C programs (see Testing below).

| Call                                                                                                                                           | Installed 2.19                        | What it does                                                                                                                                                                                                            |
| ---------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `get_ostype()`                                                                                                                                 | Yes                                   | Machine: `APPLE_II` `$10`, `APPLE_IIPLUS` `$11`, `APPLE_IIE` `$30`, `APPLE_IIEENH` `$31`, `APPLE_IIC` `$50`, `APPLE_IICPLUS` `$55`, `APPLE_IIGS` `$80`, ... (the high nibble is the family)                             |
| `_dos_type`                                                                                                                                    | Yes                                   | A variable: `$00` = DOS 3.3, `$10`-`$1x` = ProDOS 8 version                                                                                                                                                             |
| `rebootafterexit()`                                                                                                                            | Yes                                   | Reboot instead of returning to DOS when the program ends                                                                                                                                                                |
| `videomode(VIDEOMODE_80COL)` / `VIDEOMODE_40COL`                                                                                               | `apple2enh` only                      | Switches 40/80-column text (needs the 80-column card) and returns the old mode. Newer cc65 also has it for `apple2` and returns -1 without the hardware                                                                 |
| `em_install(a2e_auxmem_emd)` (`a2_auxmem_emd` on `apple2`), then `em_map`/`em_use`/`em_commit`/`em_copyfrom`/`em_copyto`, `em_pagecount()`     | Yes                                   | The IIe/IIc 64 KB of aux RAM as 256-byte pages. Map a page, change it, `em_commit` before mapping another, or the changes may be lost. `em_pagecount` returns 0 if no driver is loaded                                  |
| `getcpu()`                                                                                                                                     | Yes                                   | `CPU_6502`, `CPU_65C02`, `CPU_65816` (IIgs), ...                                                                                                                                                                        |
| `waitvsync()`, `get_tv()`, `beep()`, `allow_lowercase()`, `dir_entry_count()`, `detect_iigs()`/`get_iigs_speed()`/`set_iigs_speed(SPEED_SLOW)` | **No** (`Call to undefined function`) | Newer cc65 only. The reference notes `waitvsync` "will silently fail" on a II+, which has no vblank flag. Until you upgrade, use the per-model vblank code in `frame-and-timing.md` and a speaker click loop for `beep` |

The cross-platform rules (fastcall prototypes, `rand` seeding, decompressors and their costs) are in `nes-development/references/cc65-library.md`. The ROM byte counts there are NES numbers, but the same 6502 library code is linked here. `decompress_lz4` and `inflatemem` are both in the installed `apple2.lib` (not run here). LZSA and ZX02 need a newer cc65.

## Mixing in assembly

Same as the NES: a `.s` file with `.export _name`, called as `void __fastcall__ name(unsigned char a)` (last argument in A/X, the rest on the C stack via `popa`). Keep hot sprite and screen code in asm, game logic in C. Assembly that touches the soft switches is the same as in plain asm programs.

## Testing C programs

The headless runner cannot run them: the runtime startup banks the language card (`$C081`) and calls ROM code (verified: stops at `$D39A`). Use MAME with the user's ROMs, or a GUI emulator, with the program on a ProDOS disk (`disks-and-dos.md`).
