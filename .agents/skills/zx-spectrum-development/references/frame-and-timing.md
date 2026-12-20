# Frame timing and interrupts

| Machine | CPU | T-states per line | Lines | T-states per frame |
| --- | --- | --- | --- | --- |
| PAL 48K | 3.5 MHz | 224 | 312 | 69,888 |
| Original 128K / +2 | ~3.547 MHz | 228 | 311 | 70,908 |

One T-state is a CPU clock. Budget for about 50 interrupts per second.
The ULA asserts a short maskable interrupt pulse each frame. Leaving
interrupts disabled across it loses the tick. A 25 Hz game can advance
on alternate ticks while still polling input and updating music at 50 Hz.

## Pick an interrupt owner

- **IM 1** jumps to $0038. The 48K BASIC ROM updates the three-byte
  FRAMES counter at $5C78 and scans keys. Keep IY at $5C3A, reserve
  system variables and allow stack space for the handler. With ROM state
  intact, `IM 1`, `EI`, then a loop beginning with `HALT` is a simple
  frame clock. EI delays interrupt acceptance until after the next instruction.
- **IM 2** lets the game provide a handler. The CPU forms a pointer from
  I and a bus byte, then fetches the little-endian handler address there.
  For a robust table, fill **257 consecutive bytes** from $9000 through
  $9100 with $92, set I to $90 and put a jump at $9292. Even a vector
  of $FF reads two valid bytes. Reserve all those addresses, including
  the jump, and set up under DI. Keep I away from $40–$7F on the original
  ULA. Save affected registers, update a counter, restore registers,
  then `EI` and `RETI`. Provide input and timekeeping if replacing the ROM.
- **Polling** with interrupts disabled needs a separate timing design.
  A bare HALT with maskable interrupts disabled can wait indefinitely.

## Estimate, then measure

`LDIR` costs 21 T-states per repeating iteration and 16 on the last.
For 6912 bytes that is 145,147 T-states plus setup and contention.
Even 768 attributes cost 16,123. Use full clears for transitions.
For action, redraw dirty cells and measure the heaviest frame including
sprite overlaps, input and [sound](sound.md). Check BC before a copy.
BC = 0 makes LDIR attempt 65,536 transfers.

On a standard 48K, the ULA delays CPU accesses in $4000–$7FFF during
display fetches. With T=0 at interrupt assertion, the usual timing model
starts at 14,335. For the first 128 T-states of each of 192 display lines,
delays repeat 6, 5, 4, 3, 2, 1, 0, 0. Apply the delay at each affected
bus access, including instruction fetches and stack traffic. I/O has
its own contention rules. Board revisions can shift the phase.

On the original 128K/+2 the sequence starts at 14,361, repeats each
228-T line and affects odd RAM banks. Recompute raster effects for the
target. For exact port delays use the [timing tables](sources.md).

To profile, bracket a routine with different border colours, keeping
the high output bits stable. Count the visible scanlines taken and
include the cost of the instrumentation. A stripe can wrap a frame.
Also compare a game tick counter against elapsed emulator frames.
A HALT reached just after the next interrupt can halve the update rate.
