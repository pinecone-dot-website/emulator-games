# Genesis / Mega Drive hardware

## CPUs and timing

| Part         | NTSC                                  | PAL                         |
| ------------ | ------------------------------------- | --------------------------- |
| 68000        | 7.67 MHz (MCLK / 7)                   | 7.60 MHz                    |
| Z80          | 3.58 MHz (MCLK / 15)                  | 3.55 MHz                    |
| Frame        | 262 lines, 59.92 Hz                   | 313 lines, 49.70 Hz         |
| Visible      | 224 lines (V28)                       | 224, or 240 (V30, PAL only) |
| 68000 cycles | about 127,800 per frame, 488 per line | about 152,900 per frame     |

Master clock: 53.693175 MHz NTSC, 53.203424 MHz PAL. The 68000 has 8 data registers `d0-d7` (32-bit), 8 address registers `a0-a7` (`a7` = stack pointer), a 24-bit address bus, and runs in supervisor mode all the time on this console. It is big-endian.

## 68000 memory map

| Range             | Contents                                                                                                                                                                                    |
| ----------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `$000000-$3FFFFF` | Cartridge ROM (4 MB). Vectors at `$000000`, header at `$000100`, code from `$000200`                                                                                                        |
| `$200000-$20FFFF` | Cartridge SRAM when the cart has it (header says where; often odd bytes only)                                                                                                               |
| `$400000-$7FFFFF` | Expansion (Sega CD)                                                                                                                                                                         |
| `$A00000-$A0FFFF` | Z80 address space, visible only while the 68000 holds the Z80 bus: 8 KB Z80 RAM at `$A00000-$A01FFF`, YM2612 at `$A04000-$A04003`                                                           |
| `$A10001`         | Version register (byte, read)                                                                                                                                                               |
| `$A10003/5/7`     | Data ports: pad 1, pad 2, EXT (bytes)                                                                                                                                                       |
| `$A10009/B/D`     | Control ports (pin directions) for the same three                                                                                                                                           |
| `$A1000F-$A1001F` | Serial mode for the three ports: TxDATA, RxDATA, S-CTRL per port (`$A1000F/11/13`, `$A10015/17/19`, `$A1001B/1D/1F`), 300-4800 baud. Word access works but only the low byte means anything |
| `$A11000`         | Memory mode (byte write, bit 0 of the high byte): 0 = ROM (production carts), 1 = D-RAM dev cartridge. Leave it 0                                                                           |
| `$A11100`         | Z80 bus request (word: write `$0100` to request, `$0000` to release; bit 0 of the read = 0 when granted)                                                                                    |
| `$A11200`         | Z80 reset (word: `$0000` holds reset, `$0100` releases)                                                                                                                                     |
| `$A14000`         | TMSS: write the long `"SEGA"` here                                                                                                                                                          |
| `$C00000`         | VDP data port (word or long)                                                                                                                                                                |
| `$C00004`         | VDP control port (write: commands; read: status)                                                                                                                                            |
| `$C00008`         | H/V counter                                                                                                                                                                                 |
| `$C00011`         | PSG (byte, write only)                                                                                                                                                                      |
| `$FF0000-$FFFFFF` | 64 KB work RAM. It mirrors through `$E00000-$FEFFFF`, but Sega's map marks that range "access prohibited": don't rely on the mirror                                                         |

Use the RAM at the top for the stack (the template sets SSP to `$01000000`, which wraps to `$FFFFFC` on the 24-bit bus) and variables from `$FF0000` up. Short absolute addressing (`move.w d0, ($FFFF8000).w`) reaches `$FF8000-$FFFFFF` with 16-bit addresses: faster and smaller code for hot variables.

Every unused header byte must be a space (`$20`), per Sega's rules.

## Version register `$A10001`

| Bit | Meaning                                                           |
| --- | ----------------------------------------------------------------- |
| 7   | 0 = Japan, 1 = overseas (US/Europe)                               |
| 6   | 0 = NTSC, 1 = PAL                                                 |
| 5   | 0 = expansion attached (Sega CD; the 1989 manual says "FDD unit") |
| 3-0 | Hardware version; non-zero means TMSS present                     |

The original manual says the hardware version is always `$0`; later consoles with TMSS report non-zero, which is why the TMSS check tests these bits.

## Vectors and the ROM header

The first 256 bytes are 64 longword vectors. The ones that matter: `0` initial SSP, `1` initial PC (entry point), `2` bus error, `3` **address error** (odd-address word access), `4` illegal instruction, `5` divide by zero, `28` ($70) level 4 = **H-interrupt**, `30` ($78) level 6 = **V-interrupt**, `26` ($68) level 2 = external interrupt (TH pin, used by light guns; enabled by VDP register 11 bit 3), `32-47` `TRAP #0-15`. Point the error vectors at a handler that halts somewhere a debugger can see (the template's `exception`) or that prints the vector and PC.

Header at `$100` (fixed widths; pad with spaces):

| Offset | Size | Field                                                                                                                                                                                                                |
| ------ | ---- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `$100` | 16   | System: `"SEGA MEGA DRIVE "` or `"SEGA GENESIS    "`. **Must start with `SEGA`** for TMSS                                                                                                                            |
| `$110` | 16   | Copyright and date: `"(C)XXXX 2026.DEC"`, where XXXX is a 4-character company code                                                                                                                                   |
| `$120` | 48   | Domestic (Japanese) title                                                                                                                                                                                            |
| `$150` | 48   | Overseas title                                                                                                                                                                                                       |
| `$180` | 14   | Type, product number, version: `"GM XXXXXXXX-XX"` (`GM` game, `AI` educational)                                                                                                                                      |
| `$18E` | 2    | Checksum: 16-bit sum of all words from `$200` to the ROM end address at `$1A4` (Sega fills unused ROM with `$FF` before summing)                                                                                     |
| `$190` | 16   | I/O support, one letter each: `J` 3-button pad, `6` 6-button (later), `0` Master System pad, `K` keyboard, `R` serial, `P` printer, `T` tablet, `B` trackball, `V` paddle, `F` floppy, `C` CD-ROM, `M` mouse (later) |
| `$1A0` | 8    | ROM start and end address                                                                                                                                                                                            |
| `$1A8` | 8    | RAM start and end (`$FF0000`, `$FFFFFF`)                                                                                                                                                                             |
| `$1B0` | 12   | SRAM: `"RA"`, then `%1x1yz000` (x = 1 battery-backed; yz = `10` even bytes only, `11` odd bytes only, `00` both), then `$20`, then start and end longs. Spaces if none                                               |
| `$1BC` | 12   | Modem                                                                                                                                                                                                                |
| `$1C8` | 40   | Notes                                                                                                                                                                                                                |
| `$1F0` | 16   | Regions: `J`, `U`, `E` (or the newer hex-digit form)                                                                                                                                                                 |

`scripts/fix-checksum.py` computes the checksum and ROM end after the build.

## Boot sequence (what the template does)

1. `move.w #$2700, sr` (interrupts off).
2. TMSS: if `$A10001 & $0F` is non-zero, write `"SEGA"` to `$A14000`.
3. Read the VDP control port once to clear any half-written command.
4. Write all 24 VDP registers.
5. Clear VRAM, CRAM, VSRAM; silence the PSG; optionally hold the Z80 in reset or load a sound driver into it.
6. Set the pad control ports (`$40` → `$A10009`, `$A1000B`).
7. Zero RAM variables, load palettes, tiles and maps.
8. Enable display and VInt (register 1), then `move.w #$2000, sr`.

## Controllers

A 3-button pad is read through a multiplexer selected by the TH pin (bit 6). Set TH as an output once (`$40` → control port), then each read:

| TH written | Bits read (active low)                                                  |
| ---------- | ----------------------------------------------------------------------- |
| 1 (`$40`)  | bit 5 C, 4 B, 3 Right, 2 Left, 1 Down, 0 Up                             |
| 0 (`$00`)  | bit 5 Start, 4 A, 1 Down, 0 Up (bits 3-2 read 0 = "a pad is connected") |

Leave a couple of `nop`s between the TH write and the read; the pad's multiplexer needs a moment. The template's `read_pad` combines both halves into one active-high byte: `U D L R B C A Start` in bits 0-7.

A **6-button pad** counts TH transitions: on the third high-to-low cycle within about 1.5 ms it returns X, Y, Z and Mode in bits 0-3 of the TH-high read, after reporting bits 3-0 all low on the TH-low read just before. Read it once per frame only, or wait at least 1.5 ms between reads, or the counter confuses 3-button reads. SGDK's `JOY_` functions handle 3- and 6-button pads and the mouse.

## Z80 bus

The Z80 runs the sound driver from its own 8 KB RAM. The 68000 must own the bus to touch `$A00000-$A0FFFF`:

```asm
    move.w  #0x0100, 0xA11100      // request the bus
1:  btst    #0, 0xA11100           // bit 0 = 0 when granted
    bne.s   1b
    // ... copy driver to 0xA00000, or write to the YM2612 ...
    move.w  #0x0000, 0xA11100      // release
```

To load a driver: request the bus, hold reset (`$0000` → `$A11200`), copy the driver into `$A00000`, release reset (`$0100` → `$A11200`), release the bus. Sega's own order (Sound Software Manual §II) is slightly different and also fine: request bus, release reset, copy, **assert reset, release bus, release reset**, so the Z80 starts cleanly at `$0000` after the bus is back. **Resetting the Z80 also resets the YM2612**, clearing every FM register. While the 68000 holds the bus the Z80 is stopped and music stutters; keep it short. During 68000 → VDP DMA the Z80 keeps running "as long as it does not attempt access to the 68K memory space" (manual §2.7); see below for what goes wrong when it does. Conversely, a 68000 DMA from ROM to VRAM while the Z80 reads 68000 memory (for samples) can corrupt the Z80's reads; SGDK's driver handles this by being told about DMA.

**Boot gotchas (Genesis Plus GX behaviour, plutiedev):** BUSACK reads "granted" only when the bus is requested *and* reset is released, so polling it while the Z80 is held in reset spins forever. Writes to Z80 RAM while reset is held are ignored: request the bus, release reset, wait for the grant, copy with byte writes, then pulse reset (at least 192 cycles). Program the YM2612 after the final release; the reset clears it.

### The Z80's view (Sound Software Manual §I)

| Z80 address   | Contents                                                                                                         |
| ------------- | ---------------------------------------------------------------------------------------------------------------- |
| `$0000-$1FFF` | 8 KB sound RAM: the driver's code, data and stack. The 68000 sees it at `$A00000` and must use **byte** accesses |
| `$4000-$4003` | YM2612: part I address, data, part II address, data (68000: `$A04000-$A04003`, bytes only)                       |
| `$6000`       | Bank register: write **9 times, one bit each in bit 0**, low bit first: 68000 address bits A15 to A23            |
| `$7F11`       | PSG (68000: `$C00011`). Both CPUs may write it at any time, so coordinate who does                               |
| `$8000-$FFFF` | 32 KB window into 68000 memory at the bank set above (ROM, for samples). The 68000 must never access it          |

The Z80's only interrupt is the VDP's V-interrupt, once a frame (drivers usually run `im 1`, so it lands at `$0038`). The manual's text gives the bank register as `$8000`; its own map and the sound manual say `$6000`, which is right.
