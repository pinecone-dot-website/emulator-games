# Sun Skimmer

A 4 KiB Atari 2600 starter. Move the ship with **left/right** on the left
joystick. Hold **fire** to turn it orange and play a tone. Release to mute.
There are no external assets or BIOS files.

From this directory with Make, cc65 and MAME on PATH, run

```sh
make                      # build/ntsc/game.bin
make run                  # interactive MAME, joystick 1
make test                 # headless, Python 3 and Pillow
make test REGION=pal      # build/pal/game.bin and separate captures
make run REGION=pal
```

Use MAME's Tab menu to check input assignments. The PAL variant changes the
palette and adds 18 lines above and below the scene. Both variants move one
pixel per frame, so PAL takes longer to cross the screen.

The test expects this directory inside the skill or at `atari2600/<game>/`
in the repo. Elsewhere pass `SKILL=/absolute/path/to/atari-2600-development`
to `make test`. Override `MAME` and `PYTHON` with executable names or absolute
paths. Each region has its own listing, labels, map and `shots/` under `build/`.
Inspect `00.png` at rest, `01.png` at the right limit with fire held, `02.png`
after release and `03.png` at the left limit. The matching `.ram` files start
at $80. The test also checks the frame counter, `lines.txt` and `audio.wav`.

Edit `main.s` for the scene, controls and timing. The positioning loop is
calibrated for X coordinates 16 through 136. Recheck its cycles if changing
the limits or store instructions. Update `test.py` when changing the design.
