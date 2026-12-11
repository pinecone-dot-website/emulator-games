# nes-sidescroller

A small NES side-scroller written in 6502 assembly for ca65. An 8x8 hero runs and jumps through a 256-column (2,048 px) level that scrolls right. Pulse 1 and the triangle play a looping original tune. Pulse 2 plays a rising chirp when you jump.

- **Board:** NROM-256 (mapper 0). 32 KB PRG, 8 KB CHR, no bank switching. Vertical mirroring places the two nametables side by side, so the screen scrolls horizontally.
- **Controls:** D-pad left and right to run, A to jump. Hold A to jump higher. Release it early for a short hop.
- **Rules:** The camera only moves forward. Falling into a pit restarts the level. The brick wall marks the end of the level.

## Build and run

You need cc65 (`brew install cc65`) and python3 (included on macOS).

```sh
make            # build/sidescroller.nes (+ .dbg for Mesen, .map, .labels)
make run        # opens in Mesen if installed, else OpenEmu
```

Mesen keyboard defaults: the arrow keys are the D-pad, **S** is A (jump), **A** is B. If those don't match, check Settings → Input. Mesen also reads `build/sidescroller.dbg`. Go to Debug → Debugger, right-click, and choose "Switch to source view" for source-level debugging with labels.

## Tests (headless, no GUI)

One-time setup: `mkdir -p ~/.cache/nes-headless && cd ~/.cache/nes-headless && npm init -y && npm install jsnes pngjs`

```sh
make test       # scripted input; PNG per step, RAM values, and build/test/audio.wav
make autoplay   # a bot plays start to finish; fails if it dies or gets stuck
```

`make autoplay` is the one to run after you change the level or physics. It reads `assets/level.txt` to look ahead, so it shows that the level is still beatable with these jump physics. The jsnes emulator used by both tests is not cycle-accurate. Use Mesen for timing questions.

## Editing

| To change        | Edit                                         | Notes                                                                                                                                             |
| ---------------- | -------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| The level        | `assets/level.txt`                           | Exactly 30 rows, 33–256 columns. Legend: `.` sky, `#` ground (grass on top is automatic), `B` brick, `=` one-way platform, `(o)` cloud, `P` start |
| Graphics         | `assets/tiles.txt`                           | Each tile is 8 rows of `.123`. Tile ids must match `TILE_*` in `src/main.s`                                                                       |
| Colors           | `palette:` at the bottom of `src/main.s`     | Only background palette 0 and sprite palette 0 are used, so attribute tables never need updating                                                  |
| Music            | `src/music.s`                                | `(note, frames)` pairs; eighth = 14 frames. The triangle sounds an octave below the written note                                                  |
| Jump sound       | `SFX_*` constants in `src/audio.s`           | Start pitch, slide step, length                                                                                                                   |
| Jump feel, speed | Physics constants at the top of `src/main.s` | 8.8 fixed point. Jump height ≈ `JUMP_VEL² / (2·GRAVITY)` = 54 px. Keep `MAX_FALL` under 8 px/frame or you fall through tiles                      |

Level-design limits for the current physics: you can climb at most 6 tiles, and you can clear a gap of about 8 tiles on flat ground.

## How it works

- **Frame:** the main loop reads the pad, runs physics, moves the camera, queues at most one nametable column, and builds OAM. Then it waits for NMI. NMI does the OAM DMA, writes the queued column (30 tiles, using the +32 increment mode), sets scroll and PPUCTRL, then runs the sound driver.
- **Scrolling:** the two nametables form a 64-column ring. Whenever the camera crosses an 8 px boundary, the level column just past the right edge of the screen is written over the one that has just scrolled off the left. Bit 8 of the camera's x position selects the nametable.
- **Level data:** `tools/level.py` stores the level column-major, 32 bytes per column. Streaming copies a column straight out of ROM, and collision is a single lookup: `level_data + col*32 + row`.
- **Collision:** tiles `$05` and up are solid on every side. `$04` is a one-way platform, which only stops you if your feet were above it on the previous frame. The hitbox is 6x8 px.
- **Sound:** pulse 1 plays the melody with a plucky software decay. The triangle bass is cut for 2 frames before each new note so that repeated notes are heard separately. Pulse 2 plays the jump sound effect; the music never uses it, so the two never fight over a channel.

## Layout

```
src/main.s        game: reset, main loop, physics, camera, streaming, NMI
src/audio.s       sound driver (music + jump SFX)
src/audio_zp.inc  sound driver zero-page variables
src/music.s       the song
assets/           level.txt and tiles.txt (source art; edit these)
tools/            level.py, chr.py and notes.py (build-time converters); headless-run.mjs and autoplay.mjs (tests)
nrom.cfg          ld65 memory map
build/            generated output (git-ignored)
```
