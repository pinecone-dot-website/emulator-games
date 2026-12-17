# NES mirroring

Based on [NESdev, Mirroring](https://www.nesdev.org/wiki/Mirroring) ([revision 24072](https://www.nesdev.org/w/index.php?title=Mirroring&oldid=24072)).

## Which nametable is next?

**Mirroring names the axis that repeats.** For a side-scroller, pick vertical mirroring. Moving right then reveals fresh columns, while moving down a screen repeats the original image with the same orientation.

The PPU sees four 1 KiB slots. Each includes 960 tile indices and 64 attribute bytes. The console supplies two pages of nametable RAM (CIRAM). The cartridge decides what backs each slot. In the table, read the letters across the top row, then across the bottom. Matching letters share storage, including attributes.

```text
       left    right
top    $2000   $2400
bottom $2800   $2C00
```

| Mirroring     | Top / bottom           | Distinct area in tiles | Typical use                            |
| ------------- | ---------------------- | ---------------------- | -------------------------------------- |
| Vertical      | `AB / AB`              | 64×30                  | Scroll left and right                  |
| Horizontal    | `AA / BB`              | 32×60                  | Scroll up and down                     |
| Single-screen | `AA / AA` or `BB / BB` | 32×30 at a time        | Switch pages between HUD and playfield |
| Four-screen   | `AB / CD`              | 64×60                  | Keep a margin for updates on both axes |

**Worked example.** With vertical mirroring, writing a tile to PPU `$2805` changes `$2005` too. To stage that tile on the right-hand screen, write `$2405`. The same rule maps attribute byte `$2BC0` to `$23C0`. All these addresses are on the PPU bus. CPU `$2005` is the scroll register.

## Choosing the hardware setting

| Mirroring  | Fixed iNES byte 6 bit 0 | CIRAM A10 input | Nintendo pad | MMC1 control bits 1–0 | Standard MMC3 `$A000` bit 0 | MMC5 `$5105` |
| ---------- | ----------------------- | --------------- | ------------ | --------------------- | --------------------------- | ------------ |
| Vertical   | 1                       | PPU A10         | H            | 2                     | 0                           | `$44`        |
| Horizontal | 0                       | PPU A11         | V            | 3                     | 1                           | `$50`        |

Nintendo's pads name the **arrangement** of distinct pages. H puts them side by side. The MMC3 bit also has the opposite sense to the iNES bit. For mapper-controlled boards, initialize the mapper explicitly. See [mapper writes](mappers.md) and [MMC5 nametable mapping](mmc5.md#nametables-fill-mode).

- **Single-screen.** Holding CIRAM A10 low selects A, high selects B. MMC1 control values 0 and 1 in the low two bits or AxROM data bit 4 can select the page at runtime.
- **Four-screen.** A board can add 2 KiB to CIRAM, provide all four pages itself, or map ROM for read-only backgrounds. Check board support before using the conventional iNES four-screen flag (byte 6 bit 3). MMC5 can combine two CIRAM pages, ExRAM and a generated fill page. Only the first three store independent tilemaps.
- **Other wiring.** Feeding CIRAM A10 with PPU A11 XOR A10 gives diagonal `AB / BA`. OR gives L-shaped `AB / BB`. Check the actual page map on boards with per-slot selection.

## Scrolling and seams

- **Fixed camera.** Any layout works for one screen. With one scrolling axis, stream new rows or columns into the second page ahead of the camera.
- **Alternating axes.** On a switchable board, change layout at a room boundary. Check which physical page holds the visible room before switching. Changing the mapping moves no bytes.
- **Two axes at once.** On the repeated axis an incoming strip can overwrite the opposite edge while it is still visible. Background clipping via `$2001` bit 1 can hide eight pixels on the left, but a palette change spans 16×16 pixels. Inspect the full frame with overscan disabled, especially for top and bottom seams on PAL.
- **Fixed HUD.** With switchable single-screen mapping, keep the HUD in A and the world in B. Switch page and scroll together at a [sprite 0 hit](frame-and-nmi.md#sprite-0-hit-status-bars-and-splits) or mapper IRQ. The HUD can cover the vertical update seam. Budget for horizontal wrap separately.

**Debugging check.** In a test scene with rendering off, write distinct tile numbers to the four slot bases in ascending order. Inspect the nametables in Mesen. Writing 1, 2, 3, 4 leaves `34 / 34` for vertical mirroring, `22 / 44` for horizontal, `44 / 44` for single-screen and `12 / 34` for four writable pages. If tiles look right but colours bleed across an edge, check the corresponding attribute bytes.

## Other memory aliases

A chip that ignores address bits responds at several addresses. Writes through any alias affect the same RAM or trigger the same register side effects.

| CPU address range | How to resolve it                                                                                                                                 |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------- |
| `$0000-$1FFF`     | RAM offset = `address & $07FF`. For example, `$0A00` aliases the usual OAM buffer at `$0200`.                                                     |
| `$2000-$3FFF`     | PPU register = `$2000 + (address & 7)`. Reading `$200A` has the same side effects as reading `$2002`.                                             |
| `$8000-$FFFF`     | NROM-128 repeats its 16 KiB PRG ROM twice. On banked boards, mapper writes may decode only a few address bits. Check the board's register ranges. |

Bank numbers can alias too. On a 128 KiB UNROM board with three effective PRG bank bits, selecting bank 9 selects bank 1. Avoid assuming simple wraparound for non-power-of-two ROMs.
