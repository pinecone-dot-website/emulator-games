# nes-mower

A lawn-mowing game for the NES, written in 6502 assembly for ca65. It shows off the techniques from NESdev's [CHR ROM vs. CHR RAM](https://www.nesdev.org/wiki/CHR_ROM_vs._CHR_RAM): the cartridge has no tile ROM at all, so every pixel on screen is put into CHR RAM by the program.

Mow 95% of each lawn before the timer runs out, steering around boulders. There are three lawns.

- **Controls:** D-pad to drive, Start to begin or continue.
- **Board:** NROM-256 with 8 KB of CHR RAM. The ROM is 32,784 bytes: a 16-byte header plus 32 KB of PRG, and no CHR. Mesen, FCEU and Nestopia (this repo's cores) all support it.

## The CHR RAM techniques, and where they live

| Technique (wiki name)           | In this game                                                                                                                                                                                                                                                                                         | Code                                        |
| ------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------- |
| **Drawing / generated tiles**   | The lawn is 224 unique tiles, one per 8×8 patch. Each tile holds 16 cells of 2×2 px. Mowing a cell sets a bit in `mowbits`, and the tile is regenerated: `plane0 = grass tips OR mowed`, `plane1 = NOT mowed`. None of the lawn is stored in ROM.                                                    | `gen_tile`, `mow`                           |
| **Compression**                 | Both pattern tables' static tiles (8 KB) RLE-pack to 420 bytes. Each level's nametable is RLE-packed too. Both are unpacked straight into the PPU with the screen off.                                                                                                                               | `rle_to_ppu`, `tools/assets.py`             |
| **Variable-width text**         | HUD labels and messages are rendered with a proportional font into a 24-tile 1bpp buffer in RAM, then uploaded.                                                                                                                                                                                      | `vwf_print`, `set_message`, `queue_message` |
| **Juxtaposition / cel copying** | The mower sprite always uses the same 4 tiles. Each of its 8 animation cels (4 directions × 2 frames) is copied in when the cel changes, the way Battletoads animates its players.                                                                                                                   | `queue_cel`                                 |
| **Tile animation**              | One background tile's pattern is rewritten every 32 frames, so every flower on screen sways at once.                                                                                                                                                                                                 | `queue_flower`                              |
| **Bandwidth limits**            | All runtime uploads share one vblank queue, capped at 8 tiles (128 bytes) per frame alongside the OAM DMA. Lawn tiles go in first; the cel, flowers and message text use whatever room is left and try again next frame if there isn't any. Big jobs (a new level) turn the screen off for a moment. | `q_alloc`, `flush_queue`, `load_level`      |

One more trick: the HUD and the sprites share pattern table 1, and the lawn uses table 0. A sprite-0 hit on the divider line switches the background table mid-frame. The divider tile is identical in both tables, so the switch can't be seen.

## Build and test

You need cc65 (`brew install cc65`), python3, and Mesen for the tests.

```sh
make            # build/mower.nes
make run        # Mesen if installed, else OpenEmu
make autoplay   # a bot mows all three lawns in Mesen (headless): PASS/FAIL
make shots      # scripted screenshots -> build/shots/
```

`make autoplay` is the regression test. The bot reads the game's own `mowbits` and rock map from RAM, and drives (breadth-first) to the nearest grass. It must clear every lawn before the timer. It also checks that **every `$2007` write lands in vblank or with rendering off**, which is the main correctness rule for a CHR RAM game. A perfect bot needs about 28 s per lawn; the timers are 75, 75 and 80 s.

## Editing

| To change                                   | Edit                                                                                            |
| ------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| Lawns: boulders, start position, time limit | `LEVELS` in `tools/assets.py` (8×7 grid of 16×16 blocks: `.` grass, `R` boulder, `S` start)     |
| Goal percentage                             | `PCT_GOAL` in `tools/assets.py`. Thresholds are precomputed per lawn, so the 6502 never divides |
| Mower art, flowers, fence, boulder, font    | `tools/assets.py`                                                                               |
| Grass texture                               | `grass_tips` in `src/main.s` (plane 0 of the unmowed grass)                                     |
| Messages                                    | `str_*` at the bottom of `src/main.s`. Up to 192 px wide: A–Z, 0–9 and `!.,:'-%`                |
| Upload budget                               | `QMAX_TILES`. Each tile costs about 150 cycles of vblank                                        |

## Bugs worth remembering (all fixed)

- **Deadlock at boot.** The main loop waited for a sprite-0 hit before setting `nmi_ready`, but sprite 0 only reaches the PPU through the OAM DMA that `nmi_ready` triggers. The first NMI now uploads OAM unconditionally.
- **The mower turned into a white square** when facing down or left. A routine kept the requested direction in a scratch byte that a routine it called also used, so `facing` became a pixel coordinate. The cel pointer then ran off into `$FF` padding.
- **Lawn 2 could never reach 95%.** The routine that cleared `mowbits` covered bytes 0–415 of 448, so lawn 1's bottom row stayed "mowed" in RAM. The bot found it: the screen showed 100% grass cut, but the HUD said 93%.
- **The message stuck after its first 4 tiles.** The routine that copies tiles counted its argument down to zero, and the caller then advanced by that zero.
