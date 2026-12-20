# 48K Spectrum flight test

Move with **O** and **P** or a Kempston joystick. Hold **Space** or
**Fire** for yellow exhaust and a beeper burst each frame. Opposite
directions cancel. The ship stops at the edges of the screen.

Use SjASMPlus, MAME with Lua and an active Python environment containing
SkoolKit 10.2 and Pillow. See the ZX Spectrum development skill's
`references/toolchain-macos.md` for setup.

```sh
make
make test
make run
```

`build/game.tap` contains a BASIC loader and the program at $8000.
Use `LOAD ""` on a 48K machine with the tape mounted. The build also
simulates the tape load and saves `build/game.z80` at program entry.
`make run` opens that snapshot in MAME. The program owns its stack
and runs until reset.

`make test` checks the loaded bytes, both controls, release, screen
edges, frame counter, ship pixels and sound. Inspect the PNGs, 48 KiB
RAM dumps and `audio.wav` under `build/shots/`. The first RAM byte
corresponds to $4000. Look up labels in `build/game.sym`.

## Separate 128K check

Run `make test128` to assemble `ay128.asm` into `build/ay.sna` and test
the original 128K model. This standalone snapshot displays bank 7 in
cyan and plays A4 while Space is held. Inspect `build/ay-shots/`.
The 48K flight test stays independent of the AY chip and paging.

When working outside the repo, pass
`SKILL=/absolute/path/to/zx-spectrum-development` to Make for the runner.
