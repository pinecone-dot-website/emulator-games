# Drawing a TIA kernel

For RGB tables, pixel aspect and modern rendering see
[hardware and look](hardware-and-look.md). For deadlines see
[frame and timing](frame-and-timing.md).

## Pack a playfield row

A half-row uses 20 bits, each four color clocks wide. In left-to-right
display order the bits are **PF0 D4→D7, PF1 D7→D0, PF2 D0→D7**. A wall
at the far left is PF0=$10. A block touching the center is PF2=$80.
This helper packs a row of 20 zeroes and ones for a ROM asset generator.

```python
def pack_half(row):
    if len(row) != 20 or any(bit not in (0, 1) for bit in row):
        raise ValueError("expected 20 binary cells")
    return (sum(row[i] << (4+i) for i in range(4)),
            sum(row[4+i] << (7-i) for i in range(8)),
            sum(row[12+i] << i for i in range(8)))
```

CTRLPF ($0A) D0 selects repeat (0) or reflection (1). Reuse the registers
over multiple lines to stretch a row. For an asymmetric row, use repeat,
pack both halves independently and replace each register after its left
portion has been consumed but before its right portion is fetched. The
left PF0/PF1/PF2 portions start at visible clocks 0/16/48, the right ones
at 80/96/128. These are pixel positions. Allow for TIA pipeline delays
and check boundary patterns in a debugger. Restore the left values next line.

## Objects and color ownership

| Write | Meaning |
| --- | --- |
| $06/$07 COLUP0/1 | Player and matching missile |
| $08/$09 COLUPF/COLUBK | Playfield and ball / background |
| $0B/$0C REFP0/1 | D3 reverses the normal D7-first player bits |
| $0D–$0F PF0–2 | Playfield row |
| $10–$14 RESP0/1, RESM0/1, RESBL | Horizontal reset strobes |
| $1B/$1C GRP0/1 | Eight bitmap bits per player |
| $1D–$1F ENAM0/1, ENABL | D1 enables each missile or ball |
| $20–$24 HMP0/1, HMM0/1, HMBL | High nibble gives fine motion |
| $28/$29 RESMP0/1 | D1 locks missile to player center and hides it until released |
| $2A/$2B/$2C HMOVE, HMCLR, CXCLR | Apply motion, clear motion, clear collisions |

For vertical placement, write zero above the object, one bitmap byte per
row while visible, then zero again. The starter repeats each byte for two
lines. Reuse a player farther down the screen when objects occupy separate
bands. Budget blank lines for any new horizontal positioning.

NUSIZ0/1 ($04/$05) D2–D0 choose player size and copies. Offsets are in
color clocks relative to the first copy. Missiles share the copy pattern.

| Value | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Copies | 0 | 0,16 | 0,32 | 0,16,32 | 0,64 | 0 | 0,32,64 | 0 |
| Player width | 8 | 8 | 8 | 8 | 8 | 16 | 8 | 32 |

NUSIZ D5–D4 set missile width to 1, 2, 4 or 8 clocks. CTRLPF D5–D4
do the same for the ball. CTRLPF D1 gives the left and right playfield
halves their respective player colors in score mode. D2 raises playfield
and ball above players and missiles. Normal priority is P0/M0, P1/M1,
PF/BL, background.

## Delayed graphics and collisions

VDELP0, VDELP1 and VDELBL ($25–$27) D0 select a delayed latch. A GRP0
write captures the previous GRP1 into its delayed latch. A GRP1 write
captures GRP0 and ENABL. This lets a two-line kernel stagger updates.
An extra write can change the picture even when the stored byte is unchanged.
Flush both players' latches when leaving a delayed kernel.

Collision reads return sticky overlap bits. Read them before clearing with
CXCLR, typically once in overscan. Mask unused bits. Priority can hide a
pixel while the underlying collision still registers. Copies of an object
share a latch. For multiplexed objects sample and clear at band boundaries
if the game needs to identify which copy hit.

| Read | D7 | D6 |
| --- | --- | --- |
| $00 CXM0P | M0–P1 | M0–P0 |
| $01 CXM1P | M1–P0 | M1–P1 |
| $02/$03 CXP0FB/CXP1FB | respective player–PF | player–BL |
| $04/$05 CXM0FB/CXM1FB | respective missile–PF | missile–BL |
| $06 CXBLPF | BL–PF | unused |
| $07 CXPPMM | P0–P1 | M0–M1 |
