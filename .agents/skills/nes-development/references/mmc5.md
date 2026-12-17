# MMC5 (mapper 5, ExROM)

Source: https://www.nesdev.org/wiki/MMC5 and https://www.nesdev.org/wiki/MMC5_audio, read from the wiki source (December 2026). Board wiring: https://www.nesdev.org/wiki/ExROM. Pins: https://www.nesdev.org/wiki/MMC5_pinout. Notes marked **(skill)** are this skill's, not the wiki's.

The MMC5 is the most elaborate mapper ASIC Nintendo made. Pick it for what no other licensed mapper does:

- **Per-tile palette and per-tile 4 KB CHR bank** (extended attributes): 16,384 background tiles addressable at once, and attribute clash is gone.
- **Independent 8x16 sprite banks**: sprites and background use separate CHR banks, a 12 KB CHR window.
- **Scanline IRQ** that doesn't depend on PPU A12, so no MMC3 rules about which pattern table holds what.
- **1 KB on-chip ExRAM** (extra nametable, extended attributes, split-screen nametable, or plain RAM), a **fill-mode nametable**, a **vertical split screen**, an **8x8→16 multiplier**, up to **128 KB PRG RAM**, and **two pulse channels plus 8-bit PCM**.

Commercial games: Castlevania III, Just Breed, Uncharted Waters, Romance of the Three Kingdoms II, Laser Invasion, Metal Slader Glory, Uchuu Keibitai SDF, Bandit Kings of Ancient China, Shin 4 Nin Uchi Mahjong. 15 in NESCartDB. No bus conflicts.

**(skill) Cost of choosing it:** the chip is a Nintendo ASIC, so check what a cart maker can actually build before committing to MMC5 for a physical release. Emulator support is uneven too (see Testing below). For raster splits alone, MMC3 is the well-trodden path (`mappers.md`).

## Register map

All registers are write-only unless noted. "Reset detection" means the MMC5 resets that register when M2 stops for ≥ 11.2 µs or AVcc is lost. That happens on a console reset, and the PRG-RAM /CE follows it, which protects battery saves at power-off.

| Address                      | Purpose                                                |
| ---------------------------- | ------------------------------------------------------ |
| `$5000-$5015`                | Audio (below)                                          |
| `$5100`                      | PRG mode                                               |
| `$5101`                      | CHR mode                                               |
| `$5102`/`$5103`              | PRG-RAM write protect                                  |
| `$5104`                      | ExRAM mode                                             |
| `$5105`                      | Nametable mapping                                      |
| `$5106`/`$5107`              | Fill-mode tile / colour                                |
| `$5113-$5117`                | PRG banks                                              |
| `$5120-$512B`                | CHR banks                                              |
| `$5130`                      | Upper CHR bank bits                                    |
| `$5200-$5202`                | Vertical split: mode, scroll, CHR bank                 |
| `$5203`                      | Scanline IRQ compare                                   |
| `$5204`                      | Scanline IRQ enable (W) / status (R)                   |
| `$5205`/`$5206`              | Multiplier: operands (W), 16-bit product (R, low/high) |
| `$5C00-$5FFF`                | ExRAM, access depends on `$5104`                       |
| `$5207-$520A`, `$5800-$5BFF` | MMC5A only: CL3/SL3 pins, CPU-cycle timer (below)      |

The MMC5 also **snoops PPU writes** at their fully decoded addresses only, not mirrors:

- **`$2000` bit 5** (sprite size): 8x16 independent sprite banks need this bit set **and** at least one of `$2001` bits 3/4.
- **`$2001` bits 3-4** (show BG / show sprites): when both are clear, the MMC5 turns off every substitution it makes on the PPU bus: 8x16 sprite banks, extended attributes, and the vertical split. Clear→set resets the scanline counter.
- **A `$2002` read with bit 7 set** (vblank) and **any `$4014` write** reset the scanline counter.
- **`$2005`**: the MMC5 latches the low 3 bits of the second write. How it uses them isn't known.

Consequence: writing a PPU register through a mirror (e.g. `$2009`) desyncs the MMC5 from the PPU. Don't, unless that's the point.

## PRG banking

`$5100` bits 1-0 select the mode. Reset value: **3**.

| Mode | `$6000-$7FFF` | `$8000-$9FFF`         | `$A000-$BFFF`   | `$C000-$DFFF`        | `$E000-$FFFF`    |
| ---- | ------------- | --------------------- | --------------- | -------------------- | ---------------- |
| 0    | RAM `$5113`   | ROM 32 KB `$5117`     | ←               | ←                    | ←                |
| 1    | RAM `$5113`   | ROM/RAM 16 KB `$5115` | ←               | ROM 16 KB `$5117`    | ←                |
| 2    | RAM `$5113`   | ROM/RAM 16 KB `$5115` | ←               | ROM/RAM 8 KB `$5116` | ROM 8 KB `$5117` |
| 3    | RAM `$5113`   | ROM/RAM `$5114`       | ROM/RAM `$5115` | ROM/RAM `$5116`      | ROM `$5117`      |

Castlevania III uses mode 2 (VRC6-like). Every other game uses mode 3. The Koei games never write `$5100` and rely on the power-on mode 3.

Bank register format (`$5113-$5117`):

```
7  bit  0
RAAA AaAA
|||| ||||
|||| |||+- PRG A13
|||| ||+-- PRG A14
|||| |+--- PRG A15 (for RAM: also chip select, /CE 0 vs 1)
|||| +---- PRG A16
|||+------ PRG ROM A17
||+------- PRG ROM A18
|+-------- PRG ROM A19
+--------- 0 = RAM, 1 = ROM ($5114-$5116 only)
```

- **8 KB windows:** bits 6-0 = PRG A19-A13. 1 MB of PRG ROM max.
- **16 KB windows:** bits 6-1 = A19-A14. **Bit 0 is ignored**, and CPU A13 drives A13. So in mode 2, `$5115 = $90` equals mode 3's `$5114 = $90, $5115 = $91`. **Unlike MMC5 CHR banks, PRG bank numbers are always in 8 KB units.**
- **32 KB window (mode 0):** bits 6-2 = A19-A15; bits 1-0 ignored.
- **`$5113` is always RAM** (bits 7-4 ignored). **`$5117` is always ROM**, so the vectors at `$FFFA-$FFFF` can never be in RAM. `$5117` resets to `$FF`, the last bank. Put reset code and vectors in the last 8 KB, as every commercial game does.
- In mode 0, `$5113`'s RAM bank is mirrored to fill the larger areas.

**PRG-RAM write enable:** writes go through only when `$5102` = `%10` **and** `$5103` = `%01`:

```
lda #$02
sta $5102
lda #$01
sta $5103
```

Both reset to the protected state.

**PRG-RAM sizes on real boards.** `bank & 7`: bits 0-1 pick an 8 KB page in a chip, bit 2 picks the chip.

| Board    | PRG RAM        | Banks 0-3          | Banks 4-7                   |
| -------- | -------------- | ------------------ | --------------------------- |
| ELROM    | none           | open bus           | open bus                    |
| EKROM    | 8 KB           | chip 0 (same 8 KB) | open bus                    |
| ETROM    | 16 KB (2 × 8)  | chip 0             | chip 1 (not battery-backed) |
| EWROM    | 32 KB          | chip 0, pages 0-3  | open bus                    |
| superset | 64 KB (2 × 32) | chip 0, pages 0-3  | chip 1, pages 0-3           |

The wiki says no game writes through one bank number and reads back through another, so emulators treat 64 KB as a safe superset. The 2018 pinout work showed bits 2 and 3 also drive RAM address pins, so 128 KB in one chip is possible. Use NES 2.0 headers to declare the PRG-RAM size; iNES 1.0 can't say it reliably.

Compatibility notes from games: Bandit Kings of Ancient China writes PRG RAM mapped at `$8000+`. Uncharted Waters writes RAM at one CPU address and reads it back at another (real bank switching).

## CHR banking

`$5101` bits 1-0: **0** = 8 KB, **1** = 4 KB, **2** = 2 KB, **3** = 1 KB pages. Metal Slader Glory uses 4 KB. Every other game uses 1 KB.

| Register | 1 KB              | 2 KB                          | 4 KB                          | 8 KB          |
| -------- | ----------------- | ----------------------------- | ----------------------------- | ------------- |
| `$5120`  | `$0000`           | —                             | —                             | —             |
| `$5121`  | `$0400`           | `$0000-$07FF`                 | —                             | —             |
| `$5122`  | `$0800`           | —                             | —                             | —             |
| `$5123`  | `$0C00`           | `$0800-$0FFF`                 | `$0000-$0FFF`                 | —             |
| `$5124`  | `$1000`           | —                             | —                             | —             |
| `$5125`  | `$1400`           | `$1000-$17FF`                 | —                             | —             |
| `$5126`  | `$1800`           | —                             | —                             | —             |
| `$5127`  | `$1C00`           | `$1800-$1FFF`                 | `$1000-$1FFF`                 | `$0000-$1FFF` |
| `$5128`  | `$0000` + `$1000` | —                             | —                             | —             |
| `$5129`  | `$0400` + `$1400` | `$0000` + `$1000` (2 KB each) | —                             | —             |
| `$512A`  | `$0800` + `$1800` | —                             | —                             | —             |
| `$512B`  | `$0C00` + `$1C00` | `$0800` + `$1800` (2 KB each) | `$0000` + `$1000` (4 KB each) | `$0000-$1FFF` |

- **Caution: CHR bank numbers are in units of the current page size**, unlike MMC1 and unlike MMC5 PRG banks. In 4 KB mode, `$5127 = 3` means the fourth 4 KB bank. Low bits are not ignored.
- **8x8 sprites:** only `$5120-$5127` are used. `$5128-$512B` are ignored.
- **8x16 sprites** (`$2000` bit 5 set, rendering on): `$5120-$5127` serve **sprite** fetches and `$5128-$512B` serve **background** fetches. That's a 12 KB window, with up to eight 1 KB sprite banks at once (256 unique 8x16 tiles), independent of the background. **`$2007` uses whichever set was written last.** Write the set you mean last before reading CHR through `$2007`.
- **`$5130`** (bits 1-0) supplies CHR bank bits 9-8 in 1 KB mode and bit 9 in 2 KB mode. It is **latched into a register when you write `$512x`**: write `$5130` first, then the bank. Changing `$5130` later doesn't change stored banks. Only needed for CHR beyond 256 KB (1 KB pages) or 512 KB (2 KB pages); no commercial game relied on it.
- The `$512x` registers are internally 10 bits and keep their contents across CHR mode changes, so stale bits can appear after a mode switch. Rewrite the banks after changing `$5101`.

## ExRAM (`$5104`, `$5C00-$5FFF`)

`$5104` bits 1-0 (reset **%11**):

| Mode | Use                 | CPU `$5C00-$5FFF`                                          | As nametable via `$5105` |
| ---- | ------------------- | ---------------------------------------------------------- | ------------------------ |
| %00  | Extra nametable     | **write only, and only while rendering**; reads = open bus | yes                      |
| %01  | Extended attributes | same as %00                                                | technically, not useful  |
| %10  | General RAM         | read/write any time                                        | reads as all `$00`       |
| %11  | Read-only RAM       | read only                                                  | reads as all `$00`       |

**The trap:** in %00/%01, CPU writes during vblank **may be ignored or corrupt memory**. To fill ExRAM during vblank or with rendering off, switch to **%10**, write, then switch back. **(skill, measured in Mesen by `nes/mmc5-test`)** A mode-%00 write with rendering off doesn't just get dropped: the byte reads back as `$00` afterwards, so it wipes what was there. With ExRAM mapped as a nametable, `$2006`/`$2007` also reach it while rendering is off (NT at `$2C00` → ExRAM `$5C00`).

### Extended attributes (`$5104` = %01)

Each ExRAM byte applies to the tile at the same offset in the nametable (all nametables share the one 1 KB):

```
7  bit  0
AACC CCCC
||++-++++- 4 KB CHR bank for this tile (CHR A17-A12)
++-------- palette for this tile
```

- **Per-tile palette.** The attribute table is ignored, so there's no 16×16 clash.
- **Per-tile 4 KB bank.** Effectively a 14-bit tile number: the nametable byte gives the low 8 bits and ExRAM the high 6. `$5130` bits 1-0 are applied **live** as CHR A19-A18 for every extended-attribute tile, picking which 256 KB.
- `$5101` and `$5120-$512B` are ignored for background fetches in this mode. Sprites still bank normally.
- Turned off automatically when `$2001` hides both layers (see snooping above). Just Breed, Yakuman Tengoku and the Koei games use it constantly.
- **(skill)** For the look-and-feel consequences (what an NES image looks like without attribute clash), compare with `look-and-sound.md`. Extended attributes remove the machine's signature constraint, so use them on purpose.

## Nametables, fill mode

`$5105`, two bits per nametable: bits 1-0 = `$2000`, 3-2 = `$2400`, 5-4 = `$2800`, 7-6 = `$2C00`. Values: **0** CIRAM page 0, **1** CIRAM page 1, **2** ExRAM, **3** fill mode.

| Layout                | `$5105` |
| --------------------- | ------- |
| Vertical mirroring    | `$44`   |
| Horizontal mirroring  | `$50`   |
| Single-screen CIRAM 0 | `$00`   |
| Single-screen CIRAM 1 | `$55`   |
| Single-screen ExRAM   | `$AA`   |
| Single-screen fill    | `$FF`   |
| Diagonal              | `$14`   |

[NESdev's register table](https://www.nesdev.org/wiki/MMC5#Nametable_mapping_.28.245105.29) names the arrangement. In PPU address order, `$44` selects pages 0, 1, 0, 1 (horizontal arrangement, vertical [mirroring](mirroring.md)). `$50` selects 0, 0, 1, 1 (vertical arrangement, horizontal mirroring).

**Fill mode:** a nametable mapped to 3 returns `$5106` as every tile and `$5107` bits 1-0 as every palette (unless `$5104` = %01, where extended attributes apply instead). CHR banking still applies to the fill tile. It's an instant solid screen for transitions, with no VRAM writes.

## Vertical split (`$5200-$5202`)

A fixed-width column of the screen, on the left or right, rendered from **ExRAM as its nametable**, with its own vertical scroll and its own 4 KB CHR bank. Uchuu Keibitai SDF uses it for ship stats in the intro.

```
$5200: ESxW WWWW
       E = enable, S = side (0 left, 1 right), W = threshold in tiles (0-31)
$5201: vertical scroll of the split region (0-239; 240-255 show attribute bytes as tiles)
$5202: 4 KB CHR bank for split-region background (CHR A19-A12; ignores $5101 and $5130)
```

- Needs `$5104` = %00 or %01. %10/%11 disable it. With %01, the **non-split** side gets extended attributes and the split side doesn't. Both can share ExRAM if the normal side is scrolled to a nametable edge.
- The threshold counts **tile fetches**, not addresses, so the split sits at a fixed screen column. Left: tiles 0..W-1 are split. Right: tiles W.. are split. Fine X scroll shifts it by up to 7 px.
- **No horizontal scroll inside the split.** Coarse X still works on the other side.
- **Fine Y caveat:** Nintendo's boards are wired "CL mode". There, `$5201`'s low 3 bits must equal the PPU's fine Y scroll, or split tiles "roll" within themselves. "SL mode" boards allow any value, but no game used one.

## Scanline IRQ (`$5203`, `$5204`)

```
$5203 (W): target scanline. $00 never matches (but a flag already pending can still fire).
$5204 (W): bit 7 = IRQ enable
$5204 (R): bit 7 = IRQ pending, bit 6 = "in frame" (rendering visible lines), bit 0 = abnormal-M2 latch
           Reading acknowledges the IRQ (clears pending). It does NOT reset the counter.
```

**How it counts.** The MMC5 watches PPU reads for **three consecutive reads of the same `$2xxx` address**. That's the two dummy nametable fetches at the end of a line plus the first fetch of the next. The next read (the attribute fetch, **PPU dot 4**) marks a new scanline. On the first one of a frame it sets "in frame" and zeroes the counter. After that it increments and compares with `$5203`, setting pending on a match whether or not IRQs are enabled. `/IRQ` is asserted only if enabled **and** pending.

- **Fires at dot 4** of the line, much earlier than MMC3 (around dot 260). For a split from scanline N's top edge, the handler starts near the left of line N, so plan mid-line writes for that.
- **(skill, measured in Mesen by `nes/mmc5-test`)** With `$5203` = N the IRQ lands on scanline N (184 and 208 tested, two per frame). The CPU enters the handler at dots 27-34: dot 4 + finishing the current instruction + the 7-cycle interrupt sequence. A short handler's first PPU write lands around dot 125-130, mid-line, so the line it's on is split partway across: a `$5105` switch shows fully from line N+1. `$5204` reads `$C0` in the handler and `$00` in NMI.
- **Doesn't care about PPU A12**, so any pattern-table layout and 8x16 sprites are fine, unlike MMC3.
- **Multiple splits per frame:** in the handler, read `$5204` (ack) and write a larger `$5203`. The counter keeps running.
- Counter reset and in-frame clear (and auto-ack): the NMI vector fetch (any CPU read of `$FFFA`/`$FFFB`), the 241st detected line, `$2001` going from both-hidden to shown, and (untested) `$4014` writes. In-frame also clears when the PPU stops reading for 3 CPU cycles (post-render line, or rendering turned off).
- **To fully suppress it:** write `$5204` = 0. Setting `$5203` = 0 alone isn't enough if pending is already set. Enabling while pending asserts `/IRQ` immediately.
- **Polling without IRQs:** `$5204` bit 6 tells you whether the PPU is drawing visible lines.

The wiki's pseudo-code and state diagram are the reference for edge cases: https://www.nesdev.org/wiki/MMC5#Scanline_Detection_and_Scanline_IRQ

## Multiplier (`$5205`/`$5206`)

Write the two unsigned 8-bit operands to `$5205` and `$5206`, then read the 16-bit product back from the same addresses (`$5205` low, `$5206` high). The result is ready immediately; all 65,536 cases were verified on an MMC5A. **(skill)** That's two stores and two loads (about 16 cycles) instead of a shift-and-add routine that runs 100+ cycles. Useful for the projection math in the raycaster-style projects in `nes/`.

## Audio (`$5000-$5015`)

Expansion audio comes out through the cartridge audio pin. **On a stock NES (not Famicom) it isn't heard** without a console mod; emulators play it either way.

- **Pulse 1 `$5000-$5003`, pulse 2 `$5004-$5007`:** same as the APU pulses (`$4000-$4003`) except:
  - **no sweep** (`$5001`/`$5005` unused);
  - periods below 8 **don't silence** the channel; they play ultrasonic;
  - envelope and length counter run at a fixed ~240 Hz with no `$4017` frame sequencer, and the length counter runs **twice as fast** as the APU's.
- **`$5015`:** like `$4015`, but only bits 0-1 (the two pulses).
- **PCM `$5011`:** 8-bit raw DAC (all 8 bits, unlike `$4011`'s 7). **Writing `$00` doesn't change the output**; it sets the PCM IRQ flag instead, so `$00` works as an end-of-sample marker.
- **`$5010`:** write bit 7 = PCM IRQ enable, bit 0 = mode (0 = write mode: you store to `$5011`; 1 = read mode: **any CPU read of `$8000-$BFFF` feeds the DAC**). Read: bit 7 = PCM IRQ (reading acks it), bit 0 = chip revision (0 MMC5, 1 MMC5A).
- Read mode saves the store: an unrolled run of `lda sample,x` from `$8000-$BFFF` plays samples at 4 cycles each, ending with a `$00`. Playback rate is the problem. Unrolled, both modes run far faster than CD rate, so a timed loop or IRQ-driven tick is more practical.
- **Mixing:** the pulses match the APU pulses in volume. **All MMC5 channels are inverted in polarity** relative to the APU. PCM matches `$4011` volume for the same input and can go twice as loud using the extra bit. Only Shin 4 Nin Uchi Mahjong used the PCM channel.

## MMC5A extras

No released game depends on these (Just Breed writes `$5800`, probably as a debug strobe), so emulator support is poor. Don't build on them.

- **`$5209`/`$520A`, CPU-cycle timer with its own IRQ:** write the MSB to `$520A`, then the LSB to `$5209`. That starts the timer (if non-zero), and it counts down once per CPU cycle. At 1→0 it raises an IRQ and stops. Reading `$5209` returns bit 7 = IRQ flag and acknowledges it (`$00` while running). It's independent of `$5204`.
- **`$5207`/`$5208`, `$5800-$5BFF`:** I/O on the CL3/SL3 pins. Boards may ground those pins, and driving them high may damage the chip. Leave them alone.

## Init sketch

Register values below come from the wiki. **(skill)** This is the init `nes/mmc5-test` runs, and that ROM's self-tests pass in Mesen and jsnes (see its README). It's a working starting point; `nes/mmc5-test/main.s` and `mmc5.cfg` are a complete mapper-5 project to copy.

```
; in the last 8 KB ($E000-$FFFF): $5117 is $FF at power-on
reset:
    sei
    cld
    ldx #$FF
    txs
    lda #3
    sta $5100        ; PRG mode 3: four 8 KB banks (the default; write it anyway)
    sta $5101        ; CHR mode 3: 1 KB pages
    lda #$02
    sta $5102        ; PRG-RAM write enable, part 1
    lda #$01
    sta $5103        ; part 2
    lda #$02
    sta $5104        ; ExRAM as plain RAM while you fill it
    lda #$44
    sta $5105        ; vertical mirroring (two pages side by side)
    lda #$00
    sta $5204        ; scanline IRQ off
    sta $5130        ; before any $512x write
    lda #$80
    sta $5114        ; $8000: ROM bank 0  (bit 7 = ROM)
    lda #$81
    sta $5115        ; $A000: ROM bank 1
    lda #$82
    sta $5116        ; $C000: ROM bank 2
    lda #$00
    sta $5113        ; $6000: RAM bank 0
    ; CHR: write $5120-$5127 (and $5128-$512B if using 8x16 sprites)
    ; then the usual two-vblank wait from frame-and-nmi.md
```

iNES header: mapper 5 = byte 6 high nibble `$5`, byte 7 high nibble `$0`. Set the battery bit (byte 6 bit 1) for saves, and use NES 2.0 to state the PRG-RAM size.

## Testing

- **Mesen:** use this. It has a full MMC5 implementation, and the headless scripts (`mesen-shots.py`, the timing technique in `debugging.md`) apply unchanged. `nes/mmc5-test/tools/check.py` is a worked example: it logs IRQ entry with `emu.eventType.irq` and register writes with memory callbacks.
- **(skill) jsnes (`headless-run.mjs`):** jsnes 3.1.0 (installed in `~/.cache/nes-headless`) has a mapper 5 with ExRAM modes, fill mode, the split, the multiplier and the scanline IRQ. `nes/mmc5-test` passes all its self-tests there, with the same IRQ count and `$5204` values as Mesen. But its source clocks the IRQ at **dot 339**, not dot 4, and its `$5010` read returns 0 (no PCM IRQ). Fine for "does it boot and bank correctly". Check any IRQ timing in Mesen. (Unrelated to MMC5: jsnes draws PPUMASK red emphasis as blue.)
- OpenEmu-Silicon's FCEU and Nestopia cores both include MMC5 code (`~/Documents/dev/OpenEmu-Silicon`). How accurate their split, extended attributes and IRQ timing are hasn't been checked here: play-test only.
