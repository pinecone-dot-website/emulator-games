# Frame pacing and raster work

## Choose the chip before counting cycles

| VIC-II | Lines × cycles | Raw cycles/frame | Approx. CPU clock | Frames/s |
| --- | --- | --- | --- | --- |
| PAL 6569 | 312 × 63 | 19,656 | 985,248 Hz | 50.12 |
| NTSC 6567R8 | 263 × 65 | 17,095 | 1,022,727 Hz | 59.83 |
| Early NTSC 6567R56A | 262 × 64 | 16,768 | 1,022,727 Hz | 60.99 |

The VIC takes bus time out of those totals. A normal 25-row screen has
25 bad lines, each with 40 screen/color fetch slots on CPU phases. Sprite
DMA and the CPU stopping on a read can cost more. Measure the worst line,
especially if an IRQ updates several sprites during a character fetch.

For conventional displays, the bad-line condition involves line $30–$F7,
low three raster bits equal to YSCROLL, and display enable sampled during
line $30. With YSCROLL = 3 expect $33, $3B, ... $F3. Use the
[VIC-II timing diagrams](https://www.cebix.net/VIC-Article.txt) for exact
BA/AEC and fetch timing.

## Start with an edge

```asm
wait_high:
    bit $d011
    bpl wait_high
wait_low:
    bit $d011
    bmi wait_low
    ; advance one frame of input, simulation, SID and display work
```

Bit 7 reads the ninth raster bit. Waiting for both edges avoids multiple
updates while a line is current. The high interval is only seven lines
on a 263-line VIC. If work runs through it the loop drops a frame. Measure
with border changes at $D020 around the hot code, restoring the original
color. Use a frame counter from an IRQ when work can span frames.

The starter deliberately moves two dots per update. For matching real-time
speed across regions, accumulate simulation ticks using the selected
refresh rate. For example, a 50 Hz simulation at nominal 60 Hz advances
on five of six displayed frames. Update music at the rate its player expects.
Compute SID oscillator frequencies from the separate chip clock.

## Raster IRQ checklist

1. Select one entry convention. With KERNAL visible the ROM saves A, X, Y
   before dispatching through $0314/$0315. Its normal handler handles the
   system tick. On a stock KERNAL $EA81 restores registers and returns
   without doing the full scan. With KERNAL hidden, install RAM vectors
   $FFFE/F and $FFFA/B, save registers yourself and finish with `RTI`.
   `SEI` masks IRQ only. RESTORE and CIA2 can still cause NMI.
2. Install with interrupts masked. For exclusive raster control, write
   $7F to $DC0D and $DD0D to disable CIA sources, then read each to
   acknowledge pending events. If keeping the system tick, distinguish
   CIA and VIC requests and dispatch accordingly. Don't run a keyboard
   scan at every raster split.
3. Write the low compare byte to $D012. Write the high bit into bit 7
   of a shadow of $D011, preserving mode, display and scroll. Reads of
   $D011/$D012 return the **current** raster. Clear pending raster status
   by writing $01 to $D019. Enable bit 0 at $D01A, then `CLI`.
4. On entry, acknowledge the intended VIC flags by writing ones to $D019.
   Avoid read-modify-write instructions here. They can clear other pending
   sources. Schedule the next compare before its line. Keep work bounded.
   A single IRQ has instruction-boundary jitter. Stabilize separately
   when the exact horizontal position matters.

## Scrolling and multiplexing

Use $D016 bits 0–2 and $D011 bits 0–2 for fine scrolling. Bit 3 on each
selects 40/38 columns or 25/24 rows. A narrow display hides the refill
edge. When fine scroll wraps, change the coarse tile origin too. Budget
for color RAM separately because switching screen pages leaves it in place.
Populate the new page's sprite pointers before changing $D018.

For more than eight objects per frame, sort by Y and reuse a slot after
its last visible line. Include vertical expansion and the deadline for the
next DMA fetch. Reassign position, high X bit, pointer, color, expansion,
priority and mode consistently. If nine objects overlap one line, choose
which to drop or draw into the background. Check PAL and NTSC under load.
