# Genesis Wacky Cart

- Build with `make`; ROM: `build/wacky-cart.bin`. `make run` opens MAME; `make test`
  runs full-race integration tests. `python3 tools/test.py 0` selects one track (0–2).
- `src/start.S` owns vectors, TMSS, BSS clearing, and VInt. `src/game.c` owns the game,
  renderer, hardware access, and PSG sound. `tools/assets.py` imports NES tracks and the Genesis sprite export.
- World coordinates are signed 8.8 map cells; angles are 0–255, with 0 east and 192 north.
  Race simulation catches up using the VInt counter independently of rendering speed.
- Use only 68000 instructions. Word/long data must be even-aligned. Keep the Z80 reset
  while PSG sound is owned by the 68000. Initialise all VDP registers and video memories.
- Upload maps, SAT and palettes at vblank. Tile patterns are loaded with display disabled.
  Plane A: C000, SAT: D800, H-scroll: D000, plane B: E000; maps are 64 tiles wide.
  Never grow tile graphics into the name-table area. DMA sources must not cross 128 KB.
- Plane B rows 5–11 hold the race sky: Moonlight Mile's panorama (`sky_moon`), plain sky
  colour on the other tracks, empty in menus. Its H-scroll is `-heading*8`, and the moon
  sprite uses the same 8 pixels per heading unit; 2048 pixels per turn is four 512-pixel
  plane widths, so the wrap is seamless. Wall-top edge tiles are transparent above the wall.
- Kart sizes 0–4 are resident tiles. Size 5 (48×31, `big_art` in ROM) streams into three
  24-tile slots at `$F000` (tiles 1920–1991), the window name table; the window is
  disabled (registers 0x11/0x12 are 0), so keep it that way or move the slots. Rival i owns
  slot i−1; `big_shown`/`big_upload` hold driver×5+view+1, and uploads run in the same
  vblank as the SAT. The build fails if the ROM passes 128 KB, where a DMA source could
  cross `$20000`.
- There is no `.data` section: `start.S` only clears BSS. Do not give globals initialisers;
  use zero as the starting state.
- SAT entries link to the next entry; the last link is zero. Lower SAT indices win overlaps.
  Race sprites have low priority so high-priority dashboard/HUD tiles clip them.
- Sprite source: `shared/wacky-cart/kart.html`, read-only. `make sprites` renders it
  through `tools/model_sprites.py` at 10° camera elevation with Genesis lighting/palettes.
  Keep `art/kart-sprites.json` and `art/driver-sheet.png` alongside the source. Normal builds
  must use this saved export without requiring Chrome or network access. Sprite rows use
  hexadecimal palette indices 0–f, not NES decimal 0–3. Palette 0 is the world/HUD;
  palettes 1–3 belong to rivals (palette 1 belongs to the selected driver on the title
  and track screens). On driver select, lines 1–2 hold the faces (Dusty/Jeff, Kip/Bonnie)
  and line 3 the selected driver's colours for the highlighted name.
- Driver-select faces come from `tools/faces.py` (64×64, plane tiles, deduplicated). Tile
  graphics are at 1532 of the 1536 tiles before plane A; check the count when adding art.
- Keep track and sprite conversion deterministic. Do not execute the NES graphics generator
  as an import: it writes output on import. Extract its track definitions/functions with AST.
- Tests drive steering/gas through the emulator controller to complete three laps on each
  track. Oil/pause use explicit RAM fixtures after a completed race. Keep that distinction
  visible in test reports. Check screenshots and performance after renderer changes.
- Preserve the upstream Nintendo NES Font attribution and noncommercial share-alike license
  documented in README.md. Do not describe the imported art/font as newly licensed assets.
