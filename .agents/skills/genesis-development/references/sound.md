# Sound: PSG, YM2612, drivers

The Genesis has two sound chips: the **PSG** (an SN76489 built into the VDP: 3 square-wave channels plus noise) and the **YM2612** (OPN2: 6 FM channels with 4 operators each; channel 6 can be an 8-bit DAC for samples). Both mix into the headphone and A/V outputs. Most games run music on the Z80 with a sound driver and send it commands from the 68000.

## PSG (`$C00011`, byte writes)

Each write is either a **latch** byte (`1 cc t dddd`: channel cc, type t = 0 tone/noise, 1 volume, 4 data bits) or a **data** byte (`0 - dddddd`: the high 6 bits of the last latched tone period).

| Do this                              | Bytes                                                                                |
| ------------------------------------ | ------------------------------------------------------------------------------------ |
| Tone channel c, period N (10 bits)   | `$80 \| c<<5 \| (N & $F)`, then `(N >> 4) & $3F`                                     |
| Volume channel c (0 loudest, 15 off) | `$90 \| c<<5 \| v`                                                                   |
| Noise (channel 3)                    | `$E0 \| fb<<2 \| rate` (fb 1 = white, 0 = periodic; rate 3 = use channel 2's period) |
| Silence everything                   | `$9F $BF $DF $FF`                                                                    |

Volume steps are 2 dB each (0 = loudest, 15 = off). Noise rates 0-2 divide the PSG clock by 2, 4 or 8 (higher to lower pitch); rate 3 follows tone channel 2, so you can sweep the noise. Silence all four channels when the game pauses (Sega's own advice). Frequency = 3,579,545 / (32 x N) on NTSC. 440 Hz is N = 254 = `$0FE`, so `$8E` then `$0F` for channel 0 (the template's beep, verified in MAME's recorded audio). The PSG needs no bus request: the 68000 writes it directly, and so can the Z80 (at `$7F11`).

## YM2612

The 68000 sees it at `$A04000-$A04003` **only while holding the Z80 bus** (`hardware.md`). Port 0 (`$A04000` address, `$A04001` data) programs channels 1-3 and global registers; port 1 (`$A04002`/`$A04003`) channels 4-6. Before each write, wait until bit 7 of a read of `$A04000` (busy) is 0.

| Register  | Purpose                                                                                          |
| --------- | ------------------------------------------------------------------------------------------------ |
| `$22`     | LFO enable and rate                                                                              |
| `$27`     | Channel 3 special mode, timers                                                                   |
| `$28`     | **Key on/off**: bits 7-4 operators, bits 2-0 channel (0-2 = ch 1-3, 4-6 = ch 4-6)                |
| `$2A`     | DAC sample data (8-bit unsigned)                                                                 |
| `$2B`     | bit 7 = DAC enable (channel 6 plays `$2A` instead of FM)                                         |
| `$30-$9F` | Per-operator: detune/multiple, total level, rate scaling/attack, decay, sustain, release, SSG-EG |
| `$A0-$A6` | Frequency: write `$A4+ch` (block and high bits) **before** `$A0+ch` (low byte)                   |
| `$B0-$B6` | Algorithm and feedback; stereo pan (`$B4+ch` bits 7-6 L/R) and LFO sensitivity                   |

Programming FM voices by hand is a deep rabbit hole. For anything beyond a test tone, use a tracker and a driver.

### Register detail (Sega's Sound Software Manual, corrected)

Per-operator registers come in groups of four per channel. **The order is operator 1, 3, 2, 4, not 1, 2, 3, 4**: for channel 1, `$30` is operator 1, `$34` operator 3, `$38` operator 2 and `$3C` operator 4 (add 1 or 2 for channels 2 and 3; part II repeats this for channels 4-6). Sega's manual draws them as 1, 2, 3, 4, and that's wrong. **Measured in MAME:** on algorithm 4, where operators 2 and 4 are the audible ones, muting the `$38` and `$3C` slots (TL = `$7F`) gave silence, while muting `$34` and `$3C` still sounded.

| Reg           | Bits                                                                                                                                                                    |
| ------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `$22`         | bit 3 LFO enable, bits 2-0 LFO frequency                                                                                                                                |
| `$24`/`$25`   | Timer A, 10 bits: `$24` the high 8, `$25` bits 1-0 the low 2. Write `$24` first. Lasts 18 × (1024 − A) µs (18 µs to 18.4 ms)                                            |
| `$26`         | Timer B, 8 bits. Lasts 288 × (256 − B) µs (0.288 ms to 73.4 ms)                                                                                                         |
| `$27`         | bits 7-6 channel 3 mode (`00` normal, `01` special: each operator gets its own frequency), bits 5-4 reset B/A flags, 3-2 enable B/A flags, 1-0 load (run) B/A           |
| `$28`         | Key on/off: bits 7-4 one bit per operator (`$F0` = all on), bits 2-0 channel (0-2 = channels 1-3, 4-6 = channels 4-6)                                                   |
| `$2A`         | DAC data (8-bit unsigned)                                                                                                                                               |
| `$2B`         | bit 7 DAC enable. Channel 6 then plays `$2A`; of channel 6's registers only the pan bits (part II `$B6`) still apply                                                    |
| `$30+`        | bits 6-4 DT1 (detune), 3-0 MUL (frequency multiple)                                                                                                                     |
| `$40+`        | bits 6-0 TL, total level: 0 loudest, 127 quietest, about 0.75 dB a step. Change the carriers' TL for volume; changing a modulator's TL changes the timbre               |
| `$50+`        | bits 7-6 RS (rate scaling), 4-0 AR (attack rate)                                                                                                                        |
| `$60+`        | bit 7 AM (let the LFO modulate this operator's amplitude), 4-0 D1R (first decay rate)                                                                                   |
| `$70+`        | bits 4-0 D2R (second decay rate, while the key is held)                                                                                                                 |
| `$80+`        | bits 7-4 D1L (level where D1R hands over to D2R; ×8 to compare with TL), 3-0 RR (release rate, stored as 2×RR+1)                                                        |
| `$90+`        | SSG-EG: the manual says "proprietary, set to 0". It's an envelope-looping mode documented elsewhere; 0 is safe                                                          |
| `$A0+`/`$A4+` | Frequency: `$A4+ch` bits 5-3 block (octave), 2-0 frequency high bits, then `$A0+ch` the low 8. **Write `$A4` first**                                                    |
| `$A8-$AE`     | Channel 3 special-mode frequencies for the other operators (the manual contradicts itself on which operator uses which pair; check a current reference before using it) |
| `$B0+`        | bits 5-3 feedback (operator 1 into itself), 2-0 algorithm (0-7)                                                                                                         |
| `$B4+`        | bit 7 left, bit 6 right, bits 5-4 AMS (LFO amplitude depth: 0, 1.4, 5.9, 11.8 dB), 2-0 FMS (LFO pitch depth: 0 to ±80% of a semitone)                                   |

- **Timers don't interrupt.** Poll the status byte (any read of `$4000-$4003`): bit 7 busy, bit 1 timer B overflowed, bit 0 timer A overflowed (a Z80 driver polls timer A with `ld a,($4000)` / `rrca`; Echo and XGM2 do this). Wait for busy to clear before _every_ write.
- **Rates:** all are 0-31 after scaling. Final rate = 2 × rate + KC / 2^(3 − RS), where KC is the top 5 bits of block and frequency, so higher notes decay faster.
- **One octave of frequency numbers** (use the same ones in every block): 617, 653, 692, 733, 777, 823, 872, 924, 979, 1037, 1099, 1164.
- **Algorithms** (which operators are audible, from the manual's diagram): 0-3 only operator 4; 4 operators 2 and 4; 5 and 6 operators 2, 3 and 4; 7 all four. Operator 1 is the only one with feedback.

Sega's tested power-on sequence and "grand piano" note. These are register values, so the slot-order mix-up doesn't affect them:

```text
$22=$00 $27=$00  $28=$00,$01,$02,$04,$05,$06 (all keys off)  $2B=$00
DT1/MUL  $30=$71 $34=$0D $38=$33 $3C=$01
TL       $40=$23 $44=$2D $48=$26 $4C=$00
RS/AR    $50=$5F $54=$99 $58=$5F $5C=$94
AM/D1R   $60-$6C=$05 $05 $05 $07     D2R $70-$7C=$02 $02 $02 $02
D1L/RR   $80=$11 $84=$11 $88=$11 $8C=$A6     SSG-EG $90-$9C=0
$B0=$32 (feedback 6, algorithm 2)  $B4=$C0 (both speakers)
$28=$00  $A4=$22 $A0=$69 (key off, set the frequency)  $28=$F0 (key on)  ... wait ...  $28=$00
```

## Sound drivers

| Driver                | Use                                                                                                                                                                   |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **XGM2** / XGM (SGDK) | SGDK's Z80 driver. rescomp converts VGM files (from Furnace or DefleMask) with `XGM2`/`XGM` resources; PCM sound effects via `WAV` resources. Simplest path with SGDK |
| **Echo** (Sik)        | Standalone Z80 driver for asm projects; its own instrument and stream format, tools to convert from trackers                                                          |
| **MDSDRV**            | Driver with an MML compiler, for asm or SGDK                                                                                                                          |
| **GEMS / SMPS**       | Historical Sega drivers in commercial games; disassembly-era projects, not new ones                                                                                   |

Workflow with SGDK: compose in **Furnace** (native macOS, Genesis chip preset) → export VGM → `XGM2 music "music.vgm"` in a `.res` file → `XGM2_play(music)`. See `sgdk.md`.

### Writing your own driver

Without SGDK, a small Z80 driver can own the YM2612 while the 68000 posts register writes into a ring in Z80 RAM: the 68000 never writes the YM (a bus request between the Z80's address and data writes would send a sample to the wrong register), and with samples kept in Z80 RAM the Z80 never touches the 68000 bus (the DMA erratum). Timer A paces the DAC. `z80-sound-and-raster.md` has the research, the boot order and the timings; `genesis/wacky-cart/tools/z80.py` is a 161-byte example assembled by a tiny Python assembler.

## Verifying sound headless

`scripts/mame-run.py ... --wav=out.wav` records MAME's mixed output. Compare the peak or RMS per half-second before and after the moment a sound should fire: in the template run, silence measures about 250 peak, the PSG beep about 1,900 (`debugging.md` shows a one-liner). To check a DAC driver, build once with FM key-ons disabled and plot the waveform: drums should show as whole decaying shapes (a sine sweep for a kick, noise bursts for snare and hats), not single clicks. Read Z80 RAM and registers from Lua with `manager.machine.devices[':genesis_snd_z80']` (`.spaces.program`, `.state.PC`) to see where a driver is stuck.
