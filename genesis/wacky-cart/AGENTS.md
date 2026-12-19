# Genesis Wacky Cart

- Build with `make`; ROM: `build/wacky-cart.bin`. `make run` opens MAME; `make test`
  runs full-race integration tests. `python3 tools/test.py 0` selects one track (0–2).
- `src/start.S` owns vectors, TMSS, BSS clearing, VInt and the H-interrupt. `src/game.c` owns
  the game, renderer and hardware access; `src/audio.h` the 68000 side of sound.
  `tools/assets.py` imports NES tracks and the Genesis sprite export and builds the banks;
  `tools/race_art.py` draws the palettes, raster programs, walls, scenery and HUD;
  `tools/z80.py` assembles the Z80 driver and synthesizes the drums; `tools/score.py` the music.
- World coordinates are signed 8.8 map cells; angles are 0–255, with 0 east and 192 north.
  Race simulation catches up using the VInt counter independently of rendering speed.
- Use only 68000 instructions. Word/long data must be even-aligned. Initialise all VDP
  registers and video memories.
- **a4 and a5 belong to the H-interrupt** (`-ffixed-a4 -ffixed-a5`): a5 = `$C00004`, a4 walks the
  current raster program (CRAM command long, colour word per event, every second line). VInt
  calls `raster_vint`, which picks the program, then reloads a4. Inline asm and any new assembly
  must not touch a4/a5. Mask the H-interrupt (`vdp_lock`/`vdp_unlock`, SR level 4, saved and
  restored) around multi-word VDP command sequences in the main program.
- Raster programs are in ROM (`raster_rom[track][phase]`, `raster_menu`): event k colours lines
  2k+2 and 2k+3. Lines 0–39 and 192–223 grade the HUD panel (line 0 index 2), 40–95 the sky
  backdrop (line 0 index 0), 96–191 the floor (line 3 index 1, stripes baked per road phase).
  Nothing else may use those three entries. The title runs with the H-interrupt off.
- Upload maps, SAT and palettes at vblank. Pattern banks (title, menus, race) and the
  per-track scenery load with the display disabled in `load_bank`.
  Plane A: C000, H-scroll: D000 (per 8-line cell), SAT: D800, plane B: E000; maps are 64
  tiles wide. Never grow bank tiles past 1536. Scenery tiles also fill the VRAM gaps at
  `$D380`, `$DA80` and `$F900` (`assets.py` FREE); keep those regions free of anything else.
- DMA may read anywhere in the 4 MB ROM: `dma()` splits a transfer at 128 KB boundaries.
  The build fails above 4 MB. Large precomputed tables (world columns, raster programs)
  are deliberate: ROM is cheaper than CPU time here.
- Plane B rows 5–11 hold each track's scenery panorama (`race_art.scenery`). Its H-scroll is
  `-heading*8`; rows 5–7 also drift (clouds). The moon and sun sprites use the same 8 pixels
  per heading unit; 2048 pixels per turn is four 512-pixel plane widths, so the wrap is
  seamless. Wall-top edge tiles are transparent above the wall.
- `column_words[zigzag][variant][height]` holds every world column (rows 5–23). Variants 0–7
  are two wall materials × four shades, 8 is the warning post. Shade comes from distance,
  north/south faces and the world-anchored panel (quarter cells along the face).
- Kart sizes 0–4 are resident tiles. Size 5 (48×31, `big_art` in ROM) streams into three
  24-tile slots at `$F000` (tiles 1920–1991), the window name table; the window is
  disabled (registers 0x11/0x12 are 0), so keep it that way or move the slots. Rival i owns
  slot i−1; `big_shown`/`big_upload` hold driver×5+view+1, and uploads run in the same
  vblank as the SAT.
- There is no `.data` section: `start.S` only clears BSS. Do not give globals initialisers;
  use zero as the starting state.
- SAT entries link to the next entry; the last link is zero. Lower SAT indices win overlaps.
  Race sprites have low priority so high-priority dashboard/HUD tiles clip them. Big
  messages and the sun/moon are queued before the karts; shadows follow each kart.
- Racing palettes: line 0 HUD/sky/shared, line 1 Dusty + Jeff, line 2 Kip + Bonnie (merged by
  `merge_driver_palettes`; a rival's sprite line is 1 + driver/2), line 3 the course. Spare
  entries 14–15 of lines 1–2 twinkle Moonlight Mile's stars. On driver select, lines 1–2 hold
  the faces and line 3 the selected driver's colours.
- Sprite source: `shared/wacky-cart/kart.html`, read-only. `make sprites` renders it
  through `tools/model_sprites.py` at 10° camera elevation with Genesis lighting/palettes.
  Keep `art/kart-sprites.json` and `art/driver-sheet.png` alongside the source. Normal builds
  must use this saved export without requiring Chrome or network access. Sprite rows use
  hexadecimal palette indices 0–f, not NES decimal 0–3.
- Sound: the Z80 owns the YM2612 and plays DAC drums from Z80 RAM; the 68000 queues FM writes
  (`ym()`, `flush_audio()`) and writes the PSG itself. Never write the YM2612 from the 68000,
  and keep the Z80 off the 68000 bus (no banked ROM reads) unless DMA is coordinated with it.
  Copy into Z80 RAM with `z80_copy`: gcc otherwise emits `move.b (a0)+,(0,a0,d0.l)`, which
  writes one byte high; the Makefile rejects that instruction form.
- Keep track and sprite conversion deterministic. Do not execute the NES graphics generator
  as an import: it writes output on import. Extract its track definitions/functions with AST.
- Tests drive steering/gas through the emulator controller to complete three laps on each
  track. Oil/pause use explicit RAM fixtures after a completed race. Keep that distinction
  visible in test reports. Check screenshots and performance after renderer changes; the
  frame rate is quantised (30 or 20 fps), so measure single phases as well.
- Preserve the upstream Nintendo NES Font attribution and noncommercial share-alike license
  documented in README.md. Do not describe the imported art/font as newly licensed assets.
