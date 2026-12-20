---
name: atari-2600-development
description: Build, debug and play-test Atari 2600 (VCS) homebrew ROMs in 6507 assembly or cc65 C. Use for TIA scanline kernels, playfields, sprites, HMOVE timing, RIOT input and timers, cartridge banking, sound, MAME tests, Stella debugging, or reproducing the 2600 look and sound in a modern renderer or synth.
metadata:
  public: true
  related_ids:
    - 1FM5vqdUKXawIKJ_eN2RULGy4IDlAAAK
    - TPIICudaaHayNJK6PcGyUVfwpYgpQAAG
---

# Atari 2600 development

The 6507 has **76 cycles per scanline** to drive a TIA with no framebuffer.
Sketch the picture in horizontal bands. For each band, decide which objects
are live and when their registers must change. That schedule is the kernel.
Fit game logic and sound around it in blanking and overscan.

## Pick a path first

| Goal | Start with |
| --- | --- |
| New game, cartridge or timing experiment | [ca65 starter](templates/ca65/) builds a 4 KiB NTSC or PAL ROM with a joystick-controlled ship and a fire tone |
| Existing DASM source | Keep its macros, origin, banks and assembler. See [toolchain on macOS](references/toolchain-macos.md) |
| C game logic | [C and cc65](references/c-and-cc65.md) for a tested input example and the cost of the runtime |
| Art, emulation, shader or synth | [Hardware and look](references/hardware-and-look.md) for palettes, aspect ratio, flicker, audio modes and rendering recipes |

## Reference files (load on demand)

| File | Read it when |
| --- | --- |
| [Toolchain on macOS](references/toolchain-macos.md) | Creating a project, building images or choosing an emulator |
| [Hardware](references/hardware.md) | Planning RAM, reset, joystick and console input, timers or bankswitching |
| [Frame and timing](references/frame-and-timing.md) | Allocating scanlines, positioning objects, counting cycles or porting between regions |
| [TIA graphics](references/graphics.md) | Packing playfields and players, controlling copies, delays, priority and collisions |
| [Hardware and look](references/hardware-and-look.md) | Choosing colors, designing art or imitating the machine |
| [Sound](references/sound.md) | Programming voices, calculating notes or scheduling effects |
| [C and cc65](references/c-and-cc65.md) | Linking C, inspecting generated code or adding assembly |
| [Debugging](references/debugging.md) | Automating MAME, inspecting captures or isolating a bad line in Stella |
| [Sources](references/sources.md) | Checking hardware details, assembler conventions and emulator behavior |

## The rules that cause most bugs

1. **The program generates sync.** There is no frame interrupt. Keep VSYNC
   and VBLANK distinct and count every path through the frame, including menus.
2. **The 128 bytes include the stack.** $0180–$01FF aliases $80–$FF. Leave
   room at the top for pushes and return addresses. Start with `CLD`.
3. **TIA reads and writes differ.** Reading $0C samples fire. Writing it
   changes player reflection. Shadow controls in RAM and avoid read-modify-write
   instructions on TIA registers.
4. **Registers persist.** Clear graphics after the last row. Read collision
   latches before `CXCLR`. A strobe reacts to a write of any value.
5. **Check each write deadline.** A cycle moves the beam three color
   clocks. A page crossing or a different addressing mode can displace a player.
   A late `WSYNC` can add a whole line.
6. **Select the region explicitly.** Match the kernel, palette, pacing and
   emulator. The same cartridge bytes can look quite different on PAL.

## Workflow and repo layout

1. Read any game-specific instructions. Copy the starter into
   `atari2600/<project-name>/` using the [setup commands](references/toolchain-macos.md).
   Adapt its README and tests. Preserve an existing game's toolchain and board.
2. Run `make`. Check the ROM size, reset vector, link map and kernel listing.
   Keep generated ROMs, assets, symbols and captures under the game's `build/`.
3. Run `make test` and `make test REGION=pal` for the dual-region starter.
   The [headless runner](scripts/mame-run.py) drives a real cartridge in MAME.
   Inspect the PNGs alongside RAM, VSYNC intervals and the recorded audio.
   Exercise input, release and a boundary case for each changed behavior.
4. Use `make run` for interactive play and Stella for cycle-level checks.
   Report the regions, inputs and emulators actually tested.

For instruction lengths, flags and page penalties use the sibling
[65xx NMOS tables](../65xx-docs/references/opcodes-6502.md). The 6507
supports decimal arithmetic and exposes 13 address lines.
