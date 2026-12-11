# nes-driver

A first-person driving demo for the NES, written in 6502 assembly for ca65. You drive from the cockpit, looking down a pseudo-3D road with curves, perspective lane markings, stripes rushing toward you, and mountains that pan as the road bends. Traffic cars grow as you close in. Hit one and you crash; get past one and the PASSED counter goes up. Leave the road and the grass slows you down.

- **Board:** NROM-256 (mapper 0). There is no scanline IRQ, so the road is drawn by a cycle-counted raster loop started from a sprite-0 hit.
- **Controls:**
  - A or Up: gas.
  - B or Down: brake.
  - Left and Right: steer. Steering only works while moving, and turns more sharply at speed.
- **Sound:** the engine (pulse 1) rises in pitch with speed. Crashes and off-road rumble play on the noise channel.

## Build and run

You need cc65 (`brew install cc65`) and python3. The Mesen-based tests also need Pillow only if you want to make contact sheets; the tools themselves don't.

```sh
make            # build/driver.nes (+ .dbg, .map, .labels)
make run        # Mesen if installed, else OpenEmu
make shots      # cycle-accurate Mesen screenshots of a scripted drive -> build/shots/
make timing     # measures the raster loop's PPU write timing in Mesen; prints PASS/FAIL
```

Run `make timing` after any change to the raster loop, `SPR0_X`, or anything that makes a frame's work longer. It checks that every per-line write lands in hblank and that every frame draws all 81 raster lines, so no dropped frames. Both `make shots` and `make timing` run Mesen headless through its `--testRunner` mode. No window opens and no Mesen settings are changed.

## How the road works

The screen has three bands:

| Scanlines | Nametable rows | What                                                                                      |
| --------- | -------------- | ----------------------------------------------------------------------------------------- |
| 0–95      | 0–11           | Sky and mountains: one 512 px panorama across both nametables, scrolled as a whole by NMI |
| 96–175    | 12–21          | Road: a 512 px wide picture centred at x = 256, re-scrolled on every line                 |
| 176–239   | 22–29          | Dashboard: scroll 0, nametable 0. Digits are updated in NMI                               |

- **Perspective and curves.** Line `i` of the road (0 = horizon) gets its own horizontal scroll:

  ```text
  128 + lat_px * (i+1)/80 - curve * k(k+1)/2 / 256,   k = 79 - i
  ```

  The first term slides the road under you as you steer. Near lines move more than far ones, which gives the perspective. The second term bends far lines more than near ones, which makes the curve. `build_tables` accumulates both terms with a single running sum, about 118 cycles per line.

- **Stripes.** `tools/gfx.py` draws the road twice using the _same tile numbers_: pattern table 0 holds the light version (white rumble strips, lane dashes, light grass) and pattern table 1 the dark version. Each line picks a table using `(z(i) + distance) & 8`, where `z(i) = 4096/(i+1)` is that line's distance. As the distance counter grows, the bands slide toward you.
- **Raster loop.** Sprite 0 sits hidden behind the mountains, with its opaque row on line 95. When it hits, the loop runs 80 times at 113⅔ cycles each and writes `$2006, $2005, $2005, $2006` plus `$2000` for the next line. The order matters: the last three writes have to land in hblank. The comments in `src/main.s` and the skill's `frame-and-nmi.md` explain why.
- **Frame budget.** The loop takes about 9k cycles and the tables about 9.5k, out of 29.8k. Game logic runs right after the raster. `build_tables` starts straight after the logic, and NMI interrupts it partway through. The main loop never polls `$2002` around the start of vblank, because doing that cancels NMIs.
- **Traffic.** Each car has a distance `z` and a lane. `zline[z/16]` gives the road line it sits on. `road_scale` and `curve_t` place it horizontally, so the car follows the road's curve. `car_size` picks one of four metasprites (8, 16, 24 or 32 px wide).

## Tuning

| To change                               | Edit                                                                    |
| --------------------------------------- | ----------------------------------------------------------------------- |
| The course (curves and lengths)         | `track:` in `src/main.s`: (length, curve) pairs, curve between −9 and 9 |
| Top speed, acceleration, grip           | Driving constants at the top of `src/main.s`                            |
| Traffic speed and spawn distance        | `spawn_car`                                                             |
| Road width, stripes, colours            | `road_pixel` in `tools/gfx.py`, and `palette:` in `src/main.s`          |
| Mountains, dashboard, font, cars, wheel | `tools/gfx.py`                                                          |

Limits to respect:

- With `MAX_CURVE` above about 10, far-line offsets overflow a signed byte.
- With `LAT_LIMIT` above about 120, the road picture wraps at the screen edge.
- Changing the number of road lines means changing the whole timing.

## Layout

```text
src/main.s            game, raster loop, road tables, traffic, sprites, NMI
src/audio.s           engine, crash and off-road sounds
tools/gfx.py          generates CHR, both nametables and the lookup tables (build/gfx.inc)
tools/mesen-shots.py  headless Mesen screenshots (also in the nes-development skill)
tools/mesen-timing.py headless Mesen PPU write-timing check
tools/headless-run.mjs jsnes harness: audio capture (jsnes can't render the raster road reliably)
```
