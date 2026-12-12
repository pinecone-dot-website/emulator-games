# demo-raycasting

A proof of concept: the Genesis Wacky Cart's raycasting technique on an Apple II in hi-res.
You can walk around a 16×16 grid map in first person. There are no game elements.

- **Controls:** I/K or ↑/↓ walk, J/L or ←/→ turn, ESC returns to DOS.
- **Machine:** any Apple II with 48K. It uses only NMOS 6502 opcodes, makes no ROM calls,
  and needs no IIe-only switches. It's a raw binary that loads and runs at `$6000`.
- **Speed:** in the headless runner's cycle count, about 21 frames a second looking across
  open rooms (casting dominates), and 30–34 while walking near walls.

## Build and test

```sh
make -C appleii/demo-raycasting          # build/raycast.bin (+ .labels, .map, .dbg)
make -C appleii/demo-raycasting test     # headless: turn, walk, back up, ESC; PNGs in build/test
make -C appleii/demo-raycasting play     # play it: a MAME window boots the disk and types BRUN RAYCAST
make -C appleii/demo-raycasting mame     # test: an emulated enhanced IIe in MAME, binary poked into RAM
make -C appleii/demo-raycasting mame-boot  # test: boot the DOS 3.3 disk, BRUN RAYCAST, check
make -C appleii/demo-raycasting dsk      # build/raycast.dsk (bootable when the System Master is present)
```

Requires cc65 (`ca65`, `ld65`) and Python 3. `make test` uses the `apple2-development`
skill's headless runner (`.agents/skills/apple2-development/scripts/headless-run.py`) and
its py65 venv. The runner emulates a 6502 with the Apple II soft switches but has no ROM
and no cycle-accurate video. It shows that the demo boots, draws, takes input and exits,
and its frame counts come from 6502 cycle counts.

`make mame` runs it on an emulated enhanced Apple IIe (`apple2ee`) with the real ROMs and
1.02 MHz timing. The IIe boots from ROM to Applesoft, Lua writes the binary to `$6000`,
and the script types `CALL 24576`. `make mame-boot` does it the real way instead: it builds
the disk from the DOS 3.3 System Master, boots it from the Disk II, and types
`BRUN RAYCAST`. Loading from the floppy takes about 10.6 seconds. Both modes wait until
`$6000` holds the whole binary. Then they turn and walk with the demo's own keys, press ESC,
and check that the CPU is back in ROM at the `]` prompt. Screenshots and logs go to
`build/mame` and `build/mame-boot`.

The `mame` and `mame-boot` targets are automated checks: MAME runs without video at
full speed, so you only see a blank window that closes. To actually look around, use `make play`.
The demo starts about 12 seconds after the window opens, once DOS has booted and the file has loaded.

Measured there: about 21 renders a second standing still, 18.5 turning, and 25 walking.
The demo hasn't run on real hardware.

**Apple's files are not in git.** The ROMs live in `appleii/roms/`, laid out the way MAME
expects: `apple2ee/` (the four IIe ROMs), `a2diskiing/341-0027-a.p5` and
`d2fdc/341-0028-a.rom` (the Disk II). The System Master is
`appleii/disks/dos33-system-master.do`. `appleii/.gitignore` keeps both folders out of the
public repo. Slot 4 is left empty because its speech card's ROM (`sc01a.bin`) isn't here.
Override the paths with `ROMPATH=` and `DOS_MASTER=`.

`make dsk` uses AppleCommander: the jar built in `~/Documents/dev/AppleCommander`
(`JAVA_HOME=/opt/homebrew/opt/openjdk@25 ./gradlew :app:cli-ac:bootJar`), or `AC=...`.
With the System Master present, the disk is a copy of it with RAYCAST added, so it boots
on its own: then `BRUN RAYCAST`. Without the master, it's a blank data disk: boot DOS 3.3
in drive 1, put this disk in drive 2, then `BRUN RAYCAST,D2`. Taking the file back off
the disk (`ac -g`) gives back the binary byte for byte.

## How it works

1. **40 rays**, one per hi-res byte column (7 pixels), across a 60° field of view.
   Angles are 0–255 for a full turn.
2. **DDA.** Each ray steps to whichever of the next x or y grid line is nearer, until it
   enters a solid cell. The distance between lines is a `1/|cos|` table lookup, so there
   is no division. The map index steps by ±1 or ±16, and the map's border stops every ray.
3. **Multiplies** use quarter squares: `a·b = sq[a+b] − sq[|b−a|]`, read through
   zero-page pointers into page-aligned tables. That's about 30 cycles for 8×8 bits.
   Each ray takes six: the distance to the first x and y lines, and the fisheye fix.
4. **No fisheye.** The hit distance is multiplied by the column's `cos(offset)`. A
   256-entry table turns that distance, in 1/16 cells, into a half-height of 0–96 rows,
   mirrored about the horizon at row 96.
5. **One look per column**, like the NES raycaster. A look depends on the wall material,
   the face (x lines lit, y lines shaded) and the distance band (near, mid or far). Far
   walls are sparse stripes of their colour. Hi-res colour is a pixel pattern along the row,
   so a look is one byte per column parity, and a whole column stores the same byte.
6. **Only what changed is drawn.** Each hi-res page remembers every column's height and
   look. A column grows or shrinks by the difference, and is redrawn in full only when its
   look changes. The demo draws on the hidden page, then flips (`$C054`/`$C055`).
7. **Unrolled writers.** Each page has a list of `sta row,y` instructions, one per row
   (5 cycles a row), with Y as the column. To fill rows f0 to f1−1, the program stores an
   `RTS` over row f1's instruction, `JSR`s into row f0's, and then restores the
   instruction. The floor has its own lists, `lda #byte / sta row,y`, so each row restores
   its own floor byte: dashed white lines at perspective spacing on black.

## Files

| File              | What                                                                                            |
| ----------------- | ----------------------------------------------------------------------------------------------- |
| `src/main.s`      | Input, movement with wall sliding, the raycaster, column drawing, page flips                    |
| `tools/tables.py` | Generates `build/tables.inc`: trig, quarter squares, heights, looks, the map, the floor writers |
| `apple2.cfg`      | ld65 layout: code at `$6000`, page-aligned multiply tables                                      |

To change the map, edit `MAP` in `tools/tables.py`: `#` and `%` are the two wall
materials and `P` is the start. The field of view, walk speed, distance bands, looks and
floor lines are also set there. Turn speed and the player's radius are `TURN` and
`RADIUS` in `src/main.s`.

## Gotchas found on the way

- **`sta (expr),y` is indirect.** A macro that expands to a parenthesised address makes
  ca65 read `sta (…), y` as `(zp),y`. Write `sta 0 + ROWADDR(r), y`.
- **Generated code goes last.** `tables.inc` emits code into `CODE`. Included at the top,
  that code landed on the `$6000` entry point and the program "ran" the floor writer and
  returned.
- **Zero page** uses only locations that no Apple II ROM or DOS touches (`$06–$09`,
  `$19–$1E`, `$CE–$CF`, `$EB–$EF`, `$FA–$FF`), so ESC can return to DOS.
