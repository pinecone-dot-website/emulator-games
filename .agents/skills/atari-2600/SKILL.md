---
name: atari-2600
description: Atari 2600 (VCS) hardware reference — the TIA, its palette, playfield, players/missiles/ball, and sound — aimed at reproducing the machine's look and sound in a modern renderer or synth. Use to get a 2600 style right (1.6:1 wide pixels, 4 colours per scanline, mirrored 40-block playfield, flicker, the HMOVE comb, out-of-tune AUDC voices) or to diagnose why a 2600-styled render or soundtrack feels wrong.
metadata:
  public: true
  related_ids:
    - 1FM5vqdUKXawIKJ_eN2RULGy4IDlAAAK
    - TPIICudaaHayNJK6PcGyUVfwpYgpQAAG
---

# Atari 2600

The TIA has **no framebuffer**: the CPU rewrites one scanline's worth of registers during
horizontal blank, so the program _is_ the raster. Design rule: **the 2600 varies freely
down the screen and barely at all across it.**

This repo has no 2600 ROM projects yet. The reference is written for reproducing the
look and sound, not for writing 6507 code. If 2600 development starts here, put games in
`atari2600/` and add the toolchain notes to this skill.

## Reference

`references/hardware-and-look.md` covers 160×192 with **1.6:1 wide pixels**, 128 NTSC
colours but only **4 per scanline**, a 40-block playfield that mirrors at screen centre,
2 players + 2 missiles + 1 ball and nothing else, no text mode. It also has the verified
128-entry NTSC palette, the PAL/SECAM differences, the AUDC sound modes and why they're
out of tune, the visual tells (symmetry, colour bars, flicker, the HMOVE comb), and
shader/CPU recipes for each.

## The constraint stack

A console's look isn't a filter. It comes from a stack of limits, and you decide
deliberately which ones to honour. Work down the list:

1. **Raster**: native grid and **pixel aspect ratio**. People skip this most often, and
   it's the most visible. A 2600 render at 160×192 with square pixels is 1.6× too narrow.
2. **Palette**: the master set of colours the hardware can produce.
3. **Simultaneity**: how many colours can be onscreen at once, and at what granularity.
   On the 2600 that's per scanline.
4. **Objects**: sprite counts, per-line limits, and what happens past them (flicker).
5. **Motion & timing**: framerate, 30 Hz multiplex flicker, mid-frame register artifacts.
6. **Output chain**: composite bleed, scanlines, overscan. It's seasoning, and easy to overdo.

**Sound is a separate stack:** pitch quantization, timbre count, channel count, envelope
resolution (volume written by the CPU at frame rate), and mixing. The character comes from
the limits, not the waveform.

## Siblings

- `.agents/skills/nes-development/references/look-and-sound.md`: the NES (color per 16×16 block).
- `.agents/skills/zx-spectrum`: the Spectrum (2 colours per 8×8 cell).
- `.agents/skills/65xx-docs`: 6507 opcode tables (the same instruction set as the 6502), if 6507 code is ever written.
- Colour granularity ladder: **2600 = per scanline → NES = per 16×16 block → Spectrum =
  per 8×8 cell, two colours only.**
