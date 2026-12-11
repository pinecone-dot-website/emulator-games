# nes-starter-kit: engine reference

Repo: https://github.com/igwgames/nes-starter-kit (v2.0.0, C plus neslib, MMC1 SKROM, built with create-nes-game). The guide lives in `guide/section_1` to `section_5` of the repo, and online at https://nes-starter-kit.nes.science.

Verified against the `main` branch source tree in Dec 2026. Feature chapters live on separate git branches (`section3_*`, `section4_*`, `section5_*`) that were not checked. Diff against them before trusting a chapter's exact code. For per-feature recipes see `starter-kit-cookbook.md`. For building on macOS see `toolchain-macos.md`.

## Getting the code

- `create-nes-game`: the interactive wizard, then choose tutorial → nes-starter-kit.
- Or `git clone https://github.com/igwgames/nes-starter-kit my-game`. create-nes-game works on a plain clone.
- Build: `create-nes-game build`. Run: `create-nes-game run` (Mesen). Clean: `create-nes-game clean`. The ROM and `.dbg` file go to `rom/`. Intermediate `.s` files go to `temp/`: read them to see what your C compiles to.
- Every build prints free bytes per PRG bank. Watch it.

## Project layout

```
.create-nes-game.config.json   build config: mapper, banks, before/after build hooks
config/ca65.cfg (+ _constants.asm)   ld65 memory map; alternates: ca65_256k.*, ca65_chr_ram.*
graphics/   tiles.chr, sprites.chr, ascii.chr; palettes/*.pal; graphics.config.asm (CHR bank list); generated/*.png (for Tiled)
levels/     overworld.tmx, game.tiled-project, tiled-extensions/
sound/      music.ftm -> music.bin, sfx.ftm -> sfx.nsf -> sfx.asm, samples.bin (DPCM)
source/assembly/   neslib.asm, system-runtime.asm (crt0: includes music, sfx, CHR), mapper.asm, mmc1_macros.asm, bank_helpers.asm
source/c/   main.c (state machine), globals.c/.h, configuration/, graphics/, library/, map/, menus/, sprites/, generated/ (tmx2c output)
```

## 0. Engine model (verified against code)

**Build and config.** The project config is `.create-nes-game.config.json`: mapper `"mmc1 (skrom)"`, horizontal mirroring, `useSram: true`, `sramSize: 8`, `prgBanks: 8`, `chrBanks: 16`, library `"neslib with famitracker"`. Build with `create-nes-game build`.
- `beforeStepActions.build`: `tools/nes-starter-kit-tools/tmx2c 3 overworld levels/overworld.tmx source/c/generated/overworld`
- `afterStepActions.build`:
  - `chr2img graphics/tiles.chr graphics/palettes/main_bg.pal graphics/generated/tiles.png`
  - `sprite_def2img ./source/c/sprites/sprite_definitions.c ./graphics/sprites.chr ./graphics/palettes/main_sprite.pal graphics/generated/sprites.png`
  - These PNGs are what Tiled displays. Rebuild after any CHR or sprite-definition change, then use File → Reload in Tiled.
- The tools are installed into `tools/nes-starter-kit-tools/` (gitignored).

**Memory and banks** (`config/ca65.cfg`):
- PRG: `ROM_00`–`ROM_06` are 16 KB switchable banks at `$8000`. `PRG` is the fixed bank at `$C000` (size `$3c00`). `DMC` is at `$fc00`. Total 128 KB.
- CHR: `CHR_00`–`CHR_1F`, each 4 KB.
- RAM `$0300`–`$07FF`. SRAM `$6000`, size `$2000` (8 KB, battery-backed).

| PRG bank | Contents (from `CODE_BANK`/`#define PRG_BANK_*`) |
|---|---|
| 0 (`ROM_00`) | `sound/music.bin`, `sound/sfx.asm` (`system-runtime.asm`) |
| 1 | `PRG_BANK_MAP_LOGIC` (map.c), `PRG_BANK_GAME_TEXT` (game_text.c), `PRG_BANK_ERROR` |
| 2 | `PRG_BANK_HUD`, `PRG_BANK_TITLE`, `PRG_BANK_PAUSE_MENU`, `PRG_BANK_CREDITS_MENU`, `PRG_BANK_GAME_OVER`, `PRG_BANK_MENU_INPUT_HELPERS`, `PRG_BANK_MAP_SPRITES`, `PRG_BANK_PLAYER_SPRITE`, `PRG_BANK_SPRITE_COLLISION` |
| 3 | overworld map data (tmx2c output) |
| 4–6 | free |
| fixed | main.c, load_map.c, sprite_definitions.c (no `CODE_BANK`), neslib, bank helpers, CHR/palette includes |

**CHR banks** (`graphics/graphics.config.asm`): `CHR_00`=`graphics/ascii.chr` (menus and text), `CHR_01`=`graphics/tiles.chr`, `CHR_02`=`graphics/sprites.chr`. `CHR_03`…`CHR_1F` are filler copies of `tiles.chr`, and you can replace any of them. Constants in `system_constants.h`: `CHR_BANK_MENU 0`, `CHR_BANK_TILES 1`, `CHR_BANK_SPRITES 2`. `init_map()` calls `set_chr_bank_0(CHR_BANK_TILES); set_chr_bank_1(CHR_BANK_SPRITES);`, and `initialize_variables()` calls `bank_spr(1)`.

**Banking API** (`source/c/library/bank_helpers.h`):
- `CODE_BANK(n)` at the top of a .c file places its code and rodata in `ROM_0n`. `CODE_BANK_POP()` reverses it.
- `banked_call(bankId, fn)` takes a `void fn(void)` only, so no arguments. Max nesting depth is `MAX_BANK_DEPTH 10`.
- `bank_push(id)` / `bank_pop()`, `set_prg_bank`, `get_prg_bank`, `set_chr_bank_0/1`, `set_mirroring`, `set_nmi_chr_tile_bank` / `unset_nmi_chr_tile_bank`.
- Variable macros: `ZEROPAGE_DEF/EXTERN`, `ZEROPAGE_ARRAY_DEF/EXTERN`, `SRAM_DEF/EXTERN`, `SRAM_ARRAY_DEF/EXTERN`. The SRAM macros put the variable in the `SRAM` segment.
- Pattern: code in bank X can only read data in the fixed bank or in bank X. To read another bank, see `load_map()`, which lives in the fixed bank and does `bank_push(currentWorldId); memcpy(...); bank_pop();`.

**Main loop** (`source/c/main.c`): `while(1){ everyOtherCycle = !everyOtherCycle; switch(gameState){...} ppu_wait_nmi(); }`. States are in `source/c/configuration/game_states.h`:

| State | Value | Behavior |
|---|---|---|
| `GAME_STATE_SYSTEM_INIT` | 0 | `initialize_variables()`, then go to TITLE_DRAW |
| `GAME_STATE_TITLE_DRAW` | 10 | `banked_call(PRG_BANK_TITLE, draw_title_screen); music_play(SONG_TITLE); fade_in();` |
| `GAME_STATE_TITLE_INPUT` | 11 | `handle_title_input` |
| `GAME_STATE_POST_TITLE` | 20 | `load_map`, `draw_current_map_to_a`, `init_map`, `load_sprites`, `ppu_off`, `draw_hud`, `ppu_on_all`, `set_rand(frameCount)`, `music_play(SONG_OVERWORLD)`, then RUNNING |
| `GAME_STATE_RUNNING` | 50 | `update_hud`, `prepare_player_movement`, `update_map_sprites`, `do_player_movement`, `update_player_sprite` (each is a `banked_call`) |
| `GAME_STATE_SHOWING_TEXT` | 60 | `draw_game_text` (bank 1) |
| `GAME_STATE_PAUSED` | 100 | fade, `draw_pause_screen`, `handle_pause_input`, then redraw map and HUD |
| `GAME_STATE_SCREEN_SCROLL` | 150 | `oam_hide_rest(FIRST_ENEMY_SPRITE_OAM_INDEX); banked_call(PRG_BANK_MAP_LOGIC, do_scroll_screen_transition);` |
| `GAME_STATE_GAME_OVER` | 201 | game-over screen, `wait_for_start`, `reset()` |
| `GAME_STATE_CREDITS` | 250 | `music_stop(); sfx_play(SFX_WIN, SFX_CHANNEL_1);`, win screen, credits, `reset()` |

The `default:` case calls `crash_error_use_banked_details(ERR_UNKNOWN_GAME_STATE, …)`, so a new state without a case crashes the game. `do_player_movement()` calls `test_player_tile_collision()` and then `handle_player_sprite_collision()`.

**World and map format:**
- The world is 8×8 rooms (128×96 metatiles). Each room is 16×12 metatiles of 16×16 px. The bottom 3 metatile rows of the 15-row screen are taken by the 48 px HUD (`HUD_PIXEL_HEIGHT 48`) at the top.
- The `playerOverworldPosition` index runs 0–63 (row-major; ±1 moves left/right, ±8 moves up/down).
- Each room is 256 bytes, so one world is exactly 64×256 = 16 KB, a full PRG bank. `load_map()`: `memcpy(currentMap, overworld + (playerOverworldPosition << 8), 256);`
- `currentMap[0..191]` (`MAP_DATA_TILE_LENGTH 192`) are tile bytes:
  - Low 6 bits (`& 0x3f`) are the metatile id 0–63. It maps to CHR 8×8 tile `((id&0xf8)<<2)+((id&7)<<1)`, so there are 8 metatiles per CHR row.
  - The top 2 bits are the palette.
- `currentMap[192..207]` hold 8 sprite slots of 2 bytes each: `[position, spriteDefinitions index]`. Position low nibble is X and high nibble is Y, in 16 px units. A position of `255` means an empty slot.
- Collision (`source/c/sprites/collision.h`): `FIRST_WALKABLE_SPRITE 0`, `LAST_WALKABLE_SPRITE 23`, `FIRST_SOLID_SPRITE 24`, `LAST_SOLID_SPRITE 47`. In other words, rows 1–3 of the 16×16 tileset are walkable and rows 4–6 are solid. `test_collision(tileId, isPlayer)` masks with `& 0x3f`.

**Sprite definitions** (`source/c/sprites/sprite_definitions.c`, `const unsigned char spriteDefinitions[]`, 8 bytes per entry, `SPRITE_DEF_SHIFT 3`, max 64 entries). An entry's position in the array is its id in the Tiled "Sprites" tileset, so **only append to the end**.

| Byte (0-idx) | `SPRITE_DEF_POSITION_*` | Meaning |
|---|---|---|
| 0 | `TYPE` | `SPRITE_TYPE_*` |
| 1 | `TILE_ID` | first 8×8 tile id in sprites.chr |
| 2 | `SIZE_PALETTE` | `SPRITE_SIZE_* \| SPRITE_PALETTE_*` (size mask `0x3f`, palette mask `0xc0`) |
| 3 | `ANIMATION_TYPE` | `SPRITE_ANIMATION_*` |
| 4 | `MOVEMENT_TYPE` | `SPRITE_MOVEMENT_*` |
| 5 | `HEALTH` / `HP_RESTORE` / `SLIDE_SPEED` (NPC id) | enemy HP, heal amount, NPC id. Negative values such as `-60` are used for the invulnerable sliders |
| 6 | `MOVE_SPEED` | subpixels per movement tick |
| 7 | `DAMAGE` | hearts of damage to the player |

Constants in `sprite_definitions.h`:
- Types: `SPRITE_TYPE_NOTHING 0x00`, `KEY 0x01`, `HEALTH 0x02`, `REGULAR_ENEMY 0x03`, `INVULNERABLE_ENEMY 0x04`, `DOOR 0x05`, `LOCKED_DOOR 0x06`, `ENDGAME 0x07`, `NPC 0x10`, `OFFSCREEN 0x7f` (skips all logic). `SPRITE_TILE_ID_OFFSCREEN 0xee` hides the sprite but keeps its logic running.
- Sizes: `SPRITE_SIZE_8PX_8PX 0x00`, `SPRITE_SIZE_16PX_16PX 0x01`.
- Palettes: `SPRITE_PALETTE_0..3` = `0x00/0x40/0x80/0xc0`.
- Animations: `SPRITE_ANIMATION_NONE 0`, `SWAP 10`, `SWAP_FAST 11`, `FULL 50`.
- Movement: `SPRITE_MOVEMENT_NONE 0`, `LEFT_RIGHT 1`, `UP_DOWN 2`, `RANDOM_WANDER 3`.
- Directions (`system_constants.h`): `SPRITE_DIRECTION_STATIONARY 0x02`, `LEFT 0x24`, `RIGHT 0x20`, `UP 0x04`, `DOWN 0x00`. Each value is the tile offset to that direction's first frame (for 16 px sprites).
- **CHR layout for `ANIMATION_FULL`:** row 1 holds down frame 1, down frame 2, up frame 1, up frame 2. Row 2 holds right ×2, then left ×2. For a two-frame `SWAP`, put the two frames adjacent; for example the sphere is at `0xca` and its second frame at `0xcc`.

**Runtime sprite RAM** (`source/c/map/map.h`): `currentMapSpriteData[16 * MAP_MAX_SPRITES]` holds 16 bytes per sprite (`MAP_SPRITE_DATA_SHIFT 4`, `MAP_MAX_SPRITES 8`). Offsets are `MAP_SPRITE_DATA_POS_*`:
- `X` 0 (2 bytes), `Y` 2 (2 bytes)
- `TYPE` 4, `SIZE_PALETTE` 5, `ANIMATION_TYPE` 6
- `HEALTH` / `SLIDE_SPEED` / `NPC_ID` 7
- `TILE_ID` 8, `MOVEMENT_TYPE` 9, `CURRENT_DIRECTION` 10, `DIRECTION_TIME` 11, `MOVE_SPEED` 12, `DAMAGE` 13
- Bytes 14–15 are free.

`currentMapSpritePersistance[64]` holds one byte per room with one bit per slot. Mark a sprite as permanently removed with `|= bitToByte[slot]`.

**Positions** are fixed-point with `PLAYER_POSITION_SHIFT` = `SPRITE_POSITION_SHIFT` = 4, so 1 px = 16 units. A 16 px sprite is 256 units and the screen is 4096×3840 units.

**OAM layout:** sprite 0 is at `0x00` (reserved for the HUD split). `PLAYER_SPRITE_INDEX 0x10`. `0x20`–`0x3F` are free. Map sprites start at `FIRST_ENEMY_SPRITE_OAM_INDEX 0x40`, with 4 hardware sprites each (`MAP_SPRITE_OAM_SHIFT 4`). `0xC0`–`0xFF` are free. Hide a sprite with `oam_spr(SPRITE_OFFSCREEN 0xfe, …)`.

**Per-frame sprite update** (`update_map_sprites()` in `source/c/sprites/map_sprites.c`, bank 2):
1. Resets `lastPlayerSpriteCollisionId = NO_SPRITE_HIT` (255).
2. Animates via `switch` on `ANIMATION_TYPE` using `frameCount` bits.
3. Moves sprites only on alternating frames: `if ((i & 0x01) == everyOtherCycle)`. The movement `switch` uses `do_sprite_movement_with_collision()`.
4. Draws with `oam_spr`.
5. Runs the AABB test against the player. Enemy hitboxes shrink by `SPRITE_HITBOX_OFFSET 24`, and tile collisions use `SPRITE_TILE_HITBOX_OFFSET 10`. A hit sets `lastPlayerSpriteCollisionId = i`.

`handle_player_sprite_collision()` in `player.c` reacts to the hit with a `switch` on `MAP_SPRITE_DATA_POS_TYPE`.

**HUD** (`source/c/graphics/hud.c` and `hud.h`, bank 2):
- `draw_hud()` writes directly to VRAM with `vram_adr`/`vram_put`, so the PPU must be off.
- `update_hud()` runs every frame and builds `screenBuffer` (a 0x20-byte zeropage array) in neslib update format, then calls `set_vram_update(screenBuffer)`.
- Constants: `HUD_POSITION_START 0x0300`, `HUD_HEART_START 0x0361`, `HUD_KEY_START 0x037d`, `HUD_ATTRS_START 0x03f0`; tiles `HUD_TILE_HEART 0xe7`, `HEART_EMPTY 0xe9`, `KEY 0xe8`, `NUMBER 0xf6`, `BLANK 0xf2`, `BORDER_BL 0xf4`, `BR 0xf5`, `HORIZONTAL 0xe5`, `VERTICAL 0xe4`, `HUD_SPRITE_ZERO_TILE_ID 0xfb`.
- neslib update format: `MSB(adr)|NT_UPD_HORZ` (0x40) or `|NT_UPD_VERT` (0x80), then `LSB(adr)`, then `len`, then the tiles, ending with `NT_UPD_EOF` (0xff). A single non-sequential tile is `MSB, LSB, byte`.

**Text engine** (`source/c/graphics/game_text.c`, `PRG_BANK_GAME_TEXT 1`):
- `trigger_game_text(const unsigned char* s)` sets `gameState = GAME_STATE_SHOWING_TEXT` and records `get_prg_bank()`. The string can therefore live in the caller's bank, and is read with `bank_push(currentBank)`.
- Layout is 30 characters per line and 3 lines per page, drawn into the HUD area. There is no word-wrap, so pad lines to exactly 30 characters by hand. Adjacent C literals concatenate.
- A is the advance key (`pad_trigger(0) & PAD_A`). The continue-arrow sprite is `SPRITE_TILE_ID_TEXT_ARROW 0xc2` at `TEXT_ARROW_OAM_ID 0x04`.
- `set_nmi_chr_tile_bank(CHR_BANK_MENU)` combined with sprite 0 switches the HUD to the ASCII CHR.
- ASCII CHR is offset by `TEXT_ASCII_SKIPPED_CHARACTERS 0x20`, so `'0'` is tile `0x10`.

**Menus and text helpers:**
- `put_str(NTADR_A(x,y), "str")` in `source/c/menus/text_helpers.h`; requires the PPU to be off. Also `clear_screen()` and `clear_screen_with_border()`.
- `NTADR_A(x,y)` takes 8×8 tile coordinates on a 32×30 grid.
- `wait_for_start()` in `input_helpers.c`.
- Input idiom: `if (controllerState & PAD_X && !(lastControllerState & PAD_X))`.

**Audio:**
- `music_play(id)`, `music_stop()`, `music_pause(0|1)`, `sfx_play(id, channel)`.
- Song and SFX ids are in `source/c/configuration/system_constants.h`: `SONG_TITLE 0`, `SONG_OVERWORLD 1`; `SFX_HURT 0`, `SFX_HEART 1`, `SFX_KEY 2`, `SFX_GAMEOVER 3`, `SFX_WIN 4`; `SFX_CHANNEL_1..4` = 0..3.

**Other globals** (`source/c/globals.h`): `gameState`, `i`, `j`, `playerHealth`, `playerMaxHealth`, `playerKeyCount`, `currentWorldId`, `screenBuffer`, `controllerState`, `lastControllerState`, `frameCount` (read-only), `everyOtherCycle`, `tempChar1..9,a`, `tempInt1..6`, `bitToByte[8]`, `ABS(x)`.
- The temporaries get clobbered. `player.c` aliases `rawXPosition`=`tempChar1`, `rawYPosition`=`tempChar2`, `tempSpriteCollisionX/Y`=`tempInt1/2`.
- Player state lives in zeropage in `player.c`: `playerXPosition`, `playerYPosition`, `playerXVelocity`, `playerYVelocity`, `nextPlayerXPosition`, `nextPlayerYPosition`, `playerControlsLockTime`, `playerInvulnerabilityTime`, `playerDirection`.

## Banking rules (guide section 3, "putting your code in the right place")

```c
// example.h
#define PRG_BANK_EXAMPLE 6
void do_example(void);
// example.c
CODE_BANK(PRG_BANK_EXAMPLE);          // everything below goes in ROM_06
const unsigned char exampleData[] = {1, 2, 3};
void do_example(void) { /* ... */ }
// caller (any bank)
banked_call(PRG_BANK_EXAMPLE, do_example);    // switch, call, switch back
// with arguments: banked_call can't pass them
bank_push(PRG_BANK_EXAMPLE); do_example_with(5); bank_pop();
```

- Code in bank X sees only the fixed bank and bank X. Data in another bank needs `bank_push`/`bank_pop` around the access, from fixed-bank code.
- Nesting depth is limited to `MAX_BANK_DEPTH` (10, one zero-page byte each).
- If a header has `#define PRG_BANK_...`, the functions it declares must be called through `banked_call`.

## When a bank is full (`ld65: Memory area overflow in 'ROM_03'` or `Start address too low ... STUB_03`)

In order of preference:
1. Move code to a free bank (4 to 6) with `CODE_BANK` and call it through `banked_call`.
2. Delete unused engine features: the static-sprite movers in `map_sprites.c`, 8x8 sprite paths, or the game over, pause, credits, title or error screens.
3. Apply the cc65 performance rules (`c-and-cc65.md`). This is a one-time gain.
4. Grow to 256 KB: rename `config/ca65_256k.cfg` to `ca65.cfg` and `ca65_256k_constants.asm` to `ca65_constants.asm`, then clean and build. Banks 7 to 15 become available. `NES_PRG_BANKS` in the `.cfg` must equal `SYS_PRG_BANKS` in the constants file. A 128 KB InfiniteNESLives cart no longer fits.

## Alternate configurations (guide section 5)

- **CHR banking:** add files to `graphics/graphics.config.asm` slots `CHR_03`… (up to 32 x 4 KB, 3 used). Switch with `set_chr_bank_0(id)` (BG) and `set_chr_bank_1(id)` (sprites), for example in `draw_current_map_to_nametable()` keyed on `currentWorldId`. Keep shared tiles (HUD in the last two rows of tiles, the player sprite, pickups) at the same positions in every set, and update them all when they change.
- **CHR RAM** (branch `section5_chr_ram`): swap in `ca65_chr_ram.*`, remove the CHR `.incbin`s, `.incbin` the `.chr` into a PRG bank, and upload with `vram_adr` + `vram_write` with the PPU off (`initialize_chr_ram_menu`/`_game`). Remove every `set_chr_bank_*` call. **This breaks the text engine**, which depends on CHR ROM switching. Mid-game tile updates go through `set_vram_update`, about 160 bytes or 10 tiles per frame at most. Tile N is at `N * 16`.
- **UNROM 512 / mapper 30** (branch `section5_mapper_30`, builds on CHR RAM): 512 KB PRG, 32 KB CHR RAM in 4 banks. No PRG RAM, so saves require self-flashing. Fixed mirroring. `set_chr_bank_1` is disabled.
- **Assembly functions:** declare `__fastcall__` in a header, write `_name:` with `.export`, and include the `.asm` from the runtime file (the guide says `crt0.asm`; in v2 the runtime is `source/assembly/system-runtime.asm`).
- **CI:** `.github/workflows/main.yml` builds in the `igwgames/create-nes-game` container and uploads `rom/` as an artifact. Delete the S3 steps if you don't use S3.

## Debug helpers

- `crash_error("Title", "message", "VarName", value)` from `source/c/menus/error.h` shows a blue screen.
- Mesen picks up `rom/*.dbg` automatically. Watch `[_gameState]`. `gameState = 0x64` forces pause. See `debugging.md`.
