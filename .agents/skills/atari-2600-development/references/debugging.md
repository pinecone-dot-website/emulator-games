# Verify the picture, controls and timing

## Script MAME

From a copied game at `atari2600/<game>/` run `make test`, or supply
a custom plan to the [Python runner](../scripts/mame-run.py). Keep
[its Lua companion](../scripts/mame-run.lua) beside it.

```sh
make
python3 ../../.agents/skills/atari-2600-development/scripts/mame-run.py \
  build/ntsc/game.bin build/ntsc/probe 20 RF:80 8 L:140 5 R:21 5 \
  --region ntsc --lines 262 --wav
```

- A bare count releases everything for that many MAME frame callbacks.
  `RF:80` holds right and fire for 80. Use `U D L R F` for joystick 1,
  `S` for Game Select and `X` for Game Reset. The runner sets input fields,
  leaving the console's normal input path intact.
- Each step produces `00.png`, `00.ram`, then `01.png`, `01.ram`, etc.
  Use a fresh output directory when comparing different plans. The first
  eight printed bytes are $80–$87 in hex. Look up addresses in `game.lbl`
  and subtract $80 for offsets into a 128-byte dump. Avoid peeking at
  write-only TIA controls or cartridge hotspots.
- `lines.txt` contains one rounded line count per pair of rising VSYNC
  edges at **$00**. The Lua tap converts elapsed emulated seconds using
  MAME 0.289 CPU clocks from `mame -listxml a2600` and `a2600p`. It
  measures intervals separately from screenshots. `--lines 262` or
  `--region pal --lines 312` rejects missing or wrong intervals after a
  short startup allowance. Allow several frames for boot. Omit `--lines`
  for a slow boot or a ROM using a VSYNC mirror, then adapt the tap to
  the actual address. This test cannot catch a short sync pulse or a
  misplaced write within a line.
- `--wav` records the entire run as `audio.wav`. See [sound](sound.md).
  `MAME=/absolute/path/to/mame` overrides the executable. A missing Lua
  completion marker, missing capture or emulator failure fails the run.

## Read the starter result

The [regression test](../templates/ca65/test.py) checks the reset vector
and moves from x=76 to 136, releases fire, holds left past x=16 and moves
right 21 pixels to x=37. The tick byte wraps. Compare differences modulo
256. In MAME 0.289 the snapshots include border pixels. The unblanked
picture starts at (8,16) and measures 160×192 or 160×228. The blue water
band behind the ship is flat, so subtracting its color isolates the
8×16 sprite. MAME can blend consecutive frames. Let motion settle for
a few frames before measuring exact bounds.

Inspect the whole images as well. Check the sun and its reflection meet
at the center, the mountains have no seams, and the ship disappears below
its last row. Raw captures have square sample spacing. For a presentation
preview crop to the active picture and stretch to 4:3.

## Isolate a failure

| Symptom | First checks |
| --- | --- |
| No boot | Size, reset bytes in the selected bank, startup code at the linked address, actual mapper |
| Black but ticks advance | VSYNC D1 clears, VBLANK D1 clears, nonzero background, correct video standard |
| Picture rolls or jumps on input | Compare `lines.txt` across paths. Look for a late WSYNC, timer wrap or omitted wait |
| Sprite jumps by three clocks | Check zero-page versus indexed stores and taken branches across a page |
| Missing edge of a playfield row | Time PF0 first, then PF1/PF2. Verify bit order and reflect mode |
| Ghost object or repeated hit | Check GRP/enable clears, delayed latches, NUSIZ copies and CXCLR placement |
| Fire stuck or reversed | Read INPT4 D7, check VBLANK D6, confirm port 1 and release frames |
| Test exits before first capture | Check MAME's Lua error, machine and port names, Lua support and ROM path |

## Stella debugger

Load the ROM in Stella and enter the debugger with the backquote key.
Use `breakIf _scan==#64` to stop on line 64 (decimal). Inspect `_scanEnd`
for the previous frame length, `_sCycles` for the current CPU cycle and
`_cClocks` for the beam. Use TIA zoom and step through the first failing
store. Compare its time on adjacent lines and on each branch path. Watch
RIOT RAM and trap **writes** to the suspect TIA address. A read at the
same address can mean something else entirely. Check the cartridge tab
for the current bank. See the [debugger manual](https://stella-emu.github.io/docs/debugger.html).
