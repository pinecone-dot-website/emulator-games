---
name: apple2-development
description: Build homebrew Apple II games and programs (6502 assembly with ca65, or C with cc65's apple2 and apple2enh targets). Use when writing, building, debugging, or play-testing Apple II software; when asking about hi-res (HGR) or lo-res graphics, the text screen, soft switches ($C0xx), the keyboard latch, the speaker, paddles and buttons, page flipping, double hi-res, double lo-res, Applesoft BASIC graphics (HPLOT, DRAW/XDRAW, shape tables), vertical blank on the IIe/IIc/IIgs, the Mockingboard, DOS 3.3 or ProDOS disks, AppleSingle files, AppleCommander, or ld65 configs for the Apple II. Covers the macOS (Apple Silicon) toolchain, a ROM-free headless runner for smoke tests, and MAME.
---

# Apple II development

The Apple II is a 1.02 MHz 6502 (65C02 on the enhanced IIe, IIc and IIgs) with 48 KB to 128 KB of RAM, no sprite hardware, no video interrupts on most models, and a video system that reads straight out of main RAM. Everything you see is bytes you wrote to a screen page. Everything you hear is the CPU flipping a speaker by touching an address. The bugs come from a handful of rules, listed below. Read the reference file for the area you are working in before you write code.

## Pick a path first

| Goal                                         | Path                                                     | Start with                                          |
| -------------------------------------------- | -------------------------------------------------------- | --------------------------------------------------- |
| Action game, full control, learn the machine | **ca65 assembly, raw binary at $6000, hi-res**           | `templates/hgr-asm/`, then `references/graphics.md` |
| Text, menus, turn-based, puzzles, tools      | **cc65 C** (`-t apple2` or `-t apple2enh`), conio        | `references/c-and-cc65.md`                          |
| Ship a bootable disk                         | Either of the above, then a DOS 3.3 or ProDOS disk image | `references/disks-and-dos.md`                       |

If the user has not said which, ask once. For "I just want to explore", recommend the assembly template: it builds in under a second, runs headless with no ROMs, and every byte in it is explainable.

Also ask which machine they target if it matters: a plain II/II+ has no lowercase, no arrow keys up/down, no vertical-blank signal and no 65C02 opcodes. "Any Apple II with 48K" is the safe default; "enhanced IIe or later" unlocks 65C02, 128K, double hi-res and `$C019` vblank.

## Reference files (load on demand)

| File                               | Read it when                                                                                                                                                                            |
| ---------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `references/toolchain-macos.md`    | Installing or running anything: cc65, the headless runner, AppleCommander, MAME and other emulators, art tools                                                                          |
| `references/hardware.md`           | Models and CPUs, memory map, zero page, the soft-switch table, keyboard, buttons, paddles, language card, aux RAM                                                                       |
| `references/graphics.md`           | Text, lo-res or hi-res layout and colors; row address tables; drawing and erasing sprites; page flipping; DHGR and DLGR                                                                          |
| `references/applesoft-graphics.md` | Applesoft BASIC graphics: HGR/HPLOT/HCOLOR, useful CALLs and POKEs, shape tables (format, DRAW/XDRAW, ROT, SCALE), picture slide shows, double hi-res picture file formats              |
| `references/frame-and-timing.md`   | Pacing the game loop, vertical blank per model, cycle counting, speaker sound, the Mockingboard                                                                                         |
| `references/c-and-cc65.md`         | Writing C: targets, configs, conio, TGI graphics, joystick driver, start address and HGR memory, Apple library calls (`get_ostype`, aux RAM via `em.h`; what 2.19 lacks), mixing in asm |
| `references/disks-and-dos.md`      | Getting a program onto a disk image: DOS 3.3 vs ProDOS, file types, AppleSingle, AppleCommander commands, booting                                                                       |
| `references/debugging.md`          | Black or garbage screen, a hang, a crash back to the monitor; the headless runner; the MAME debugger                                                                                    |
| `references/sources.md`            | Finding the right manual, book or web page for anything not covered here                                                                                                                |

## The rules that cause most bugs

1. **Hi-res rows are not contiguous.** Row y starts at `$2000 + (y mod 8)*$400 + ((y/8) mod 8)*$80 + (y/64)*$28`. Use a 192-entry table of row addresses (the template builds one at assembly time). Adding 40 to get "the next row" is wrong.
2. **A hi-res byte is 7 pixels, not 8.** Bit 0 is the leftmost pixel, bits 0-6 are pixels, bit 7 shifts the byte's pixels half a pixel and picks the color pair. Moving a sprite 1 pixel needs 7 pre-shifted copies or shifting at draw time. Byte-column movement (7 pixels) is the cheap default.
3. **Color depends on the column.** A lone pixel at an even screen x is violet (blue with bit 7 set); at odd x it is green (orange). Two adjacent lit pixels are white. A sprite moved by an odd number of pixels changes color. `graphics.md` has the details.
4. **Never write to `$C000-$C0FF` by accident.** Every access, read or write, to a soft switch flips something: `$C030` clicks the speaker, `$C050-$C057` change video mode, `$C080-$C08F` bank the language card, `$C0E8`+ can spin up a disk drive. Indexed stores that run off the end of a buffer at `$BFxx` hit them.
5. **Clear the keyboard strobe.** `$C000` bit 7 stays set until you touch `$C010`. Forget it and the same key repeats forever.
6. **Watch the memory DOS and ProDOS own.** On a 48K machine, DOS 3.3 and ProDOS's BASIC.SYSTEM live at `$9600-$BFFF`. Hi-res page 1 is `$2000-$3FFF` and page 2 is `$4000-$5FFF`. A program loaded at `$0803` that grows past `$1FFF` is overwritten the moment you draw. Load action games at `$6000`, or keep code below `$2000` and data above `$6000`.
7. **Zero page belongs to the ROM and DOS unless you never return.** Safe everywhere: `$06-$09`, `$19-$1E`, `$CE-$CF`, `$EB-$EF`, `$FA-$FF`. If the program never calls the ROM and never exits, you may take the rest, but then `RTS` to DOS will crash.
8. **There is no frame interrupt on a II/II+.** Pace the loop by counting cycles, or poll the vertical-blank flag on machines that have one (`$C019`, polarity differs per model). See `frame-and-timing.md`.
9. **Sound costs CPU.** The speaker is one bit you toggle; a tone is a timed loop that does nothing else. Short clicks between frames, or a Mockingboard, are the ways around it.
10. **`CLD` at entry.** Nothing guarantees decimal mode is off when your program starts.

## Workflow

1. Set up tools: `references/toolchain-macos.md`. On this Mac cc65 comes from Homebrew; the headless runner needs a one-time `py65` venv.
2. Build: `make` in the template (raw binary at `$6000` plus `game.labels` for symbols), or `cl65` for C.
3. **Verify without a GUI** after every change: `scripts/headless-run.py` runs the binary on a 6502 with the Apple II soft switches, holds keys, saves PNGs of the hi-res or lo-res screen, prints the text screen, peeks RAM and counts speaker clicks. Look at the PNGs and check the RAM moves the way the keys should move it. `make test` in the template does this. It has **no ROM and no DOS**: code that calls `COUT`, `HOME`, or anything at `$C100+` stops the run, and so does cc65's C runtime. Usage in `references/debugging.md`.
4. For ROM-dependent code, C programs, disk images and timing, run the real machine in MAME (`apple2ee`, needs the user's own Apple ROM files) or a GUI emulator; see `toolchain-macos.md`.
5. Make a disk image when it is ready to share: `make dsk` (DOS 3.3, needs AppleCommander) or the ProDOS recipe in `disks-and-dos.md`.
6. When something looks wrong, go to `references/debugging.md` before guessing.

## Relation to this repo

This repo (`emulator-games`) keeps one folder per platform: `nes/`, `appleii/`, `genesis/`. Put new Apple II projects in `appleii/<project-name>/` unless the user says otherwise, starting from a copy of `templates/hgr-asm/`. When copying, pass `SKILL=` to `make test` (or edit the Makefile) so it still finds `scripts/headless-run.py`. Sibling skills: `.agents/skills/nes-development` (same 6502, same cc65; its 6502 and C-performance advice applies here) and `.agents/skills/genesis-development`. For opcode tables (6502, and the enhanced IIe/IIc 65C02, with what differs on the IIgs's 65816), see `.agents/skills/65xx-docs`. For copy, splash screens and docs in the spirit of the platform, the user has a `beaglebros` skill.
