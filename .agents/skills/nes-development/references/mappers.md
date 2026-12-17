# Mappers and banking

Sources: https://www.nesdev.org/wiki/Programming_mappers and the NROM, UNROM, MMC1 and MMC3 pages it links to. MMC5 has its own file: `mmc5.md`. For board-by-board details, see https://www.nesdev.org/wiki/Mapper.

## Choosing a board

| Board (iNES mapper) | PRG                                                                        | CHR                          | Why pick it                                                                        |
| ------------------- | -------------------------------------------------------------------------- | ---------------------------- | ---------------------------------------------------------------------------------- |
| **NROM** (0)        | 16 or 32 KB, no banking                                                    | 8 KB ROM                     | First game. Nothing to configure.                                                  |
| **UxROM** (2)       | Up to 256 KB: 16 KB switchable at `$8000` plus last 16 KB fixed at `$C000` | 8 KB RAM                     | Lots of code and level data. CHR RAM lets you upload, compress, or generate tiles. |
| **CNROM** (3)       | 32 KB                                                                      | Banked 8 KB ROM              | Small game with lots of art.                                                       |
| **MMC1** (1)        | Up to 256 KB (512 on SUROM)                                                | Banked 4 or 8 KB, ROM or RAM | Battery saves, switchable mirroring. Used by the starter kit (SKROM).              |
| **MMC3** (4)        | Up to 512 KB in 8 KB banks                                                 | 1 or 2 KB banks              | Scanline IRQ for splits and parallax. Fine-grained CHR.                            |
| **UNROM 512** (30)  | 512 KB                                                                     | 32 KB RAM, 4 banks           | Common for modern homebrew carts (NESmaker). Self-flash saves. No PRG RAM.         |
| **MMC5** (5)        | Up to 1 MB in 8/16/32 KB banks, up to 128 KB PRG RAM                      | 1/2/4/8 KB banks, up to 1 MB | Per-tile palettes and CHR banks, independent 8x16 sprite banks, A12-free scanline IRQ, split screen, multiplier, extra audio. See `mmc5.md`. |

Rule of thumb: start on NROM. Move to UxROM or MMC1 when 32 KB runs out. Use MMC3 when you need raster IRQs. Check what a cartridge maker (for example InfiniteNESLives) sells before committing, if you want physical carts.

CHR ROM or CHR RAM (full comparison, bandwidth and an NROM conversion recipe: `chr-rom-vs-ram.md`):

- **CHR ROM** switches a whole bank instantly, even mid-frame, but you can't edit a single tile.
- **CHR RAM** lets you rewrite any tile, but costs PRG space and vblank bandwidth (about 10 tiles per frame at best).

## NROM

No registers. The iNES header and the linker config are the whole job. NROM-128 (16 KB) mirrors its PRG at `$C000`, so vectors at `$FFFA` still work. See `templates/nrom-asm/nrom.cfg`.

## UxROM (mapper 2)

- `$8000-$BFFF` holds the switchable bank. `$C000-$FFFF` is fixed to the **last** bank.
- To select a bank, write the bank number anywhere in `$8000-$FFFF`.
- **Bus conflicts:** the ROM byte at the address you write must equal the value written. Write through a table in ROM:

```asm
banktable: .byte $00,$01,$02,$03,$04,$05,$06   ; in the fixed bank
bankswitch_y:
    sty current_bank          ; the mapper is write-only: remember the bank in RAM
bankswitch_nosave:
    lda banktable,y
    sta banktable,y           ; value equals the ROM byte, so no conflict
    rts
```

- Never write `current_bank` from NMI. If NMI switches banks, restore at the end with `ldy current_bank` then `jsr bankswitch_nosave`.
- NES 2.0 header for 128 KB UNROM with CHR RAM, from the wiki: `"NES",$1A, 8, 0, $20, $08, $00, $00, $07, $00`. Change `$20` to `$21` for vertical mirroring.

## MMC1 (mapper 1)

Registers are loaded **serially**: five writes to the same address range, one bit each, LSB first. A write with bit 7 set resets the shift register.

| Address       | Register                                                                                                                                                    |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `$8000-$9FFF` | Control: mirroring (bits 0-1: 0 one-screen low, 1 one-screen high, 2 vertical, 3 horizontal), PRG mode (bits 2-3), CHR mode (bit 4: 0 = 8 KB, 1 = two 4 KB) |
| `$A000-$BFFF` | CHR bank 0                                                                                                                                                  |
| `$C000-$DFFF` | CHR bank 1 (4 KB mode only)                                                                                                                                 |
| `$E000-$FFFF` | PRG bank (bit 4 disables PRG RAM on some revisions)                                                                                                         |

```asm
; Control = $0E: vertical mirroring, PRG mode 3 (fixed $C000, switch $8000), 8 KB CHR
; ($0F for horizontal mirroring; set bit 4 too, e.g. $1E or $1F, for 4 KB CHR banks)
mmc1_set_control:     ; value in A
    sta $8000
    lsr a
    sta $8000
    lsr a
    sta $8000
    lsr a
    sta $8000
    lsr a
    sta $8000
    rts

mmc1_set_prg:         ; bank number 0-15 in A
    sta $E000
    lsr a
    sta $E000
    lsr a
    sta $E000
    lsr a
    sta $E000
    lsr a
    sta $E000
    rts
```

**Reset stub in every bank.** Some MMC1 revisions power up without `$C000` fixed. Put this in the last 16 bytes of **every** 16 KB bank, with `reset` located at `$C000-$FFED` in the fixed bank:

```asm
reset_stub:
    sei
    ldx #$FF
    txs
    stx $8000      ; reset the mapper: PRG mode 3, last bank fixed at $C000
    jmp reset
    .addr nmi, reset_stub, irq   ; vectors at $FFFA
```

The starter kit's ld65 config does exactly this with `STUB_00` through `STUB_06` segments at `$BFF0`.

**Interrupts during serial writes:** an NMI that writes MMC1 in the middle of the main thread's five-write sequence corrupts both. Either never touch the mapper from NMI, or set an "interrupted" flag in NMI and have the main thread retry.

## MMC3 (mapper 4)

Init and vectors go in the fixed bank at `$E000-$FFFF`.

| Address       | Even write                                                                          | Odd write                                                       |
| ------------- | ----------------------------------------------------------------------------------- | --------------------------------------------------------------- |
| `$8000-$9FFF` | `$8000` bank select: bits 0-2 choose R0-R7; bit 6 PRG mode; bit 7 CHR A12 inversion | `$8001` bank data for the selected register                     |
| `$A000-$BFFF` | `$A000` mirroring (0 vertical, 1 horizontal)                                        | `$A001` PRG RAM: `$80` enabled, `$C0` read-only, `$40` disabled |
| `$C000-$DFFF` | `$C000` IRQ latch (scanline count)                                                  | `$C001` IRQ reload                                              |
| `$E000-$FFFF` | `$E000` IRQ disable and acknowledge                                                 | `$E001` IRQ enable                                              |

- PRG mode 0: `$8000`=R6, `$A000`=R7, `$C000`=second-to-last bank, `$E000`=last bank (8 KB banks).
- CHR (A12 inversion 0): R0 and R1 are 2 KB banks at `$0000` and `$0800`; R2 to R5 are 1 KB banks at `$1000` to `$1C00`.
- Bank switching is two writes, so an interrupt can land between them. Keep a shadow of the last `$8000` value and rewrite it before returning from NMI or IRQ.

**Scanline IRQ:**

1. In NMI, after the PPU work: `sta $C000` with N, `sta $C001`, `sta $E001`, then `cli`.
2. The IRQ fires at the end of visible scanline N+1 (counting from 0).
3. In the IRQ handler: `sta $E000` (ack), change scroll or CHR, and optionally set the next latch and `$E001` for another split.

The counter is clocked by PPU A12 rising edges, so background tiles must come from `$0000` and sprites from `$1000`, even in 8x16 mode. Hide unused 8x16 sprites at Y >= `$F0`.

**(skill, measured in Mesen for `nes/nes-raycaster`)**

- **When it fires.** Latch N, with `$C001` written in vblank: the counter reloads on the pre-render line. The handler's first instructions then run at about dot 0–20 of line N, so the IRQ arrives at the end of line N−1.
- **Re-arming for the next split.** Write `$C000` and `$C001` early in the handler, before that line's own clock at about dot 260. The counter then reloads on this line, and the next IRQ comes about latch + 1 lines later.
- **CHR bank switch without a torn line.** It must land after the line's last background fetch and before the next line's first: dots 249–324. From the IRQ:
  1. Preselect the register with `$8000`.
  2. Load the bank value.
  3. Wait about 60 cycles.
  4. `sta $8001`.

  Over 1,800 frames that landed at dots 282–299. One write per split is the trick: lay out each group's tiles so the _other_ 2 KB bank isn't used for a few rows either side of the boundary, then write it after the precise one.

- **Spurious clocks.** Moving `v` across `$1000` with `$2006` while rendering is off (palette writes, a `$3F1C` blanking trick) can clock the counter. Turn the IRQ off (`$E000`) once the last split is done, and re-arm it in NMI after the last `$2006` write.
- **8x16 sprites and mid-frame blanking.** Odd tile numbers alone aren't enough if rendering goes off mid-frame while sprites are in range of the next line. The pre-render line then fetches leftover secondary-OAM bytes (Y, attribute, X) as tile numbers. In 8x16 mode an even one reads `$0000`, so A12 rises twice and the counter gets an extra clock. Every split that frame lands a line early: about 1 frame in 10 in the raycaster, from a fist sprite reaching below the view. Fix: 8x8 mode (PPUCTRL bit 5 clear, bit 3 set) from the blanking through vblank, the pre-render line and the HUD, where every sprite fetch is `$1000` whatever the byte. Switch to 8x16 with a `$2000` write in the first split IRQ, above any 8x16 sprite, and back before blanking. HUD sprites are then 8x8: put their picture in the odd tile of a pair.
- **Delay loops in an IRQ must not cross a page.** A taken `bne` into another page costs a cycle more, every pass. In the raycaster, an unrelated edit higher in the file moved the blanking delay loop across a page: 11 passes, ~30 dots late, into the next line. Put the handler in its own page-aligned segment (`align = $100` in the ld65 config) and add `.assert >loop = >*, error, "..."` after each timing loop.
- **Reset with 32 KB PRG.** Only `$C000-$FFFF` is fixed at power-on. A stub there sets R6 = 0 and R7 = 1, so the image is linear, like NROM.

## MMC5 (mapper 5)

Too big for this file: registers, ExRAM, extended attributes, split screen, scanline IRQ, audio and an init sketch are in `mmc5.md`.

## ld65 linker configs

Every banked layout is a `MEMORY` area per bank, all starting at the same CPU address, plus `SEGMENTS` you place code into. Excerpt from the starter kit (MMC1, 8 x 16 KB):

```
MEMORY {
    ZP:      start = $0000, size = $0100, type = rw, define = yes;
    HEADER:  start = $0000, size = $0010, file = %O, fill = yes;
    ROM_00:  start = $8000, size = $4000, file = %O, fill = yes, define = no;
    ...      (ROM_01 to ROM_06 identical)
    PRG:     start = $c000, size = $3c00, file = %O, fill = yes, define = no;
    DMC:     start = $fc00, size = $03f0, file = %O, fill = yes, define = yes;
    PRG_STUB: start = $fff0, size = $0010, file = %O, fill = yes, define = no;
    CHR_00:  start = $0000, size = $1000, file = %O, fill = yes;
    ...
}
SEGMENTS {
    ROM_00:  load = ROM_00, type = ro, define = no;
    STUB_00: load = ROM_00, type = ro, start = $BFF0;
    ...
}
```

Order in `MEMORY` is the order in the output file: header, PRG banks (last bank last), then CHR. "Memory area overflow in `ROM_03`" means that bank is full: move code to another bank. ld65 reference: https://cc65.github.io/doc/ld65.html.
