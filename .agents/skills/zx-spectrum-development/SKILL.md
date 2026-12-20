---
name: zx-spectrum-development
description: Build, debug and play-test Sinclair ZX Spectrum homebrew in Z80 assembly or z88dk C. Use for 48K tape loaders and snapshots, 128K paging, ULA graphics and colour clash, frame timing, keyboard and Kempston input, beeper and AY sound, MAME tests, or reproducing the Spectrum look and sound in a modern renderer.
metadata:
  public: true
  related_ids:
    - 3MQ9nqZUKHby4KO-foWQVQuy4eqlQAAO
    - 1FM5vqdUKXawIKJ_eN2RULGy4IDlAAAK
---

# ZX Spectrum development

The Z80 draws every sprite into a one-bit bitmap. Each 8×8 cell shares
one pair of colours and one brightness bit. Decide what can move across
each cell, how to restore its background and how much work fits in a frame.

## Pick a path first

| Goal | Start with |
| --- | --- |
| New 48K game or hardware experiment | [SjASMPlus starter](templates/sjasmplus/) builds a BASIC-loadable TAP and a Z80 snapshot with a movable ship and beeper |
| Existing game or 128K target | Preserve the assembler, loader and machine model. Check the [memory map](references/hardware.md) before moving code or switching screens |
| Game logic in C | [C and z88dk](references/c-and-z88dk.md) for the Spectrum runtime and assembly boundaries |
| Art, shader or synth | [Hardware and look](references/hardware-and-look.md) for the palette, monochrome-first art, cell search, dithering and sound reproduction |

## Reference files (load on demand)

| File | Read it when |
| --- | --- |
| [Toolchain on macOS](references/toolchain-macos.md) | Setting up SjASMPlus, SkoolKit and MAME or starting a game |
| [Hardware](references/hardware.md) | Planning RAM, BASIC entry, input ports and bank switches |
| [Frame and timing](references/frame-and-timing.md) | Choosing IM 1 or IM 2, budgeting T-states and measuring contention |
| [Graphics](references/graphics.md) | Addressing scanlines, packing SCR images or drawing moving objects |
| [Hardware and look](references/hardware-and-look.md) | Designing around attribute clash or emulating the display |
| [Sound](references/sound.md) | Timing beeper edges or programming the 128K AY-3-8912 |
| [C and z88dk](references/c-and-z88dk.md) | Compiling C and integrating Z80 routines |
| [Debugging](references/debugging.md) | Driving MAME, checking symbols and RAM or diagnosing loader failures |
| [Sources](references/sources.md) | Checking model-specific timings, ports, file formats or tools |

## The rules that cause most bugs

1. **Match the loader to the program.** Check CLEAR, CODE address, USR
   entry and assembler origin together. A snapshot can bypass a broken loader.
2. **Separate pixels and attributes.** The bitmap starts at $4000. Adding
   $100 advances one scanline only within a cell. Attributes at $5800 are linear.
3. **Budget for the ULA.** On a 48K, $4000–$7FFF is contended. Keep hot
   code above it. Even an uncontended full-screen LDIR takes over two frames.
4. **Know who handles interrupts.** HALT needs a wakeup. The ROM's IM 1
   handler uses IY and system variables. Reserve both or supply a handler.
5. **Decode the full port.** The keyboard uses active-low half-rows selected
   by the high byte. Kempston bits are active high. Writes to $FE change
   the border and beeper together.
6. **Keep the stack visible.** On a 128K, the CPU bank at $C000 and the
   ULA display bank have separate selectors. Keep paging code, interrupt
   state and the stack in fixed RAM during switches.

## Workflow and repo layout

1. Read game-specific instructions. For a new game, follow the
   [setup commands](references/toolchain-macos.md) to copy the starter
   into `zxspectrum/<project-name>/`. Adapt its README and tests.
2. Run `make`. Inspect the listing, symbols and tape blocks. Keep generated
   assets, binaries, tape images, snapshots and captures under `build/`.
3. Run `make test`. Inspect the PNGs alongside RAM and audio. Exercise
   press, hold, release and a boundary case. Use `make run` for live play.
4. Report the machine, emulator, loading path and inputs verified. Run
   `make test128` for the separate paging and AY example. The
   [runner](scripts/mame-run.py) selects 48K or original 128K from
   snapshot metadata. Check other models separately.
