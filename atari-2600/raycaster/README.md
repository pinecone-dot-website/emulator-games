# Far Beacon

A first-person raycaster for the Atari 2600. Explore the 16×16 floor plan from
[the Apple II demo](../../appleii/demo-raycasting/), starting between the pillars
on the north side. Like [the NES engine](../../nes/nes-raycaster/), it casts a
fan of grid rays and shades the walls by face and distance. This is a free-roaming
graphics demo. There are no enemies or objectives.

| Starting view                                                                                      | Further down the corridor                                                                       |
| -------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------- |
| ![Sunset between two striped walls, with compass, map and range bars](build/screenshots/start.png) | ![A bright pillar on the left and a shadowed wall on the right](build/screenshots/corridor.png) |

Captured in MAME on the NTSC Atari 2600. [Compare the Commodore 64 version](../../commodore64/raycaster/).

## Build and play

From the repository root, with Make, Python 3, cc65 (ca65 and ld65) and MAME installed,

```sh
make -C atari-2600/raycaster
make -C atari-2600/raycaster run
make -C atari-2600/raycaster run REGION=pal
```

The two builds produce `build/ntsc/raycaster.bin` and `build/pal/raycaster.bin`
under this directory. Each is a 12 KiB headerless **CBS RAM Plus (FA)** cartridge.
Use the matching machine and video standard. In MAME the machines are `a2600`
and `a2600p`. No system ROM is needed.

| Joystick 1 or console | Action                                                        |
| --------------------- | ------------------------------------------------------------- |
| Up / down             | Walk forward / backward                                       |
| Left / right          | Turn                                                          |
| Fire                  | Hold for sonar. A closer wall produces a higher, faster ping. |
| Fire + left / right   | Strafe, taking priority over forward movement                 |
| Game Select           | Cycle three wall palettes                                     |
| Game Reset            | Return to the starting position facing east                   |

The arrow points along your heading on the north-up map. The bright dot is
your position. Each of the seven bars samples one ray, from left to right.
Taller bars mean nearer walls. Try walking straight, then turning left as the
first pillar passes to explore the colonnade.

## What runs on the 6507

- **Bank 0, ray traversal** · The camera has 256 headings, a 72° field of
  view and 40 distinct rays. The horizontal and vertical crossing rates sum
  to 256. Two table reads initialize a fractional error from the camera's
  position. Adding the horizontal rate makes carry select the next grid
  crossing. The low byte is already the error for the following step. Four
  specialized quadrant loops avoid sign tests inside the walk. The residual
  at impact also marks narrow panel seams.
- **Bank 1, projection and movement** · A logarithm of the hit-axis distance
  plus a log secant and minus a column correction gives the log perpendicular
  distance. An inverse table returns a half-height of 1–20 rows. Each ray
  sets just its top pixel. Six running OR passes extend the bits to the
  horizon. Three additional bit masks select side lighting, panel fill and
  highlights. Movement tests both corners of each leading edge independently
  on X and Y, so the camera slides along obstacles.
- **Bank 2, scanlines and audio** · The TIA gets six timed playfield writes
  per line, changing PF0, PF1 and PF2 mid-line. Each group of four scanlines
  combines the wall silhouette and three masked passes against a sunset and
  floor stripes. Reading the rows in reverse below the horizon gives a
  40×40 grid across 160 scanlines. The next 36 lines reuse two double-width
  players for the map, the ball for the position and PF1 for both instruments.
  The audio channels play footsteps and sonar or a palette-change chirp.

The cartridge supplies 256 bytes of RAM, written at `$F000` and read at
`$F100`. Two 120-byte half-views start 128 bytes apart. The 128-byte RIOT
RAM holds state, front/back lighting masks and stack. Each bank has the same
switching code and boot vectors. All ray math runs on the console. Python
generates constants and lookup tables, including a worst-case traversal
budget for each starting cell across all headings and initial error values.

The RIOT timer schedules work during vertical blank and overscan. The screen
keeps displaying the last completed view until the next one is ready. At
rest, casting stops until input arrives. PAL uses its additional blank lines
for more rays and takes smaller steps per render.

## Verify and record

The tests and preview also require Pillow and the repository's Atari 2600
development skill. Override `PYTHON`, `MAME` or `SKILL` on the make command
line if needed.

```sh
make -C atari-2600/raycaster test
make -C atari-2600/raycaster test REGION=pal
make -C atari-2600/raycaster preview
```

Tests drive the joystick and switches through MAME. They check the vectors,
VSYNC intervals, movement, wall stops, reset, sonar audio, palettes and map
marker. At 20 stops they read the wall heights from actual screenshots and
compare them with independent floating-point grid intersections. The test
allows a one-row rounding difference and up to three outliers per view where
a quantized ray can pass the other side of a corner. Output goes to
`build/<region>/test/`. The preview samples MAME every three NTSC frames
and saves a silent, aspect-corrected `build/ntsc/tour.gif`.

In MAME 0.289 the three sustained motion tests measured about **9 complete
views/s on NTSC** and **18 on PAL**, at stable 262- and 312-line TV timing
respectively. Rates vary with sightlines. Physical hardware is untested.

Edit `MAP` in `tools/tables.py` to change the maze. Keep a solid border,
use `#` and `%` for the materials and put one `P` on an open starting tile.
The joystick regression route assumes the supplied map.
