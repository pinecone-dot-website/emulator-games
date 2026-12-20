# Beeper and AY sound

## 48K beeper

The ULA output byte at $FE carries border colour in bits 0–2, MIC in
bit 3 and the main speaker signal in bit 4. Keep a software copy when
more than one subsystem writes it. Reading the same port samples inputs.
Toggle bit 4 with `XOR $10` and preserve the other bits. End bursts
at a known level. The [starter](../templates/sjasmplus/main.asm) owns
the whole byte and keeps border and MIC at zero.

For a square wave at frequency f, aim for `CPU_Hz / (2 * f)` T-states
between edges. At 3.5 MHz, A4 needs about 3977 T-states per half-wave.
For a simple loop with `LD B,n` followed by `DJNZ` back to itself,
the delay including the load is `7 + 13*(n-1) + 8` for n=1…255.
Count the OUT, toggle and outer loop too. B=0 means 256 iterations.
Contention and interrupts can stretch an interval.

The starter plays four cycles per held frame. Its repeating half-wave
takes about 946 T-states before contention. Short bursts leave time
for input and drawing. For a longer tune, schedule tone work against
frame deadlines or dedicate a title screen to it. A long DI section
can miss frame interrupts. Check for border flashes, DC steps,
lost input ticks and audible clicks on release.

## Original 128K AY-3-8912

Select a register at $FFFD and write data at $BFFD. Both bytes of BC
matter. Give one routine ownership of the select/write pair. An interrupt
selecting a different register between the two writes redirects the data.

```asm
; A = register number, E = value. Clobbers BC.
ay_write:
        ld bc,$fffd
        out (c),a
        ld b,$bf
        out (c),e
        ret
```

| Registers | Use |
| --- | --- |
| 0/1, 2/3, 4/5 | Tone A/B/C, low byte first, four high bits in the next register |
| 6 | One 5-bit noise period shared by all channels |
| 7 | Set bits 0–2 to disable tone A/B/C, 3–5 to disable noise A/B/C. Preserve I/O direction bits when sharing the port |
| 8–10 | Fixed level 0–15, or bit 4 set to use the shared envelope |
| 11/12, 13 | Envelope period low/high and shape. Writing 13 restarts the envelope |
| 14 | I/O port A, also used by 128K peripherals. Leave it alone for sound |

Compute `round(1773400 / (16 * Hz))` and clamp to 1…4095. A4 uses
period 252 ($FC, $00). In [ay128.asm](../templates/sjasmplus/ay128.asm)
mixer $3E enables tone A alone with port A set to input. Space gates
register 8 between 0 and 15. `make test128` verifies pitch and release.

For music, shadow the registers, resolve effect priority before committing
changes and write register 13 only to retrigger. Mute by zeroing channel
levels. Disabling both sources can leave a constant output. Allocate
noise and envelope centrally, or use per-frame volume tables for separate
decays. For synthesis see [hardware and look](hardware-and-look.md).
