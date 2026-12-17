# MMC5 test ROM

A small mapper-5 ROM that checks the claims in
`.agents/skills/nes-development/references/mmc5.md` in an emulator. It isn't a game. It runs
register self-tests with rendering off, then shows the MMC5's visual features.

Board: NES 2.0 header, mapper 5, 64 KB PRG ROM (eight 8 KB banks), 32 KB CHR ROM, 32 KB PRG RAM
(EWROM-like, no battery).

## Build, run, test

```
make            # build/mmc5-test.nes (+ .dbg, .map, .labels, chr.bin)
make test       # headless Mesen: checks RAM results and IRQ timing, saves build/shots/screen.png
make run        # open in Mesen
```

Needs cc65 (`ca65`/`ld65`), Python 3 (standard library only), and Mesen at
`/Applications/Mesen.app` (override with `MESEN=`).

jsnes smoke run (the skill's runner):

```
NES_HEADLESS_MODULES=~/.cache/nes-headless/node_modules \
  node ../../.agents/skills/nes-development/scripts/headless-run.mjs build/mmc5-test.nes build/jsnes 90 --peek=0x14
```

`0x14` is `all_ok` (check `build/mmc5-test.labels` if the layout changes).

## What it checks

Self-tests (RAM `res`+0..10, shown as PASS/FAIL on screen):

| #   | Test               | What it proves                                                                     |
| --- | ------------------ | ---------------------------------------------------------------------------------- |
| 0   | PRG mode 3         | `$5114-$5116` with bit 7 set map 8 KB ROM banks at `$8000/$A000/$C000`             |
| 1   | PRG mode 2         | `$5115` maps 16 KB at `$8000`, **bit 0 ignored**; `$5116` 8 KB at `$C000`          |
| 2   | PRG mode 1         | `$5115` 16 KB at `$8000`; `$5117` (`$FF`) 16 KB at `$C000`                         |
| 3   | PRG mode 0         | `$5117` (`$FF`) maps 32 KB, banks 4-7                                              |
| 4   | PRG RAM pages      | `$5113` = 0-3 select four separate 8 KB pages at `$6000`                           |
| 5   | PRG RAM protect    | writes ignored unless `$5102 = 2` and `$5103 = 1`                                  |
| 6   | PRG RAM at `$8000` | `$5114` with bit 7 clear maps RAM; reads and writes go through                     |
| 7   | ExRAM `%10`        | all 1 KB readable and writable                                                     |
| 8   | ExRAM `%11`        | writes ignored                                                                     |
| 9   | Multiplier         | `$5205`/`$5206` products, five cases including 255×255                             |
| 10  | CHR bank units     | read through `$2007`: the bank number counts in the current page size (1/2/4/8 KB) |

Observation: an ExRAM write in mode `%00` with rendering off is shown as `EXRAM M0 OFF WRITE`.

Visual (screenshot) and checked by `tools/check.py`:

- **Extended attributes:** the row `EXT ATTR: 01234567` is one tile number eight times. ExRAM gives
  each tile its own 4 KB CHR bank (the digit) and its own palette (white/red/green/blue). Stock
  NES attributes can't change palette between neighbouring 8×8 tiles.
- **8x16 sprite banks:** the yellow arrow's tiles exist only in 1 KB CHR bank 25, reachable only
  through the sprite bank set (`$5121 = 25`).
- **Scanline IRQ, twice per frame:** IRQ 1 at line 184 turns on red emphasis (white text below it
  turns pink), and re-arms `$5203` for line 208. IRQ 2 switches `$5105` to `$FF`, and the rest of the
  screen is fill mode (green checker). NMI restores both.

## Results (December 2026)

**Mesen 2 (`make test`): all checks pass.**

- All 11 self-tests pass. The skill's init sketch is the init in `main.s`.
- IRQs land on lines 184 and 208, 2 per frame. `$5204` reads `$C0` in the IRQ (pending + in frame)
  and `$00` in NMI.
- Mesen's IRQ event (CPU entering the handler) is at dots 27-34. That's consistent with the
  assert at dot 4 the wiki describes, plus up to 3 CPU cycles to finish the idle loop's `jmp`
  and the 7-cycle interrupt sequence. The handler's `$2001`/`$5105` writes land at dots 125-132.
- ExRAM mode `%00` write with rendering off: the byte read back is **`$00`**, not the value
  written and not the old value.

**jsnes 3.1.0 (skill runner):** all 11 self-tests pass, 2 IRQs per frame, same `$5204` values,
same picture, except red emphasis renders **blue** (a jsnes PPUMASK emphasis quirk, not MMC5).

Not tested here: vertical split, `$5130`, PCM/pulse audio, the MMC5A timer, real hardware.
