# Far Beacon for the Commodore 64

Explore [the Atari 2600 demo's](../../atari-2600/raycaster/) 16×16 maze from the
same starting point. This version casts 80 rays across a 72° field of view,
with a striped sunset, two kinds of wall panels, a perspective grid, a live
map and SID proximity sonar. The 6510 computes each view as you move.

| Starting view                                                                                     | Further down the corridor                                                                                  |
| ------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------- |
| ![Striped sun above the grid between a cyan pylon and a yellow wall](build/screenshots/start.png) | ![White pylons and a red wall framing the sunset, with the live map below](build/screenshots/corridor.png) |

Captured in VirtualC64 on the PAL Commodore 64. [Compare the Atari 2600 version](../../atari-2600/raycaster/).

## Play

From the repository root, with Make, cc65 and Python 3 installed, run

```sh
make -C commodore64/raycaster
make -C commodore64/raycaster run
```

The second command opens the 16 KiB cartridge `build/beacon.crt` in VirtualC64
on macOS. The same build also makes `build/beacon.prg`. Load that at its
normal address and type `RUN` in BASIC. Both images support PAL and NTSC.

| Action              | Joystick in port 2  | C64 keyboard  |
| ------------------- | ------------------- | ------------- |
| Walk forward / back | Up / down           | W / S         |
| Turn left / right   | Left / right        | A / D         |
| Ping                | Hold fire           | Hold Space    |
| Strafe              | Fire + left / right | Space + A / D |
| Return to the start |                     | R             |

Joystick input takes priority. The north-up map shows the player in yellow.
HDG gives the compass bearing in degrees. RNG estimates the range ahead in
map cells from the projected height, so very close walls read 0.8 and distant
readings are coarse. The nine bars sample the view from left to right.
Nearer walls give taller bars and faster, higher pings.

## How it works

- **Traversal** · The carry-based grid walk in `src/cast.s` adapts the Atari
  algorithm to 512 headings. Adding the normalized horizontal crossing rate
  chooses the next axis by carry. The residual locates panel seams. Logarithm
  tables apply perpendicular distance correction before projection.
- **Drawing** · Each four-dot strip has one of 40 half-heights and six finishes.
  At boot, `src/init.s` expands 240 states into left and right nybble tables.
  Mixing two nybbles produces one character code. Each pair of rays needs ten
  lookups per side for both halves of the 320×160 viewport. Empty lower cells
  use spare glyphs for the grid. It stays fixed relative to the camera.
- **VIC-II** · `src/video.s` changes sky colors on raster interrupts, swaps
  character sets at the horizon and switches again for the 40-line instrument
  panel. Two expanded sprites behind foreground pixels draw the sun. A third
  marks the map. The two screens alternate at $4000 and $4400. Color RAM is
  shared, so an unrolled routine updates all 800 wall cells from 40 column
  inks during the border. Two neighboring rays share that ink.
- **Memory** · The alphabets live at $4800, $5000 and $5800, the sprite data
  at $6000, the fraction products at $C000 and the projection strips at
  $E000–$F3FF. The cartridge cold-start stub copies the PRG payload into RAM
  before taking the same entry point as BASIC. Generated data and all linked
  images, listings and captures stay in `build/`.
- **Edits** · Change `MAP` in `tools/data.py` for a different floor plan.
  Keep the solid border and one starting cell P. The route tests assume the
  original course.

## Tests and preview

```sh
make -C commodore64/raycaster test
make -C commodore64/raycaster test REGION=ntsc
make -C commodore64/raycaster preview
```

These targets use Pillow, CMake, a C++20 compiler and the repository's
Commodore 64 skill runner. The default VirtualC64 source checkout is
`../commodore64/src/virtualc64` relative to the repo root. The runner loads
your own `basic.bin`, `char.bin` and `kernal.bin` from
`~/Library/Application Support/VirtualC64/Roms`. Override `VC64`, `ROMS`,
`PYTHON` or `SKILL` as needed.

Each test boots both images, drives joystick 2 and checks frame ticks,
collision, movement, sonar state and release. At 11 stops it compares 880 rays
per image against floating-point grid intersections, allowing for rounding and
corner misses. It decodes the screen and character RAM and checks the wall and
floor pixels in the VIC texture. See `build/<region>/<media>/`. The preview
records a silent joystick tour to `build/tour.gif`.

VirtualC64 core 30b42f3af measured 16.5–16.6 completed views/s on PAL and
15.0–17.4 on NTSC during the sustained movement tests. Rendering stops when
idle. The raster and audio routines still run every TV frame. Physical
hardware and disk loading are untested.
