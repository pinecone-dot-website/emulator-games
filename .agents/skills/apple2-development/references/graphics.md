# Graphics: text, lo-res, hi-res, double lo-res, double hi-res

The video hardware reads a page of main RAM every frame. Mode switches (`hardware.md`) choose which page and how its bytes are interpreted. There are no sprites, no scrolling registers and no palette: moving anything means rewriting bytes.

## Text (40x24) and lo-res (40x48)

Both use page 1 at `$0400-$07FF` or page 2 at `$0800-$0BFF`. Row r (0-23) starts at:

```text
$0400 + (r mod 8)*$80 + (r/8)*$28
```

So rows 0, 8 and 16 are 40 bytes apart, and each group of three rows uses 120 of a 128-byte block. The last 8 bytes of each block (`$0478-$047F`, `$04F8-$04FF`, ...) are the **screen holes**: the firmware keeps slot data there. Never fill a whole page with a 1K loop; write 24 rows of 40 bytes.

Text character codes (primary character set):

| Byte      | Shows                                                                              |
| --------- | ---------------------------------------------------------------------------------- |
| `$00-$3F` | Inverse `@A-Z[\]^_` and space-to-`?`                                               |
| `$40-$7F` | Flashing, same characters (MouseText `$40-$5F` with ALTCHARSET on an enhanced IIe) |
| `$80-$BF` | Normal `@A-Z...` and space-to-`?`                                                  |
| `$C0-$DF` | Normal `@A-Z[\]^_`                                                                 |
| `$E0-$FF` | Lowercase on IIe and later; upper case again on II/II+                             |

Normal text is ASCII with bit 7 set: `"A" | $80` = `$C1`, space is `$A0`. In ca65, `.byte "HELLO" | $80` does not work on strings; use `.repeat` over `.strlen`, or a `.charmap` for the whole file, or set bit 7 at runtime.

Lo-res: each text byte is two blocks stacked vertically, low nibble on top. A block is 7x4 pixels at 40x48 resolution. Colors (nibble): 0 black, 1 magenta, 2 dark blue, 3 purple, 4 dark green, 5 grey, 6 medium blue, 7 light blue, 8 brown, 9 orange, 10 grey, 11 pink, 12 green, 13 yellow, 14 aqua, 15 white. Lo-res is cheap (960 bytes a screen) and colorful; good for big chunky games and fast full-screen updates.

## Hi-res (280x192)

Page 1 `$2000-$3FFF`, page 2 `$4000-$5FFF`, 8 KB each, 40 bytes per row (7,680 bytes used, the rest are holes again). Row y starts at:

```text
base + (y mod 8)*$400 + ((y/8) mod 8)*$80 + (y/64)*$28
```

Rows y and y+1 are `$400` apart, so "draw 8 rows down" within one character cell is just `+$04` on the high byte, which is why fonts and 8-row tiles are fast. Every other case: use a lookup table of 192 low bytes and 192 high bytes (the template generates one with `.repeat` at assembly time; page 2 is the same table plus `$20` on the high byte).

**Byte layout.** Bits 0-6 are 7 pixels, **bit 0 leftmost**. Bit 7 is the palette bit: it delays that byte's pixels by half a pixel, which changes the colors they produce.

**Color.** The picture is NTSC artifact color. On a color monitor, for one lit pixel with dark neighbours:

| Screen x | Bit 7 = 0 | Bit 7 = 1 |
| -------- | --------- | --------- |
| even     | violet    | blue      |
| odd      | green     | orange    |

Two or more adjacent lit pixels are white; adjacent dark pixels are black. That gives six colors (black, white twice over) and an effective color resolution of 140x192. Consequences:

- Solid green across a row is `$2A` in even byte columns and `$55` in odd ones (the template's ground). Solid violet is `$55`/`$2A`; set bit 7 for orange (`$AA`/`$D5`) or blue (`$D5`/`$AA`).
- A 7-pixel byte means even and odd columns start on different pixel parities. A sprite drawn as the same bytes at column 3 instead of column 2 changes color. Keep separate sprite data for even and odd columns, or move color sprites 2 columns at a time.
- Different palette bits within one 7-pixel group are impossible; at the boundary between a bit-7=0 byte and a bit-7=1 byte there is a half-pixel color fringe.
- On a monochrome monitor (or emulator mono mode) it is simply 280x192 white-on-black. Fine detail art looks good there and smeary on color.

**Drawing sprites.** In rough order of cost:

1. **Byte-aligned, STA** (template): sprite moves in 7-pixel steps, overwrites the background. Restore the background (or redraw that area) on erase.
2. **XOR (EOR)** draw and erase with the same routine; background survives, overlaps look odd, no mask needed.
3. **Pre-shifted, masked**: 7 shifted copies of the sprite (each one byte wider) plus masks; `LDA (screen),y / AND mask / ORA sprite / STA`. Pixel-smooth movement at 7x the memory. This is how most commercial action games did it.
4. **Shift at draw time** with lookup tables (one 256-byte table per shift amount for the bits that stay and the bits that carry into the next byte). Less memory, more cycles.

A cycle budget for reference: a full-screen copy (7,680 `LDA abs,x / STA abs,x` pairs) is about 75,000 cycles, more than 4 frames. Redraw only what changed.

**Page flipping.** Draw on the page not being shown, then flip with `$C054`/`$C055`. Each page has its own "old sprite position": erase there, not where the sprite was on the other page (the template keeps `old_x[2]`, `old_y[2]`). Flipping is instant but not synchronised to the beam unless you wait for vertical blank (`frame-and-timing.md`), so a flip can still tear once.

**Mixed mode** (`$C053`): rows 160-191 show text lines 20-23 of the matching text page instead of hi-res. A cheap status bar.

## Double hi-res (enhanced IIe 128K, IIc, IIgs)

560x192 monochrome or 140x192 with 16 colors. Each row interleaves aux and main memory: aux byte 0, main byte 0, aux byte 1, ... with 7 bits each, 4 bits per color pixel spanning byte boundaries. Turn it on with 80COL on (`sta $C00D`), AN3 off (`$C05E`), hi-res and graphics on; write aux memory through 80STORE + PAGE2 (`sta $C001`, then `$C055` selects aux for `$2000-$3FFF`) or RAMWRT. It is twice the memory and roughly twice the work of hi-res, and plain IIe or II+ machines cannot show it. Only choose it when the user targets 128K machines. For how Dazzle Draw and other period programs store DHGR pictures on disk, see `applesoft-graphics.md`.

Everything below was checked in MAME (`apple2ee`, Dec 2026); `appleii/demo-double` is a working example of both double modes.

**Color encoding.** A color pixel is 4 dots, first dot in bit 0, packed 7 dots to a byte (bit 7 unused) in the order aux, main, aux, main. The 4-bit value is the lo-res color number (list above) **rotated right one bit**: `(c >> 1) | ((c & 1) << 3)`. Unrotated numbers give the wrong colors, not garbage, so it is easy to miss:

| Lo-res color | DHGR bits | Lo-res color  | DHGR bits | Lo-res color | DHGR bits | Lo-res color | DHGR bits |
| ------------ | --------- | ------------- | --------- | ------------ | --------- | ------------ | --------- |
| 0 black      | 0         | 4 dark green  | 2         | 8 brown      | 4         | 12 green     | 6         |
| 1 magenta    | 8         | 5 grey        | A         | 9 orange     | C         | 13 yellow    | E         |
| 2 dark blue  | 1         | 6 medium blue | 3         | 10 grey      | 5         | 14 aqua      | 7         |
| 3 purple     | 9         | 7 light blue  | B         | 11 pink      | D         | 15 white     | F         |

**Sprites.** Seven color pixels are exactly 4 bytes (2 aux, 2 main), so a sprite moving by single color pixels needs 7 shifted copies, and one that only moves vertically needs one. Store aux and main bytes as separate blocks. Keep a clean copy of the picture at `$4000` in both banks and write `(clean AND mask) OR sprite` to the screen once per byte: no flicker, and a transparent border on the sprite does the erasing.

**Reading aux moves the code too.** RAMRD (`$C003`) switches all reads of `$0200-$BFFF`, instruction fetches included. Either copy the program to the same addresses in aux first (with RAMWRT, `$C005`), or stay with 80STORE + PAGE2, which switches only the screen pages. Zero page and the stack stay in main unless ALTZP is on, so keep loop variables there. With 80STORE on, PAGE2 decides the bank for `$2000-$3FFF` (only while HIRES is on) and `$0400-$07FF`, overriding RAMRD and RAMWRT.

**Check for the memory.** A plain 80-column card has 1K of aux that repeats: with 80STORE, HIRES and PAGE2 on, write different values to `$2000` and `$2400` and read both back.

## Double lo-res (80x48, 16 colors; same machines)

Same switches as double hi-res, but with `$C056` (LORES): 80COL on, AN3 off (`$C05E`), graphics on. It uses the text page in both banks: 40 aux and 40 main bytes a row, aux column n on the left of main column n, low nibble on top as in lo-res. Reach aux through 80STORE + PAGE2.

- **Aux bytes need the rotated color** (`(c >> 1) | ((c & 1) << 3)` in each nibble); main bytes use the normal lo-res number. Without the rotation, every other column is the wrong color.
- A screen is 1,920 bytes, so full-screen effects are possible: the demo's 16-color plasma redraws everything about 9 times a second.
- Blocks are nearly square, unlike lo-res's wide ones, so art keeps its shape.

## Fonts on hi-res

A 7x8 font is 8 bytes per character, one per row, drawn at a byte column: `ptr` high byte += 4 per row. 96 printable characters = 768 bytes. That is the standard way to put text on a hi-res screen without mixed mode.

## Converting art

There is no standard Mac tool here yet. A converter script needs: quantise to the 6 hi-res colors at 140x192, then pick per 7-pixel group which palette bit fits best, emit bit patterns with bit 0 leftmost, and write rows in the interleaved order above (or emit a 192-row table and let the program place rows). For sprites, emit one `.byte` table per shift and parity.
