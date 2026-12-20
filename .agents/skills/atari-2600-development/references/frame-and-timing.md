# From one VSYNC to the next

## Frame ledger

Each line lasts 228 TIA color clocks, three per CPU cycle. The first 68
clocks are horizontal blank, followed by 160 visible clocks. That gives
**76 CPU cycles total**, with only about 22 before the left edge. There
is no vertical counter to poll on the TIA.

| Phase | NTSC lines | PAL lines | Work in the [starter](../templates/ca65/main.s) |
| --- | ---: | ---: | --- |
| VSYNC | 3 | 3 | Set VSYNC D1 while blanked, wait three WSYNCs, clear D1 |
| Vertical blank | 37 | 45 | Read input, position P0, apply motion, update sound |
| Picture | 192 | 228 | Clear VBLANK D1, draw the bands |
| Overscan | 30 | 36 | Set VBLANK D1, clear graphics, finish game logic |
| **Total** | **262** | **312** | **19,912 or 23,712 CPU cycles** |

These are conventional budgets. Choose a stable total and check the active
area on the target display. NTSC blank plus overscan gives at most
`67 × 76 = 5,092` cycles before setup, waits and sync overhead. An extra
WSYNC in a subroutine comes out of that allocation. The starter waits
`OVER-1` times at the bottom because `frame` supplies the final WSYNC.

The visible bands are 64 lines of sky, 32 of mountains, 32 of reflected sun,
16 of ship and 48 of water. PAL adds 18 lines above and below. Separate PAL
color codes and gameplay timing. For equal average speeds on 50 and 60 Hz
machines, accumulate 6 units per PAL tick and 5 per NTSC tick, advancing
one pixel per 5 units. Budget the occasional double step.

## Count from WSYNC

`sta WSYNC` stalls the CPU until the next horizontal blank. The write itself
costs cycles. Start the next line's ledger at zero on release. For each TIA
write, record the **completion cycle** on all paths, the first pixel it
affects and any chip delay. A total below 76 alone says little about the
left edge.

- A zero-page store takes 3 cycles, a zero-page indexed store 4. Check the
  listing after changing include files or labels.
- Branches cost 2 cycles untaken, 3 taken and 4 taken across a page. Compare
  the destination with the address **after** the branch. Indexed absolute
  reads can add a cycle too. For a fixed table, assert
  `.assert >table = >(table+15), lderror, "page crossing"` for indices 0–15.
- The starter's `lines` macro uses Y. On the last iteration `dey / bne`
  consumes four cycles on the new line. Include those cycles before the
  next band's first store. Passing zero waits 256 lines.
- A balanced loop can still change timing on its last iteration. Check
  entry, steady state, exit and transitions in [Stella](debugging.md).

## Horizontal positioning, worked example

A write to RESP0 starts the player counter at the current beam position.
The starter combines a coarse delay with a fine offset during blanking.
Enter with A = 16…136, X = 0, decimal mode clear. After WSYNC let
`q = floor(A / 15)`.

| Operation | Cycles | Cumulative |
| --- | ---: | ---: |
| SEC | 2 | 2 |
| SBC #15 / BCS, q taken then one failed subtraction | 5q + 4 | 6 + 5q |
| EOR #7 and four accumulator shifts | 10 | 16 + 5q |
| STA HMP0 | 3 | 19 + 5q |
| STA RESP0,X | 4 | 23 + 5q |
| STA WSYNC | 3 plus wait | 26 + 5q |

Each taken iteration advances 15 clocks. The negative remainder becomes
a signed motion nibble in D7–D4. At x=136 the last store completes at
cycle 71. Extending the range to 150 reaches cycle 76 and loses the margin.
Changing `STA HMP0` to `STA HMP0,X` shifted the ship three clocks right
in MAME, even though X was zero.

Strobe HMOVE immediately after the next WSYNC. It applies **all five**
motion registers. Positive values move left, negative values move right.
Keep them unchanged for at least 24 CPU cycles after HMOVE. Use HMCLR
after that window or reload all necessary values before the next strobe.
Early HMOVE on a displayed line can blacken its left eight clocks.

For variable workloads use a [RIOT timer](hardware.md) or replace a
known number of waiting lines. Check timing while moving across multiples
of 15, holding fire and entering the most expensive game state.
