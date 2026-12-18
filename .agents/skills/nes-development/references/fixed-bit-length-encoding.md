# Fixed bit length encoding

Based on [NESdev, Fixed Bit Length Encoding](https://www.nesdev.org/wiki/Fixed_Bit_Length_Encoding) ([revision 3017](https://www.nesdev.org/w/index.php?title=Fixed_Bit_Length_Encoding&oldid=3017)). The packer and ca65 routines below are local examples.

## Choose a width

Give every value in a stream the same number of bits. For unsigned values starting at zero, choose the smallest width that fits the largest value. Include control codes in that maximum. A 32-symbol alphabet fits in five bits, but adding a separate terminator would require a sixth bit. Use a known length or reserve one of the 32 codes.

| Data              | Width  | Packed size for 256 entries |
| ----------------- | ------ | --------------------------- |
| Terrain IDs 0–7   | 3 bits | 96 bytes                    |
| Metatile IDs 0–15 | 4 bits | 128 bytes                   |
| Text codes 0–31   | 5 bits | 160 bytes                   |

For `count` entries of width `w`, budget `(count * w + 7) // 8` bytes plus any length, codebook and decoder overhead. Sparse IDs can be renumbered first. For a small table read every frame, four bits may be worth the extra space over three because every pair fits in one byte.

## Pack assets at build time

Write the most significant bit of each value first. Fill each byte from bit 7 down and zero-pad the last byte on the right. Keep the item count so the decoder can distinguish padding from data.

```python
def pack_fixed(values, width):
    if not 1 <= width <= 8:
        raise ValueError(width)
    out = bytearray()
    pending = bits = 0
    for value in values:
        if not 0 <= value < (1 << width):
            raise ValueError(value)
        pending = (pending << width) | value
        bits += width
        if bits >= 8:
            bits -= 8
            out.append(pending >> bits)
            pending &= (1 << bits) - 1
    if bits:
        out.append(pending << (8 - bits))
    return bytes(out)

assert pack_fixed([7, 1, 2, 4, 7, 7, 7, 1, 1, 1, 2, 3, 4], 3) == bytes.fromhex("E5 4F F9 25 38")
assert pack_fixed([10, 3], 4) == bytes.fromhex("A3")
assert pack_fixed([2, 23, 22, 31], 5) == bytes.fromhex("15 ED F0")
```

## Split a byte into nibbles

For entry `i`, load byte `i >> 1`. Even entries occupy the high nibble. Odd entries occupy the low nibble. This ca65 routine returns both, with the first in X and the second in A.

```asm
split_pair:
    pha
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    pla
    and #$0F
    rts
```

## Decode a stream across byte boundaries

The five-bit example packs `00010 10111 10110 11111` into `00010101 11101101 11110000`. The second code takes three bits from the first byte and two from the second. A reader that refills only when empty can handle every alignment without a trailing sentinel byte.

Set `packed_src` to the first byte and clear `bits_left` once per stream. Call `read5` once per code. For another fixed width, load X with 1–8 before each call to `read_field`. A returns the unsigned value. X, Y and flags are clobbered.

```asm
.segment "ZEROPAGE"
packed_src: .res 2
bit_buffer: .res 1
bits_left:  .res 1

.segment "CODE"
read5:
    ldx #5
read_field:
    lda #0
    tay
@bit:
    cpy bits_left           ; Y stays zero
    bne @take
    pha                     ; save the partial result
    lda (packed_src),y
    sta bit_buffer
    inc packed_src
    bne @loaded
    inc packed_src+1
@loaded:
    lda #8
    sta bits_left
    pla
@take:
    asl bit_buffer          ; next bit into carry
    rol a
    dec bits_left
    dex
    bne @bit
    rts
```

Keep the source mapped throughout the read. The pointer advances across CPU pages, but a mapper bank boundary needs explicit handling. For scrolling maps, decode in the main loop and queue the resulting tiles for [NMI upload](frame-and-nmi.md). Packing saves PRG space. The PPU still needs the expanded tile bytes.

## Direct access and the wiki's five-bit shortcut

For zero-based entry `i`, start at byte `(i * w) >> 3` and skip `p = (i * w) & 7` high bits. With five-bit fields, the offsets repeat every eight entries in the order `0, 5, 2, 7, 4, 1, 6, 3`. Eight codes occupy exactly five bytes.

- **Offsets 0–3.** Shift the current byte right by `3 - p` and mask with `$1F`.
- **Offsets 4–7.** Copy the current and following bytes. Repeat `ASL next` then `ROL current` exactly `p - 3` times. Mask the resulting current byte with `$1F`.

NESdev uses an [RTS jump table](6502-optimisations.md#rts-trick-for-jump-tables) indexed by the offset to enter a shared sequence of shifts. Its sliding window prefetches the next byte. For a bounded stream, fetch that byte only for a crossing field and stop after the last code, or provide safe padding for any lookahead.
