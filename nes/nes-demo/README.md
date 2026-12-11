# nes-demo

A one-screen NES demo, written in 6502 assembly for ca65, that pushes the graphics as far as an NROM cartridge (no mapper, no scanline IRQ) will go. Everything here runs on the 1.79 MHz CPU, measured cycle-exact in Mesen.

- **Real-time 3D wireframe:** cube, octahedron or icosahedron. Each is rotated, projected and drawn line by line into CHR RAM about 23 times a second (13 for the 30-edge icosahedron). A changes the shape; the D-pad changes the spin.
- **A bouncing, wobbling 16×16 text scroller**, with the scroll rewritten on every one of its 32 scanlines.
- **An OPENEMU / SILICON logo** with a rainbow cycling through its palette.
- **36 sprite stars** in three parallax layers, set _behind_ the background, so they pass behind the wireframe's lines and the logo's letters.
- **Three-channel music:** lead, arpeggios and bass.

## Build, run, check

You need cc65 (`brew install cc65`), python3, and Mesen for the checks.

```sh
make            # build/demo.nes (32,784 bytes: CHR RAM board, no CHR ROM)
make run        # Mesen if installed, else OpenEmu
make check      # Mesen headless: raster timing, DMC IRQ, VRAM safety, 3D frame rates -> PASS/FAIL
make profile    # cycle-exact CPU time per routine
make shots      # screenshots -> build/shots/
```

## How it works

**The frame.**

| When              | Who     | What                                                                                                     |
| ----------------- | ------- | -------------------------------------------------------------------------------------------------------- |
| Line 241 (vblank) | NMI     | OAM DMA; up to 13 tiles of 3D; palettes (flip and rainbow); one column of scroller text                  |
| Lines 15–47       | NMI     | Sprite-0 hit, then 32 raster lines: `$2006, $2005, $2000, $2005, $2006` per line, all in hblank          |
| Line 48           | NMI     | Read the pad; start the DMC "timer" sample; music                                                        |
| Lines 48–~208     | main    | Per-frame bookkeeping, then the 3D renderer: one vertex or one edge per step, resuming where it left off |
| Line ~208         | DMC IRQ | The sample ends. Rendering turns **off** below the logo, and up to 24 more 3D tiles go up before vblank  |

**3D.**

- **Math:** vertices are rotated about Y then X using a sine table and **quarter-square multiplication**: `a·b = ⌊(a+b)²/4⌋ − ⌊(a−b)²/4⌋`, from one 256-entry table, about 50 cycles a multiply. Perspective comes from a 128-entry `64·160/(160+z)` table.
- **Drawing:** Bresenham lines go into a 56×56, 1-bit buffer in RAM. Bytes are laid out so that stepping right is `+1`, stepping down is `+64`, and crossing a tile boundary is `±441`.
- **Plane double-buffering:** each of the 49 tiles holds two frames, one per bitplane. The palette shows one plane (colors 1 and 3, or 2 and 3) while the other is uploaded, so there's no tearing and only 8 bytes per tile go up per frame. Only tiles that hold lines now, or held them last time, are sent.

**Extra upload time from the DMC.** NROM has no scanline counter, but the sound chip's sample channel raises an IRQ when a sample ends. The NMI starts a silent 33-byte sample at 576 CPU cycles per byte, and its IRQ fires around line 208, just under the logo. The IRQ turns rendering off (the bottom of the screen is black anyway) and uses the ~30 lines until vblank to upload more tiles. That raised the cube from 14 to 19 fps. `make check` confirms that the blank always starts below the logo and that the IRQ's last write lands before line 241.

**Raster scroller.** The writes for each line land in hblank, at dots 245–305, as measured by `tools/mesen-timing.py`. The `$2000` write must carry the line's **nametable bit** too, because `$2000` reloads those bits after the first `$2006` has set them. Leaving it out showed the wrong half of the 512 px text ring.

## Profile (cube, per frame of 29,780 cycles)

About 3,300 cycles go to waiting for the sprite-0 hit and about 3,600 to the raster lines themselves: that's the price of an NMI-driven raster. The rest is roughly half 3D (lines, transforms, occupancy) and half bookkeeping. The bookkeeping was cut by moving the star sprites' x into OAM directly, using lookup tables for the wobble, and inlining the multiply's absolute value. Those changes took the cube from 19 to 24 fps.

## Layout

```text
src/main.s            everything: renderer, raster NMI, DMC IRQ, scroller, stars
src/audio.s           three-channel music driver and the song
tools/gfx.py          CHR (both tables), nametables, font, logo, shapes and maths tables -> build/assets.inc
tools/checks.py       make check
tools/mesen-*.py      Mesen headless: screenshots, raster timing, profiler
```
