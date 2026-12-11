# Apple II hardware

## Models

| Model         | Year | CPU               | RAM                        | What it adds                                                                               |
| ------------- | ---- | ----------------- | -------------------------- | ------------------------------------------------------------------------------------------ |
| Apple II      | 1977 | 6502, 1.02 MHz    | 4-48K                      | Integer BASIC ROM, text, lo-res, hi-res, speaker, paddles                                  |
| II+ (II plus) | 1979 | 6502              | 48K (+16K LC)              | Applesoft BASIC ROM, autostart ROM. Upper case only, no up/down arrow keys                 |
| IIe           | 1983 | 6502              | 64K, 128K with 80-col card | Lowercase, up/down arrows, open- and solid-apple keys, aux RAM, 80 columns, `$C019` VBL    |
| Enhanced IIe  | 1985 | **65C02**         | 64K/128K                   | MouseText, fixed firmware; double hi-res needs 128K and rev B board                        |
| IIc           | 1984 | 65C02             | 128K                       | Like an enhanced IIe, built-in drive, mouse port, VBL interrupt through the mouse firmware |
| IIc Plus      | 1988 | 65C02, 4 MHz      | 128K                       | Accelerator, 3.5" drive                                                                    |
| IIgs          | 1986 | 65C816, 1/2.8 MHz | 256K-8M                    | Runs II software in emulation mode; its own super hi-res, Ensoniq sound. Out of scope here |

Timing (NTSC): 1,020,484 Hz average CPU clock. One scan line is 65 CPU cycles, a frame is 262 lines = **17,030 cycles**, about 59.9 frames a second. The visible picture is lines 0-191 (12,480 cycles); lines 192-261 are vertical blank (4,550 cycles). PAL machines run 312 lines, 20,280 cycles.

## Memory map (48K/64K machine)

| Range         | Contents                                                                                                |
| ------------- | ------------------------------------------------------------------------------------------------------- |
| `$0000-$00FF` | Zero page. Shared with the monitor, BASIC and DOS (see below)                                           |
| `$0100-$01FF` | 6502 stack                                                                                              |
| `$0200-$02FF` | Keyboard input buffer for `GETLN`                                                                       |
| `$0300-$03CF` | Free (small routines, the classic `CALL 768`)                                                           |
| `$03D0-$03FF` | DOS and ProDOS vectors: `$03D0` DOS warm start, `$03F0-$03FF` BRK, reset and IRQ vectors                |
| `$0400-$07FF` | Text / lo-res page 1. Contains "screen holes" used by firmware for slot data: don't use them as storage |
| `$0800-$0BFF` | Text / lo-res page 2. Also where BASIC programs start (`$0801`) and binaries usually load (`$0803`)     |
| `$0C00-$1FFF` | Free                                                                                                    |
| `$2000-$3FFF` | Hi-res page 1                                                                                           |
| `$4000-$5FFF` | Hi-res page 2                                                                                           |
| `$6000-$95FF` | Free under DOS 3.3 and ProDOS BASIC.SYSTEM (`HIMEM` is `$9600` with both)                               |
| `$9600-$BFFF` | DOS 3.3 (or BASIC.SYSTEM plus buffers). ProDOS itself lives in the language card                        |
| `$C000-$C0FF` | Soft switches and I/O (table below). Slot n's I/O is `$C080 + n*16`                                     |
| `$C100-$C7FF` | Slot ROMs, 256 bytes per slot (`$Cn00`). Slot 6 is usually the Disk II, slot 4 often a Mockingboard     |
| `$C800-$CFFF` | Shared expansion ROM space                                                                              |
| `$D000-$FFFF` | ROM: Applesoft (`$D000-$F7FF`) and the monitor (`$F800-$FFFF`). Or 16K of language card RAM over it     |

Zero page locations that are free with Applesoft, the monitor and DOS 3.3 or ProDOS all present: `$06-$09`, `$19-$1E`, `$CE-$CF`, `$EB-$EF`, `$FA-$FF`. A program that never returns and never calls the ROM may use all of zero page. One that calls monitor routines must leave `$20-$4F` alone (the text window, cursor, I/O hooks `CSW` `$36` and `KSW` `$38`).

Useful monitor entry points (II+ and later; all clobber registers and some zero page): `COUT $FDED` print the character in A (high bit set for normal text), `HOME $FC58` clear the text window, `RDKEY $FD0C` wait for a key, `WAIT $FCA8` delay ≈ (26 + 27A + 5A²)/2 cycles, `BELL $FBDD`, `PRBYTE $FDDA` print A as hex. Applesoft's `HGR $F3E2` and `HCLR $F3F2` are tied to BASIC's state; draw yourself instead.

## Soft switches

Reading or writing toggles these; the value is ignored. Use `BIT addr` (or `LDA`) so no register is changed. A few IIe switches (`$C000-$C00F`) respond to **writes only**; reading those addresses reads the keyboard.

| Address         | Name            | Effect                                                                                                                    |
| --------------- | --------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `$C000` read    | KBD             | Bit 7 = a key is waiting; bits 0-6 = its ASCII code                                                                       |
| `$C010`         | KBDSTRB         | Clears the waiting flag. On IIe+ a read returns bit 7 = some key is still held down                                       |
| `$C020`         | TAPEOUT         | Cassette output toggle                                                                                                    |
| `$C030`         | SPKR            | Toggles the speaker cone                                                                                                  |
| `$C050`/`$C051` | TXTCLR/TXTSET   | Graphics / text                                                                                                           |
| `$C052`/`$C053` | MIXCLR/MIXSET   | Full-screen graphics / graphics with 4 lines of text at the bottom                                                        |
| `$C054`/`$C055` | LOWSCR/HISCR    | Display page 1 / page 2 (with 80STORE on, selects main/aux memory instead)                                                |
| `$C056`/`$C057` | LORES/HIRES     | Lo-res / hi-res                                                                                                           |
| `$C058`-`$C05F` | AN0-AN3         | Annunciator outputs on the game port. On IIe and later, `$C05E` (AN3 off) turns double hi-res on and `$C05F` turns it off |
| `$C061`-`$C063` | PB0-PB2         | Bit 7 = button pressed. PB0/PB1 are also open-apple / solid-apple on IIe and later                                        |
| `$C064`-`$C067` | PADDL0-3        | Bit 7 = paddle timer still running (see below)                                                                            |
| `$C070`         | PTRIG           | Starts all paddle timers                                                                                                  |
| `$C019` read    | RDVBLBAR (IIe+) | Vertical blank. Polarity differs by model: `frame-and-timing.md`                                                          |
| `$C080-$C08F`   | Language card   | Bank `$D000-$FFFF` between ROM and 16K RAM (two `$D000` banks). Read twice to write-enable                                |

IIe and later, 128K (aux memory): writes to `$C000`/`$C001` 80STORE off/on, `$C002`/`$C003` RAMRD main/aux, `$C004`/`$C005` RAMWRT main/aux, `$C008`/`$C009` ALTZP main/aux (zero page, stack and language card), `$C00C`/`$C00D` 80COL off/on, `$C00E`/`$C00F` ALTCHARSET off/on (MouseText). Status reads at `$C013-$C01F` report each switch in bit 7. With RAMRD/RAMWRT pointing at aux, the code doing the copy must be in memory visible in both banks (zero page and stack follow ALTZP, `$C000+` is always main), or it vanishes from under the CPU.

## Keyboard

```asm
        lda $C000
        bpl nokey       ; bit 7 clear: nothing waiting
        sta $C010       ; clear the strobe (any access works)
        and #$7F        ; ASCII
```

- The II and II+ return upper case only, and have only left (`$08`) and right (`$15`) arrows. IIe adds up (`$0B`) and down (`$0A`), lowercase, and Delete (`$7F`). Return is `$0D`, Escape `$1B`, Tab `$09` (IIe).
- The keyboard latches one key and repeats it when held (after about half a second, then about 15 per second). A game that wants "is the key still down" reads `$C010` bit 7 on IIe and later; on a II+ it can only see new strobes, so movement feels like the auto-repeat rate. Design controls around that, or use a joystick.
- Ctrl-Reset breaks out of anything that does not take over the reset vector. The vector is `$03F2-$03F3`; the ROM only trusts it if `$03F4` (the power-up byte) equals `$03F3` EOR `$A5`, so set all three.

## Joystick, paddles, buttons

Two analog axes are read with a timer: touch `$C070`, then count how long `$C064` (x) / `$C065` (y) keeps bit 7 set. Centre is about 128 counts of an 11-cycle loop, roughly 1.5 ms; a full read of both axes can take 3 ms, a fifth of a frame. The monitor routine `PREAD $FB1E` (X = paddle number, returns Y = 0-255) does this. Read the two axes on alternate frames, or wait about 3 ms after one read finishes before the next `$C070` so the capacitor discharges. Buttons: `$C061` (button 0 / open-apple), `$C062` (button 1 / solid-apple), `$C063` (button 2; shift key on some II+ mods).

The cc65 joystick driver `a2.stdjoy.joy` turns the stick into 8 directions plus 2 buttons; see `c-and-cc65.md`.

## Slots

Slot n's I/O is `$C080+n*16` to `$C08F+n*16` and its ROM `$Cn00-$CnFF`. Conventions: slot 1 printer, 2 serial (SSC), 3 80-column (built in on IIe), 4 mouse or Mockingboard, 5 second drive controller or Mockingboard, 6 Disk II, 7 hard disk. Find a card by scanning `$Cn05`/`$Cn07`/`$Cn0B`/`$Cn0C` ID bytes (Pascal 1.1 firmware protocol) rather than assuming a slot.
