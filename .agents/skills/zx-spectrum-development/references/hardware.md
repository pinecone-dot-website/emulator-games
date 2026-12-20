# Memory, entry and input

## A 48K program loaded from BASIC

| CPU range | Use |
| --- | --- |
| $0000–$3FFF | 16 KiB ROM, including the IM 1 handler at $0038 |
| $4000–$57FF | 6144 bitmap bytes |
| $5800–$5AFF | 768 attributes |
| $5B00–$5BFF | Printer buffer on 48K. 128K firmware also uses this area |
| $5C00–$7FFF | System variables, BASIC, workspaces and stack below the starter's CLEAR limit |
| $8000–$FFFF | 32 KiB uncontended RAM for the starter, including its downward-growing stack |

The 16K model ends at $7FFF. The [starter](../templates/sjasmplus/main.asm)
requires 48K. Its BASIC loader effectively runs
`CLEAR 32767: LOAD "" CODE: RANDOMIZE USR 32768`. CLEAR lowers RAMTOP
before loading. USR needs an executable instruction at its target. Changing
the origin also means reviewing the CODE header, entry, stack and tests.

The starter sets SP to $FF00 with interrupts off, keeps the ROM's IY at
$5C3A and never returns. For a callable BASIC routine, save the incoming
SP before replacing it, restore it and the ROM's register and interrupt
environment, put the integer result in BC and RET. Keep ROM workspaces
intact while using ROM services. See [frame timing](frame-and-timing.md).

## Keyboard and joystick

A zero address bit in A8–A15 selects a half-row. Each pressed key pulls
its data bit low. The other input bits include tape EAR on bit 6.

| Port | D0 | D1 | D2 | D3 | D4 |
| --- | --- | --- | --- | --- | --- |
| $FEFE | Caps Shift | Z | X | C | V |
| $FDFE | A | S | D | F | G |
| $FBFE | Q | W | E | R | T |
| $F7FE | 1 | 2 | 3 | 4 | 5 |
| $EFFE | 0 | 9 | 8 | 7 | 6 |
| $DFFE | P | O | I | U | Y |
| $BFFE | Enter | L | K | J | H |
| $7FFE | Space | Symbol Shift | M | N | B |

```asm
        ld bc,$dffe
        in a,(c)
        cpl
        and 3           ; bit 0 right (P), bit 1 left (O)
```

`IN A,($FE)` uses the **previous A** as the port's high byte. Reload
it before each read. Selecting multiple rows combines their low bits.
For menus use `pressed = current & ~previous` after normalising to
active high. Test simultaneous controls on the actual keyboard for ghosting.

A classic Kempston interface returns right, left, down, up, fire in
bits 0–4 of $1F, pressed = 1. A Sinclair joystick instead maps to number
keys. Without a Kempston interface an open port may return $FF or floating
bus data. The starter rejects high bits as a heuristic. Offer explicit
control selection for games that must work with different peripherals.

## Original 128K and +2

In normal paging mode, RAM bank 5 stays at $4000, bank 2 at $8000.
Write a complete byte to port $7FFD using `LD BC,$7FFD` and `OUT (C),A`.

| Bits | Meaning |
| --- | --- |
| 0–2 | RAM bank 0–7 at $C000 |
| 3 | ULA reads bank 5 when clear, bank 7 when set |
| 4 | ROM choice, 0 for 128K editor, 1 for 48K BASIC |
| 5 | Disable further paging until reset |

Keep a RAM copy of the last value. Reads cannot recover it. When using
the 128K ROM maintain BANKM at $5B5C. Run this example from fixed RAM,
with SP and the return address also in fixed RAM and interrupts already
disabled. It assumes the ROM's shadow is current and paging is unlocked.

```asm
        ld a,($5b5c)
        and $f8
        or 7
        ld ($5b5c),a
        ld bc,$7ffd
        out (c),a
```

This makes bank 7 writable at $C000. Bit 3 still selects the same visible
screen. Draw the hidden page, including its attributes, then flip bit 3
at the frame boundary. Maintain dirty regions separately for each page.
The starter's SP at $FF00 would switch banks. Move it before paging.
The +2A/+3 have extra modes via $1FFD and different contention. Check the
[model reference](sources.md) before using these assumptions.
