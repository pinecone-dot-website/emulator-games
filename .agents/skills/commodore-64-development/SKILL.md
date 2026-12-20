---
name: commodore-64-development
description: Build, debug and play-test Commodore 64 (C64) homebrew in 6510 assembly or cc65 C. Use for PRG and CRT builds, VIC-II graphics and raster timing, CIA joystick input, SID music and effects, VirtualC64 testing, or reproducing the C64 look and sound in a modern renderer.
---

# Commodore 64 development

The 6510 and VIC-II share 64 KiB of RAM but see different maps. Plan the CPU
layout and the VIC bank together. Decide which code owns interrupts, the
keyboard matrix and the SID voices before adding a game loop.

## Pick a path first

| Goal | Start with |
| --- | --- |
| Action game, joystick input, precise raster work | [ca65 starter](templates/ca65/) builds a BASIC-loadable PRG and a standard 8 KiB CRT from one source |
| Menus, tools, turn-based play or a C project | [C and cc65](references/c-and-cc65.md) uses the stock C64 runtime |
| Reproduce the C64 in a shader, sprite editor or synth | [Hardware and look](references/hardware-and-look.md) and [SID sound](references/sound.md) |

Keep an existing project's assembler, target region and packaging. For a new
prototype, the starter uses PAL and joystick port 2. Test NTSC separately.
For visual work, choose a VIC-II mode before making the art. The same four
colors can be legal in bitmap mode and impossible in character mode.

## Reference files (load on demand)

| File | Read it when |
| --- | --- |
| [Toolchain on macOS](references/toolchain-macos.md) | Setting up cc65, VirtualC64, the runner or a new project |
| [Hardware](references/hardware.md) | Planning memory, banking ROMs, reading the joystick, booting a PRG or CRT |
| [Hardware and look](references/hardware-and-look.md) | Packing tiles, bitmap cells, sprites and palettes or reproducing the display |
| [Frame and timing](references/frame-and-timing.md) | Synchronizing updates, budgeting bad lines, scrolling, splitting the screen or debugging IRQs |
| [Sound](references/sound.md) | Programming SID voices, tuning notes, sharing the filter or scheduling effects |
| [C and cc65](references/c-and-cc65.md) | Building C, linking drivers or reserving memory for VIC data |
| [Debugging](references/debugging.md) | Driving the emulator, reading labels and captures or diagnosing failures |
| [Sources](references/sources.md) | Checking register semantics, timings, file formats and emulator behavior |

## The rules that cause most bugs

1. **CPU banking and VIC banking are independent.** $01 controls the CPU map.
   CIA2 $DD00 selects the VIC's 16 KiB bank with inverted low bits. $D018
   selects the screen and graphics offsets inside it.
2. **Screen codes, PETSCII and ASCII differ.** In the default uppercase font
   a screen byte of 1 draws A. Each cell also needs a color at $D800 + index.
3. **Reserve sprite pointers.** The last eight bytes of each 1 KiB screen
   page belong to sprites. A 1024-byte clear destroys them. Update $D010
   as well as the low X byte when crossing 255.
4. **Treat device reads as operations.** Reading a CIA interrupt register
   acknowledges it. Reading VIC collision registers clears the latches.
   Keep software copies of write-only SID controls and the raster compare.
5. **Budget for the video chip.** Bad lines and sprite fetches steal cycles.
   Measure a crowded scene. A KERNAL timer tick and a video frame can drift.
6. **Check input polarity and port.** Port 2 is CIA1 A ($DC00), port 1 is B
   ($DC01). The five joystick lines are active low. The cc65 driver returns
   pressed bits set.

## Workflow and repo layout

1. For a new game, copy the template into `c64/<project-name>/` as shown in
   [toolchain-macos.md](references/toolchain-macos.md). Read the game's own
   instructions. Adapt its README, controls and tests as the design changes.
2. Run `make` and inspect the link map. Keep generated images, graphics,
   symbols, object files and captures in the game's `build/` directory.
3. Run `make test` and `make test REGION=ntsc`. Inspect the PNGs alongside
   the RAM values. Exercise input, release and an edge case in the changed
   behavior. Use `make run` for interactive play and sound checks.
4. Report the images and regions actually tested. A PRG quickload doesn't
   exercise a 1541 loader. Test disk or tape entry separately when shipping it.

For instruction flags and page-cross penalties use the sibling
[65xx NMOS tables](../65xx-docs/references/opcodes-6502.md).
The 6510 supports decimal arithmetic. Use `CLD` before binary arithmetic
and keep $00/$01 out of your zero-page allocator.
