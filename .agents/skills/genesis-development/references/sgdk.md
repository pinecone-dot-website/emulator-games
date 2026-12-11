# SGDK (C)

SGDK (https://github.com/Stephane-D/SGDK, by Stéphane Dallongeville) is the standard C kit for the Genesis: a library (VDP, sprites engine, DMA queue, maps, input, math, memory), `rescomp` (turns PNGs, Tiled maps, VGMs and WAVs into ROM data and C headers), and the XGM2 Z80 sound driver.

**Not yet verified on this Mac.** The API names below are SGDK 2.x as remembered, not checked against a checkout. The first time SGDK is set up here: build `sample/basics/hello-world` (or any sample) in Docker, note the version, and check these names against `inc/*.h` of that version. SGDK renames things between major versions (`VDP_setPalette` became `PAL_setPalette`, `SYS_doVBlankProcess` replaced `VDP_waitVSync` + manual updates). When in doubt, the headers and `sample/` folder in the user's SGDK are the authority.

## Project layout

```text
my-game/
  src/        main.c and other .c / .s files
  inc/        your headers
  res/        resources.res plus the PNG, TMX, VGM, WAV files it names
  out/        build output: rom.bin, symbol.txt, rom.out (ELF with debug info)
```

rescomp generates `res/resources.h` (include it) from `res/resources.res`.

## Build

```sh
# from the project folder (see toolchain-macos.md)
docker run --rm -v "$PWD":/m68k -t ghcr.io/stephane-d/sgdk:latest           # build
docker run --rm -v "$PWD":/m68k -t ghcr.io/stephane-d/sgdk:latest clean     # clean
python3 .agents/skills/genesis-development/scripts/mame-run.py genesis out/rom.bin shots 120 R:60
```

`out/symbol.txt` is `nm`-style, so `mame-run.py --sym=out/symbol.txt --peek=player_x:w` works for globals (C names, no leading underscore on m68k-elf).

## A minimal game

```c
#include <genesis.h>
#include "resources.h"

static s16 x = 144, y = 96;

int main(bool hardReset)
{
    VDP_setScreenWidth320();
    PAL_setPalette(PAL1, player_sprite.palette->data, DMA);
    VDP_drawImageEx(BG_B, &background, TILE_ATTR_FULL(PAL0, FALSE, FALSE, FALSE, TILE_USER_INDEX),
                    0, 0, TRUE, DMA);
    VDP_drawText("HELLO GENESIS", 13, 2);

    SPR_init();
    Sprite *player = SPR_addSprite(&player_sprite, x, y, TILE_ATTR(PAL1, TRUE, FALSE, FALSE));

    while (TRUE)
    {
        u16 pad = JOY_readJoypad(JOY_1);
        if (pad & BUTTON_LEFT)  x--;
        if (pad & BUTTON_RIGHT) x++;
        if (pad & BUTTON_UP)    y--;
        if (pad & BUTTON_DOWN)  y++;
        SPR_setPosition(player, x, y);

        SPR_update();             // build the sprite table, queue it for DMA
        SYS_doVBlankProcess();    // wait for V-blank, flush the DMA queue
    }
    return 0;
}
```

## resources.res

```text
PALETTE  pal_main     "gfx/main.png"
IMAGE    background   "gfx/background.png"  BEST
SPRITE   player_sprite "sprites/player.png" 4 4 FAST 5
TILESET  level_tiles  "maps/tiles.png"      BEST
MAP      level1       "maps/level1.tmx"     layer1 BEST
XGM2     music_title  "music/title.vgm"
WAV      sfx_jump     "sfx/jump.wav"        XGM2
```

- PNGs must be **indexed color, 16 colors or fewer** per palette; index 0 is transparent. Use the same palette order across a sprite sheet.
- `SPRITE name file w h compression time`: w and h are the frame size in tiles (a sheet is cut into frames of that size; rows are animations), `time` is frames per animation step.
- Compression: `NONE`, `FAST`, `BEST`, `AUTO`. `BEST` for things loaded once, `FAST`/`NONE` for things streamed every frame.

## Commonly used APIs

| Area    | Calls                                                                                                                                                                       |
| ------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Frame   | `SYS_doVBlankProcess()`, `SYS_setVBlankCallback(fn)`, `SYS_getFPS()`                                                                                                        |
| Text    | `VDP_drawText(str, x, y)`, `VDP_clearText(x, y, len)`, `VDP_setTextPlane(BG_A)`                                                                                             |
| Palette | `PAL_setPalette(PALn, data, DMA)`, `PAL_setColor(index, color)`, `PAL_fadeIn/ PAL_fadeOut`                                                                                  |
| Planes  | `VDP_drawImageEx`, `VDP_setTileMapXY(plane, attr, x, y)`, `VDP_setHorizontalScroll(plane, v)`, `VDP_setVerticalScroll`, `VDP_setScrollingMode(HSCROLL_LINE, VSCROLL_PLANE)` |
| Maps    | `MAP_create(&map_def, BG_A, attr)`, `MAP_scrollTo(map, x, y)` (streams tiles as the camera moves)                                                                           |
| Sprites | `SPR_init()`, `SPR_addSprite`, `SPR_setPosition`, `SPR_setAnim`, `SPR_setFrame`, `SPR_setHFlip`, `SPR_releaseSprite`, `SPR_update()`                                        |
| Input   | `JOY_readJoypad(JOY_1)`, `JOY_setEventHandler(cb)` (cb gets joy, changed, state), `BUTTON_A/B/C/START/X/Y/Z/MODE`                                                           |
| Sound   | `XGM2_play(music)`, `XGM2_stop()`, `XGM2_playPCM(sfx, size, channel)`                                                                                                       |
| Math    | `fix16`/`fix32` fixed point (`FIX16(1.5)`), `sinFix16`, `random()`                                                                                                          |
| Memory  | `MEM_alloc`, `MEM_free`; tile allocation via `TILE_USER_INDEX` and the size of each loaded tileset                                                                          |

## C performance on the 68000

- `s16`/`u16` are the natural size; 32-bit math is fine but `*`/`/` on 32 bits is slow (the 68000 has 16x16 multiply and 32/16 divide only). Use shifts and fixed point.
- Keep structs word-aligned (the compiler does, unless you pack them); never cast a `u8*` at an odd address to `u16*`.
- Avoid floats entirely (software emulated).
- `-O2` or `-O3` is the default in SGDK's makefile; check generated asm (`out/` has the `.s` with `make asm`) for hot loops.
- Interrupt callbacks must be short; never call `SPR_update` from a callback.
