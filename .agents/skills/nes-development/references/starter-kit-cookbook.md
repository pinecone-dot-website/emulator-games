# nes-starter-kit: cookbook

One recipe per guide chapter (sections 2 to 4), checked against the `main` branch source. **[MISMATCH]** marks a place where the guide text disagrees with the code; trust the code. Chapters with a named branch have full code on that branch. Read `starter-kit-engine.md` first for the data formats (sprite definitions, map bytes, OAM layout, HUD buffer).

General rules for every recipe:
- Only **append** rows to `spriteDefinitions[]`. A row's index is its id in Tiled.
- Rebuild after changing CHR or sprite definitions, then use File → Reload in Tiled.
- New `gameState` values need a `case` in `main.c`, or the game crashes on the default case.
- PPU-off drawing (`vram_put`, `put_str`) is only allowed between `ppu_off()` and `ppu_on_*()`. While rendering, use `screenBuffer` + `set_vram_update`, and set it back to `NULL` when done.

---

## Contents

- 2.1 Changing the World
- 2.2 Adding New Map Tiles
- 2.3 Changing Sprite Art
- 2.4 Changing Movement
- 2.5 Changing the HUD
- 2.6 Adding a New Collectible Sprite
- 2.7 Adding New Enemies
- 2.8 Adding NPCs and NPC Text
- 2.9 Changing the Music
- 2.10 Changing Sound Effects
- 3.1 Adding a Second Map
- 3.2 Adding Features to the Pause Menu
- 3.3 Mimic Enemy
- 3.4 Attracting or Repelling the Player
- 3.5 Giving the Player a Sword
- 3.6 Adding New Sprite Sizes
- 3.7 Saving the Game
- 4.1 Making a Full Title Screen
- 4.2 Animating Tiles
- 4.3 Playing on a Real NES
- Cross-chapter conflicts and pitfalls (end of file)

## SECTION 2

### 2.1 Changing the World. `guide/section_2/changing_the_world.md`
**Goal:** edit the overworld layout in Tiled.
**Files:** `levels/game.tiled-project`, `levels/overworld.tmx`, `levels/tiled-extensions/`, `source/c/map/map.c` (only needed if you change the map size).
**Steps:**
1. Open `levels/game.tiled-project` in Tiled.
2. Pick the **Overworld Tiles** layer and paint with the **Overworld Tiles** tileset. Pick the **Sprites** layer and place objects from the **Sprites** tileset.
3. Save the .tmx and run `create-nes-game build`. tmx2c converts it.

**Gotchas:**
- Mixing layers and tilesets breaks the build. View → "Highlight current layer" helps you see which layer is active.
- The bundled Tiled extension warns on save. `Map` menu / `ctrl+shift+k` auto-fixes the mix-up.
- Empty tiles are filled with the first tile, so leave no gaps.
- Max **8 sprites per room** (`MAP_MAX_SPRITES 8`). Extras are dropped with a build warning.
- The map is fixed at 128×96 tiles (8×8 rooms of 16×12). Resizing needs changes in `map.c` and in tmx2c, and no guide exists for that. For smaller worlds, leave space unused or pack sub-maps into one map (Zelda-style).
- The `Room Grid` layer is locked and ignored at build.

**Tools:** Tiled (.tmx, .tiled-project).

### 2.2 Adding New Map Tiles. `guide/section_2/adding_new_map_tiles.md`
**Goal:** edit background metatiles and palettes.
**Files:** `graphics/tiles.chr`, `graphics/palettes/main_bg.pal`, `source/c/sprites/collision.h` (walkable/solid ranges), `graphics/generated/tiles.png` (generated).
**Steps:**
1. In NEXXT: Patterns → Open chr `graphics/tiles.chr`, then Palettes → Open `graphics/palettes/main_bg.pal`.
2. Double-click an 8×8 cell to edit it.
3. Save with File → Patterns → "Save 4K (Current Table)". Save palettes separately with File → subpalettes → "save current set".
4. Rebuild so `chr2img` regenerates the PNG for Tiled.

**Data rules:**
- Tiles are 16×16 metatiles. The first 3 rows are walkable and the next 3 rows are solid (`FIRST_SOLID_SPRITE 24`…`LAST_SOLID_SPRITE 47`).
- 4 palettes of 4 colors, with color 0 shared. Any palette can be applied to any tile in Tiled, so design tiles that work with all 4.

**Alternative workflow:** File → Export → "Tileset as bmp file", edit in any program with 4 colors only, then File → Import → "bmp file as tileset".
**Gotcha:** the palette is not saved together with the CHR.
**Tools:** NEXXT (successor to NES Screen Tool / NESST), chr2img. Formats: .chr, .pal, .bmp.

### 2.3 Changing Sprite Art. `guide/section_2/changing_sprite_art.md`
**Goal:** edit sprite graphics.
**Files:** `graphics/sprites.chr` **[MISMATCH: the chapter says `graphics/sprite.chr`]**, `graphics/palettes/main_sprite.pal`.
**Rules:**
- Color 0 is transparent.
- Two-frame sprites need their frames adjacent (e.g. `0xca` and `0xcc` for 16 px). Give the engine the first tile and it finds the rest.
- 4-direction sprites: row 1 = down ×2, up ×2; row 2 = right ×2, left ×2 (copy the player's layout).
- Default sizes are 8×8 and 16×16, laid out with no padding.

Rebuild so `sprite_def2img` regenerates `graphics/generated/sprites.png` for Tiled.
**Tools:** NEXXT.

### 2.4 Changing Movement. `guide/section_2/changing_movement.md`
**Goal:** tune player speed, add a run button, change the hitbox and grid snapping.
**Files:** `source/c/sprites/player.h`, `source/c/sprites/player.c` (`prepare_player_movement()`).
**Constants (verified):** `PLAYER_MAX_VELOCITY 20`, `PLAYER_VELOCITY_ACCEL 4`, `PLAYER_VELOCITY_NUDGE 8` (must be a multiple of ACCEL), `PLAYER_WIDTH_EXTENDED 205`, `PLAYER_HEIGHT_EXTENDED 120`, `PLAYER_X_OFFSET_EXTENDED 28`, `PLAYER_Y_OFFSET_EXTENDED 136`, `MOVEMENT_STYLE_LOOSE 0`, `MOVEMENT_STYLE_GRID 1`, `PLAYER_MOVEMENT_STYLE MOVEMENT_STYLE_GRID` (`#if` in player.c).
**Steps:**
1. **Speed.** Edit MAX and ACCEL. **MAX must be evenly divisible by ACCEL**, otherwise movement is erratic. For example, 28 with ACCEL 4 or 2 is fine. A low ACCEL feels icy.
2. **Run button.** Add `#define PLAYER_MAX_RUNNING_VELOCITY 36` (divisible by ACCEL). In `prepare_player_movement()`, below the `PAD_START` check, add `if (controllerState & PAD_B) { maxVelocity = PLAYER_MAX_RUNNING_VELOCITY; }`. The local is `int maxVelocity = PLAYER_MAX_VELOCITY;`.
3. **Hitbox.** Values are in 1/16 px. The default box covers the lower half of the sprite. For a full-height box use `HEIGHT 240` and `Y_OFFSET 16`.
4. **Free movement.** `#define PLAYER_MOVEMENT_STYLE MOVEMENT_STYLE_LOOSE` disables the 8 px grid snapping. Grid snapping may misbehave if you change the sprite size or hitbox.

**Limit:** there is only one hitbox. A separate damage hitbox is left for you to implement.
**Path note:** the chapter links `source/sprites/player.c`; the real path is `source/c/sprites/player.c`.

### 2.5 Changing the HUD. `guide/section_2/changing_the_hud.md`
**Goal:** add static and dynamic HUD elements.
**Files:** `source/c/graphics/hud.c`, `source/c/graphics/hud.h`, `source/c/globals.c` (`screenBuffer` size).
**Static content:**
1. Find the tile id in NEXXT. "Player" starts at `$ea` in `tiles.chr`.
2. Add `#define HUD_TILE_PLAYER_TEXT 0xea` and `#define HUD_POSITION_PLAYER_TEXT_START 0x0381`. A row is 0x20 tiles, so 0x0381 is one row below the hearts at 0x0361.
3. At the end of `draw_hud()` add:
```c
vram_adr(NAMETABLE_A + HUD_POSITION_PLAYER_TEXT_START);
for (i = 0; i != 6; ++i) { vram_put(HUD_TILE_PLAYER_TEXT + i); }
```
**[MISMATCH]** The chapter's `draw_hud` excerpt references `HUD_BORDER_START`, which does not exist. The real `draw_hud()` writes 160 blanks from `HUD_POSITION_START`, then BL, 30× HORIZONTAL, BR, then 16× `0xff` at `HUD_ATTRS_START`.

**Dynamic content:** append to `update_hud()` before `NT_UPD_EOF`:
```c
screenBuffer[i++] = MSB(NAMETABLE_A + HUD_FRAME_COUNTER_START) | NT_UPD_HORZ;
screenBuffer[i++] = LSB(NAMETABLE_A + HUD_FRAME_COUNTER_START);
screenBuffer[i++] = 2;
screenBuffer[i++] = HUD_TILE_NUMBER + ((frameCount >> 4) & 0x0f);
screenBuffer[i++] = HUD_TILE_NUMBER + (frameCount & 0x0f);
```
Here `HUD_FRAME_COUNTER_START 0x033d` is `HUD_KEY_START` minus 0x40. The chapter's snippet mistakenly reuses `HUD_KEY_START`; use the new constant.

**Gotchas:**
- `screenBuffer` is 0x20 (32) bytes and roughly 14 are used. The heart count varies with `playerMaxHealth`, so budget for it.
- `update_hud` calls `set_vram_update(NULL)` first while editing the buffer.
- Hex digits above 9 show as unrelated tiles.
- `vram_put` only works with the PPU off. `draw_hud` is called between `ppu_off()` and `ppu_on_all()`.

### 2.6 Adding a New Collectible Sprite. `guide/section_2/collectible_sprites.md`
**Goal:** add a new pickup type (blue heart, then life-up).
**Files:** `source/c/sprites/sprite_definitions.c`, `sprite_definitions.h`, `source/c/sprites/player.c` (`handle_player_sprite_collision()`).
**Steps:**
1. Append a row, keeping the comma syntax correct:
   `SPRITE_TYPE_HEALTH, 0xea, SPRITE_SIZE_8PX_8PX | SPRITE_PALETTE_1, SPRITE_ANIMATION_NONE, SPRITE_MOVEMENT_NONE, 2, 0x00, 0x00`
   Byte index 5 is the heal amount (`playerHealth += …HEALTH`, clamped to max).
2. Build, place the sprite on the **Sprites** layer in Tiled, and build again.
3. For a new type, add `#define SPRITE_TYPE_LIFE_UP …` and use the row:
   `SPRITE_TYPE_LIFE_UP, 0xec, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_2, SPRITE_ANIMATION_NONE, SPRITE_MOVEMENT_NONE, 2, 0x00, 0x00`
4. Add a case in `handle_player_sprite_collision()`:
```c
case SPRITE_TYPE_LIFE_UP:
    playerMaxHealth += 1;
    currentMapSpriteData[(currentMapSpriteIndex) + MAP_SPRITE_DATA_POS_TYPE] = SPRITE_TYPE_OFFSCREEN;
    break;
```
**Gotchas:**
- **Inserting a row in the middle remaps every sprite already placed on the map.** Only append.
- **[MISMATCH]** The chapter suggests `0x10` as the value for `SPRITE_TYPE_LIFE_UP`, but `SPRITE_TYPE_NPC` is already `0x10`. Use an unused value instead (e.g. `0x08`).
- The chapter's life-up case does not set `currentMapSpritePersistance`, so the item respawns when you re-enter the room. The existing heart and key cases do `currentMapSpritePersistance[playerOverworldPosition] |= bitToByte[lastPlayerSpriteCollisionId];` and play `sfx_play(SFX_HEART, SFX_CHANNEL_3)`.
- If Tiled does not show the new sprite, use File → Reload.

### 2.7 Adding New Enemies. `guide/section_2/adding_enemies.md`
**Goal:** add an enemy, a new animation type, and a new movement type.
**Files:** `graphics/sprites.chr`, `sprite_definitions.c` and `.h`, `source/c/sprites/map_sprites.c` (`update_map_sprites()`, `do_sprite_movement_with_collision()`).
**Steps:**
1. **Enemy row:** `SPRITE_TYPE_REGULAR_ENEMY, 0x88, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_1, SPRITE_ANIMATION_FULL, SPRITE_MOVEMENT_RANDOM_WANDER, 0x00, 20, 0x01`. That is health (0 = invincible), speed 20 subpixels, and 1 damage. The smiley is at `0x88`. In the current code, the slimes use HP `0x01` and `0x02`, while the chapter's excerpt shows `0x00`.
2. **Slow animation:**
   - Add `#define SPRITE_ANIMATION_SWAP_SLOW 12`.
   - In the animation switch, add a case: `if 8PX: tile += (frameCount & 0x20) >> 5; else if 16PX: tile += (frameCount & 0x20) >> 4;`.
   - For reference, SWAP uses `0x10 >> 4` / `>> 3` and SWAP_FAST uses `0x08 >> 3` / `>> 2`.
3. **No-collision movement:**
   - Add `#define SPRITE_MOVEMENT_RANDOM_NO_COLLISION 4`.
   - Copy the `case SPRITE_MOVEMENT_RANDOM_WANDER:` block. Direction re-picks via `rand8() & 0x07`, and the timer is `20 + (rand8() & 31)` stored in `MAP_SPRITE_DATA_POS_DIRECTION_TIME`.
   - Copy `do_sprite_movement_with_collision()` to `do_sprite_movement_no_collision()`, keep the screen-edge clamp, and delete the `test_collision(...)` if/else in all 4 directions.
   - Call the new function from the new case.

**[MISMATCH]** The chapter alternates between `do_sprite_movement_with_collisions` and `..._collision`; the real name is `do_sprite_movement_with_collision` (forward-declared at map_sprites.c:38). It also writes `source/sprites/map_sprites.c`; the real path is `source/c/sprites/...`.
**Data notes:**
- Movement runs on alternating frames only.
- Positions are stored as 16-bit X/Y split across `POS_X`, `POS_X+1`.
- The edge test is `sprX < SCREEN_EDGE_LEFT << SPRITE_POSITION_SHIFT`.
- Tile lookup is `currentMap[SPRITE_MAP_POSITION(sprX, sprY + SPRITE_TILE_HITBOX_OFFSET)]`.

### 2.8 Adding NPCs and NPC Text. `guide/section_2/adding_npc_text.md`
**Goal:** add NPC sprites with custom dialogue.
**Files:** `sprite_definitions.c`, `source/c/sprites/player.c` (strings `introductionText` and `movedText` near the top; `case SPRITE_TYPE_NPC` in `handle_player_sprite_collision()`), `source/c/graphics/game_text.h`.
**Steps:**
1. Append an NPC row with a distinct NPC id in byte index 5:
   `SPRITE_TYPE_NPC, 0x40, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_1, SPRITE_ANIMATION_SWAP, SPRITE_MOVEMENT_NONE, 0x01, 14, 0x00`
   The existing NPC row already has `0x01` in the current code (the chapter shows `0x00`), so pick an id that is actually distinct, e.g. `0x02`.
2. Define the string, padding each line to exactly 30 characters:
```c
const unsigned char* newNpcText =
    "I can add my own NPC text!    "
    "This is so awesome. I will    " ...;
```
3. In the NPC case, inside `if (controllerState & PAD_A && !(lastControllerState & PAD_A))`, branch on `currentMapSpriteData[(currentMapSpriteIndex) + MAP_SPRITE_DATA_POS_NPC_ID] == 1` and call `trigger_game_text(newNpcText)`. The stock logic picks the text by `playerOverworldPosition == 0`.

**Scaling to many NPCs:**
- Move the text to `source/c/sprites/npc_text.c` with `CODE_BANK(PRG_BANK_NPC_TEXT)`; the chapter uses bank 6, which is a free bank.
- Declare `void trigger_npc_text(void);`.
- Call `banked_call(PRG_BANK_NPC_TEXT, trigger_npc_text);`. This works because `trigger_game_text` records the current bank.
- The chapter's example has a typo: `trigger_game_Text`.

**Gotchas:**
- There is no word-wrap. Text is 30 characters per line and 3 lines per page.
- Text uses a lot of PRG space.
- **[MISMATCH]** The chapter names the palette file `main_sprites.pal`; the real file is `graphics/palettes/main_sprite.pal`.

### 2.9 Changing the Music. `guide/section_2/changing_music.md`
**Goal:** replace or add songs.
**Files:** `sound/music.ftm` (source), `sound/music.bin` (`.incbin` in `source/assembly/system-runtime.asm`, `ROM_00`), `source/c/configuration/system_constants.h`, `source/c/sprites/player.c`.
**Steps:**
1. Compose in FamiTracker.
2. Export with File → "Create nsf…" → **"BIN - Raw music data"** to `sound/music.bin`. This export is manual and must be repeated after every music change.
3. Song ids follow the order of the FamiTracker song list. Add `#define SONG_MY_NEW_SONG 2`.
4. Play it with `music_play(SONG_…)`. The chapter's demo binds A and B in `prepare_player_movement()`.

**Other API:** `music_stop()`; `music_pause(1)` pauses and `music_pause(0)` resumes.
**Limits:**
- No expansion audio.
- DPCM is possible but needs extra setup (`sound/samples.bin` goes in the `DMC` segment when `FT_DPCM_ENABLE` is set).
- SFX interrupt pulse 2, so leave room for them in the music.

**Conflict:** binding A conflicts with NPC talk (A) and the sword (A); binding B conflicts with the run button.

### 2.10 Changing Sound Effects. `guide/section_2/changing_sfx.md`
**Goal:** add or replace SFX.
**Files:** `sound/sfx.ftm`, `sound/sfx.nsf` (export target), `sound/sfx.asm` (the file actually included by `system-runtime.asm` under `.if(FT_SFX_ENABLE)`), `system_constants.h`.
**Steps:**
1. Make each effect in FamiTracker: one note with an instrument, followed by a rest `-`.
2. Export with File → Create nsf… → **"NSF - Nintendo Sound File"** to `sound/sfx.nsf`. This is a different export type than for music.
3. Add `#define SFX_PAUSE 5` (the next index after `SFX_WIN 4`).
4. Call `sfx_play(SFX_PAUSE, SFX_CHANNEL_1);`, for example inside the `PAD_START` branch of `prepare_player_movement()` before `return`.

**Limits:**
- Each effect is capped at 255 bytes of data (famitone2).
- Slides are allowed but grow the data quickly.
- No DPCM and no expansion audio.
- SFX override music on any channel they use, so prefer Pulse 2.
- Priority: a lower channel number wins over a higher one.

**Unverified:** The nsf→`sfx.asm` conversion step is not listed in `.create-nes-game.config.json`. Presumably create-nes-game's famitracker integration does it, but this is not confirmed. Check that `sound/sfx.asm` actually changes after a build.

---

## SECTION 3

### 3.1 Adding a Second Map. `guide/section_3/adding_a_second_map.md`. Branch: `section3_second_map`
**Goal:** a second 8×8-room world, connected by warp doors.
**Files:** `levels/underworld.tmx` (copy of `overworld.tmx`), `.create-nes-game.config.json`, `sprite_definitions.c` and `.h`, `source/c/sprites/player.c`, `source/c/map/load_map.c`, `source/c/map/map.h`, `source/c/configuration/game_states.h`, `source/c/main.c`, new `source/c/map/levels/overworld_warp_locations.c/.h` and `underworld_warp_locations.c/.h`.
**Steps:**
1. Add a build step:
   `"tools/nes-starter-kit-tools/tmx2c 5 underworld levels/underworld.tmx source/c/generated/underworld"`
   Usage is `tmx2c [bank number] [variable name] [file to convert] [file to save output to]`. **The bank must be a single uppercase hex digit 0–F**, and each map fills an entire PRG bank, so it needs a free one (4–6).
2. Add the sprite row `SPRITE_TYPE_WARP_DOOR, 0xce, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_0, SPRITE_ANIMATION_NONE, SPRITE_MOVEMENT_NONE, 0x00, 0x00, 0x00` and define the type. Place one door in each map.
3. Add `case SPRITE_TYPE_WARP_DOOR` to `handle_player_sprite_collision()`:
   - Set `TILE_ID = SPRITE_TILE_ID_OFFSCREEN`.
   - `if (warpCooldownTime != 0) break;`
   - Check that the player is fully inside the door with a 2 px margin (`playerXPosition > tempSpriteCollisionX - (2 << PLAYER_POSITION_SHIFT)` … `+ (18 << PLAYER_POSITION_SHIFT)`).
   - Then set `warpCooldownTime = DOOR_WARP_COOLDOWN_TIME;`.
   - Swap `currentWorldId` between `WORLD_OVERWORLD` and `WORLD_UNDERWORLD`.
   - Set `playerOverworldPosition = overworld_warp_locations[playerOverworldPosition];` (or the underworld table).
   - Set `gameState = GAME_STATE_WORLD_TRANSITION;`.
4. At the top of `handle_player_sprite_collision()` add `if (warpCooldownTime != 0) { --warpCooldownTime; }`. `DOOR_WARP_COOLDOWN_TIME` goes in `sprite_definitions.h` and should be about a couple of seconds.
5. Warp tables are `const unsigned char overworld_warp_locations[64]`, one per room in row-major order, holding the destination room (0–63). The example maps 8→17 and back 17→8.
6. Add a new state and its main-loop case:
```c
case GAME_STATE_WORLD_TRANSITION:
    oam_hide_rest(FIRST_ENEMY_SPRITE_OAM_INDEX);
    banked_call(PRG_BANK_MAP_LOGIC, do_fade_screen_transition);
    break;
```
`do_fade_screen_transition()` already calls `load_map()` and `load_sprites()`, redraws, and sets RUNNING.

**[MISMATCH / missing step]**
- `source/c/map/load_map.c` hardcodes `memcpy(currentMap, overworld + (playerOverworldPosition << 8), 256);`. It must choose the `underworld` symbol when `currentWorldId` is the underworld bank, and the chapter never shows this. `bank_push(currentWorldId)` already switches the bank.
- `WORLD_OVERWORLD` is `#define`d as `PRG_BANK_MAP_OVERWORLD`, which comes from the generated `source/c/generated/overworld.h` included in `map.h`. You need to include `generated/underworld.h` and define `WORLD_UNDERWORLD`.
- The chapter's first config snippet says `tools/create-nes-game-tools/tmx2c`; the real path is `tools/nes-starter-kit-tools/tmx2c`.

**Gotchas:**
- Without the cooldown tick, the player can warp only once.
- Before the new state case exists, the game crashes on the unknown gameState.
- The swap logic does not scale past 2 worlds. Options: store the world id in the sprite definition; use the top 2 bits of the warp table byte (positions only need 0–63); or add a parallel `*_warp_map_ids` array.
- The sprite-persistence table is per room only, not per world. (Inferred from `currentMapSpritePersistance[64]`.)

### 3.2 Adding Features to the Pause Menu. `guide/section_3/adding_to_pause_menu.md`. Branch: `section3_pause_improvements`
**Goal:** a menu with Continue, Trigger Game Over, and Exit, with an arrow cursor.
**Files:** `source/c/menus/pause.c` and `pause.h` (bank 2), with reference to `source/c/menus/input_helpers.c`.
**Steps:**
1. In `draw_pause_screen()` (PPU is off; it uses `clear_screen_with_border`, `CHR_BANK_MENU`, and `ppu_on_bg()` so sprites stay hidden):
   - Move the title with `put_str(NTADR_A(11, 6), "- Paused -");`.
   - Add `put_str(NTADR_A(10,18),"Continue")`, `(10,20) "Trigger Game Over"`, `(10,22) "Exit Game"`.
2. In `pause.h`: `#define MENU_ARROW_TILE 0xe2` (ascii.chr) and `#define MENU_BLANK_TILE ' ' - 0x20`. In pause.c: `#define currentMenuItem tempChar1`.
3. Replace `handle_pause_input()` with its own loop (`pad_poll(0)`, edge detection, `ppu_wait_nmi()`). Before the loop, build a vertical update buffer:
```c
i = 0;
screenBuffer[i++] = MSB(NTADR_A(8, 18)) | NT_UPD_VERT;
screenBuffer[i++] = LSB(NTADR_A(8, 18));
screenBuffer[i++] = 6;
screenBuffer[i++] = MENU_ARROW_TILE;
for (; i != 9; ++i) { screenBuffer[i] = MENU_BLANK_TILE; }
screenBuffer[i] = NT_UPD_EOF;
set_vram_update(screenBuffer);
```
   Each frame, set `screenBuffer[3|5|7] = (currentMenuItem == 0|1|2 ? MENU_ARROW_TILE : MENU_BLANK_TILE);`. UP and DOWN clamp the selection to 0..2.
4. Start always resumes. On A:
   - item 0 → `break`;
   - item 1 → `gameState = GAME_STATE_GAME_OVER; set_vram_update(NULL); return;`;
   - item 2 → `reset();` (never returns).
5. After the loop: `gameState = GAME_STATE_RUNNING; set_vram_update(NULL);`.

**Gotchas:**
- `put_str` and `vram_put` only work while the PPU is off. Use `set_vram_update` while it is rendering.
- Always clear the buffer with `set_vram_update(NULL)` on exit.
- Game Over from the pause menu loses its sounds, because the sounds live in the collision handler.

### 3.3 Mimic Enemy. `guide/section_3/mimic.md`. Branch: `section3_mimic_enemy`
**Goal:** an enemy that mirrors the player's movement.
**Files:** `sprite_definitions.c` and `.h`, `source/c/sprites/map_sprites.c`.
**Steps:**
1. Define `SPRITE_MOVEMENT_MIMIC` (an unused movement value) and append the row:
   `SPRITE_TYPE_REGULAR_ENEMY, 0x88, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_3, SPRITE_ANIMATION_FULL, SPRITE_MOVEMENT_MIMIC, 0x01, 14, 0x01`.
2. Add a case in the movement switch of `update_map_sprites()`:
```c
case SPRITE_MOVEMENT_MIMIC:
    if (playerXVelocity == 0 && playerYVelocity == 0) {
        currentMapSpriteData[currentMapSpriteIndex + MAP_SPRITE_DATA_POS_CURRENT_DIRECTION] = SPRITE_DIRECTION_STATIONARY;
    } else {
        switch (playerDirection) { /* LEFT->RIGHT, RIGHT->LEFT, UP->DOWN, DOWN->UP */ }
    }
    do_sprite_movement_with_collision();
    break;
```
**Variants:**
- To copy the player's movement exactly instead of mirroring it, set the direction to `playerDirection` whenever the player is moving.
- Speed is byte index 6 (14 is slower than the player).

`playerXVelocity`, `playerYVelocity` and `playerDirection` are zeropage variables from `player.c`; `map_sprites.c` needs `player.h` included.

### 3.4 Attracting or Repelling the Player. `guide/section_3/attract_repel.md`. Branch: `section3_attract_repel`
**Goal:** a magnet sprite that pulses on and off and pulls the player toward it.
**Files:** `sprite_definitions.c` and `.h`, `source/c/sprites/map_sprites.c`, `source/c/sprites/player.c` and `.h`.
**Steps:**
1. Define `SPRITE_TYPE_MAGNET` and append `SPRITE_TYPE_MAGNET, 0xe0, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_2, SPRITE_ANIMATION_NONE, SPRITE_MOVEMENT_NONE, 0x00, 0x00, 0x00`. The definition is deliberately not animated; animation is toggled at runtime.
2. In `player.c` add `int playerMagnetXAccel; int playerMagnetYAccel;`. In `player.h` add the `extern`s and `#define MAGNET_ACCELERATION_CHANGE 4`.
3. At the top of `update_map_sprites()`, after `lastPlayerSpriteCollisionId = NO_SPRITE_HIT;`, zero both accel values.
4. Inside the `if ((i & 0x01) == everyOtherCycle)` block, after the movement switch:
   - If `TYPE == SPRITE_TYPE_MAGNET` and `frameCount & 0x80` is set:
     - set `ANIMATION_TYPE = SPRITE_ANIMATION_SWAP_FAST`;
     - `if (ABS(sprX - playerXPosition) > 4)`, add or subtract `MAGNET_ACCELERATION_CHANGE` toward the magnet (`playerXPosition < sprX` → `+=`). Same for Y.
   - Otherwise set `ANIMATION_NONE` and zero both accel values.
5. In `prepare_player_movement()`, after the invulnerability tick-down and before `nextPlayerXPosition = …`, add `playerXVelocity += playerMagnetXAccel; playerYVelocity += playerMagnetYAccel;`.

**Variants:**
- Repel: invert the comparisons.
- Range limit: wrap the logic in `ABS(...) < 180` for both axes.
- Moving magnet: use `SPRITE_MOVEMENT_LEFT_RIGHT` or `RANDOM_WANDER`.
- Multiple magnets work as-is.
- Add an SFX when the magnet switches on.

**[MISMATCH]**
- The chapter says to make it an enemy via `SPRITE_TYPE_MONSTER`, which does not exist. The damage case is `SPRITE_TYPE_REGULAR_ENEMY` / `SPRITE_TYPE_INVULNERABLE_ENEMY` in `handle_player_sprite_collision()`.
- The "off" branch zeroes the accel globally. With several magnets out of phase, an off magnet cancels the effect of an earlier on magnet in the same frame (inferred from the code, not stated in the chapter).

### 3.5 Giving the Player a Sword. `guide/section_3/giving_the_player_a_sword.md`. Branch: `section3_add_sword`
**Goal:** an A-button sword that damages enemies, with flashing invulnerability frames and knockback.
**Files:** `source/c/sprites/player.h`, `player.c`, `map_sprites.c`, `map_sprites.h`, `source/c/map/map.h`, `source/c/map/map.c` (`load_sprites()`).
**[MISMATCH paths]** The chapter writes `source/c/sprite/player.h`, `source/c/player/map_sprites.h` and `source/map/map.c`; the real paths are `source/c/sprites/…` and `source/c/map/map.c`. It also has the typo `handler_player_sprite_collision`.

**OAM table** (verified against `PLAYER_SPRITE_INDEX 0x10` and `FIRST_ENEMY_SPRITE_OAM_INDEX 0x40`):
- `0x200` holds sprite 0 (reserved).
- `0x210` holds the player.
- `0x220` and `0x230` are open; the sword uses `0x220`.
- `0x240`–`0x2bf` hold map sprites 1–8.
- `0x2c0`–`0x2ff` are open.

**Steps:**
1. Constants in `player.h`:
```c
#define PLAYER_WEAPON_OAM_LOCATION 0x20
#define PLAYER_SWORD_TILE_ID_H1 0xd1
#define PLAYER_SWORD_TILE_ID_H2 0xc1
#define PLAYER_SWORD_TILE_ID_V1 0xd0
#define PLAYER_SWORD_TILE_ID_V2 0xc0
#define PLAYER_SWORD_SIZE_LONG (14 << PLAYER_POSITION_SHIFT)
#define PLAYER_SWORD_SIZE_SHORT (4 << PLAYER_POSITION_SHIFT)
#define PLAYER_SWORD_POSITION_FULLY_EXTENDED 14
```
   Add `ZEROPAGE_EXTERN(unsigned char, swordPosition);` in the .h and `ZEROPAGE_DEF` in the .c.
2. At the start of `prepare_player_movement()`: `if (swordPosition == 0 && controllerState & PAD_A && !(lastControllerState & PAD_A)) swordPosition = PLAYER_SWORD_POSITION_FULLY_EXTENDED; else if (swordPosition != 0) swordPosition -= 2;`.
3. At the end of `update_player_sprite()`, draw 2 hardware sprites per direction. For example, for RIGHT: `oam_spr(rawXPosition + swordPosition, rawYPosition + 6, PLAYER_SWORD_TILE_ID_H1, 0x00, PLAYER_WEAPON_OAM_LOCATION)` and `+ NES_SPRITE_WIDTH` with H2 at `+0x04`. Otherwise draw both at `SPRITE_OFFSCREEN`.
4. Change the guards from `if (playerInvulnerabilityTime)` to `if (playerInvulnerabilityTime || swordPosition)` so the player cannot turn or start a screen transition mid-swing.
5. In `update_map_sprites()`, add `lastPlayerWeaponCollisionId = NO_SPRITE_HIT;`. If `swordPosition > 4`, compute `playerSwordX/Y/Width/Height` from the player position and direction (RIGHT: `X += PLAYER_WIDTH_EXTENDED; Y += PLAYER_HEIGHT_EXTENDED/2; W = LONG; H = SHORT`).
6. In the per-sprite loop, **above** the `SPRITE_HITBOX_OFFSET` shrink (so the sword hits the full hitbox), add an AABB test against `currentSpriteFullTileCollisionWidth/Height` that sets `lastPlayerWeaponCollisionId = i`.
7. At the very start of `handle_player_sprite_collision()`:
   - `if (lastPlayerWeaponCollisionId != NO_SPRITE_HIT) { currentMapSpriteIndex = lastPlayerWeaponCollisionId << MAP_SPRITE_DATA_SHIFT; switch(TYPE){...} }`
   - HEALTH, KEY and DOOR set `lastPlayerSpriteCollisionId = lastPlayerWeaponCollisionId`, so the sword collects items.
   - REGULAR_ENEMY: `if (--…[MAP_SPRITE_DATA_POS_HEALTH] == 0) { TYPE = SPRITE_TYPE_OFFSCREEN; currentMapSpritePersistance[playerOverworldPosition] |= bitToByte[lastPlayerWeaponCollisionId]; }`
8. Invulnerability frames:
   - `#define MAP_SPRITE_DATA_POS_INVULN_COUNTDOWN 14` (free byte) in `map.h`.
   - `SPRITE_INVULNERABILITY_TIME` (about 60 frames) in `map_sprites.h`.
   - In `load_sprites()`, zero it.
   - Skip the hit if it is non-zero. On a non-lethal hit, set it to `SPRITE_INVULNERABILITY_TIME`.
   - In the draw code, wrap with `if (!…INVULN_COUNTDOWN || (frameCount & 0x04)) { draw } else { 4× oam_spr(SPRITE_OFFSCREEN, …, oamMapSpriteIndex + 0/4/8/12) }`, then decrement the counter.
9. Knockback: on a non-lethal hit, set `CURRENT_DIRECTION = playerDirection` and `DIRECTION_TIME = SPRITE_INVULNERABILITY_TIME`. In `do_sprite_movement_with_collision()`, after loading `MOVE_SPEED`, add `if (…INVULN_COUNTDOWN) currentSpriteData <<= 2;`. The prose says "double", but `<<= 2` is ×4.

**[MISMATCH]**
- The chapter says enemy health is "the last parameter". In code, health is byte index **5** (`SPRITE_DEF_POSITION_HEALTH`, which is copied to `MAP_SPRITE_DATA_POS_HEALTH` 7). Index 7 is DAMAGE.
- The `sprite_definitions.c` comment mentions "Byte 7 … health … in our add_sword branch", so the branch may differ from main. Verify on the branch.
- The sword and NPC talk both use A. Disambiguate yourself.
- Persistence uses `lastPlayerSpriteCollisionId` in one snippet and `lastPlayerWeaponCollisionId` in another. Use the weapon id.

**Limit:** the NES draws at most 8 hardware sprites per scanline.

### 3.6 Adding New Sprite Sizes. `guide/section_3/adding_new_sprite_sizes.md`. Branch: `section3_sprite_size`
**Goal:** a 24×8 "snake" sprite. Any multiple of 8 px is possible, and sprites need not be square.
**Files:** `sprite_definitions.c` and `.h`, `source/c/sprites/map_sprites.c`.
**Steps:**
1. Append a row that starts out as 16×16: `SPRITE_TYPE_REGULAR_ENEMY, 0x08, SPRITE_SIZE_16PX_16PX | SPRITE_PALETTE_2, SPRITE_ANIMATION_FULL, SPRITE_MOVEMENT_RANDOM_WANDER, 0x01, 14, 0x01`. Build and place it.
2. Add `#define SPRITE_SIZE_24PX_8PX 0x02` (it must fit inside `SPRITE_SIZE_MASK 0x3f`) and switch the row to it.
3. In `update_map_sprites()`, track width and height separately with `currentSpriteSizeName`. For 24×8:
   - `currentSpriteFullWidth = (NES_SPRITE_WIDTH*3) << PLAYER_POSITION_SHIFT;`
   - `currentSpriteFullHeight = NES_SPRITE_WIDTH << PLAYER_POSITION_SHIFT;`
   - The collision width subtracts `3*SPRITE_TILE_HITBOX_OFFSET` and the height subtracts 1×.
4. For `SPRITE_ANIMATION_FULL`, replace the ternaries with if/else per direction. LEFT adds `0x12` for 24×8 and 8×8, and `0x24` for 16×16.
5. Frame toggle for 24×8: for LEFT/RIGHT `tile += ((frameCount & 0x08) >> 3)*3`, otherwise `tile += (frameCount & 0x08) >> 3`.
6. Draw:
   - Tile 0 at (x, y).
   - If facing LEFT/RIGHT: `+1` at x+8 and `+2` at x+16.
   - Otherwise: `+16` at y+8 and `+32` at y+16.
   - Always hide the 4th slot with `oam_spr(SPRITE_OFFSCREEN, SPRITE_OFFSCREEN, SPRITE_OFFSCREEN, tempMapSpriteIndex, oamMapSpriteIndex + 12)`.

**Limits:**
- Each map sprite has 4 hardware sprites. More requires changing `MAP_SPRITE_OAM_SHIFT` and lowering `MAP_MAX_SPRITES`, which the chapter does not cover.
- Three 24 px sprites on one row cause flicker (8 per scanline).
- The Tiled preview from `sprite_def2img` stays a 16×16 box.
- The multiply by 3 is slow, but the chapter offers no alternative.
- The chapter mentions `SPRITE_SIZE_8PX_24PX` in prose but only implements 24×8.
- The `currentSpriteSizeName` and `currentSpriteFullWidth` variables exist only on the branch. Main uses `currentSpriteSize` and the 16PX ternaries (map_sprites.c lines 104–108).

### 3.7 Saving the Game. `guide/section_3/saving_the_game.md`
**Goal:** battery-backed variables, demonstrated with a "games beaten" counter.
**Files:** `source/c/globals.c` and `.h`, `source/c/main.c`, `source/c/menus/title.c`.
**Mechanism:** `SRAM_DEF(type, name)` places the variable in the `SRAM` segment ($6000, 8 KB). Use `SRAM_ARRAY_DEF(type, name, n)` for arrays, with `SRAM_EXTERN` / `SRAM_ARRAY_EXTERN` in headers. The config already has `useSram: true` and `sramSize: 8`.
**Steps:**
1. Add `SRAM_DEF(unsigned char, gamesBeaten);` to globals.c and `SRAM_EXTERN(unsigned char, gamesBeaten);` to globals.h.
2. In `case GAME_STATE_CREDITS:`, add `gamesBeaten++;` first.
3. In `draw_title_screen()`, before `ppu_on_all()`, add `put_str(NTADR_A(6, 22), "Games Beaten: "); vram_put((gamesBeaten / 10) + 0x10); vram_put((gamesBeaten % 10) + 0x10);`. Here 0x10 is `'0'` in ascii.chr.
4. **Magic-value init:**
   - Add `SRAM_DEF(unsigned int, magicValue);` and `#define EXPECTED_MAGIC_VALUE 100` with the extern.
   - Write `void test_and_reset_sram(void){ if (magicValue != EXPECTED_MAGIC_VALUE) { gamesBeaten = 0; /* loop-clear arrays */ magicValue = EXPECTED_MAGIC_VALUE; } }`.
   - Call it first in `case GAME_STATE_SYSTEM_INIT:`.
   - Change the magic value whenever the SRAM layout changes.
5. **Checksum alternative:**
   - Add `unsigned int temporarySramChecksum;` and `SRAM_DEF(unsigned int, sramChecksum);`.
   - Write `calculateSramChecksum()` that sums every SRAM value, including array elements.
   - In `test_and_reset_sram()`, reset if the checksum mismatches.
   - Call `update_sram_checksum()` after **every** SRAM write, e.g. right after `gamesBeaten++`.

**Gotchas:**
- SRAM contents are random on first boot.
- The chapter's temporary `gamesBeaten = 0;` in `main()` must be removed afterwards.
- Emulator save states can leave SRAM in an unknown state.
- The magic method has a 1/256 false-positive chance with a byte-sized value; never use 0 as the magic value.
- Clearing saves on real carts is hard, which is why a reset path matters.
- SRAM can also serve as extra general RAM if you clear it on boot.

---

## SECTION 4

### 4.1 Making a Full Title Screen. `guide/section_4/title_screen.md`. Branch: `section4_custom_title`
**Goal:** a graphical title screen from a NEXXT nametable.
**Files (new; all exist only on the branch):**
- `graphics/static/title.chr`, `title.pal`, `title.nam` (RLE'd to `title.rle.nam` at build), `potatoquest.bmp`
- `custom_title_assets.asm`, for which the chapter gives both `graphics/static/` and `source/graphics/static/`
- `source/graphics/static/custom_title_assets.h`, `source/graphics/static/custom_title.h`, `source/c/graphics/static/custom_title.c`

**Modified:** `source/assembly/system-runtime.asm`, `graphics/graphics.config.asm`, `source/c/main.c`.
**Steps:**
1. Make the art.
   - In NEXXT, place tiles in the Nametable panel. Attribute granularity is 16×16 (shift-drag places a block).
   - Or draw a 256×240 image in GIMP using 4 colors (NES .gpl palette), convert to indexed with a 16-color max, export .bmp, then in NEXXT use File → Import → "BMP File as Nametable". It imports only one 4-color palette. If color 0 comes out wrong (a known bug), fix it manually.
2. Save the pieces: Patterns → Save "4K (Current Bank)" to `title.chr`; Palettes → "Save Palettes" to `title.pal`; Nametable → "Save Nametable and Attributes" **without RLE** to `title.nam`.
3. Create `custom_title_assets.asm` (copy from the branch). It sets the PRG bank segment, which must match `PRG_BANK_CUSTOM_TITLE`, and exports the palette and RLE nametable. `.include` it in `source/assembly/system-runtime.asm` after the neslib and palette includes.
4. In `graphics/graphics.config.asm`, replace one filler segment, e.g. `.segment "CHR_03"` → `.incbin "graphics/static/title.chr"`.
5. Header with `extern const unsigned char custom_title_palette[16]; extern const unsigned char custom_title_nametable_rle[];`.
6. `custom_title.h`: `#define PRG_BANK_CUSTOM_TITLE 4`, `#define CHR_BANK_CUSTOM_TITLE 3`, `void draw_custom_title(void); void handle_custom_title_input(void);`. Drawing uses `vram_unrle(custom_title_nametable_rle)`; the neslib signature is `vram_unrle(const unsigned char *data)` with no address argument.
7. In `main.c`, swap `banked_call(PRG_BANK_TITLE, draw_title_screen)` for `banked_call(PRG_BANK_CUSTOM_TITLE, draw_custom_title)`, do the same for input, and `#include "source/c/graphics/static/custom_title.h"`.

**[MISMATCH]**
- The chapter says `source/graphics/graphics.config.asm`; the real file is `graphics/graphics.config.asm`.
- It says `source/graphics/palettes.config.asm`; the real file is `graphics/palettes/palettes.config.asm`.
- It says `source/assembly/library/bank_helpers.asm`; the real file is `source/assembly/bank_helpers.asm`.
- It refers to `crt0.asm`; the file is now `source/assembly/system-runtime.asm`.
- It mixes `graphics/static`, `source/graphics/static` and `source/c/graphics/static`; pick one and keep the `#include` paths consistent.
- The "automatic RLE to `title.rle.nam`" step is not in `.create-nes-game.config.json` on main, so it may be a branch build step or tool feature. Verify.

**Tools:** NEXXT, GIMP. Formats: .chr, .pal, .nam, .bmp, .gpl.

### 4.2 Animating Tiles. `guide/section_4/animated_tiles.md`. Branch: `section4_animated_tiles`
**Goal:** animate background tiles by swapping CHR banks.
**Files:** `graphics/tiles_2.chr` (new), `graphics/graphics.config.asm`, new `source/c/map/tile_animation.c/.h` (the bank boilerplate is on the branch only), `source/c/main.c`.
**Steps:**
1. Copy `tiles.chr` and edit the frame-2 tiles in place. **Save as `graphics/tiles_2.chr`, not over `tiles.chr`.** To preview, load both as Pattern tables A and B in NEXXT.
2. In `graphics/graphics.config.asm`, change `CHR_03` to `.incbin "graphics/tiles_2.chr"`. The base tiles are `CHR_01`.
3. Write:
```c
void animate_map_tiles(void) {
    if (frameCount & 0x20) { set_chr_bank_0(CHR_ANIMATION_BANK_0); }
    else { set_chr_bank_0(CHR_ANIMATION_BANK_1); }
}
```
   with `CHR_ANIMATION_BANK_0/1` = 1 and 3, a `PRG_BANK_MAP_TILE_ANIMATION` define, and `CODE_BANK`.
4. In the `GAME_STATE_RUNNING` case of `main.c`, call `banked_call(PRG_BANK_MAP_TILE_ANIMATION, animate_map_tiles);` between `update_map_sprites` and `do_player_movement`.

**Notes:**
- Any number of tiles animate at no extra cost; the whole 4 KB bank swaps.
- For more frames, mask two bits (`0x30`) and compare against `0x00`, `0x10`, `0x20`, `0x30`.
- Watch for conflicts: `init_map()` and the text engine (`game_text.c` repeatedly calls `set_chr_bank_0(CHR_BANK_TILES)`) reset bank 0. (Inferred from the code; the chapter does not discuss it.)

**[MISMATCH]** The chapter says `source/main.c`; the real path is `source/c/main.c`.

### 4.3 Playing on a Real NES. `guide/section_4/real_nes.md`
**Goal:** get the ROM onto hardware.
**Facts:**
- The default is MMC1 with 128 KB PRG and up to 128 KB CHR. Both match `config/ca65.cfg`: 7 + 1 PRG banks, and CHR_00–CHR_1F at 4 KB each.
- The target board is **MMC1 SKROM**, battery-backed if you use SRAM.
- A `config/ca65_256k.cfg` also exists for a 256 KB PRG layout. The chapter refers to "doubling to 256kb… a later chapter".

**Options:**
1. **InfiniteNesLives SKROM + Kazzo / INL-Retro programmer.** Parts have since been pulled from the store, and the new flashing tool is undocumented.
   - Split the ROM into .prg and .chr (ReadNES.js online, or a Windows splitter with "Remove 16 Byte Nes Header", "Output CHR / PRG" and "Auto Split").
   - Flash with "INL-Retro Prog", renaming the files to .bin or choosing All Files.
   - Shells are sold separately.
2. **PowerPak (RetroUSB, CompactFlash)** or **Everdrive (krikzz)**: copy the .nes file from the ROM output folder (`rom/`, per the build config) onto the card and pick it from the menu. These work with any mapper.
3. **DIY:** MouseBiteLabs MMC1 repro board with their guide, or a Muramasa TxSxROM board (untested by the author).

**Tools:** ROM splitter, INL-Retro Prog, Kazzo, PowerPak, Everdrive.

---

## Cross-chapter conflicts and pitfalls for agents
- **Input collisions:** A is used by NPC talk (stock), the sword (3.5) and the music demo (2.9). B is used by run (2.4) and the music demo. Start triggers pause.
- **The sprite definitions array is append-only.** The Tiled map stores indices into it, and there is a hard cap of 64 entries.
- **Choosing a new `SPRITE_TYPE_*`:** values 0x00–0x07, 0x10 and 0x7f are taken.
- **New `SPRITE_ANIMATION_*` / `SPRITE_MOVEMENT_*`:** they need cases in `update_map_sprites()`, otherwise they fall into `default`.
- **New `gameState`:** add a case to the main.c switch, otherwise the game crashes via `crash_error_use_banked_details`.
- **Code placement:** new code needs `CODE_BANK(n)` and must be called with `banked_call(n, fn)` from other banks. Functions called via `banked_call` must be `void fn(void)`; pass data through globals. Data in another bank is unreachable unless you `bank_push`/`bank_pop` from the fixed bank. Free PRG banks are 4, 5 and 6; bank 3 holds the overworld map.
- **VRAM writes:** use `vram_adr`/`vram_put`/`put_str` only while the PPU is off. While rendering, use `set_vram_update(buf)` with the `NT_UPD_*` format, and clear it with `set_vram_update(NULL)` when done.
- **Temporaries:** `tempChar*` and `tempInt*` are clobbered across calls. In `player.c`, `tempChar1–3` belong to `update_player_sprite`; `map.c` notes the same.
- **After graphics or sprite changes:** rebuild so the PNGs regenerate, then reload in Tiled. The music and SFX exports from FamiTracker are manual.
