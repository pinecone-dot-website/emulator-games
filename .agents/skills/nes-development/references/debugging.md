# Debugging NES ROMs

## Symptom to cause

| Symptom                                                    | Usual cause                                                                                      | Check                                                                                                         |
| ---------------------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------- |
| Black or grey screen, nothing happens                      | Rendering never enabled; NMI never enabled; stuck in a `$2002` poll loop; bad reset vector       | Mesen debugger: break on reset and step. Check that `$FFFC` points at your code.                              |
| Grey or garbage screen, emulator says "unsupported mapper" | Wrong iNES header (mapper nibbles, PRG or CHR counts that don't match the file size)             | `xxd -l 16 game.nes`. File size must be 16 + 16384×PRG + 8192×CHR.                                            |
| Screen shifted or jittering by a tile                      | Scroll not reset after VRAM writes in NMI                                                        | After `$2006`/`$2007` writes: `bit $2002`, write `$2000` (nametable bits), then `$2005` twice                 |
| New tiles or colours appear at the opposite edge           | The incoming strip shares a nametable with the visible edge                                      | Check the [four slot bases](mirroring.md#scrolling-and-seams) and the mapper's current setting.               |
| Garbage tiles streak during play                           | Writing `$2007` outside vblank, or NMI work overran vblank                                       | Mesen Event Viewer: PPU writes must be in the vblank region. Move work earlier in NMI or queue less.          |
| Pile of sprites at the top left                            | OAM buffer cleared to `$00` instead of `$FF`                                                     | Fill unused OAM entries with Y=`$FF`                                                                          |
| Sprites vanish on busy lines                               | More than 8 sprites in Y range, including blank rows                                             | Rotate objects in the [shadow buffer](hardware.md#scanline-selection-and-overlap). Keep `$2003` at 0 for DMA. |
| Everything looks right in one emulator only                | Uninitialized RAM, open-bus reads, timing races                                                  | Mesen: enable "randomize RAM on power" and break on uninitialized reads                                       |
| Colors wrong in one 16×16 block                            | Attribute byte or quadrant wrong                                                                 | Mesen PPU Viewer: Attributes overlay                                                                          |
| Random crash after adding code (banked game)               | Called a function in a bank that isn't mapped; bank-stack overflow; NMI clobbered a mapper write | Check the call goes through `banked_call` or `bank_push`; see `mappers.md` interrupt notes                    |
| Game slows or music drags                                  | Frame logic over budget (lag frames)                                                             | Mesen: Profiler, or count lag frames. See the performance rules in `c-and-cc65.md`                            |
| `ld65: Memory area overflow`                               | A bank or segment is full                                                                        | Move code or data to another bank, or remove unused engine features                                           |

## Headless smoke test (no GUI; agents should use this)

`scripts/headless-run.mjs` runs a ROM in jsnes, a JavaScript emulator, from the terminal. It holds controller buttons for N frames, saves a PNG after each step, and prints RAM bytes and OAM entry 0. Use it to confirm a ROM boots, draws, and responds to input before asking a human to play it. Read the PNGs: a black or grey frame means a boot or rendering failure.

```sh
# one-time setup, outside any repo
mkdir -p ~/.cache/nes-headless && cd ~/.cache/nes-headless && npm init -y && npm install jsnes pngjs
# run: 30 idle frames, Right+Down for 40, Left for 20; print player x and y at $03 and $04
NES_HEADLESS_MODULES=~/.cache/nes-headless/node_modules \
  node .agents/skills/nes-development/scripts/headless-run.mjs game.nes /tmp/frames 30 RD:40 L:20 --peek=0x03,0x04
```

Button letters: `U D L R A B S` (Select) `T` (Start). Peek by symbol name instead of address: link with `ld65 -Ln game.labels` and pass `--labels=game.labels --peek=player_x,player_y`. Add `--wav=out.wav` to record the run's audio (16-bit mono, 44.1 kHz) and print the loudness of each step.

In zsh, build a step list as an array (`steps=(R:40 RA:20)` then `"${steps[@]}"`). zsh does not word-split a plain `$steps`, so the whole list arrives as one step.

Checks that work well headless, beyond PNGs:

- **Sound effect really sounds.** jsnes is deterministic. Run the same input twice, with and without the trigger, and diff the audio samples. They should be identical before the trigger and differ after it.
- **Level is beatable.** Write a bot that holds Right and jumps when the level data shows a pit or wall ahead. Fail if x drops sharply (a respawn) or the bot times out. Hold A for about 20 frames per jump: a one-frame tap triggers any variable-jump-height cut and makes the bot look broken.
- **Frame-by-frame trace.** Log x, y and velocity each frame around a suspicious moment. A value snapping to 0 or a wrap-around shows up immediately. jsnes 3.x is ESM-only, so the script imports `jsnes/src/index.js`. jsnes is not cycle-accurate. Use Mesen for timing questions (raster splits, sprite 0, NMI overruns).

Template check, Dec 2026 (cc65 2.19 from Homebrew; `ca65 --version` reports V2.18): `templates/nrom-asm` builds a 40,976-byte ROM. In jsnes the brick background and the yellow smiley render. The sprite moves +40/+40 over 40 frames of Right+Down, and −20 over 20 frames of Left. NMI fires once per frame.

## Mesen headless (cycle-accurate; use for raster effects)

jsnes is not accurate enough for mid-frame scroll, sprite-0 timing or NMI races. Mesen's test runner is, and it runs without a window: `Mesen --testRunner script.lua game.nes`. It runs at full speed until the script calls `emu.stop(code)`, which becomes the exit code. Lua `print` goes to stdout. Mesen's Lua sandbox blocks file access by default (`AllowIoOsAccess` in its settings). Don't turn that on: print data to stdout instead.

- `scripts/mesen-shots.py ROM OUTDIR 30 A:240 AR:40 --labels=game.labels --peek=speed,x` uses the same step syntax as `headless-run.mjs`. It hex-dumps `emu.takeScreenshot()` to stdout and decodes PNGs, and reads RAM with `emu.read(addr, emu.memType.nesMemory)`. Input comes from `emu.setInput({a=true,right=true}, 0)` in an `inputPolled` callback.
- **Write-timing measurement:** `emu.addMemoryCallback(fn, emu.callbackType.write, 0x2000, 0x2007)`, and in `fn` print `emu.getState()["ppu.scanline"]` and `["ppu.cycle"]` (the dot). That gives the exact dot of every PPU register write. Check them against the hblank windows in `frame-and-nmi.md`. Counting writes per frame also catches dropped frames, for example a raster that runs only every other frame. An `emu.eventType.nmi` callback catches missing NMIs. `nes/nes-driver/tools/mesen-timing.py` is a worked example.
- **Bots and invariants:** a Lua bot can read game state with `emu.read` and decide the input each frame. `nes/nes-mower/tools/autoplay.py` plays every level, with a breadth-first search over the game's own RAM map. It also asserts that no `$2007` write lands on a rendering line, meaning scanlines 0–239 or the pre-render line, which Mesen numbers −1.
- **Finding who wrote a byte:** `emu.addMemoryCallback(fn, emu.callbackType.write, addr, addr)`, then print `emu.getState()["cpu.pc"]`. Look the PC up in the ld65 map or labels file.
- **Reading other memory:** `emu.memType.nesChrRam`, `nesPaletteRam` and `nesSpriteRam` (OAM) dump the PPU side. Compare them against the RAM state that should have produced them.
- **Cycle-exact profiler:** `scripts/mesen-profile.py ROM LABELS [first] [frames]`. An exec callback reads `emu.getState()["cpu.cycleCount"]` on every instruction and charges the cycles to the routine owning the previous PC, using labels from `ld65 -Ln`. It found a 4k-cycle table builder and a 2k-cycle sprite loop in the demo that no estimate had flagged. Local labels that share a name, such as `line` or `loop`, are merged, so give hot loops unique names.
- **Raster write windows:** `scripts/mesen-timing.py ROM first frames buttons first_line last_line` reports the dot of each per-line `$2000`, `$2005` and `$2006` write, and PASS or FAIL against the hblank windows in `frame-and-nmi.md`.
- The binary on macOS is `/Applications/Mesen.app/Contents/MacOS/Mesen`.

## Mesen (primary debugger)

Load the ROM with the `.dbg` file beside it, same basename. Mesen imports cc65 symbols, so labels and C source appear. create-nes-game builds emit this automatically; for hand builds pass `--dbgfile` to ld65 and `-g` to cc65 and ca65.

- **Debugger** (Debug menu): breakpoints, stepping (instruction, scanline, frame), call stack, CPU and PPU state. Right-click in the code view and choose "Switch to source view" to see C or asm source. Mesen often resolves variables in the generated asm view better than in C.
- **Editing registers:** cc65 often keeps a value in A rather than reloading it from RAM, so changing a C variable mid-function may not take effect. Edit A in CPU status instead.
- **Watch window:** wrap addresses in brackets to see the value, and prefix C names with an underscore: `[_controllerState]`.
- **Memory viewer:** edit RAM live. For example, set the starter kit's `gameState` to `0x64` to force the pause menu.
- **PPU viewer:** nametables (watch scrolling seams), CHR (edit tiles live, not saved to ROM), sprites, palettes (try colors live).
- **Event viewer:** plots every PPU and APU register write against the frame's scanlines. Writes outside vblank are immediately visible.

## In-game diagnostics

- The starter kit has `crash_error(title, message, varName, value)` from `source/c/menus/error.h`. It halts and shows a blue screen with one variable value. Useful when the emulator isn't attached.
- In your own code: write a value to an unused palette entry (a color flash), or `sta $4444` to an unused address and set a Mesen write breakpoint on it.
- Bisect with `while(1){}`. If the game freezes, execution reached that point.

## Build sanity

- ROM not changing after edits: save all files, then clean and rebuild. Prove the file is compiled by adding a deliberate syntax error.
- Check the bank breakdown after every build (create-nes-game prints free bytes per bank). For hand builds, `ld65 -m map.txt` shows segment sizes.
