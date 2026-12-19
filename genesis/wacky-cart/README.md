# Wacky Cart — Genesis / Mega Drive

A native Genesis port of [`nes/wacky-cart`](../../nes/wacky-cart), built with freestanding
C and a small 68000 assembly boot stub. The ROM runs at 320×224 with a first-person
raycast track, model-rendered kart sprites, and stereo FM music with PSG effects.
See [NES and Genesis differences](PARITY.md) for the feature comparison and port checks.

| Title                                  | Track select                            |
| -------------------------------------- | --------------------------------------- |
| ![Title screen](screenshots/title.png) | ![Track select](screenshots/tracks.png) |

| Sunday Loop                                      | Moonlight Mile                                         | Zigzag                                 |
| ------------------------------------------------ | ------------------------------------------------------ | -------------------------------------- |
| ![Sunday Loop race](screenshots/sunday-loop.png) | ![Moonlight Mile race](screenshots/moonlight-mile.png) | ![Zigzag race](screenshots/zigzag.png) |

Screenshots are MAME captures of the controller-driven test race, scaled 2× with nearest-neighbour.

## Build and play

Requires `m68k-elf-gcc`, `m68k-elf-binutils`, Python 3 with Pillow, and MAME for testing.
No SGDK, Docker, browser, or network access is needed to build.

```sh
make -C genesis/wacky-cart
make -C genesis/wacky-cart run
make -C genesis/wacky-cart navigation
make -C genesis/wacky-cart test
```

Load **`build/wacky-cart.bin`** in MAME, Genesis Plus GX, or another Genesis emulator.
From this folder, `make`, `make run`, and `make test` work too.

| Control                    | Action                                  |
| -------------------------- | --------------------------------------- |
| Left / Right               | Choose driver/track; steer while racing |
| A or Up                    | Accelerate                              |
| B or Down                  | Brake, then reverse                     |
| A or Start                 | Confirm menu selection                  |
| B in menus                 | Back                                    |
| Start in countdown or race | Pause or resume                         |
| Start after finishing      | Retry the current track                 |
| C on pause or results      | Next track, wrapping after Zigzag       |
| B on pause or results      | Open track selection                    |

Choose Dusty Rhinestone, Jeff, Kip, or Bonnie Bruiser, then race Sunday Loop,
Moonlight Mile, or Zigzag against the other three drivers. Complete three laps;
the dashboard shows lap, position, and speed, with a live leaderboard and minimap
above the view. The clock starts at GO. Each track retains the best total time across
all drivers until reset. C or B while paused abandons the current run. B from the
track picker returns to the driver cards. Oil sends the kart through two turns along
its original path. Walls slow the kart, collisions with rivals
cost speed, and reversing through sectors triggers the wrong-way warning.
Each course has its own look: Sunday Loop's red and white barriers under clouds and green
hills, Moonlight Mile's twinkling stars, crescent moon and lit skyline, and Zigzag's desert
sunset with mesas and a setting sun. Every screen has music, with FM instruments, a stereo
echo and sampled drums, including the countdown and all three courses.

## Port details

- Track centre lines, starting grids, sector maps, oil positions, and slanted wall cells
  come from the NES assets. All four drivers are freshly rendered from the shared
  `shared/wacky-cart/kart.html` geometry at **10° camera elevation**, with shaded
  16-entry Genesis palettes (including transparency), five views and six race sizes
  (8 to 48 pixels wide).
- The title combines the NES logo outlines and Genesis faces with a new four-kart
  starting grid. Plane B scrolls a sunset city behind plane A. Highlight colours
  cycle independently. The title (972 tiles), the menus (397) and the race (1,379)
  each have their own pattern bank, loaded with the display off when the scene
  changes. The race bank also loads the current course's scenery (up to 239 tiles),
  which spills into unused VRAM after the H-scroll table, the sprite table and the
  big-kart slots.
- The five smaller sizes stay in VRAM. The closest (48×31) would need 480 more tiles, so it
  stays in ROM. Each rival has a 24-tile slot at `$F000`, the window plane's area, which
  this game doesn't use. A slot is filled by DMA in vblank, only when that rival's driver or
  view at that size changes.
- The driver select follows the NES layout: four framed cards in a row, short names
  underneath, and the selected driver's full name and tagline. Each card is a 64×64
  close-up drawn by `tools/faces.py` after the NES portrait designs, shaded in Genesis
  colours. `python3 tools/faces.py` writes a review sheet to `build/faces.png`.
  `tools/assets.py` converts the tracks and saved Genesis sprite export at build time;
  it leaves the NES files untouched.
- The renderer casts 40 rays through a grid, intersecting diagonal barrier faces.
  Each ray spans eight screen pixels; a hand-written 68000 loop marches each ray.
  Every possible column (two horizon styles, nine wall variants, heights 0-90) is
  precomputed in ROM, so drawing a column is 19 word copies. Walls have a light and
  dark cap rail, a dark foot, four distance shades fogging toward the horizon colour,
  darker north/south faces, and panels anchored to the wall a quarter cell wide. At a
  depth jump, a striped post marks the nearer wall.
- Colour goes beyond 64 CRAM entries with an H-interrupt every second line that
  rewrites one colour: the HUD panels, the sky and the floor are gradients with up to 112
  colours, dithered between lines. The floor stripes move with speed at the full
  display rate even while the world draws at 20-30 frames a second: every road phase of
  every course is a complete interrupt program in ROM (522 KB), and VInt just picks one.
- Palettes: line 0 is the HUD, sky and shared colours; the four drivers share lines 1-2
  (each uses black, white, grey and five colours of its own); line 3 is the course's
  walls, posts, floor and scenery, so every track has its own 15 colours.
- Each course has a 512-pixel panorama on plane B, hardware-scrolled with the heading
  so it stays fixed in the world, with clouds drifting on their own rows: hills and a
  tree line, a skyline with lit windows under twinkling stars and a crescent moon, or
  mesas, buttes and cacti under a setting sun.
- Rivals are projected, sorted by depth, and clipped in eight-pixel columns against
  the wall depths, with shadows under them. Countdown, lap and warning messages are
  16×16 sprite letters with a yellow-to-red ramp. The dashboard has a 12-segment speed
  gauge and a three-pose wheel; the HUD repaints its panels only when the layout changes.
- VInt samples the pad every display frame, keeping short taps until the game
  consumes them. The simulation catches up between renders. Maps, sprites and
  palettes use DMA at vblank. DMA transfers split at 128 KB boundaries, so data can
  sit anywhere in the cartridge (up to 4 MB; the build is about 750 KB).
- Sound: a 161-byte Z80 driver, assembled by `tools/z80.py`, owns the YM2612. It plays
  synthesized kick, snare, hat and tom samples through the DAC at 10.65 kHz, paced by
  YM timer A, from Z80 RAM, and applies FM register writes that the 68000 queues in a
  ring buffer. Five FM voices play the NES melody and bass with a brassy lead with
  vibrato, a plucked bass, panned electric-piano stabs and a quieter echo of the lead
  on the right. The 68000 writes the PSG itself: an engine made of periodic noise whose
  pitch follows speed, tyre squeal while spinning, and effects. The Z80 never uses the
  68000 bus, so VDP DMA can start at any time.

## Regenerate driver sprites

```sh
make sprites  # from genesis/wacky-cart
```

This uses headless Google Chrome (override its executable with `CHROME`) and the
Three.js CDN dependency referenced by the model page. `tools/model_sprites.py`
creates a temporary Genesis rendering variant in `build/`, adds directional lighting,
and snaps pixels to 3-bit-per-channel CRAM palettes. It saves
`art/kart-sprites.json` and the review sheet `art/driver-sheet.png`, then rebuilds the
ROM. Regular `make` uses the saved export and needs neither Chrome nor the network.
The shared model page and NES sprite export are left unchanged.

## Verification

Run these from `genesis/wacky-cart` after building.

```sh
make navigation                # menu loops, audio, short taps, pause, driver and course changes
make test                      # three full races and post-race fixtures
python3 tools/test.py 0        # Sunday Loop only
python3 tools/test.py 1 2      # Moonlight Mile and Zigzag
SYSTEM=megadriv python3 tools/test.py 0  # PAL MAME variant
```

The controller-only navigation test writes snapshots, RAM readings and the MAME
stereo recording to `build/navigation/`, including a 13-second `title.wav` excerpt. The race bot drives three laps through
the controller on each course, checks the soundtrack and best time, then tests
retry, advance or track selection. Only after this does it use a RAM fixture
for an oil spin, pause and recovery. See `build/test/genesis-{0,1,2}/`.

In MAME the bot measured 26.5, 28.5 and 24.1 rendered frames per second on Sunday
Loop, Moonlight Mile and Zigzag (15.4, 15.1 and 15.3 before the renderer work).
An earlier build passed a Genesis Plus GX smoke test; this version has been tested in
MAME only, and physical hardware has not been tested. MAME does not show CRAM dots or
DMA timing, so the per-line colour writes should be checked in BlastEm or on hardware.

## Source and assets

- `src/start.S`: cartridge header, reset, TMSS, BSS clear, interrupt handlers.
- `src/game.c`: input, race simulation, raycaster, raster control, sprites, menus, timing and HUD.
- `src/audio.h`: FM queue, Z80 boot, sequencer and PSG engine; `tools/score.py`: NES score
  conversion, drum patterns and FM patches; `tools/z80.py`: Z80 driver, assembler and drums.
- `tools/race_art.py`: palettes, raster gradients, walls, posts, scenery, HUD and sprite font.
- `tools/title.py` for the two-plane title.
- `tools/assets.py`: deterministic conversion from NES tracks and saved Genesis sprites.
- `tools/model_sprites.py`: shaded 10° model rendering and Genesis palette export.
- `tools/faces.py`: driver-select close-ups and their two palette lines.
- `tools/test.py`: MAME integration tests and controller-driven racing bot.
- `md.ld`: ROM/RAM placement; `Makefile`: ROM build and checksum.

The imported Nintendo NES Font is by **Goatmeal / FontStruct (2010)**, licensed
**CC BY-NC-SA 3.0**. Its attribution and license remain in
[`nes/wacky-cart/art/fonts/nintendo-nes-font`](../../nes/wacky-cart/art/fonts/nintendo-nes-font).
The imported kart artwork retains the NES project's provenance; this port does not
relicense those assets.
