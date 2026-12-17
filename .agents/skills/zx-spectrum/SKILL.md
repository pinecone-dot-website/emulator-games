---
name: zx-spectrum
description: Sinclair ZX Spectrum hardware reference — the ULA's 1-bit bitmap plus 8×8 attribute layer, the 15-colour palette, colour clash, the beeper and 128K AY — aimed at reproducing the machine's look and sound in a modern renderer or synth. Use to get a Spectrum style right (INK/PAPER per cell sharing one BRIGHT bit, square pixels, monochrome-first art) or to diagnose why a Spectrum-styled render or soundtrack feels wrong.
metadata:
  public: true
  related_ids:
    - 3MQ9nqZUKHby4KO-foWQVQuy4eqlQAAO
    - 1FM5vqdUKXawIKJ_eN2RULGy4IDlAAAK
---

# ZX Spectrum

The ULA's screen is **two layers at two resolutions**: a 1-bit 256×192 bitmap, and a
32×24 attribute layer holding **2 colours per 8×8 cell that share a brightness bit**.
That's 8×8 chroma subsampling with a 1-bit luma. Design rule: **draw the shape in 1 bit,
and colour it in blocks that don't line up with it.**

This is a home computer, not a console. It's here as a style target, and the repo has no
Spectrum projects. If Z80 development starts here, put games in `zxspectrum/` and add
toolchain notes to this skill.

## Reference

`references/hardware-and-look.md` covers the verified 15-colour palette, the attribute
byte layout, the border, the non-linear screen address formula, colour clash and the
monochrome-first art direction that grew up around it, the 48K beeper and 128K AY-3-8912
limits, and a full cell-search + Bayer-dither reproduction recipe. **Square pixels**: it
needs no aspect correction, unlike the 2600 and NES.

## The constraint stack

A machine's look isn't a filter. It comes from a stack of limits, and you decide
deliberately which ones to honour:

1. **Raster**: native grid and pixel aspect (square here).
2. **Palette**: the master colour set.
3. **Simultaneity**: colours at once, and at what granularity. Here it's two per 8×8
   cell, and that's where clash comes from.
4. **Objects**: the Spectrum has no hardware sprites. Everything is drawn into the bitmap.
5. **Motion & timing**: framerate and character-cell-aligned movement artifacts.
6. **Output chain**: composite/RF artifacts. Seasoning only.

**Sound is a separate stack:** pitch quantization, timbre count, channel count, envelope
resolution, and mixing. The 48K beeper is one CPU-toggled bit, and that limit is the sound.

## Siblings

- `.agents/skills/atari-2600`: colour per scanline, no framebuffer.
- `.agents/skills/nes-development/references/look-and-sound.md`: colour per 16×16 block.
- `.agents/skills/apple2-development`: the other 8-bit home computer in this repo (HGR has
  its own colour-fringing clash).
