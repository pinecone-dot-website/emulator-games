# VIC-II graphics and the C64 look

Start with a **40 × 25 grid** of 8 × 8 dot cells. The normal inner display
is 320 × 200 dots. Multicolor packs adjacent horizontal dots into one
sample, giving 160 × 200 samples in a full multicolor bitmap. A hi-res
sprite or caption can still use the finer grid. Plan that combination
before reducing the whole image.

## Choose where the colors come from

$D011 bits 6 and 5 are ECM and BMM. $D016 bit 4 is MCM. Keep display,
scroll and raster-compare bits intact. Below, `S` is the screen byte, `C`
is the color RAM nibble, and `BG0..3` are $D021–24. Codes run from most
significant bit or pair to least significant.

| ECM BMM MCM | Mode | Pixel codes in ascending order |
| --- | --- | --- |
| 0 0 0 | Standard characters | 0 = BG0, 1 = C. S selects one of 256 glyphs. |
| 0 0 1 | Multicolor characters, C < 8 | Standard hi-res glyph with foreground C |
| 0 0 1 | Multicolor characters, C ≥ 8 | 00 = BG0, 01 = BG1, 10 = BG2, 11 = C & 7 |
| 1 0 0 | Extended background | 0 = BG selected by S >> 6, 1 = C. S & 63 selects a glyph. |
| 0 1 0 | Hi-res bitmap | 0 = S low nibble, 1 = S high nibble |
| 0 1 1 | Multicolor bitmap | 00 = BG0, 01 = S high, 10 = S low, 11 = C |

**Character mode** makes three colors common across the multicolor playfield.
Only the fourth varies by cell, and it comes from indices 0–7. A value of
$0F in color RAM selects multicolor with local yellow (7). Set it to $07
and the identical glyph bytes become hi-res yellow. This lets small text
sit beside chunky scenery. Rewriting one glyph updates every use of it.

**Bitmap mode** gives each cell an independent eight-byte pattern. In
multicolor, three local colors can use all 16 indices. Example: BG0 = 6,
S = $27 and C = 13. The row byte $1B (%00 01 10 11) draws two dots each
of blue, red, yellow and light green. This is a useful decoder test.

## Address a pixel

Use the [VIC bases](hardware.md) with `x` measured in 320-wide dots,
`y` in rows. For 160-wide input, multiply its x coordinate by two first.

```text
cell     = 40 * (y >> 3) + (x >> 3)
S        = screen[cell]
C        = colorRAM[cell] & 15
glyphRow = charset[8 * glyphIndex + (y & 7)]
bitmapRow= bitmap[8 * cell + (y & 7)]
hires    = (row >> (7 - (x & 7))) & 1
multi    = (row >> (6 - (x & 6))) & 3
```

In bitmap memory the next byte is usually the next row **inside the same
cell**. Move eight bytes to the next cell across and 320 to the next cell
row. Reserve 8192 aligned bytes for 8000 visible bytes. A character set
is 256 × 8 bytes aligned to 2048. The global border color is $D020.

## Sprites

Eight hardware slots can overlap one line. Each sprite consumes 63 bytes
in a 64-byte aligned slot, three bytes per row for 21 rows. Store the
bank-relative slot number at `screen + $3F8 + n`. Set X and Y at
`$D000 + 2*n` and `$D001 + 2*n`, with X bit 8 in bit n of $D010.
In ordinary 40 × 25 mode the inner top left is sprite coordinate (24, 50).
Check the first lit scanline when aligning artwork to a tile.

| Register | Meaning |
| --- | --- |
| $D015 | Enable mask |
| $D017, $D01D | Double height and double width masks |
| $D01B | Set to put a sprite behind foreground graphics |
| $D01C | Multicolor mask |
| $D025, $D026 | Shared sprite colors 0 and 1 |
| $D027–2E | Per-sprite colors |
| $D01E, $D01F | Sprite/sprite and sprite/background collision masks. Read once to clear. |

A hi-res sprite has 24 × 21 dots, transparent 0 and one opaque color.
A multicolor sprite has 12 × 21 wide samples. Codes are transparent,
$D025, individual color, $D026. The individual color uses all four bits.
Lower slot numbers win sprite overlap. A hi-res outline layered over
multicolor fill costs two slots. In multicolor character and bitmap graphics
the foreground codes for priority are 10 and 11. Test collisions with
game geometry when the identity of the other object matters.

## Reproduce the display

The chip outputs an analog signal. Choose one RGB approximation for a
renderer and keep palette indices in assets. Here is the Pepto PAL
approximation in hardware order, from [this color table](https://pixelflipbook.com/commodore-64-palette).

```js
const C64 = [
  0x000000, 0xffffff, 0x68372b, 0x70a4b2, // black, white, red, cyan
  0x6f3d86, 0x588d43, 0x352879, 0xb8c76f, // purple, green, blue, yellow
  0x6f4f25, 0x433900, 0x9a6759, 0x444444, // orange, brown, light red, dark gray
  0x6c6c6c, 0x9ad284, 0x6c5eb5, 0x959595  // gray, light green, light blue, light gray
];
```

1. Render background and actors separately. Choose a darker common ground,
   a middle tone and a highlight for multicolor characters. Reserve local
   accents for gameplay cues. Check silhouettes against all three.
2. For multicolor bitmap conversion, fix BG0 for the scene. Downsample
   each 8 × 8 region to 4 × 8 samples. Precompute each sample's squared
   error to each palette color. Try all 455 triples from the other 15.
   Score a triple by summing the minimum error to BG0 or a member of
   the triple for each sample. Pack the winning indices into S and C.
3. For character conversion, fix BG0–2 and try eight local colors instead.
   Compare with a hi-res two-color version for text. Deduplicate **packed
   patterns** independently of C. A single normal charset fits 256 patterns.
   Keep a stable tile dictionary and color choices across frames.
4. Resolve into the 320-dot grid, then composite hardware sprites and
   the border. Use nearest sampling. Apply display aspect correction to
   the chosen PAL/NTSC viewport, accounting for the border crop. A
   multicolor sample spans two hi-res dots on either system.
5. Validate indices **before** composite simulation or scaling. For a
   multicolor bitmap without splits, removing BG0 from each cell must
   leave at most three colors and every horizontal pair must match.
   Character mode also requires legal shared colors and local indices.
   Check sprite counts by scanline, including transparent rows occupying
   hardware slots. Apply raster palette changes only to their own bands.
