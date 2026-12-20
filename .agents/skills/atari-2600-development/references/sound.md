# TIA sound in a cartridge

There are two independent voices. Each keeps playing its last settings
until the program changes them. Clear both volumes at boot and on transitions
that should be silent. Use RAM shadows for any state you need to read back.

| Register | Voice 0 | Voice 1 | Value |
| --- | --- | --- | --- |
| AUDC | $15 | $16 | 0–15, tone or polynomial mode |
| AUDF | $17 | $18 | 0–31, larger means slower |
| AUDV | $19 | $1A | 0–15, zero mutes |

See [hardware and look](hardware-and-look.md) for the full mode table,
pitch errors and synthesis guidance. Use AUDC $4 for a high square tone,
$C for a lower one, $8 for a long noise sequence. The divider equation
for periodic modes is

```text
frequency = (CPU Hz / 38) / (mode_divisor × (AUDF + 1))
```

For $4/$5 use 2, for $C/$D use 6, for $6/$A use 31 and for $E use 93.
For a note table try each legal divider and minimize the absolute cents
error `abs(1200 * log2(actual / target))`. Listen for timbre changes when
switching modes. For a stable instrument fix the mode first. Noise modes
need a choice of texture and clock rate.

## Schedule effects during blanking

The [starter](../templates/ca65/main.s) sets AUDC0=$C and AUDF0=11
once, about 436 Hz on NTSC. It writes AUDV0=4 while fire is held and
zero on release. To change it to a short shot, initialize a byte counter
on the **press edge**, then step it once per frame. For example, reserve
voice 1 for this descending chirp. Initialize `remaining` to zero at boot
and set it to 5 on a new shot.

```asm
    ldx remaining
    beq mute
    dex
    stx remaining
    lda #$0c
    sta AUDC1
    lda pitch,x
    sta AUDF1
    lda volume,x
    sta AUDV1
    jmp done
mute:
    stx AUDV1
done:
    ; continue the frame here

.pushseg
.rodata
pitch:  .byte 24, 18, 12, 8, 5
volume: .byte  1,  2,  4, 6, 8
.popseg
```

Insert this work in place of budgeted wait time. Recheck the longest
path including both the trigger and update. Five frames last about
83 ms NTSC and 100 ms PAL. If a voice interrupts music, keep advancing
the music cursor and restore **all three** registers when the effect ends.

Use the [runner](debugging.md) with `--wav`. Compare a settled idle
window, a held press and a released window. A nonzero peak only checks
activity. Check pitch over a steady span and listen to transitions and
voice contention with `make run`.
