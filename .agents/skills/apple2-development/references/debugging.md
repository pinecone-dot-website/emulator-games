# Debugging Apple II programs

## Symptom to cause

| Symptom                                                  | Usual cause                                                                                               | Check                                                                                 |
| -------------------------------------------------------- | --------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------- |
| Screen stays text, full of `@` or garbage                | Never switched to graphics (`$C050`), or crashed before it                                                | Headless runner: the mode is printed after every step (`[text page1]`, `[hgr page2]`) |
| Hi-res shows the wrong picture or a mess of stripes      | Showing the other page (`$C054`/`$C055`), or drawing with the wrong row addresses                         | Peek your "back page" variable; draw a single horizontal line and see where it lands  |
| Picture is cut into 8 or 64 slices                       | Row address computed as `base + y*40`                                                                     | Use the interleaved formula / table in `graphics.md`                                  |
| Colors change when the sprite moves                      | Odd vs even byte column, or bit 7 differs between sprite and background                                   | `graphics.md` color table; separate data per column parity                            |
| Sprite leaves a trail with page flipping                 | Erasing the position from the other page                                                                  | One "old position" per page                                                           |
| Same key repeats forever                                 | `$C010` never touched                                                                                     | Every read that sees bit 7 set must clear the strobe                                  |
| Program dies when it draws, or after drawing for a while | Code or data overlaps hi-res page 1 or 2                                                                  | `-m game.map`: nothing between `$2000` and `$5FFF` you mean to keep                   |
| Crash or garbage after returning to BASIC/DOS            | Zero page clobbered, DOS area (`$9600+`) overwritten, or the stack not balanced                           | Use only the free ZP list in `hardware.md`; check the map for `$9600+`                |
| Drops into the monitor (`*` prompt) with a register dump | `BRK` (opcode `$00`): jumped into zeroed memory, bad `JMP (ind)`, or stack corruption returned to garbage | The dump shows the PC near the `BRK`; look it up in `game.map` or `game.labels`       |
| Disk drive spins forever, or mode flickers               | Indexed store ran into `$C0xx`                                                                            | Bounds of buffers near `$BFxx`; headless runner prints a note for `$C080+` accesses   |
| Fast on one machine, slow on another                     | Accelerators, IIgs speed, or a loop paced on work done rather than time                                   | Cycle-count or vsync; see `frame-and-timing.md`                                       |
| Uses 65C02 opcodes and crashes on a II+/IIe              | `ca65 --cpu 65C02` (or `.pc02`) code, or `-t apple2enh` build, run on an NMOS machine                     | Assemble with the default 6502 CPU for wide compatibility                             |

## Headless runner (agents should use this first)

`scripts/headless-run.py` runs a binary on py65 (a Python 6502/65C02) with the Apple II soft switches, keyboard latch, buttons and speaker, and renders the displayed screen. It has **no ROM, no DOS, no disk**; any jump to `$C100` or above stops the run and names the address, and so does `BRK`. Setup is in `toolchain-macos.md`.

```sh
PY=~/.cache/apple2-headless/venv/bin/python
# 20 idle frames, then L for 30 frames, then I for 20; print px, py, frame by symbol
$PY .agents/skills/apple2-development/scripts/headless-run.py game.bin out 20 L:30 I:20 \
    --labels=game.labels --peek=px,py,frame
# arrow keys, a button, a WAV of the speaker
$PY .../headless-run.py game.bin out 30 RIGHT:40 PB0+LEFT:10 ESC:2 --wav=out/a.wav
```

- Steps: `N` idle frames; `KEY:N` hold a key. Keys: one character (case matters), `LEFT RIGHT UP DOWN ESC RET SPACE TAB`, buttons `PB0 PB1 PB2`; join with `+`. Held keys re-strobe every `--repeat` frames (default 4), like auto-repeat.
- Each step prints the peeked bytes, the video mode and page, the number of speaker toggles (`spkr=`), the text screen when text is showing (identical rows collapsed), and saves a PNG (560x384, artifact colors approximated: isolated pixels colored by column parity and bit 7, adjacent pixels white).
- `--labels` reads `ld65 -Ln` output, `--load=$6000 --entry=$6000` override the load address (default `$6000` for raw files; AppleSingle files carry their own). `--cpu=65c02` for enhanced-IIe code.
- A top-level `RTS` ends the run with "exit"; this is how the template's ESC test passes.
- Frame = 17,030 cycles. `$C019` reads IIe vblank polarity. It is not cycle-accurate against the video beam: it proves "boots, draws, responds to input, makes sound", not cycle timing against the beam.

Good checks beyond the PNG: run the same input twice and compare peeks (it is deterministic); hold a direction long enough to hit every edge and confirm the clamp; peek a game-state byte across a scripted sequence of keys.

## MAME (the real machine)

Needs the user's Apple ROM sets; see `toolchain-macos.md`. Not yet verified on this Mac.

- Run with the debugger: `mame apple2ee -flop1 game.dsk -debug -rompath ~/roms`. The debugger window has breakpoints (`bp 6000`), watchpoints (`wp 0006,2,w`), memory views and single-stepping. MAME's debugger does not import ld65 symbols; keep `game.labels` open beside it.
- Headless with Lua: `.agents/skills/genesis-development/scripts/mame-run.py` drives any MAME system (screenshots after each step, `--peek` through the CPU bus, `--wav`). For Apple II use `--media=flop1` and pass `--rompath`; its button letters only map Genesis pads, so it cannot press Apple keys yet. For keyboard input, extend its Lua with `manager.machine.natkeyboard:post("L")`.
- `mame apple2p` checks II+ compatibility (no lowercase, no up/down arrows, NMOS 6502).

## In-program diagnostics

- There is no border color to flash. Instead, toggle text mode (`$C051`) at a checkpoint and look at what the text page shows, or write a byte to a fixed spot on the text page (`$0400` is the top-left character) as a progress marker.
- A `BRK` at a suspicious point drops into the monitor on real hardware and in emulators, with registers shown; the headless runner reports it as `stopped: BRK at $xxxx`.
- Bisect with an infinite loop (`: jmp :-`): if the screen freezes in the expected state, execution got that far.

## Build sanity

- `ld65 -m game.map` shows each segment's start and size. After any change, check that code and data stay out of the hi-res pages you use and below `$9600`.
- `make` rebuilds only when `main.s` or the cfg changes; `make clean` if you change an included file.
