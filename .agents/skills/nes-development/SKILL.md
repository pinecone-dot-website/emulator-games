---
name: nes-development
description: Build homebrew NES games (6502 assembly with ca65, or C with cc65 and neslib), including the nes-starter-kit engine. Use when writing, building, debugging, or play-testing an NES ROM; when asking about PPU, OAM, sprites, nametables, palettes, vblank and NMI, controllers, APU sound, mappers (NROM, UxROM, MMC1, MMC3, MMC5), iNES headers, ld65 linker configs, or PRG/CHR banking; or when modifying an nes-starter-kit project (CODE_BANK, banked_call, Tiled maps, sprite definitions). Covers the macOS (Apple Silicon) toolchain and testing ROMs in OpenEmu-Silicon's FCEU and Nestopia cores. Also the reference for reproducing the NES look and sound outside the console (palette, 16×16 attribute clash, sprite limits, APU character) in a modern renderer or synth.
---

# NES development

The NES is a 1.79 MHz 6502 with 2 KB of RAM, a tile-based PPU that can only be written safely during vblank, and a cartridge that decides how much ROM, which graphics, and which banking tricks are available. Most NES bugs come from breaking one of a few hardware rules. They are listed below. Read the reference file for the area you are working in before you write code.

Sources this skill is built from:

- NESdev Wiki [Programming guide](https://www.nesdev.org/wiki/Programming_guide) and the pages it links to.
- [igwgames/nes-starter-kit](https://github.com/igwgames/nes-starter-kit) v2.0.0: a C top-down adventure engine (neslib, MMC1 SKROM, 128 KB PRG plus 128 KB CHR) with a 38-chapter guide.

## Pick a path first

| Goal                                                        | Path                                                          | Start with                                                                    |
| ----------------------------------------------------------- | ------------------------------------------------------------- | ----------------------------------------------------------------------------- |
| Learn the hardware, small game, full control                | **ca65 assembly, NROM** (32 KB PRG plus 8 KB CHR, no banking) | `templates/nrom-asm/`, then `references/hardware.md`                          |
| Make a game in C quickly                                    | **cc65 with neslib**, NROM or MMC1                            | `references/c-and-cc65.md`                                                    |
| Top-down adventure (Zelda-like) by modifying a working game | **nes-starter-kit**                                           | `references/starter-kit-engine.md`, then `references/starter-kit-cookbook.md` |

If the user has not said which, ask once. For "I just want to explore", recommend the assembly template: it builds in under a second and every byte in it is explainable.

## Reference files (load on demand)

| File                                      | Read it when                                                                                                                                                                                              |
| ----------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `references/toolchain-macos.md`           | Installing or running anything: cc65, Mesen, Docker, node tools, art and music tools; testing ROMs in OpenEmu-Silicon                                                                                     |
| `references/hardware.md`                  | CPU and PPU maps, PPU registers, OAM layout, 8x16 sprites, priority, DMA and decay, nametables, attributes, palettes, controllers, APU, iNES header                                                       |
| `references/mirroring.md`                 | Memory aliases, nametable mirroring and CIRAM wiring, choosing a scrolling layout, HUD splits, edge glitches and mapper settings                                                                          |
| `references/frame-and-nmi.md`             | Init and reset code, the frame loop, what to do in NMI, vblank budget, sprite 0 hit, raster splits                                                                                                        |
| `references/mappers.md`                   | Choosing a board, banking PRG or CHR, the UxROM, MMC1 and MMC3 register sequences, linker configs                                                                                                         |
| `references/mmc5.md`                      | Using MMC5 (mapper 5, ExROM): PRG/CHR banking, PRG RAM, ExRAM and extended attributes (per-tile palette and bank), fill mode, vertical split, its scanline IRQ, multiplier, expansion audio               |
| `references/6502-optimisations.md`        | Making 6502 assembly faster or smaller: tail calls, split pointer tables, the RTS trick, flag tricks, compare-free loops, lookup tables, the BIT trick, and their NES hazards                             |
| `references/cycle-counting.md`            | Timing code exactly: cycle rules of thumb, page-crossing costs, short fixed delays, `dex`/`bne` loop formulas, clockslides, what breaks a counted delay (DMC DMA, NMI), and measuring cycles in Mesen     |
| `references/jump-tables.md`               | Dispatching on a state or type index: `jmp (ptr)`, split lo/hi tables, `rts`/`rti` dispatch, indirect `jsr`, the `$xxFF` bug, measured cycles and bytes, banking and NMI safety                           |
| `references/unofficial-opcodes.md`        | Using undocumented 6502 opcodes (LAX, SAX, AXS, ALR, DCP, SLO, SKB/IGN skips...): ca65 `6502X` mnemonics, which are unstable, PPU-read hazards, measured behaviour in Mesen and jsnes                     |
| `references/fixed-bit-length-encoding.md` | Packing text, map IDs and lookup tables into fixed-width fields, splitting nibbles, decoding across byte boundaries in ca65                                                                               |
| `references/chr-rom-vs-ram.md`            | Deciding between CHR ROM and CHR RAM; uploading tiles at runtime; converting NROM to CHR RAM; tile animation and compression options                                                                      |
| `references/c-and-cc65.md`                | Writing C for the NES: neslib API, performance rules, zero page, mixing C and assembly with `__fastcall__`                                                                                                |
| `references/cc65-library.md`              | Calling cc65's own library (funcref): which functions the installed 2.19 has, measured ROM and cycle cost per call, LZ4/DEFLATE decompression, the stock `nes` runtime and conio, fastcall/`rand` gotchas |
| `references/debugging.md`                 | A ROM shows a black screen, garbage, flicker, or a crash; using Mesen's debugger; testing in OpenEmu                                                                                                      |
| `references/starter-kit-engine.md`        | Working inside an nes-starter-kit project: layout, build, ROM map, banking macros, config files                                                                                                           |
| `references/starter-kit-cookbook.md`      | A specific starter-kit change: sprites, enemies, maps, HUD, text, music, saving, title screen                                                                                                             |
| `references/nesdev-index.md`              | Finding the right NESdev Wiki page for anything not covered here                                                                                                                                          |
| `references/look-and-sound.md`            | Art direction and audio character: the 64-colour palette as an array, attribute clash, pattern budget, APU timbre and mixing, and reproducing the NES look/sound in a modern renderer or synth            |

## The rules that cause most bugs

1. **Write the PPU only in vblank, or with rendering off.** Writing `$2006` or `$2007` while rendering corrupts VRAM and scroll. Queue updates in RAM and flush them in NMI. To draw a full screen, turn rendering off (`$2001 = 0`) first.
2. **Reset `$2005` and `$2006` after VRAM writes.** They share an internal latch and the scroll position. After writing VRAM in NMI, read `$2002`, then write `$2000` and `$2005` (twice) to restore the scroll, or the screen jumps.
3. **Wait two vblanks after reset** before touching PPU registers. The PPU ignores writes for about 29,658 CPU cycles after power-on.
4. **OAM is rebuilt every frame from a RAM page** (usually `$0200`) with `$4014` DMA in NMI. Hide unused sprites with Y = `$EF` to `$FF`, not 0. Sprite Y is one line late: write Y-1.
5. **8 sprites per scanline, 64 total.** The first eight in Y range count, even on transparent rows. Rotate objects in the RAM buffer to spread flicker. Keep sprite 0 fixed if it times a split.
6. **Attributes are 16x16 pixels.** Each 2x2-tile block of background shares one 3-color palette, plus the shared backdrop color. Design art to that grid.
7. **2 KB of RAM, 256 bytes of zero page, 256 bytes of stack at `$0100`.** In C, every `int`, struct array, and local variable costs space and time.
8. **Vblank is short.** About 2,270 CPU cycles on NTSC. Budget 513 or 514 cycles for OAM DMA after the `$4014` write. Expect to move roughly 100 to 160 bytes to VRAM per frame, so do PPU work first in NMI, music last.
9. **Banked code cannot call into another switchable bank directly.** Keep NMI, IRQ, reset, and bank-switch code in the fixed bank. On MMC1 put a reset stub in every bank.
10. **Test in a cycle-accurate emulator before trusting it.** Mesen is the reference for development. FCEU and Nestopia (OpenEmu-Silicon's cores) are fine for play-testing.

## Workflow

1. Set up tools: `references/toolchain-macos.md`. On this Mac, cc65 comes from Homebrew. create-nes-game, which the starter kit uses, has no macOS build.
2. Build: `make` (template) or the starter-kit build in the toolchain file.
3. **Verify without a GUI** after every change: `scripts/headless-run.mjs` runs the ROM in jsnes, holds buttons, saves PNG frames, and prints RAM bytes. Look at the PNGs, and check that RAM moves the way the input should move it. Setup and usage are in `references/debugging.md`.
4. For raster effects (mid-frame scroll, sprite 0, timing), verify in Mesen headless: `scripts/mesen-shots.py` for accurate screenshots, and the write-timing technique in `debugging.md`. Then run in Mesen with the `.dbg` file next to the ROM for source-level debugging.
5. Play-test in OpenEmu-Silicon (built from `~/Documents/dev/OpenEmu-Silicon`): drag the `.nes` into the library. It opens with FCEU or Nestopia.
6. When something looks wrong, go to `references/debugging.md` before guessing.

## Relation to this repo

This repo (`emulator-games`) keeps one folder per platform: `nes/`, `appleii/`, `genesis/`. NES projects live in `nes/` (worked examples: `nes-sidescroller` column streaming, `nes-driver` raster road, `nes-mower` CHR RAM techniques, `nes-demo` real-time 3D + DMC IRQ timer + NMI raster, `nes-raycaster` grid raycaster on MMC3: CHR bank splits per row group + full-view nametable upload under the scanline IRQ + 8x16 metasprite fists with a mid-frame sprite-size switch + projected, depth-sorted punchable sprite enemies), `nes-racing` the raycaster turned kart racer: track carved from a centre line, waypoint AI, sector-based laps and places, multi-view kart metasprites. `mmc5-test` is a mapper-5 hardware test: PRG/CHR/RAM banking self-tests, extended attributes, 8x16 sprite banks, two scanline IRQs per frame, fill mode, with a Mesen checker (`make test`). Put new ones there unless the user says otherwise, and don't commit them unless asked. Sibling skills: `.agents/skills/apple2-development` and `.agents/skills/genesis-development`. For opcode-level facts (bytes, cycles, flags, every undocumented opcode, other 65xx CPUs), see `.agents/skills/65xx-docs`, whose 6502 table is machine-checked against ca65 and Mesen.

The emulator frontend, OpenEmu-Silicon, is a separate checkout at `~/Documents/dev/OpenEmu-Silicon`; its NES cores are `FCEU/` and `Nestopia/`. ROMs built here are handy test inputs when working on those cores.
