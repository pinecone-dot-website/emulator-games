# NES hardware quick reference

Condensed from the NESdev Wiki. Each section names its source page. When an exact behavior matters (edge timing, revision quirks), open the linked page.

## CPU memory map

| Range                       | What                                                       |
| --------------------------- | ---------------------------------------------------------- |
| `$0000-$00FF`               | Zero page: fast addressing, pointers for `(zp),y`          |
| `$0100-$01FF`               | Hardware stack (SP starts at `$FF`)                        |
| `$0200-$02FF`               | Conventionally the OAM shadow buffer for DMA               |
| `$0300-$07FF`               | General RAM (2 KB total, mirrored up to `$1FFF`)           |
| `$2000-$2007`               | PPU registers (mirrored every 8 bytes to `$3FFF`)          |
| `$4000-$4017`               | APU and I/O (`$4014` OAM DMA, `$4016`/`$4017` controllers) |
| `$6000-$7FFF`               | Cartridge PRG RAM or save RAM, if the board has it         |
| `$8000-$FFFF`               | Cartridge PRG ROM                                          |
| `$FFFA` / `$FFFC` / `$FFFE` | NMI / RESET / IRQ vectors (2 bytes each, little-endian)    |

The 2A03 has no decimal mode. `cld` at reset anyway, out of habit.

## PPU memory map (14-bit, separate bus)

Source: https://www.nesdev.org/wiki/PPU_memory_map

| Range                       | What                                                                                        |
| --------------------------- | ------------------------------------------------------------------------------------------- |
| `$0000-$0FFF`               | Pattern table 0 (cartridge CHR ROM or RAM)                                                  |
| `$1000-$1FFF`               | Pattern table 1                                                                             |
| `$2000-$23BF`               | Nametable 0 (32x30 tiles = 960 bytes); `$23C0-$23FF` attribute table 0                      |
| `$2400` / `$2800` / `$2C00` | Nametables 1, 2, 3, each with its attribute table at `+$3C0`                                |
| `$3F00-$3F1F`               | Palette RAM: `$3F00` backdrop, `$3F01-$3F0F` 4 BG palettes, `$3F11-$3F1F` 4 sprite palettes |

The console supplies two 1 KiB CIRAM pages. For fixed two-page boards, the following iNES settings describe how they repeat. See [mirroring](mirroring.md) for mapper control, single-screen and four-screen layouts, and scroll seams.

- **Vertical mirroring** (iNES flags6 bit 0 = 1): `$2000`=`$2800`, `$2400`=`$2C00`. Two screens side by side. Use for horizontal scrolling.
- **Horizontal mirroring** (bit 0 = 0): `$2000`=`$2400`, `$2800`=`$2C00`. Use for vertical scrolling.

Tiles: each 8x8 tile is 16 bytes, two bitplanes of 8 bytes each (plane 0, then plane 1). The pixel value is 0 to 3, and 0 is transparent or backdrop. Tile N of a table is at `table + N*16`.

Palettes: `$3F10`, `$3F14`, `$3F18` and `$3F1C` mirror `$3F00`, `$3F04`, `$3F08` and `$3F0C`. Each palette's color 0 is effectively the shared backdrop. Common color values: `$0F` black, `$30` white, `$00` and `$10` greys. Avoid `$0D`, which can upset some TVs.

## PPU registers

Source: https://www.nesdev.org/wiki/PPU_registers

| Addr    | Name             | Notes                                                                                                                                                                                                                                                                                            |
| ------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `$2000` | PPUCTRL (W)      | `VPHB SINN`. V=NMI enable, H=8x16 sprites, B=BG pattern table (`$1000` if 1), S=8x8 sprite table, I=VRAM increment (0: +1 across, 1: +32 down), NN=base nametable (also bit 8 of the scroll X and Y). Enabling NMI while the vblank flag is set fires an NMI immediately, so read `$2002` first. |
| `$2001` | PPUMASK (W)      | `BGRs bMmG`. b(3)=show BG, s(4)=show sprites, m(1)/M(2)=show BG or sprites in the leftmost 8 px, G=greyscale, BGR=emphasis. `$1E` = everything on. `$00` = rendering off (safe to write VRAM).                                                                                                   |
| `$2002` | PPUSTATUS (R)    | bit 7 vblank (cleared on read), bit 6 sprite 0 hit, bit 5 overflow (buggy). **Reading resets the `$2005`/`$2006` write latch.**                                                                                                                                                                  |
| `$2003` | OAMADDR (W)      | Write 0 before `$4014` DMA.                                                                                                                                                                                                                                                                      |
| `$2004` | OAMDATA          | Avoid. Use DMA.                                                                                                                                                                                                                                                                                  |
| `$2005` | PPUSCROLL (W x2) | X then Y. Y of 240 to 255 reads attribute bytes as tiles: garbage.                                                                                                                                                                                                                               |
| `$2006` | PPUADDR (W x2)   | High byte, then low. Read `$2002` first to reset the latch. Writing it **overwrites the scroll**.                                                                                                                                                                                                |
| `$2007` | PPUDATA (RW)     | Reads are buffered: one dummy read after setting the address (palette reads excepted).                                                                                                                                                                                                           |
| `$4014` | OAMDMA (W)       | Write page number N: copies `$N00-$NFF` to OAM. Stalls the CPU 513 or 514 cycles.                                                                                                                                                                                                                |

Internal registers: `v` (current VRAM address and scroll), `t` (temporary), `x` (fine X), `w` (write toggle shared by `$2005`/`$2006`). For split-screen and mid-frame scroll tricks, see https://www.nesdev.org/wiki/PPU_scrolling.

Rules:

- Write `$2006`/`$2007` only in vblank or with rendering off. Otherwise VRAM corrupts.
- Change PPUMASK in vblank: keep a RAM copy and write it in NMI.
- After palette writes, point `$2006` at `$3F00` and then outside palette RAM to avoid a palette-corruption glitch.

## OAM (sprites)

See [NESdev, PPU OAM](https://www.nesdev.org/wiki/PPU_OAM) ([revision 23161](https://www.nesdev.org/w/index.php?title=PPU_OAM&oldid=23161)).

The PPU's Object Attribute Memory holds 64 sprites. Entry `i` starts at byte `4*i`. Build the same layout in a page-aligned RAM buffer, usually `$0200-$02FF`.

| Offset | What to write                                                                                                                                                                                          |
| ------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| +0     | Top Y minus 1. Stored `$00` starts on line 1. Line 0 and partial clipping above the screen are impossible. Hide unused entries with `$EF-$FF`.                                                         |
| +1     | Tile index. In 8x8 mode, `$2000` bit 3 selects the pattern table. See below for 8x16.                                                                                                                  |
| +2     | `VH P---pp` (bits 7 to 0). Vertical flip, horizontal flip, behind opaque background, three unused bits, sprite palette 0–3 (overall 4–7). On PPUs with readable `$2004`, compare against `attr & $E3`. |
| +3     | Left X. `$F9-$FF` clips at the right edge. Negative X wraps to the right. To mask the leftmost eight pixels for all sprites, clear `$2001` bit 2.                                                      |

**8x16 example.** With `$2000` bit 5 set, bit 3 is ignored. The index's low bit selects `$0000` or `$1000`. Clear that bit to get the top tile and add one for the bottom. Index `$05` uses tiles `$04/$05` at `$1040-$105F`. Vertical flip puts `$05` above `$04` and reverses both tiles' rows. The bounding box stays put.

### Scanline selection and overlap

During each visible line the PPU clears its private 32-byte secondary OAM to `$FF` and selects the first eight entries in Y range for the **next** line. Even a blank tile consumes a slot. For example, four two-sprite-wide characters on the same row can hide a later bullet anywhere on that row.

At each pixel the earliest opaque sprite wins. Its priority bit then decides whether an opaque background covers it. A later sprite cannot jump ahead by clearing bit 5.

[Allocate entries as you draw](https://www.nesdev.org/wiki/Don%27t_hardcode_OAM_addresses). Reserve entry 0 for a [timed split](frame-and-nmi.md#sprite-0-hit-status-bars-and-splits) if needed. Rotate less important objects in the RAM buffer to share dropouts, keeping each object's pieces in order. Fill leftover Y bytes with `$FF`.

### DMA and refresh

In NMI, set `$2003` to zero and write the buffer's high byte to `$4014`. For example, `$02` transfers `$0200-$02FF` through `$2004`. After the register write the CPU stalls for 513 or 514 cycles depending on alignment (one or two idle cycles plus 256 read/write pairs).

OAM is dynamic RAM. Rendering either layer refreshes it each scanline. Most emulators omit decay, so a successful emulator test can miss a hardware problem.

- **NTSC** — Normal vblank (~1.3 ms) is safe. If forced blank lasts longer, defer DMA until just before restoring rendering.
- **PAL 2C07** — Complete DMA in the first 24 scanlines of vblank. Forced refresh occupies lines 265–310. With both layers off, decay is still possible outside that interval.

## Attribute tables

Source: https://www.nesdev.org/wiki/PPU_attribute_tables

64 bytes per nametable. Each byte covers a 32x32 px (4x4 tile) area and holds four 2-bit palette numbers, one per 16x16 quadrant:

```
value = (bottomright << 6) | (bottomleft << 4) | (topright << 2) | topleft
address = $23C0 + (tileY / 4) * 8 + (tileX / 4)      ; nametable 0
```

The bottom row of attribute bytes covers only half height, because 30 tiles is not a multiple of 4.

## Controllers

Source: https://www.nesdev.org/wiki/Controller_reading

Strobe, then shift out 8 bits:

```asm
read_pad1:
    lda #1
    sta $4016        ; latch on
    sta buttons      ; seed: when this 1 reaches carry, 8 bits are done
    lsr a            ; A = 0
    sta $4016        ; latch off, serial mode
@loop:
    lda $4016
    lsr a            ; bit 0 -> carry
    rol buttons
    bcc @loop
    rts
```

Bit order after this loop, MSB to LSB: A, B, Select, Start, Up, Down, Left, Right. That gives A=`$80` and Right=`$01`. **neslib uses the opposite order** (`PAD_A`=`$01`, `PAD_RIGHT`=`$80`), so do not mix the conventions.

The DPCM sample channel can corrupt controller reads (a phantom Right press). If you play DMC samples, read twice and compare, or sync reads to OAM DMA. Edge detection: `pressed = buttons & ~last_buttons`.

## APU basics

Source: https://www.nesdev.org/wiki/APU_basics

| Regs          | Channel                                              |
| ------------- | ---------------------------------------------------- |
| `$4000-$4003` | Pulse 1                                              |
| `$4004-$4007` | Pulse 2                                              |
| `$4008-$400B` | Triangle                                             |
| `$400C-$400F` | Noise                                                |
| `$4010-$4013` | DMC (samples)                                        |
| `$4015`       | Channel enable and status                            |
| `$4017`       | Frame counter (write `$40` to disable the frame IRQ) |

Init: write `$30,$08,$00,$00` to each pulse; `$80,$00,$00,$00` to triangle; `$30,$00,$00,$00` to noise; `$00` to `$4010-$4013`; `$0F` to `$4015`; `$40` to `$4017`.

- Pulse `$4000`: `DD11VVVV`. Duty 00=12.5%, 01=25%, 10=50%, 11=75%. V = volume 0 to 15 (the 11 bits mean constant volume, no length counter).
- Pulse period: `period = 111860.8 / Hz - 1`. The low 8 bits go in `$4002`, the high 3 bits in `$4003`. **Writing `$4003` resets the phase (audible pop)**, so for vibrato change only `$4002`.
- Triangle period: `55930.4 / Hz - 1`. The same period sounds an octave lower than a pulse. Unmute with `$4008 = $C0`, then `$4017 = $C0`.
- Noise: `$400C` = `--11VVVV`, `$400E` = `T---PPPP` (T = tonal or metallic mode).
- Use a lookup table: https://www.nesdev.org/wiki/APU_period_table. For real music use a driver (FamiTone2, FamiStudio's engine, Pently, or GGSound). See https://www.nesdev.org/wiki/Audio_drivers.

## iNES header (16 bytes)

Source: https://www.nesdev.org/wiki/INES

| Byte | Value                                                                                                                            |
| ---- | -------------------------------------------------------------------------------------------------------------------------------- |
| 0-3  | `"NES", $1A`                                                                                                                     |
| 4    | PRG ROM size in 16 KB units                                                                                                      |
| 5    | CHR ROM size in 8 KB units (0 = board has CHR RAM)                                                                               |
| 6    | bit 0 mirroring (0 horizontal, 1 vertical), bit 1 battery save RAM, bit 2 trainer, bit 3 four-screen, bits 4-7 mapper low nibble |
| 7    | bits 2-3 = `%10` means NES 2.0; bits 4-7 mapper high nibble                                                                      |
| 8-15 | Zero for plain iNES (byte 8 = PRG RAM size in 8 KB units, rarely honored)                                                        |

File layout: header, then PRG (16 KB x N), then CHR (8 KB x M). Common headers:

```asm
.byte "NES", $1A, 2, 1, $01, $00   ; NROM-256: 32K PRG, 8K CHR, vertical mirroring, mapper 0
.byte "NES", $1A, 8, 0, $21, $00   ; UNROM: 128K PRG, CHR RAM, vertical mirroring, mapper 2
.byte "NES", $1A, 8, 16, $12, $00  ; MMC1 SKROM-like: 128K PRG, 128K CHR, battery, mapper 1
```

Byte 6: high nibble = mapper low nibble, low nibble = flags. Mapper 1 with battery and horizontal mirroring is `$12`; mapper 2 with vertical mirroring is `$21`.

## Timing numbers

|                            | NTSC              | PAL               |
| -------------------------- | ----------------- | ----------------- |
| CPU clock                  | 1.789773 MHz      | 1.662607 MHz      |
| Frame rate                 | 60.1 Hz           | 50.0 Hz           |
| CPU cycles per frame       | ~29,780           | ~33,247           |
| CPU cycles per scanline    | ~113.7            | ~106.6            |
| Vblank length (CPU cycles) | ~2,273 (20 lines) | ~7,459 (70 lines) |

Design for NTSC vblank. Code that fits NTSC works on PAL, but game speed differs unless you compensate (neslib's `ppu_system()` reports which).

## Genre-shaping limits

Source: https://www.nesdev.org/wiki/Limitations

- 8 sprites per line: two side-by-side 32 px-wide characters already fill a line, so fighting games draw one fighter as background.
- 64 sprites total, so bullet-hell games flicker.
- 16x16 attribute cells limit puzzle grids to roughly 6x12 colored cells.
- 8 KB PRG RAM is the practical ceiling for big simulation state.
