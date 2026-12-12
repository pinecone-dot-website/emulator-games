# Wacky Cart — Genesis / Mega Drive

A native Genesis port of [`nes/wacky-cart`](../../nes/wacky-cart), built with freestanding
C and a small 68000 assembly boot stub. The ROM runs at 320×224 with a first-person
raycast track, model-rendered kart sprites, and PSG sound.

## Build and play

Requires `m68k-elf-gcc`, `m68k-elf-binutils`, Python 3 with Pillow, and MAME for testing.
No SGDK, Docker, browser, or network access is needed to build.

```sh
make -C genesis/wacky-cart
make -C genesis/wacky-cart run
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
| Start during a race   | Pause / resume                          |
| Start after finishing | Return to driver selection              |

Choose Dusty Rhinestone, Jeff, Kip, or Bonnie Bruiser, then race Sunday Loop,
Moonlight Mile, or Zigzag against the other three drivers. Complete three laps;
the dashboard shows lap, position, and speed, with a live leaderboard and minimap
above the view. Oil causes spinouts, walls slow the kart, collisions with rivals
cost speed, and reversing through sectors triggers the wrong-way warning.
Moonlight Mile races under a starry, twinkling night sky with a crescent moon,
with a PSG bass accompaniment.

## Port details

- Track centre lines, starting grids, sector maps, oil positions, and slanted wall cells
  come from the NES assets. All four drivers are freshly rendered from the shared
  `shared/wacky-cart/kart.html` geometry at **10° camera elevation**, with shaded
  16-entry Genesis palettes (including transparency), five views and six race sizes
  (8 to 48 pixels wide). The title screen's kart is rendered directly at 64 pixels wide.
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
  vertical resolution, so only the name table needs uploading each frame.
- Moonlight Mile's sky is a panorama on plane B, hardware-scrolled with the heading so
  the stars and moon stay fixed in the world. It has a dithered gradient from black through
  navy to a violet horizon glow, and its twinkling stars cycle spare entries in the rivals'
  palettes.
- Rivals are projected, sorted by depth, and clipped in eight-pixel columns against
  the wall depths. The dashboard clips sprites using plane priority.
- VInt counts display frames; simulation catches up between rendered frames. Maps,
  sprite attributes, and palettes upload during vblank. Graphics load at boot with
  the display disabled. The Z80 stays in reset; the 68000 owns PSG sound.
- This is a fresh implementation using the original content, rather than a 6502
  instruction translation. It has a simpler dashboard, 40 rather than 64 rays,
  new PSG effects/accompaniment, and no FM soundtrack or save data.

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

`tools/test.py` launches MAME headlessly. It checks menu input and countdown, then
steers with controller buttons around each track for three complete laps and checks
finish/restart. Explicit RAM fixtures then check oil spinouts and pausing. Screenshots
and logs are saved in `build/test/genesis-0`, `genesis-1`, and `genesis-2`.

```sh
python3 tools/test.py 0       # Sunday Loop only
python3 tools/test.py 1 2     # Moonlight Mile and Zigzag
SYSTEM=megadriv python3 tools/test.py 0  # PAL MAME variant
```

The ROM has also been smoke-tested for 600 frames in the separate Genesis Plus GX
core: title, menu navigation, countdown, race, acceleration, and audio output.
Full-race tests measured about 15 rendered frames/second on Sunday Loop and Zigzag,
and 17 on Moonlight Mile in MAME; simulation uses the display-frame clock. Real hardware has not been tested.

## Source and assets

- `src/start.S`: cartridge header, reset, TMSS, BSS clear, interrupt handlers.
- `src/game.c`: input, race simulation, raycaster, sprites, menus, HUD, PSG.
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
