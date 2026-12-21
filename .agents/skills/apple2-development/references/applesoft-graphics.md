# Applesoft BASIC graphics, shape tables, picture files

Condensed from William H. DeWitt, _HiRes/Double HiRes Graphics for the Apple IIc and Apple II Family_ (Wiley, 1986; link in `sources.md`), with the book's errors corrected. **[ROM]** marks what was checked by typing it into the real Applesoft ROM (MAME `apple2ee`, Dec 2026) and reading back screen memory. Unmarked items come from the book or from standard Apple II knowledge.

Use this for BASIC programs, title-card loaders, shape tables, and reading or writing period picture files. For an action game, draw from assembly (`graphics.md`): the book itself says machine language is the fast way and only covers BASIC.

## Commands

| Command                                   | Notes                                                                                                                                              |
| ----------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| `GR`                                      | Lo-res page 1, 40x40 plus 4 text lines. `COLOR=0-15`, `PLOT X,Y`, `HLIN X1,X2 AT Y`, `VLIN Y1,Y2 AT X`. Applesoft has no command for lo-res page 2 |
| `HGR`                                     | Clears and shows hi-res page 1, 280x160 plus 4 text lines                                                                                          |
| `HGR2`                                    | Clears and shows hi-res page 2, full 280x192. The text lines are not visible                                                                       |
| `HPLOT X,Y` / `HPLOT X,Y TO X2,Y2 TO ...` | X 0-279, Y 0-191. Always after `HGR`/`HGR2`: before that, plotting can write over other memory                                                     |
| `HPLOT TO X,Y`                            | Continues from the last plotted point **in that point's color**, ignoring any `HCOLOR=` since [ROM]                                                |
| `DRAW n AT X,Y` / `XDRAW n AT X,Y`        | Shape n from the shape table. Set `SCALE=` and `ROT=` first, and `HCOLOR=` for `DRAW`                                                              |

### HCOLOR and the column rule

| HCOLOR | Color  | Bit 7 | Lights only |     | HCOLOR | Color  | Bit 7 | Lights only |
| ------ | ------ | ----- | ----------- | --- | ------ | ------ | ----- | ----------- |
| 0      | black  | 0     | nothing     |     | 4      | black  | 1     | nothing     |
| 1      | green  | 0     | odd x       |     | 5      | orange | 1     | odd x       |
| 2      | violet | 0     | even x      |     | 6      | blue   | 1     | even x      |
| 3      | white  | 0     | any x       |     | 7      | white  | 1     | any x       |

All eight [ROM]. Consequences: `HCOLOR=1: HPLOT 100,10` lights **nothing**, and a one-pixel vertical line in green, violet, orange or blue disappears at half of the x positions. A single white dot still shows as a color. Plotting also sets bit 7 for the whole byte, black included, so erasing with the wrong black recolors the neighbours: erase 1-3 with 0, and 5-7 with 4.

## CALLs and POKEs

Negative addresses are the same address minus 65536.

| BASIC                             | Address         | Does                                                                                                                              |
| --------------------------------- | --------------- | --------------------------------------------------------------------------------------------------------------------------------- |
| `POKE 49234,0` (`-16302`)         | `$C052`         | Full-screen graphics. Must come **after** `GR`/`HGR`, which switch back to mixed                                                  |
| `POKE 49235,0` (`-16301`)         | `$C053`         | Mixed: 4 text lines back                                                                                                          |
| `POKE -16300,0` / `POKE -16299,0` | `$C054`/`$C055` | Show page 1 / page 2 without clearing either                                                                                      |
| `CALL -1998`                      | `$F832`         | Clear all 48 lo-res rows to black [ROM]. Use after `GR: POKE 49234,0`, or the bottom 8 rows show the text page's blanks as blocks |
| `CALL 62450`                      | `$F3F2`         | Clear the current hi-res page to black [ROM]                                                                                      |
| `CALL 62454`                      | `$F3F6`         | Fill the current hi-res page with the color **last plotted**, not the last `HCOLOR=` [ROM]. Do `HCOLOR=6: HPLOT 0,0: CALL 62454`  |
| `CALL -958`                       | `$FC42`         | Clear text from the cursor to the end of the window                                                                               |
| `X=PEEK(-16336)`                  | `$C030`         | One speaker click                                                                                                                 |

Bytes written by `CALL 62454`, even column then odd column [ROM]: green `2A 55`, violet `55 2A`, orange `AA D5`, blue `D5 AA`. This confirms the solid-color patterns in `graphics.md`.

## Shape tables

A shape is a list of one-pixel moves, each plotting or not, that the ROM scales and rotates.

**Table layout** (offsets are two bytes, low first, counted from the start of the table):

```text
+0        number of shapes (1-255)
+1        unused
+2n,+2n+1 offset of shape n          (n = 1, 2, ...)
...       shape data; each shape ends with a 0 byte
```

With one shape the header is `1,0,4,0`. With two, shape 1 starts at offset 6: `2,0,6,0,9,0, 44,62,0, 56,54,45,36,7,0` [ROM].

**Vector bytes** (the book leaves this to the Applesoft manual; this decoding matched the ROM pixel for pixel on seven tables). Each byte holds up to three moves, taken from the low bits up:

```text
bits 0-2 first move   bits 3-5 second move   bits 6-7 third move (cannot plot)
move value: 0 up, 1 right, 2 down, 3 left; +4 = plot the current pixel BEFORE moving
```

- A whole byte of 0 ends the shape. Zero moves at the top of a byte are skipped, so "up without plotting" (value 0) only works when a nonzero move follows it in the same byte. Otherwise, take another route.
- The third move is 2 bits: moves without plotting only, and never up.
- The start point is wherever `AT X,Y` lands, so begin in the middle of the art if it is going to rotate.

Ready-made shapes (put `1,0,4,0` in front), all [ROM]:

| Shape                          | Data                           |
| ------------------------------ | ------------------------------ |
| 2x2 square                     | `44,62,0`                      |
| 3x3 square outline             | `56,54,45,36,7,0`              |
| Horizontal line, centered      | `15,5,0`                       |
| Loose square (corners missing) | `18,63,32,100,45,21,54,30,7,0` |
| Small cross / blob             | `44,46,62,62,60,44,0`          |

**Installing one.** The ROM finds the table through `$E8/$E9` (232 low, 233 high):

```basic
10 HIMEM: 7676
20 POKE 232,252: POKE 233,29: REM $1DFC = 7676
30 FOR L = 7676 TO 7685: READ B: POKE L,B: NEXT
40 DATA 1,0,4,0,56,54,45,36,7,0
50 HGR: HCOLOR= 3: SCALE= 25: ROT= 0: DRAW 1 AT 140,80
```

- The last address is start + count **- 1**. (The book's text says "7676 plus 7 = 7682"; its listings are right.)
- `$1DFC-$1FFF` leaves 516 bytes below hi-res page 1. The book sets no `HIMEM:`; without it a long program or its variables can run into the table. A table of up to 208 bytes also fits at `$300-$3CF` (`POKE 232,0: POKE 233,3`), if nothing else uses that area.

**SCALE and ROT**

- `SCALE=1-255`; `SCALE=0` means **256** [ROM], not an "anomaly". Scaling repeats each move, so big shapes are lines, not fat pixels.
- `ROT=0-63`, clockwise, 16 per quarter turn. The number of usable angles grows with scale: 4 at `SCALE=1`, 8 at `SCALE=2`, and so on. In-between values at `SCALE=1` smear (`ROT=8` turned a one-pixel shape into two) [ROM].
- Drawing a shape at every `ROT` from 0 to 63 makes a ring: a cheap circle, flower or sunburst.

**XDRAW erases only what XDRAW drew.** It inverts the pixels under the shape and ignores `HCOLOR`.

- `XDRAW` twice at the same place restores the background exactly [ROM].
- `DRAW` then `XDRAW` leaves a black hole wherever the shape crossed something already lit [ROM]. The book claims this pair keeps the background; that holds only over black.
- So animate with `XDRAW`, move, `XDRAW`. In mid-flight colors will look odd over a colored background.

## Slide show or title cards: load hidden, then flip

Load each picture on the page not being shown, so the viewer never sees it paint in:

```basic
10 D$ = CHR$(4): HGR: HGR2: REM showing blank page 2
20 PRINT D$"BLOAD PIC1,A$2000": POKE -16300,0: REM show page 1
30 PRINT D$"BLOAD PIC2,A$4000": POKE -16299,0: REM show page 2
```

- Save with `BSAVE PIC,A$2000,L$2000`. The same file loads on either page: give `A$4000` to override.
- **DOS only sees the Ctrl-D at the start of a line.** If the last `PRINT` ended in `;`, `PRINT D$"BLOAD PIC"` just prints the text: no error, no picture. Do a bare `PRINT` first when unsure. Seen under DOS 3.3 in MAME (`appleii/demo-applesoft`).
- Use `CHR$(4)`, not the invisible Ctrl-D typed between quotes that the book's listing uses: it is lost in any text copy.
- On DOS 3.3, `L$1FF8` saves a sector per picture (33 rather than 34). It drops only the last 8 bytes, a screen hole.
- A program that uses both pages must itself end below `$2000`. Put `LOMEM: 24576` (`$6000`) on its first line so its variables are stored above page 2.

## Double hi-res picture files

A DHGR picture is 16K: 8K from aux memory and 8K from main, both displayed from `$2000-$3FFF`. Period programs store the halves differently (book ch. 12, from its converter listings):

| Program                      | DOS     | Files                                                   |
| ---------------------------- | ------- | ------------------------------------------------------- |
| Dazzle Draw                  | ProDOS  | One file: **aux 8K first, then main**, length `$3FF8`   |
| Beagle Graphics              | Either  | `PICTURE` = main, `PICTURE.AUX` = aux, `$2000` each     |
| The Complete Graphics System | DOS 3.3 | `PICTURE.DPM` = main, `PICTURE.DPA` = aux, `$2000` each |

To convert, concatenate or split: aux + main, trimmed to `$3FF8`, is a Dazzle Draw file. For a new project the single aux-then-main file is the simplest: one load to `$2000-$5FFF`, then copy the first half to aux `$2000` and the second to main `$2000`. These layouts were read from the listings, not tested against real files.

**Aspect ratio.** At 560x192 a pixel is half as wide as in hi-res, so a circle needs twice the X radius, and shapes that make a ring in `HGR` make a tall ellipse.

## Beagle Graphics `&` commands (only for reading old listings)

Applesoft has no double hi-res of its own. Beagle Graphics (Beagle Bros, 1984, commercial) adds it after `BRUN DHGR`, as `&` versions of the usual commands: `& HGR`, `& HGR2`, `& HCOLOR=0-15`, `& HPLOT`, `& DRAW`, `& XDRAW`, `& ROT`, `& SCALE`, `& TEXT`. It also adds:

- `& BOX(w,h) AT x,y` (top-left corner), `& CIRCLE(rx,ry) AT x,y`, and `& XBOX`/`& XCIRCLE`, the erasing versions. One number means the same for both.
- `& FILL(c1,c2) AT x,y`: fills a closed outline with one color or a mix of two.
- `& BCOLOR=c: & CLEAR`: clear to a color, in that order.
- `& MODE(n)`: the book lists 1 = 560, 2 = 140, 3 = 560 mixed, 4 = 140 mixed. Only `& MODE(1)` with 560-wide coordinates is backed up by one of its listings.
- `& LOAD "PIC","PIC.AUX"` and `& SAVE "PIC","PIC.AUX"`.

A listing with these commands needs that software. In a new program, write DHGR from assembly (`graphics.md`).
