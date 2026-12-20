# 6510, VIC-II and CIAs

## Start with two maps

The CPU sees 64 KiB of addresses and 64 KiB of underlying RAM. ROMs and
devices cover parts of it. These are common settings **without a cartridge**,
assuming the low three data-direction bits at $00 are outputs.

| $01 example | $A000–BFFF | $D000–DFFF | $E000–FFFF |
| --- | --- | --- | --- |
| $37 | BASIC | I/O | KERNAL |
| $36 | RAM | I/O | KERNAL |
| $35 | RAM | I/O | RAM |
| $33 | BASIC | character ROM | KERNAL |
| $30 | RAM | RAM | RAM |

Bits 0, 1 and 2 are LORAM, HIRAM and CHAREN. Preserve other port bits.
Writes beneath system ROM go to RAM. Writes with I/O visible hit devices.
When copying the character ROM, suspend IRQs, arrange safe NMI handling,
save $01, expose the ROM, copy, restore the map and restore processor status.
A write to $D020 during that copy goes to underlying RAM.

| Range | Typical ownership |
| --- | --- |
| $0000–0001 | 6510 direction and data ports |
| $0002–00FF | Zero page shared with BASIC, KERNAL or the C runtime. Reserve explicitly. |
| $0100–01FF | Hardware stack |
| $0200–03FF | KERNAL buffers, vectors and cassette workspace |
| $0400–07FF | Default screen. 1000 visible cells, 16 spare bytes and 8 sprite pointers |
| $0801 onward | Normal BASIC program and PRG start |
| $8000–9FFF | ROM in a standard 8 KiB cartridge |
| $C000–CFFF | RAM, used for starter state. Verify availability with other runtimes. |
| $D000, $D400, $D800 | VIC-II, SID and 1 KiB of four-bit color RAM with I/O visible |
| $DC00, $DD00 | CIA1 and CIA2 |
| $DE00, $DF00 | Expansion I/O |
| $FFFA–FFFF | NMI, reset and IRQ/BRK vectors in the active CPU map |

The VIC reads a 16 KiB window, independent of $01. Set $DD02 bits 0–1
to outputs. Preserve the other CIA2 port A lines, including serial bus
control. For normal modes, use these formulas with a shadow of $D018.

```text
bank    = (3 - ($DD00 & 3)) * $4000
screen  = bank + (($D018 >> 4) * $0400)
charset = bank + (($D018 & $0e) * $0400)
bitmap  = bank + (($D018 & $08) * $0400)
spriteN = bank + RAM[screen + $3f8 + N] * 64
```

The VIC sees character ROM at $1000–1FFF and $9000–9FFF on a stock
machine. This affects sprite and bitmap fetches too. The starter stores
code at $0801 or $8000 and copies its sprite to $2000. $DD00 low bits
3 and $D018 = $14 give screen $0400, font $1000 and pointer $07F8 = $80.
For a RAM font, bank $4000 with $D018 = $18 gives screen $4400 and font
$6000. Color RAM stays at $D800 even when the screen moves.

## Joysticks and keyboard

| Socket | Data | Direction | Bits 0 through 4 |
| --- | --- | --- | --- |
| 2 | $DC00 | $DC02 | Up, down, left, right, fire |
| 1 | $DC01 | $DC03 | Up, down, left, right, fire |

A zero bit means pressed. For a dedicated joystick loop, disable the
keyboard scan and make the lines inputs. For shared use coordinate with
the keyboard scanner, save its port state and restore it after sampling.
The keyboard matrix couples the two ports. Don't drive a held line high.

```asm
    lda $dc00
    eor #$ff
    and #$1f
    sta held
    eor previous
    and held
    sta pressed                 ; only rising edges
    lda held
    sta previous
```

Initialize `previous`. Use `held` for movement and `pressed` for one-shot
actions. With the KERNAL keyboard scan running, `JSR $FFE4` (GETIN) reads
a buffered character or zero. The starter takes over the machine, so GETIN
will no longer receive normal keyboard updates.

## Boot paths

- **PRG** starts with a little-endian load address. The starter loads at
  $0801. A BASIC link pointer, line number, SYS token $9E, ASCII decimal
  digits, zero and final null link put machine code at $080D (2061).
  Recalculate if the line changes. A plain machine-code PRG may need a
  manual SYS instead of RUN.
- **CRT** uses big-endian container fields. The starter has a $40-byte
  header and one $10-byte CHIP header followed by 8192 bytes at $8000.
  EXROM = 0, GAME = 1. Inside the ROM, two **little-endian** vectors at
  $8000 and $8002 precede the signature `C3 C2 CD 38 30`. Reset checks
  the signature before normal BASIC initialization. Initialize the stack,
  I/O, vectors and display. Keep mutable state out of cartridge ROM.
- **D64** is a disk image. For a single-file game, put the complete PRG
  on the disk, then verify `LOAD"*",8,1` and `RUN` from a fresh boot. For
  a multi-file game also exercise subsequent reads with drive emulation.
  Keep a separate copy for tests that save progress.
