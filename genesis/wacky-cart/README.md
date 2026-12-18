# Wacky Cart — Genesis / Mega Drive

A native Genesis port of [`nes/wacky-cart`](../../nes/wacky-cart), built with freestanding
C and a small 68000 assembly boot stub. The ROM runs at 320×224 with a first-person
raycast track, model-rendered kart sprites, and stereo FM music with PSG effects.
See [NES and Genesis differences](PARITY.md) for the feature comparison and port checks.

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

| Control               | Action                                  |
| --------------------- | --------------------------------------- |
| Left / Right          | Choose driver/track; steer while racing |
| A or Up               | Accelerate                              |
| B or Down             | Brake, then reverse                     |
| A or Start            | Confirm menu selection                  |
| B in menus            | Back                                    |
| Start in countdown or race | Pause or resume                    |
| Start after finishing | Retry the current track                  |
| C on pause or results | Next track, wrapping after Zigzag        |
| B on pause or results | Open track selection                     |

Choose Dusty Rhinestone, Jeff, Kip, or Bonnie Bruiser, then race Sunday Loop,
Moonlight Mile, or Zigzag against the other three drivers. Complete three laps;
the dashboard shows lap, position, and speed, with a live leaderboard and minimap
above the view. The clock starts at GO. Each track retains the best total time across
all drivers until reset. C or B while paused abandons the current run. B from the
track picker returns to the driver cards. Oil sends the kart through two turns along
its original path. Walls slow the kart, collisions with rivals
cost speed, and reversing through sectors triggers the wrong-way warning.
Moonlight Mile races under a starry, twinkling night sky with a crescent moon.
Every screen has music, including the countdown and all three courses.

## Port details

- Track centre lines, starting grids, sector maps, oil positions, and slanted wall cells
  come from the NES assets. All four drivers are freshly rendered from the shared
  `shared/wacky-cart/kart.html` geometry at **10° camera elevation**, with shaded
  16-entry Genesis palettes (including transparency), five views and six race sizes
  (8 to 48 pixels wide).
- The title combines the NES logo outlines and Genesis faces with a new four-kart
  starting grid. Plane B scrolls a sunset city behind plane A. Highlight colours
  cycle independently. The title uses a separate set of 972 tiles. On entering
  or leaving the title, rendering is disabled while replacing the pattern data.
  The selectors and races share 1,447 tiles below plane A at $C000.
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
  Each ray spans eight screen pixels. Prebuilt tiles provide wall edges at single-pixel
  vertical resolution. At a depth jump, a striped post marks the nearer wall.
  The day sky scrolls behind the walls on plane B. The dashboard wheel has
  three poses, and the oil graphics have four sizes.
- Moonlight Mile's sky is a panorama on plane B, hardware-scrolled with the heading so
  the stars and moon stay fixed in the world. It has a dithered gradient from black through
  navy to a violet horizon glow, and its twinkling stars cycle spare entries in the rivals'
  palettes.
- Rivals are projected, sorted by depth, and clipped in eight-pixel columns against
  the wall depths. The dashboard clips sprites using plane priority.
- VInt samples the pad every display frame, keeping short taps until the game
  consumes them. The simulation catches up between renders. Maps, sprites and
  palettes use DMA at vblank. The build enforces a 128 KiB cartridge ceiling to
  keep ROM DMA sources in one bank.
- The 68000 sequences the NES melodies and bass with stereo FM backing at the
  display interrupt rate. Presentation frames defer audio until after the DMA.
  A small Z80 routine writes PSG packets for effects, engine and noise. It uses
  only local sound RAM and the PSG port. The 68000 takes the bus for YM2612
  programming and mailbox updates. No extra sound assembler is required.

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

In MAME the bot measured 15.4, 15.1 and 15.3 rendered frames per second on Sunday
Loop, Moonlight Mile and Zigzag. A separate Genesis Plus GX smoke test covered
title, menus, acceleration, pause, resume and audio output. Physical hardware
has not been tested.

## Source and assets

- `src/start.S`: cartridge header, reset, TMSS, BSS clear, interrupt handlers.
- `src/game.c`: input, race simulation, raycaster, sprites, menus, timing and HUD.
- `src/audio.h` and `tools/score.py` for FM voices, the PSG worker and NES score conversion.
- `tools/title.py` and `tools/road.py` for the two-plane title, sky, posts, wheel and oil.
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
