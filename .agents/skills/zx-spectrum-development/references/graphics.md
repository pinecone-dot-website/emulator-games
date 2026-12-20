# Drawing into the ULA display

## Pack an SCR file

A standard SCR is exactly the 6912 bytes at $4000–$5AFF in address order.
The first 6144 select INK (1) or PAPER (0), most significant bit left.
The following 768 set colour. Border colour is external to the file.

```python
def offsets(x, y):
    if not (0 <= x < 256 and 0 <= y < 192):
        raise ValueError((x, y))
    col = x >> 3
    bitmap = ((y & 192) << 5) | ((y & 7) << 8) | ((y & 56) << 2) | col
    attr = 6144 + (y >> 3) * 32 + col
    return bitmap, attr, 0x80 >> (x & 7)
```

Add $4000 to the offsets for CPU addresses. For bank 7 mapped at $C000,
add $C000 instead. Useful vertical boundary checks at x = 0 follow.

| y | 0 | 1 | 7 | 8 | 63 | 64 | 128 | 191 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Bitmap | $4000 | $4100 | $4700 | $4020 | $47E0 | $4800 | $5000 | $57E0 |

The final pixel (255,191) uses bit 0 at $57FF and attribute $5AFF.
Pack `ink | (paper << 3) | (bright << 6) | (flash << 7)`. Blue, red
and green have weights 1, 2 and 4. Both colours share BRIGHT. FLASH
swaps the colour interpretation every 16 frames. A zeroed attribute
hides all bitmap detail in black. Try $47 for bright white on black.

## Moving objects

- **Aligned tile.** Start at the first scanline of a cell. Write one
  byte and increment the address high byte for each of the next seven
  rows. Compute a new address for the next character row. See `draw`
  in [main.asm](../templates/sjasmplus/main.asm). It erases with zero
  because the entire flight path has empty, black paper.
- **Free motion.** Cache 192 row addresses (384 bytes) or compute them
  when crossing a cell. A 16-pixel object spans three bytes when shifted.
  Pre-shift pixels and masks for eight phases if RAM permits. Clip before
  touching the next byte at column 31 or the next row at y=191.
- **Masked blit.** Use `(old & keep_mask) | pixels` with zeros in the
  transparent parts of `pixels`. Restore the union of old and new dirty
  cells from the tile map, then draw intersecting actors in depth order.
  Erasing each object independently can punch holes in the others.
- **Colour.** Set a shared playfield attribute where actors roam, or
  restore attributes as well as pixels. A shifted sprite can recolour
  scenery in every cell it touches. Test crossings at x=7/8 and y=63/64.

For art conversion, see [hardware and look](hardware-and-look.md).
Quantise each cell to a legal pair before packing pixels. Round-trip
the SCR and compare it with the intended indexed image at native size.
