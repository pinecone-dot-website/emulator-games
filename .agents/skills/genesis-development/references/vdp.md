# The VDP

The VDP (Sega 315-5313, a Master System VDP descendant) owns 64 KB of VRAM, 128 bytes of CRAM (64 colors) and 80 bytes of VSRAM (40 vertical-scroll words). The 68000 reaches them only through the ports at `$C00000` (data) and `$C00004` (control).

## Ports and the status register

- **Register write:** one word to the control port: `$8000 | (reg << 8) | value`. `move.w #$8174, $C00004` sets register 1 to `$74`.
- **Address set:** a 32-bit command to the control port (below), then read or write words at the data port. The address auto-increments by register 15 after each access (2 is normal).
- **Status read** (word from the control port): bit 0 PAL, 1 DMA busy, 2 in H-blank, 3 in V-blank, 4 odd frame (interlace), 5 sprite collision, 6 sprite overflow, 7 V-interrupt pending, 8 FIFO full, 9 FIFO empty. Reading status also resets the "first half of a command written" latch.

## Command words

A command is two words. With CD the 6-bit access code and A the 16-bit address:

```text
first word:  CD1 CD0 A13 A12 ... A0
second word: 0 0 0 0 0 0 0 0 CD5 CD4 CD3 CD2 0 0 A15 A14
long = ((CD & 3) << 30) | ((A & $3FFF) << 16) | ((CD & $3C) << 2) | (A >> 14)
```

| Access                 | CD                 | Long for address 0                                    | Template macro |
| ---------------------- | ------------------ | ----------------------------------------------------- | -------------- |
| VRAM write             | `000001`           | `$40000000`                                           | `VRAM_W(a)`    |
| CRAM write             | `000011`           | `$C0000000`                                           | `CRAM_W(a)`    |
| VSRAM write            | `000101`           | `$40000010`                                           | `VSRAM_W(a)`   |
| VRAM read              | `000000`           | `$00000000`                                           |                |
| CRAM read              | `001000`           | `$00000020`                                           |                |
| VSRAM read             | `000100`           | `$00000010`                                           |                |
| DMA (any write target) | add `100000` (CD5) | VRAM `$40000080`, CRAM `$C0000080`, VSRAM `$40000090` |                |
| VRAM copy (DMA)        | `110000`           | `$000000C0`                                           |                |

Worked example: VRAM `$D800` (sprite table) write = `$40000000 | ($1800 << 16) | 3` = `$58000003`.

## Registers

| Reg   | Bits (value used by the template)                                                                                                                                      |
| ----- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 0     | bit 5 blank the leftmost 8 pixels, bit 4 **H-interrupt enable**, bit 2 must be 1, bit 1 freeze H/V counter (`$04`)                                                     |
| 1     | bit 6 **display enable**, bit 5 **V-interrupt enable**, bit 4 **DMA enable**, bit 3 V30 (240 lines, PAL only), bit 2 must be 1 (mode 5) (`$14` at boot, `$74` running) |
| 2     | Plane A name table address / `$400` (multiple of `$2000`) (`$30` → `$C000`)                                                                                            |
| 3     | Window name table / `$400` (multiple of `$1000` in H40, `$800` in H32) (`$3C` → `$F000`)                                                                               |
| 4     | Plane B name table / `$2000` (`$07` → `$E000`)                                                                                                                         |
| 5     | Sprite attribute table / `$200` (multiple of `$400` in H40) (`$6C` → `$D800`)                                                                                          |
| 7     | Backdrop color: bits 5-4 palette, 3-0 index (`$00`)                                                                                                                    |
| 10    | H-interrupt counter: fire every N+1 lines (`$FF`)                                                                                                                      |
| 11    | bit 3 external interrupt enable, bit 2 V-scroll mode (0 full, 1 per 2-cell column), bits 1-0 H-scroll mode (00 full, 10 per 8-line cell, 11 per line) (`$00`)          |
| 12    | bits 7 and 0 H40 (both set = 320 wide, clear = 256), bit 3 shadow/highlight, bits 2-1 interlace (01 normal interlace, 11 double resolution) (`$81`)                    |
| 13    | H-scroll table / `$400` (`$34` → `$D000`)                                                                                                                              |
| 15    | Auto-increment (`$02`)                                                                                                                                                 |
| 16    | Plane size: bits 5-4 height, 1-0 width; 00 = 32 cells, 01 = 64, 11 = 128. Max 4096 cells total (64x64, 128x32) (`$01` → 64x32)                                         |
| 17    | Window horizontal: bit 7 = window right of the split, bits 4-0 split in 2-cell (16-pixel) units (`$00` = off)                                                          |
| 18    | Window vertical: bit 7 = window below the split, bits 4-0 split in cells (`$00` = off)                                                                                 |
| 19-20 | DMA length in words (low, high)                                                                                                                                        |
| 21-23 | DMA source / 2 (low, mid, high). Reg 23 bits 7-6 select the DMA type: `0x` 68000 → VDP (bit 6 is source bit 23), `10` VRAM fill, `11` VRAM copy                        |

## VRAM layout

The template's layout (H40, 64x32 planes), a common default:

| VRAM          | Use                                   |
| ------------- | ------------------------------------- |
| `$0000-$BFFF` | Tiles 0-1535 (32 bytes each)          |
| `$C000-$CFFF` | Plane A name table (64x32 x 2 bytes)  |
| `$D000-$D37F` | H-scroll table (224 lines x 4 bytes)  |
| `$D800-$DA7F` | Sprite attribute table (80 x 8 bytes) |
| `$E000-$EFFF` | Plane B name table                    |
| `$F000-$FFFF` | Window name table                     |

Bigger planes or more tiles: move tables around, keeping each table's alignment rule above.

## Tiles and colors

A tile is 8x8 pixels at 4 bits per pixel: 32 bytes, one long per row, **leftmost pixel in the high nibble**. Index 0 is transparent in every palette.

CRAM holds 4 palettes of 16 colors (`CRAM_W(palette * 32 + index * 2)`). Color format, 9 bits: `0000 BBB0 GGG0 RRR0` (`$0EEE` white, `$000E` red, `$00E0` green, `$0E00` blue). That is 512 colors; the DAC steps are not linear (the low end is darker than a straight scale). Writing CRAM during active display shows a dot of the written color on screen ("CRAM dots"): do palette writes in V-blank.

## Planes

Two scrolling planes (A in front of B by default) and a fixed window that replaces plane A in a screen region (for HUDs). Each name table entry is a word:

```text
bit 15     priority
bits 14-13 palette 0-3
bit 12     vertical flip
bit 11     horizontal flip
bits 10-0  tile index (0-2047)
```

Draw order from back to front: backdrop color, plane B low, plane A low, sprites low, plane B high, plane A high, sprites high. Priority is per tile, so a foreground layer and HUD can sit in front of sprites with no extra plane.

## Scrolling

- **Horizontal:** the H-scroll table in VRAM: per line (or per cell, or once for the screen, by register 11) two words, plane A then plane B. A value of +N shifts the plane N pixels right; a camera moving right writes `-camera_x`. Only the low 10 bits count.
- **Vertical:** VSRAM: word 0 plane A, word 1 plane B (full-screen mode), or 20 pairs for each 16-pixel column (2-cell mode). Positive values move the plane up.
- Planes wrap. A 64-cell-wide plane is 512 pixels: stream a new column of tiles into the name table just off-screen as the camera moves, exactly like NES column streaming but with far more VRAM bandwidth.
- Line scroll plus an H-interrupt that changes VSRAM gives most raster effects (wavy water, rotating floors are fake).

## Sprites

Up to 80 (H40) or 64 (H32) sprites in the sprite attribute table, 8 bytes each:

| Word | Bits                                                                                             |
| ---- | ------------------------------------------------------------------------------------------------ |
| 0    | Y position + 128 (bits 8-0; bits 9-0 in double-resolution interlace)                             |
| 1    | bits 11-10 width - 1, bits 9-8 height - 1 (in cells, 1-4 each); bits 6-0 link to the next sprite |
| 2    | Same as a name table entry: priority, palette, flips, first tile                                 |
| 3    | X position + 128 (bits 8-0)                                                                      |

So `$0500` in word 1 is 2x2 cells, link 0. A multi-cell sprite's tiles are **column-major**: for 2x2, tile n top-left, n+1 bottom-left, n+2 top-right, n+3 bottom-right. Sprites are drawn in link order starting from sprite 0; the list ends at the first link of 0. Sprite 0 is always processed, so park it off-screen (Y = 0) if unused, rather than leaving garbage in its link.

Limits per line: 20 sprites and 320 pixels in H40 (16 / 256 in H32). Overflow sets status bit 6 and drops the later sprites in the list. A sprite at **X = 0** (raw value, i.e. screen x = -128) masks every later sprite on the lines it covers (provided an earlier sprite on that line has X ≠ 0), which is a feature for cutting sprites off behind a status bar and a bug when you park unused sprites at X = 0.

The VDP caches the Y, size and link fields of the table internally when you write VRAM at the table's address. Writing the table through the data port or DMA keeps the cache in step; changing register 5 to point at a table that was written earlier does not, so rewrite after moving it.

Keep a copy of the table in RAM, build it each frame, and DMA it in V-blank: 640 bytes for all 80 sprites.

## DMA

Three kinds, all need register 1 bit 4 set:

1. **68000 memory → VRAM/CRAM/VSRAM** (the common one; the 68000 is halted while it runs):
   ```text
   reg 19/20 = length in words
   reg 21/22/23 = (source >> 1) low/mid/high (reg 23 bit 7 = 0)
   control port = destination command with CD5 set (VRAM: $40000080 | address bits)
   ```
   Write the last word of the command from RAM or with the 68000 not reading ROM at that instant; the usual way is to push the command to RAM and `move.l (ram), $C00004`. Source must not cross a 128 KB boundary within one transfer.
2. **VRAM fill**: length, reg 23 = `$80`, the VRAM write command with CD5, then write one word to the data port; the high byte of that word fills the range (the first word lands normally). Good for clearing.
3. **VRAM copy**: length, source VRAM address in regs 21-22, reg 23 = `$C0`, then the copy command (`$000000C0` | address bits). Byte-wise, set auto-increment to 1.

Wait for status bit 1 (DMA busy) to clear before the next VDP access after a fill or copy.

Bandwidth per scan line, 68000 → VRAM DMA: **H40 about 205 bytes during V-blank, 18 bytes during active display**; H32 about 167 and 16. NTSC V-blank is 38 lines, so plan on roughly **7 KB per frame** in H40, minus the sprite table and palette. Longer transfers spill into the visible frame and crawl. Turning the display off (register 1 bit 6 clear) gives V-blank speed everywhere, for level loads.

## Shadow / highlight

Register 12 bit 3. Low-priority plane pixels draw at half brightness (shadow); high-priority ones normal. Sprites using palette 3 color 15 shadow what's beneath them, color 14 highlights it, instead of drawing. Gives a 3-level brightness range for lighting and transparency effects.

## Interlace

Register 12 bits 2-1 = 11 (double resolution): 448 lines, tiles become 8x16 (64 bytes), sprite Y uses 10 bits. Two-player split screens (Sonic 2) use it. It flickers on CRTs and costs twice the tile memory.
