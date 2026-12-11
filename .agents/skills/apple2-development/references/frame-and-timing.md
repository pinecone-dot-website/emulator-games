# Frame pacing, vertical blank, and sound

## The loop

A typical action-game loop on a 48K II+ with no interrupts:

```text
loop:  read input -> update state -> draw on hidden page -> flip -> pace -> loop
```

There is no NMI and no frame interrupt to hang this on. Pick one of the pacing methods below; the only thing that matters is that the loop takes the same time every pass, or the game speeds up when little is on screen.

At 17,030 cycles per 60 Hz frame and hi-res drawing at roughly 10-20 cycles per byte, a frame buys you about 1,000 sprite bytes of masked drawing plus logic. Many good Apple II games ran at 15-30 updates a second. Choose the update rate first and budget to it.

## Pacing methods

| Method                            | Works on                                        | Notes                                                                                                                                                                                                                                                                                                                   |
| --------------------------------- | ----------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fixed delay loop                  | All                                             | Template's `wait_frame`. Speed varies with how much was drawn; pad short paths or measure and subtract                                                                                                                                                                                                                  |
| Cycle-counted loop                | All                                             | Every path through the loop costs the same, counted by hand or with the MAME debugger                                                                                                                                                                                                                                   |
| Poll `$C019` for vertical blank   | IIe, enhanced IIe, IIgs                         | Accurate, tear-free flips. Polarity differs (below). Not on II/II+                                                                                                                                                                                                                                                      |
| VBL interrupt                     | IIc (mouse firmware), IIgs, IIe with mouse card | Needs IRQ handler setup through the firmware; complex, rarely worth it for a small game                                                                                                                                                                                                                                 |
| Mockingboard 6522 timer interrupt | Any machine with the card                       | Free-running timer, IRQ at any rate. Requires the card                                                                                                                                                                                                                                                                  |
| "Vapor lock" (floating bus)       | II, II+, IIe                                    | On these machines, reading an I/O address that nothing drives returns the byte the video circuit is fetching at that moment. Put a marker byte in the frame buffer and poll until it shows up to find the beam. Pick the address with care: reading a soft switch also flips it. Clever and fragile; skip unless needed |

`$C019` polarity:

- **IIe (all versions):** bit 7 = **0 during vertical blank**, 1 while drawing (the name RDVBLBAR, "VBL bar", is active-low).
- **IIgs:** bit 7 = **1 during vertical blank**. The opposite of the IIe.
- **IIc:** `$C019` reports the VBL _interrupt_ flag, which only sets when VBL interrupts are enabled through the mouse firmware; polling it like a IIe does not work.

So for a IIe: wait for bit 7 = 1 (drawing), then wait for bit 7 = 0 (blank started). That two-step wait guarantees you catch the start of blank rather than the middle of it:

```asm
vsync:  lda $C019
        bpl vsync      ; already in blank: wait for it to end
:       lda $C019
        bmi :-         ; wait for blank to start
        rts
```

Detect the model once at startup (`$FBB3` = `$06` for IIe-class ROMs, then `$FBC0` = `$EA` original IIe, `$E0` enhanced IIe/IIgs, `$00` IIc; on IIgs `SEC / JSR $FE1F` returns with carry clear) and pick the pacing routine. cc65's `get_ostype()` does this for C programs.

The headless runner (`scripts/headless-run.py`) models IIe polarity: bit 7 = 0 during the last 4,550 cycles of each 17,030-cycle frame.

## Cycle counting

The 6502 cycle costs to remember: `LDA #` 2, `LDA zp` 3, `LDA abs` 4, `LDA abs,x` 4 (+1 crossing a page), `LDA (zp),y` 5 (+1 crossing), `STA abs,x` and `STA (zp),y` always 5 and 6, taken branch 3 (+1 crossing a page), not taken 2, `JSR`+`RTS` 12. Align tight loops and tables so they don't cross pages. ca65 can warn about branches across pages with `.assert >* = >target`.

## Speaker sound

`$C030` toggles the speaker cone between two positions on every access. A square wave of period P cycles is "touch `$C030`, wait P/2, repeat":

```asm
; tone: Y = half-period in loop passes (about 5 cycles each), X = number of half-waves
tone:   bit $C030
        tya
        pha
:       dey
        bne :-
        pla
        tay
        dex
        bne tone
        rts
```

- The pitch is set by the delay and the duration by the count; the CPU does nothing else while it plays. A 1,000 Hz tone for a tenth of a second eats the whole of six frames.
- For games: play short clicks and chirps (a few hundred cycles) inside the frame, or interleave sound with work by splitting the loop. Explosions are a random delay between toggles (noise).
- Two-voice music and sampled sound on the speaker exist (pulse-width tricks, e.g. the "DAC522" technique), at 100% CPU.
- Read-modify-write instructions (`INC`, `ASL`, ...) and indexed stores touch an address twice on an NMOS 6502, which toggles the speaker twice and cancels the click. Use `BIT $C030` or `LDA $C030`: one access, one toggle.

The headless runner counts toggles per step (`spkr=`) and writes the waveform with `--wav=`; use it to check that a sound fired and roughly when.

## Mockingboard

The Mockingboard (sound card, usually slot 4) has two 6522 VIAs, each driving an AY-3-8910 sound chip: 3 square-wave voices plus noise and an envelope per chip, so 6 voices in stereo. VIA 1 is at `$Cn00`, VIA 2 at `$Cn80` (n = slot, so `$C400`/`$C480` in slot 4).

VIA registers used (offsets from the VIA base): `$00` ORB (AY control lines: bit 0 BC1, bit 1 BDIR, bit 2 /RESET), `$01` ORA (AY data bus), `$02` DDRB, `$03` DDRA, `$04-$05` timer 1 counter, `$0B` ACR, `$0D` IFR, `$0E` IER.

```asm
MB      = $C400
        lda #$FF
        sta MB+$03      ; DDRA: all outputs
        lda #$07
        sta MB+$02      ; DDRB: 3 control lines
        lda #$00
        sta MB+$00      ; reset the AY
        lda #$04
        sta MB+$00      ; inactive
; write value A to AY register X
ay_write:
        stx MB+$01
        ldx #$07
        stx MB+$00      ; latch address
        ldx #$04
        stx MB+$00      ; inactive
        sta MB+$01
        ldx #$06
        stx MB+$00      ; write data
        ldx #$04
        stx MB+$00      ; inactive
        rts
```

AY registers: 0-5 tone periods (12 bits, A/B/C), 6 noise period, 7 mixer (bits 0-2 tone off for A-C, bits 3-5 noise off; 0 = enabled), 8-10 volume A-C (0-15, or 16 = use envelope), 11-12 envelope period, 13 envelope shape. Tone frequency = 1,020,484 / (16 x period).

VIA timer 1 in free-run mode (ACR = `$40`), enabled in IER (`$C0`), gives a steady IRQ for a music player at any rate, independent of the main loop: the cleanest way to get music and a smooth game at once. Point the IRQ vector (`$03FE-$03FF` under the monitor ROM's handler, which saves A in `$45`) at your handler, acknowledge by reading timer 1's low counter (`$04`). Detect the card first: write to the timer and see if it counts.

None of the Mockingboard code above has been run on this Mac (the headless runner does not emulate it). Verify in MAME (`-sl4 mockingboard`) or an emulator with Mockingboard support.
