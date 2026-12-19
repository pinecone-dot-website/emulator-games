---
name: genesis-development
description: Build homebrew Sega Genesis / Mega Drive games (68000 assembly with GNU as from m68k-elf-binutils, or C with SGDK). Use when writing, building, debugging, or play-testing a Genesis ROM; when asking about the VDP (VRAM, CRAM, VSRAM, registers, control-port commands, planes A/B and window, name tables, sprites and the link list, scrolling, DMA, H-interrupts and raster effects, shadow/highlight), the ROM header and TMSS, controllers (3- and 6-button), the Z80 and bus requests, the YM2612 and PSG, or linker scripts and checksums; or when working in an SGDK project (rescomp .res files, SPR_ and VDP_ APIs, XGM). Covers the macOS (Apple Silicon) toolchain and headless testing in MAME.
---

# Sega Genesis / Mega Drive development

The Genesis is a 7.67 MHz 68000 with 64 KB of work RAM, a Z80 for sound, and a VDP with 64 KB of its own VRAM that you reach only through two I/O ports. Graphics are 8x8 tiles in two scrolling planes plus up to 80 hardware sprites, all in 4 palettes of 16 colors. Most Genesis bugs come from breaking a few rules about the VDP and the 68000's alignment. They are listed below. Read the reference file for the area you are working in before you write code.

## Pick a path first

| Goal                                             | Path                                                      | Start with                                     |
| ------------------------------------------------ | --------------------------------------------------------- | ---------------------------------------------- |
| Learn the hardware, small game, full control     | **68000 assembly with GNU as** (m68k-elf), flat ROM       | `templates/asm-gas/`, then `references/vdp.md` |
| Make a game in C quickly, with sprites and music | **SGDK** (C library, resource compiler, XGM sound driver) | `references/sgdk.md`                           |

If the user has not said which, ask once. For "I just want to explore", recommend the assembly template: it builds in under a second, runs headless in MAME with no BIOS, and every byte in it is explainable. For a real game with music, SGDK saves weeks; the toolchain setup on macOS is the cost (see `toolchain-macos.md`).

## Reference files (load on demand)

| File                             | Read it when                                                                                                                                                          |
| -------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `references/toolchain-macos.md`  | Installing or running anything: m68k-elf binutils/gcc, MAME, SGDK via Docker, BlastEm, art and music tools                                                            |
| `references/hardware.md`         | 68000 memory map, I/O and version register, TMSS, the ROM header, controllers, the Z80 bus, regions and timing                                                        |
| `references/vdp.md`              | VDP ports and command words, every register, VRAM layout, tiles, palettes, planes, scrolling, sprites, DMA                                                            |
| `references/frame-and-vblank.md` | Init order, the frame loop, what to do in VInt, DMA budget per frame, H-interrupt raster effects, lag                                                                 |
| `references/sound.md`            | PSG and YM2612 registers, Z80 bus requests, sound drivers (XGM, Echo), trackers                                                                                       |
| `references/sgdk.md`             | Working in SGDK: project layout, build, rescomp `.res` resources, sprites, maps, input, sound, common APIs                                                            |
| `references/debugging.md`        | Black screen, garbage tiles, a crash or freeze, address errors; the MAME runner and debugger; BlastEm                                                                 |
| `references/z80-sound-and-raster.md` | Writing a Z80 driver or DAC sample playback, sharing the YM2612, the Z80/DMA erratum, per-line colour or H-interrupt timing, CRAM dots, line scroll; source-cited, with measurements |
| `references/sega-manual.md`      | What Sega's own Genesis manual (Technical Overview + Sound Software Manual) covers, where its facts went, and its errors (YM2612 operator order, PAL line count, ...) |
| `references/sources.md`          | Finding the right document or forum thread for anything not covered here                                                                                              |

## The rules that cause most bugs

1. **Word and long accesses must be at even addresses.** A `move.w` or `move.l` to or from an odd address raises an **address error** exception and the game dies. Align data (`.align 2` / `.even`) after any byte data, strings especially.
2. **The VDP is only reachable through its ports.** Write a 32-bit command to the control port (`$C00004`) to set an address and target (VRAM, CRAM or VSRAM), then stream words to the data port (`$C00000`). The address bits are scrambled into the command; use a macro (the template's `VRAM_W`).
3. **Write TMSS before touching the VDP.** Later consoles lock the VDP until `"SEGA"` is written to `$A14000`. Check the version register (`$A10001` low nibble) and write it if non-zero. And put `"SEGA"` at `$100` in the header, or the console won't boot the cart at all.
4. **Bulk VRAM work belongs in vertical blank.** During active display the VDP accepts only a trickle of writes (about 18 bytes per line in H40). Write sprite tables, palettes, scroll values and streamed tiles in VInt or right after it, by DMA, or turn the display off (register 1 bit 6) for big loads.
5. **Sprites are a linked list, not an array.** Each entry's link field names the next sprite; link 0 ends the list. A wrong link hides sprites or loops. Coordinates are offset by 128: (128,128) is the top-left of the screen.
6. **20 sprites or 320 sprite pixels per scan line (H40); 16 / 256 in H32.** Beyond that, sprites drop out. Cycle the list order per frame if you go over.
7. **DMA source must not cross a 128 KB boundary,** and the source address and length are in words (address >> 1). Crossing silently wraps and copies garbage. Keep DMA-able graphics inside one 128 KB block or split the transfer.
8. **Request the Z80 bus before touching Z80 space or the YM2612 from the 68000.** Write `$0100` to `$A11100`, wait until bit 0 of `$A11100` reads 0, do the access, then write `$0000`. Holding the bus too long stalls the sound driver.
9. **Registers you don't initialise are random on hardware.** Emulators often zero them. Set all 24 VDP registers, clear VRAM, CRAM and VSRAM, and zero your RAM variables at boot.
10. **Test in more than one emulator, and an accurate one.** MAME (headless, used here) and BlastEm or Genesis Plus GX are good; old Gens/Kega Fusion forgive bugs that real hardware punishes.

11. **In C, `int` maths is 32-bit and calls libgcc.** `int * int`, `int / int` and `%` on the 68000 become `__mulsi3`/`__divsi3` calls; use `s16`/`u16` operands and inline `muls.w`/`divs.w`/`divu.w` (quotient must fit 16 bits) in hot code. Check `objdump -d` for `jsr __` in loops.
12. **gcc can emit `move (An)+,d(An,Xn)`.** The 68000 forms the destination after the source's post-increment, so a byte copy written as `dst[i]=src[i]` (or two pointers that gcc rewrites as base + offset) lands one address high. Seen with gcc 16.2 copying into Z80 RAM. Copy with a small inline-asm `move.b (a0)+,(a1)+` / `dbra` loop and grep the disassembly for `%aN@+,%aN@(` in the build.

## Workflow

1. Set up tools: `references/toolchain-macos.md`. On this Mac `m68k-elf-binutils`, `m68k-elf-gcc` and MAME come from Homebrew.
2. Build: `make` in the template (`game.bin`, `game.sym`, `game.map`; the checksum is fixed by `scripts/fix-checksum.py`), or the SGDK build in `sgdk.md`.
3. **Verify without a GUI** after every change: `scripts/mame-run.py` runs the ROM in MAME headless, holds pad buttons, saves a PNG after each step, prints RAM words by symbol, and can record a WAV. Look at the PNGs and check RAM moves the way the input should move it. `make test` in the template does this. Usage in `references/debugging.md`.
4. Play-test with a window: `make run` (MAME), or BlastEm / OpenEmu's Genesis Plus GX core if installed.
5. When something looks wrong, go to `references/debugging.md` before guessing.

## Relation to this repo

This repo (`emulator-games`) keeps one folder per platform: `nes/`, `appleii/`, `genesis/`. Put new Genesis projects in `genesis/<project-name>/` unless the user says otherwise, starting from a copy of `templates/asm-gas/`. When copying, pass `SKILL=` to `make` (or edit the Makefile) so it still finds `scripts/fix-checksum.py` and `scripts/mame-run.py`. Sibling skills: `.agents/skills/nes-development` and `.agents/skills/apple2-development`; the general game-structure advice there (frame loop, headless verification, bots that play levels) carries over.
