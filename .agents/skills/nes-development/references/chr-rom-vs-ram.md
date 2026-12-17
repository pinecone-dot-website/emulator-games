# CHR ROM vs CHR RAM

Source: NESdev Wiki, [CHR ROM vs. CHR RAM](https://www.nesdev.org/wiki/CHR_ROM_vs._CHR_RAM). Read December 2026. Notes for this skill are marked **(skill)**.

The PPU reads tiles from 8 KB of pattern memory at `$0000-$1FFF`. The cartridge supplies that memory in one of two ways:

- **CHR ROM.** A fixed tile set that is there at power-on. To get more than 8 KB, the mapper bank-switches it.
- **CHR RAM.** Empty at power-on. The CPU fills it through `$2006`/`$2007` from data stored in PRG ROM.

A few boards have both, for example some MMC3 boards. On either type, the PPU only ever sees 8 KB at once.

## Choosing

| You want                                                                                         | Use                                                                                                                                            |
| ------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------- |
| The simplest start; tiles that never change                                                      | CHR ROM. NROM is "hello world" level, about 16 lines shorter than the CHR RAM version                                                          |
| To swap whole tile sets instantly, even mid-frame or mid-scanline                                | CHR ROM with a bank-switching mapper. Switching costs no vblank time                                                                           |
| Tiles generated or edited at runtime: drawing, compositing, variable-width text, vector graphics | CHR RAM                                                                                                                                        |
| Compressed tile data                                                                             | CHR RAM, since CHR ROM can't be compressed                                                                                                     |
| Per-character animation sets larger than a bank, or more than ~250 glyphs (CJK text)             | CHR RAM: copy in only the cels or glyphs needed right now                                                                                      |
| Fine-grained switching on a simple mapper                                                        | CHR RAM: switch in any increment, independent of mapper features                                                                               |
| One address space for all data                                                                   | CHR RAM. Data stored in CHR ROM can't be read while rendering is on, and `$2007` reads are unreliable while DPCM samples play (DMC DMA glitch) |
| Cheapest reproduction hardware, or battery-backed tiles                                          | CHR RAM: one fewer chip to program. NES 2.0 can declare battery-backed CHR RAM, but few mappers or emulators support it                        |

**(skill)** For the demos in `nes/`: the NROM templates use CHR ROM. Move to CHR RAM when tiles need to change at runtime. Move to a CHR-ROM banking mapper (CNROM, MMC1, MMC3) when you need instant per-frame or per-line switches; `nes/nes-driver`'s per-scanline pattern-table flip is the cheap two-bank version of that.

## What each one is good at (examples from the wiki)

**CHR ROM**

- **More than 8 KB in one screen.** Smash TV's title screen switches banks partway down the screen.
- **Status bars.** Super Mario Bros. 3 uses a different bank for the status bar, switched by a raster IRQ or a sprite-0 trigger.
- **Blanking artifacts.** Jurassic Park points the top and bottom 8–16 scanlines at a blank pattern table to hide scroll-seam garbage.
- **Pseudo-texture mapping across more than two banks.** Cosmic Epsilon does this. Plain `$2000` switching only offers `$0000` and `$1000`.
- **Extra data storage.** Super Mario Bros. keeps title map data at the end of CHR ROM and copies it to RAM with rendering off. Mind the DPCM read caveat above.
- **MMC3 donor carts.** Only a handful of MMC3 boards have CHR RAM: TNROM (6 games, all Japan-only), TGROM (3) and TQROM (2, with both ROM and RAM). CHR ROM MMC3 boards are far more common. This matters less now that new MMC3-compatible boards exist.

**CHR RAM**

- **Compositing.** Build tiles from parts: falling-block games (Hatris, Shanghai II, Blockout, 3D Block), Cocoron's characters assembled from body parts, and drawing extra objects into background tiles to beat the 8-sprites-per-line limit.
- **Variable-width text.** Word Munchers, Fraction Munchers, the Action 53 menu, RHDE and Nova the Squirrel. Scripts like Arabic and Vietnamese need it.
- **Compression.** Konami used byte-level RLE (Blades of Steel, US Contra, JP Simon's Quest). Codemasters used pixel-level compression (Bee 52). See [Tile compression](https://www.nesdev.org/wiki/Tile_compression).
- **Drawing and vector graphics.** Videomation, Color a Dinosaur, Dezaemon; Qix, Elite.
- **Large animation and glyph sets.** Final Fantasy, Dizzy and Animal Crossing copy in only what's on screen. Battletoads copies one animation frame per player into CHR RAM each frame, and blanks a status-bar strip to buy time for the copy. `$1000-$1FFF` holds the current and next cel for all 64 sprites. Games with more than about 250 distinct glyphs (Chinese games, JP Faxanadu, JP Bionic Commando) need it.

**Both** can animate tiles: SMB3's ? blocks, coins and conveyors; SMB2's grass and quicksand; parallax by animating tiles in Batman: Return of the Joker, Crisis Force and Metal Storm.

- With CHR ROM, switch a bank per animation frame, or per scroll offset for parallax. This works best with small banks (1–2 KB, as on MMC3).
- With CHR RAM, copy the changed tiles in vblank.

A character-select screen that shows many fighters' sprites needs CHR RAM, or a CHR ROM mapper with 1 KB sprite banks. According to Nintendo Power, Pro Wrestling's needs led to UNROM.

Juxtaposing many arbitrary tiles on CHR ROM is possible but rare: MMC5's ExGrafix, i.e. extended attributes (with limits on vertical scrolling; see `mmc5.md`) and MMC4's limited automatic switching.

## Updating CHR RAM: bandwidth

- **Rendering off** (init, screen transitions): copy as much as you like. 8 KB takes a few frames' worth of CPU time.
- **During gameplay, in vblank:** NTSC vblank carries about **160 bytes per frame** plus the OAM DMA, without starting rendering late. That is **10 tiles**, or **8 tiles plus** one nametable row or column, or a full palette. Queue tile uploads in RAM and flush them in NMI first, as in `frame-and-nmi.md`. No PAL figure is given; PAL vblank is much longer.
- **More per frame:** blank part of the screen (as Battletoads does), or turn rendering on late. Both cost visible screen area.

## Converting an NROM game to CHR RAM

From the wiki. These steps apply to `templates/nrom-asm` as well:

1. Check that PRG ROM has about **8,300 bytes free**: 8 KB of tiles plus the copy routine.
2. Move the tile data out of the CHR segment into PRG (`RODATA`) with `.incbin`.
3. Set the iNES header's CHR size (byte 5) to **0**, which means CHR RAM. In an NES 2.0 header, byte 11 = `$07` declares 8 KB of CHR RAM (64 << 7 = 8,192 bytes).
4. Copy the tiles in your init code after the PPU has warmed up (the second vblank wait) and before turning rendering on.
5. The ROM file is now **32,784 bytes**: 16-byte header plus 32 KB PRG, with no CHR.

Copy routine from the wiki (ca65):

```asm
PPUMASK = $2001
PPUADDR = $2006
PPUDATA = $2007

.segment "CODE"
.proc copy_mytiles_chr
src = 0
  lda #<mytiles_chr  ; load the source address into a pointer in zero page
  sta src
  lda #>mytiles_chr
  sta src+1

  ldy #0       ; starting index into the first page
  sty PPUMASK  ; turn off rendering just in case
  sty PPUADDR  ; load the destination address into the PPU
  sty PPUADDR
  ldx #32      ; number of 256-byte pages to copy
loop:
  lda (src),y  ; copy one byte
  sta PPUDATA
  iny
  bne loop  ; repeat until we finish the page
  inc src+1  ; go to the next page
  dex
  bne loop  ; repeat until we've copied enough pages
  rts
.endproc

.segment "RODATA"
mytiles_chr: .incbin "mytiles.chr"
```

**(skill)** Tested December 2026 on `templates/nrom-asm`: the ROM is 32,784 bytes and renders and moves the same as the CHR ROM version in Mesen. The ld65 changes for the template's `nrom.cfg`:

- Delete the `CHR` memory area and the `CHARS` segment.
- Change the header to `.byte "NES",$1A, 2, 0, $01, $00`.
- The routine above clobbers zero-page `$00-$01`. Either give it a `.res 2` zero-page pointer of its own, or call it before those variables are in use.

**Caveats**

- Original NROM boards take a mask ROM or EPROM in the CHR socket, not a 6264 SRAM, so NROM + CHR RAM is a homebrew configuration. **Some emulators don't emulate it.** Test in Mesen and in OpenEmu-Silicon's FCEU and Nestopia cores.
- For a CHR RAM board that is supported everywhere, use **BNROM (mapper 34)**, which adds 32 KB PRG switching, or **UNROM (mapper 2)**. See [Programming UNROM](https://www.nesdev.org/wiki/Programming_UNROM), [Programming MMC1](https://www.nesdev.org/wiki/Programming_MMC1) and `mappers.md`.

## Worked example: `nes/nes-mower` (skill)

A complete NROM + CHR RAM game that uses every technique above. It's tested in Mesen headless by a bot that clears all its levels and verifies every `$2007` write happens in vblank. Patterns worth copying:

- **One upload queue for everything.** Entries are `[ntiles, addr hi, addr lo, ntiles*16 bytes]`, page-aligned, with a tile cap per frame (8 tiles ≈ 1.2k cycles). NMI copies them with a 16× unrolled `lda qbuf+K,x / sta $2007`, 8 cycles per byte. Allocate the must-have tiles first. Optional uploads (animation cels, text) take whatever room is left and retry next frame if there's none.
- **Generated tiles from a bitmask.** Keep the game state, not the pixels: 2 bytes per tile for 4×4 cells. Rebuild a tile's 16 bytes from a texture and the mask in about 360 cycles. RAM is 2 KB; 224 tiles of pixels would need 3.5 KB.
- **Variable-width text:** render into a RAM buffer of 1bpp rows (8 bytes per tile), then expand to 2bpp while queueing. Writing the same byte to both planes gives color 3.
- **Shared pattern tables:** put the HUD in the sprite table, and switch the background table at a sprite-0 hit on a row whose tile is identical in both tables. The switch can't be seen, and its timing doesn't matter.
- **Precompute what the 6502 shouldn't do,** like percentage thresholds per level. Then "percent done" is a compare, not a division.
- **Bugs that cost the most time:**
  - two routines sharing one scratch byte;
  - a clear loop that missed the last 32 bytes of a 448-byte buffer;
  - waiting for a sprite-0 hit before the first OAM upload.

  The Mesen RAM dumps and write-watchpoints in `debugging.md` found each one in a single run.

## Further reading

- [MMC3 with CHR ROM and CHR RAM](https://www.nesdev.org/wiki/MMC3_with_CHR_ROM_and_CHR_RAM)
- [CHR](https://www.nesdev.org/wiki/CHR)
- [Tile compression](https://www.nesdev.org/wiki/Tile_compression)
- [NES 2.0](https://www.nesdev.org/wiki/NES_2.0) (CHR RAM size and battery fields)
- [INES Mapper 034](https://www.nesdev.org/wiki/INES_Mapper_034)
- [APU DMC](https://www.nesdev.org/wiki/APU_DMC) (why `$2007` reads glitch during DPCM)
