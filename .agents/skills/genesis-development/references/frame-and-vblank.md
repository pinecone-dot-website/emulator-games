# The frame: VInt, V-blank work, H-interrupts

## Frame structure

NTSC: 262 lines a frame. Lines 0-223 are drawn (active display); 224-261 are vertical blank, 38 lines, about 18,500 68000 cycles. The V-interrupt (level 6) fires at the start of line 224 when register 1 bit 5 is set. PAL: 313 lines, 89 lines of V-blank in V28 mode, so much more DMA time per frame.

## Two ways to structure the loop

**A. VInt counts, main loop does everything** (the template; simplest, recommended):

```text
vint:  addq.l #1, frame_count ; rte

main:  wait until frame_count changes
       -> VDP uploads first (sprite table, palettes, scroll, queued tiles) while still in V-blank
       -> read pads
       -> game logic, build next frame's sprite table and upload queue in RAM
       -> loop
```

Uploads happen right after the wait, so they land in V-blank as long as the previous frame's logic finished in time. If logic overruns a frame, the next wait catches a later V-blank and the game slows down evenly (a lag frame) instead of tearing.

**B. VInt does the uploads** (what SGDK's `SYS_doVBlankProcess()` and most commercial games do): the handler DMAs queued data, updates scroll, maybe runs the sound update, then the main loop continues with logic. Make the queue double-buffered or flagged ("ready"), so the handler never uploads a half-built sprite table when the main loop overruns.

Either way: **V-blank time is for VDP work only.** Do not run game logic there.

## What to upload each frame, in order

1. Sprite attribute table: DMA from the RAM copy (8 bytes x sprites used).
2. Palettes changed this frame (CRAM writes outside V-blank make dots).
3. H-scroll and V-scroll values (or the full H-scroll table for line scroll).
4. Streamed tiles and name table columns or rows for scrolling, animated tile frames.

Budget about 7 KB of DMA per NTSC frame in H40 (`vdp.md`). A 32x32 sprite's animation frame is 512 bytes; a full 64-cell column of a name table is 128 bytes.

## Lag and timing checks

- Count frames: VInt increments a counter; the main loop increments another; if they diverge, logic overran.
- Debug color trick: write a CRAM color (the backdrop) at the start and end of logic. In MAME or on hardware the colored band shows exactly how much of the frame the logic takes. Remove it before release (it makes CRAM dots).
- The H/V counter (`$C00008`, high byte = V line) reads the current line: log it at the end of logic for a numeric version of the same check.

## H-interrupt and raster effects

Register 0 bit 4 enables the H-interrupt (level 4); register 10 sets the line count. The counter reloads at each H-blank during active display and fires when it underflows, so value N means "every N+1 lines". It reloads during V-blank, so set register 10 in VInt for the first split of the next frame.

Uses: change H-scroll mode or VSRAM per line (water ripples, perspective floors), swap a palette color mid-screen (water surface color change: a few CRAM writes in the handler, timed into H-blank to hide dots), change plane priority or window split for a status bar.

- An H-interrupt handler must be short: H-blank is about 73 68000 cycles of the 488 per line. Do the register or CRAM write first, then the bookkeeping.
- Changing register values mid-line shows a glitch on that line; writes must land in H-blank. Status bit 2 tells you when you are in H-blank.
- **You change the next line, not this one.** The H-interrupt fires just before H-blank, and the VDP fetches the next line's settings in about 36 clocks, so writes in the handler affect the line after the one that triggered it (Sega manual §2.3).  Measure where a split actually lands (MAME debugger, or `debugging.md`) rather than counting by hand.
- Long-running raster effects compete with DMA in V-blank: avoid enabling the H-interrupt over V-blank lines.
- **A write to register 10 takes effect at the next reload**, which happens when the counter expires, before your handler runs: a value written in handler k sets the gap between interrupts k+1 and k+2. For irregular splits make the first two gaps equal, add a dummy split, or use a fixed interval and skip work in the table.
- **Timing (H40):** the interrupt is asserted about 16 pixels before the end of the visible line; H-blank lasts about 92 68000 cycles; the next line's pixels start about 141 cycles after the interrupt, less the 44-cycle exception and the instruction in flight (up to ~160 for `divs`).
- **CRAM dots:** a CRAM write during display shows as a one-pixel dot at the beam. MAME and Genesis Plus GX don't show them; BlastEm does. To grade only the backdrop, write register 7 (`$87xx`, colour index) instead: no CRAM write, no dot (Road Rash).
- **Cheap per-line colour:** reserve two address registers (`-ffixed-a4 -ffixed-a5`) so the handler is `move.l (a4)+,(a5)` / `move.w (a4)+,-4(a5)` / `rte`, about 100 cycles. Every second line costs about 11% of the CPU. Point `a4` at a precomputed program in ROM from VInt. Details and measurements: `z80-sound-and-raster.md`.
- **Mask the H-interrupt (SR `$2400`) while the main program writes multi-word VDP commands or DMA setups:** a handler that writes the control port between the two words of a command corrupts it. Save and restore SR rather than forcing `$2000`, or interrupts come on too early during boot.

## Reading the H/V counter

`move.w $C00008, d0`: high byte is the V counter (the line, with jumps around V-blank), low byte the H counter (non-linear). Good enough for "which line am I on", not for cycle-exact timing.

From the Sega manual (§2.6):

- **Both halves are 8 bits.** V runs `$00-$DF` over the 224 visible lines (`$00-$EF` in V30). H drops its lowest bit, so it reads pixel ÷ 2: up to about `$7F` (H32) or `$9F` (H40) across the visible line.
- **In interlace modes** the V counter's lowest bit is replaced by its 9th bit, so it still fits in 8 bits.
- **Sega says the value is not valid during V-blank.** It jumps there, so check you're in active display (status bit 3 clear) before trusting it.
- **Latching:** with register 0 bit 1 set, the counter freezes when the TH pin is triggered (light guns), with a level 2 external interrupt if that's enabled (register 11 bit 3 and the port's control bit 7).
