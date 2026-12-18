# Reset, the frame loop, and NMI

Sources: https://www.nesdev.org/wiki/Init_code, https://www.nesdev.org/wiki/NMI, https://www.nesdev.org/wiki/NMI_thread, https://www.nesdev.org/wiki/PPU_registers. Disch's "The frame and NMIs" (https://www.nesdev.org/wiki/The_frame_and_NMIs) is the classic long-form explanation.

## Reset code (the standard sequence)

```asm
reset:
    sei              ; ignore IRQs
    cld              ; no decimal mode on the 2A03
    ldx #$40
    stx $4017        ; disable APU frame IRQ
    ldx #$FF
    txs              ; stack at $01FF
    inx              ; X = 0
    stx $2000        ; NMI off
    stx $2001        ; rendering off
    stx $4010        ; DMC IRQs off

    bit $2002        ; clear a stale vblank flag
@vblankwait1:
    bit $2002
    bpl @vblankwait1

    ; about 30,000 cycles must pass before PPU writes: clear RAM meanwhile
    lda #0
@clrmem:
    sta $0000,x
    sta $0100,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne @clrmem
    lda #$FF         ; OAM shadow page: Y=$FF hides every sprite
@clroam:
    sta $0200,x
    inx
    bne @clroam

@vblankwait2:
    bit $2002
    bpl @vblankwait2
    ; PPU is now ready: load palettes, nametables, then enable NMI and rendering
```

Then, in order: initialize the mapper (if any), write the palette, fill the nametables with rendering off, set the scroll, enable NMI (`$2000` bit 7), wait for an NMI, then enable rendering (`$2001`).

Gotchas:

- The Famicom and the top-loader NES do not reset the PPU when you press Reset. Turn rendering and NMI off yourself.
- Boards that switch all 32 KB at once (AxROM, BxROM, GxROM, MMC1 in some modes) have no guaranteed fixed bank at power-on. Put a reset stub and the vectors in every bank. See `mappers.md`.
- Polling `$2002` bit 7 is acceptable only during init. During gameplay it can miss frames because of a read race. Use NMI.

## Three ways to structure a game loop

From https://www.nesdev.org/wiki/NMI_thread:

1. **Main only.** NMI just increments a counter. Main waits for the counter to change, then does PPU updates and logic. Simple, but if logic overruns vblank, PPU writes land during rendering.
2. **NMI only.** All work happens inside NMI (Super Mario Bros. does this). Main is an empty `jmp` loop. Hard to handle lag frames.
3. **Main plus NMI (recommended).** Main does game logic and fills buffers in RAM. NMI uploads the buffers (OAM, VRAM updates, palette, scroll) and plays music. neslib and the starter kit both work this way.

### Recommended NMI shape

```asm
nmi:
    pha
    txa
    pha
    tya
    pha

    lda nmi_ready          ; did main finish preparing this frame?
    beq @skip_ppu          ; no: lag frame, keep the old picture, still play music

    lda #0
    sta $2003
    lda #>oam_buffer       ; usually $02
    sta $4014              ; OAM DMA: 513 or 514 cycles, early in normal vblank

    jsr flush_vram_queue   ; nametable or palette updates from the RAM queue

    lda #0
    sta nmi_ready

@skip_ppu:
    bit $2002              ; reset the w latch
    lda scroll_x
    sta $2005
    lda scroll_y
    sta $2005
    lda ppuctrl_shadow     ; includes the nametable select bits
    sta $2000
    lda ppumask_shadow
    sta $2001

    jsr music_update       ; after the PPU work: vblank time is precious

    inc frame_counter
    pla
    tay
    pla
    tax
    pla
    rti
```

Main loop:

```asm
main_loop:
    jsr read_pads
    jsr update_game        ; logic, then build OAM in oam_buffer, queue VRAM writes
    lda #1
    sta nmi_ready
    lda frame_counter
@wait:
    cmp frame_counter      ; wait for NMI to happen
    beq @wait
    jmp main_loop
```

## The vblank budget

NTSC vblank is about 2,273 CPU cycles.

- OAM DMA: 513 to 514 cycles after the write. See [DMA and refresh](hardware.md#dma-and-refresh) for PAL and extended blanking.
- Scroll and register restores: roughly 30 cycles.
- What's left for VRAM: roughly 1,600 to 1,700 cycles. An unrolled `lda abs,x / sta $2007` costs about 8 cycles per byte, so plan on 100 to 160 bytes per frame, at most.
- A full screen redraw (1 KB of nametable) does not fit. Turn rendering off for scene changes, or stream it in over several frames: one 32-tile column or row per frame is the usual scrolling update.

If the logic overruns a frame (more than about 27,000 cycles of work), the next NMI arrives with `nmi_ready` still 0. With the shape above, that becomes a clean lag frame instead of corruption.

## VRAM update queue format

Any format works if NMI can drain it quickly. neslib's `set_vram_update` format, also used by the starter kit:

```
MSB, LSB, byte                        ; single byte
MSB|NT_UPD_HORZ, LSB, len, bytes...   ; horizontal run ($40 flag)
MSB|NT_UPD_VERT, LSB, len, bytes...   ; vertical run ($80 flag, +32 increment)
NT_UPD_EOF ($FF)                      ; end
```

## Sprite 0 hit (status bars and splits)

[Sprite 0 hit](https://www.nesdev.org/wiki/PPU_OAM#Sprite_0_hits) sets `$2002` bit 6 at the first opaque overlap of OAM entry 0 and the background. Use it to time a scroll change below a fixed HUD. Both CHR pixel indices must be nonzero. Matching palette colours and behind-background priority still allow a hit, so you can hide the marker behind the HUD.

Reading `$2002` leaves bit 6 set. It clears at dot 1 of the pre-render line. Wait for the old hit to clear before waiting for the new one. Only one hit per frame is detectable.

```asm
; in main or the end of NMI, after setting the scroll for the top part
@wait_clear:
    bit $2002
    bvs @wait_clear        ; wait until the previous frame's hit flag clears (pre-render line)
@wait_hit:
    bit $2002
    bvc @wait_hit          ; spin until sprite 0 is hit
    ; now on the hit scanline: write the new scroll for the rest of the screen
```

It will never hit when:

- BG or sprite rendering is off.
- The pixel is at x = 255.
- The pixel is at X = 0–7 and either `$2001` bit 1 or bit 2 is clear. PAL edge blanking alone does not prevent a hit at X = 0, 1 or 254.
- Either pixel is transparent.

If the hit never happens, the loop hangs. Add an escape (check a frame counter) in shipping code. The spin wastes CPU time until the hit line, so put the split near the top of the screen. For several splits, or splits low on the screen, use the MMC3 scanline IRQ (`mappers.md`).

## Per-scanline scroll (pseudo-3D roads, wavy effects)

A cycle-counted loop started from a sprite-0 hit can rewrite the scroll on every scanline, even on NROM. Verified in `nes/nes-driver` (first-person road, 80 lines per frame, measured in Mesen).

- **Use `$2006, $2005, $2005, $2006`, not `$2005` alone.** A `$2005` X write changes fine X at once, but coarse X only reaches the PPU at dot 257, so a plain `$2005` write must land before 257 and also after the visible pixels. That window is too narrow for a sprite-0 poll's jitter. The second `$2006` write copies the whole address immediately, so it can land after dot 257. Sequence per line, for the _next_ line at screen Y:
  1. `$2006` = nametable << 2
  2. `$2005` = Y
  3. `$2005` = X
  4. `$2006` = ((Y & $F8) << 2) | (X >> 3)

  Writes 1 and 2 only touch the temporary address, so they can land anywhere in the line. Writes 3 and 4 must land in hblank: X at dot ≥ 256, and the final `$2006` at dots 257–320.

- **If you also write `$2000` per line** (for example to switch the pattern table), its low two bits are the nametable select, and they **overwrite** what the first `$2006` write set. Put the line's nametable bit into the `$2000` value as well. Otherwise any line whose scroll crosses into the second nametable silently shows the first. This bug shipped twice here, because every test shot happened to stay in nametable 0.
- **Switching the background pattern table** (`$2000` bit 4) per line gives a second copy of the graphics, for example road stripes. It affects tile fetches immediately, so write it at dot ≥ 241, where the fetches are for pixels past the right edge.
- **Timing:** a scanline is 113⅔ CPU cycles. Pad the loop to 113 and add one cycle two lines in three (`lda frac / clc / adc #$AA / sta frac / bcs +`). Branches and `abs,y` reads that cross a page add a cycle. Assert the loop and its tables stay on one page (`.assert >start = >end, error, ...`). Delay formulas, short fixed delays and clockslides are in `cycle-counting.md`.
- **Placement:** the sprite-0 poll loop has about 7 cycles (21 dots) of jitter. Pick sprite 0's x so the whole jitter range lands inside the windows, then _measure_: see the Mesen write-timing technique in `debugging.md`.
- **Never poll `$2002` across the start of vblank.** A `$2002` read within a dot of vblank starting cancels that frame's NMI. If the frame's work overruns and the sprite-0 wait spins through line 241, NMIs silently go missing. Wait for the NMI (a frame counter) before polling for the hit.
- **Budget the frame.** The raster loop eats its scanlines whole: 80 lines is about 9k of the 29.8k cycles. Building 80 lines of tables at about 120 cycles each is another 9.5k. Start it right after game logic and let NMI interrupt it. Finishing late means missing the hit and dropping to 30 fps.

## A mid-frame timer on NROM: the DMC IRQ

NROM has no scanline IRQ, but the APU's DMC channel raises an IRQ when a sample finishes. Start a silent sample at a known time, and its length and rate set when the IRQ fires. Verified in `nes/nes-demo`, where it blanks the bottom of the screen to get extra VRAM upload time.

- **Setup**, for example right after a sprite-0 raster at line 48:
  - `$4011 = 0` (output level 0, once).
  - `$4010 = $80 | rate`: IRQ on, no loop.
  - `$4012 = (sample − $C000) / 64`. The sample must be at `$C000` or higher and 64-byte aligned: give it its own ld65 segment.
  - `$4013 = n` for 16n+1 bytes.
  - `$4015 = $10 | (other channels)` to start.
  - Fill the sample with `$00`, so the output stays at level 0 and makes no sound.
  - `cli` once, and point the IRQ vector at the handler.
- **Timing:** NTSC bit periods per rate index are 428, 380, 340, 320, 286, 254, 226, 214, 190, 160, 142, 128, 106, 84, 72, 54 CPU cycles. A byte is 8 bits. The IRQ fires when the _last byte is fetched_, so it comes about (length − 1) bytes after the start, with up to one byte of jitter (rate `$E`, 33 bytes: about 160 lines, ±5). Measure it in Mesen and keep anything visible out of the jitter band. `nes/nes-raycaster` measured rate `$D`, 33 bytes, started near the end of vblank: IRQ on lines 186–192 (7 lines of jitter), then a 512-byte unrolled upload (`lda abs / sta $2007`, 8 cycles a byte) that ends by line 229.
- **Precise splits from a jittery timer:** let the DMC IRQ fire a few lines _early_, then wait in the handler for a sprite-0 hit placed on the exact line, and write in its hblank. `nes/nes-raycaster` switches the background pattern table on line 103 this way (dots 276–307, every frame), and starts a second DMC sample from that IRQ for a later event. That's two mid-frame events on NROM. Sprite 0 can sit behind any opaque background pixel, so it's invisible. If the background under it can be dithered (transparent pixels in a checkerboard), give sprite 0 two adjacent pixels: one of them always overlaps an opaque pixel. A missed hit is silent, and everything timed after it slips.
- **Blanking without a seam when the backdrop isn't black** (verified in Mesen, `nes/nes-raycaster`): with rendering off, the screen shows the backdrop, or the palette entry at `v` if `v` is in `$3F00-$3FFF`. The PPU also draws one backdrop pixel on the dot rendering goes off. Switching off in dots 256–319 copies OAM row 0 over row `(dot−256)/2` at the next frame's start, after your DMA, and 0–63 likewise. So sync to a known dot (the sprite overflow flag from 9 blank sprites, with every other line kept to 7 sprites or fewer, because of the overflow bug), set `v` to black palette entries, switch off in hblank at about dots 303–325 (the corrupted rows, 23–30, are unused), and write the backdrop in a later hblank.
- **Calibrating:** start the sample after a fixed delay loop in NMI. Keep the NMI's work before it constant-time, so the IRQ line doesn't drift. Then move the delay until the earliest IRQ clears the last visible line. A black area below the hide zone makes the jitter invisible, since rendering off shows the backdrop colour.
- **In the handler:** write `$4015` (without bit 4) to acknowledge and stop the DMC. Then do the work.
- **Cautions:**
  - NMI can interrupt the IRQ handler, so budget the IRQ's PPU work to finish well before line 241 and measure the worst case.
  - While the DMC plays, its DMA can corrupt `$4016` controller reads and `$2007` reads on real hardware. Read the pad while it is idle.
  - Turning rendering off mid-frame is safe on a black area. Turn it back on in NMI before the pre-render line.

## Changing the NMI handler at runtime

Point the vector at a 3-byte RAM trampoline. To swap handlers atomically, write `RTI` (`$40`) to its first byte, then the new address, then `JMP` (`$4C`).
