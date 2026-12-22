# demo-double: MOO-F-O II

The sequel to [demo-applesoft](../demo-applesoft/), in 6502 assembly and 16 colors: Applesoft has no
commands for either double-resolution mode.

1. **Double lo-res, 80x48:** a full-screen plasma behind a cow, about 9 frames a second.
2. **Double hi-res, 140x192:** the abduction again, over a sunset, with masked sprites that move one
   color pixel at a time, 21 to 24 frames a second.

- **Controls:** any key skips to the other scene, ESC quits to BASIC. Left alone, it loops.
- **Machine:** needs 128K. Tested only on MAME's enhanced IIe. It should run on an older 128K IIe
  whose board supports double hi-res, a IIc or a IIgs, but none has been tried, nor has real
  hardware. With less memory it says so and stops.

## Build, play, test

```sh
make -C appleii/demo-double         # build/moofo2.dsk, boots straight into the demo
make -C appleii/demo-double play    # a MAME window; the show starts after about 30 seconds of loading
make -C appleii/demo-double test    # three headless MAME runs
```

Needs cc65, Python 3, MAME, AppleCommander, and Apple's ROMs and DOS 3.3 System Master (git-ignored;
see [demo-raycasting](../demo-raycasting/README.md)). The disk contains Apple's DOS, so don't share it.

`make test` checks, in both main and aux memory, that after each abduction the screen matches the
original picture byte for byte. It also skips a scene with the beam lit, quits with ESC, and boots a
machine with a plain 80-column card to see it refused. Screenshots land in `build/mame-*`.

## How it works

- **Color numbers are rotated.** Double hi-res draws a color pixel as 4 dots, first dot in bit 0,
  7 dots a byte, bytes alternating aux and main. Those 4 bits are the lo-res color number rotated right
  by one. Double lo-res needs the same rotation in its aux (even) columns only.
- **Two copies of the program.** Reading the picture in aux `$4000` means switching reads to aux
  (`$C003`), and that switches instruction fetches too. So the program copies itself to the same
  addresses in aux, and the loops keep their variables in zero page, which doesn't switch.
- **No erasing, no flicker.** A clean picture sits at `$4000` in both banks. Each sprite byte is
  computed as `(clean AND mask) OR sprite` and written to the screen once. The sprite's transparent
  border repairs what it just left, so it may move only 1 pixel sideways and 2 rows vertically a frame;
  `tools/data.py` refuses a path that goes faster.
- **Seven shifts.** Seven color pixels are exactly 4 bytes (2 aux, 2 main), so the saucer is stored at
  7 offsets. The cow only goes up, so it needs one.
- **The beam is an EOR** on every other row of the clean picture. Doing it again removes it.
- **`SCENE` is one file, aux half then main half**, `$3FF8` bytes: the order and length DeWitt's book
  gives for Dazzle Draw. It hasn't been opened in Dazzle Draw.

## Files

| File                 | What                                                                    |
| -------------------- | ----------------------------------------------------------------------- |
| `src/main.s`         | The program, loaded at `$6000`                                          |
| `src/hello.bas`      | Loads both files and starts it                                          |
| `tools/data.py`      | The art, the picture, shifted sprites, the flight path, plasma tables   |
| `tools/mame-test.py` | The test                                                                |
