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

Frequency = 3,579,545 / (32 x N) on NTSC. 440 Hz is N = 254 = `$0FE`, so `$8E` then `$0F` for channel 0 (the template's beep, verified in MAME's recorded audio). The PSG needs no bus request: the 68000 writes it directly, and so can the Z80 (at `$7F11`).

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

## Sound drivers

| Driver                | Use                                                                                                                                                                   |
| --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **XGM2** / XGM (SGDK) | SGDK's Z80 driver. rescomp converts VGM files (from Furnace or DefleMask) with `XGM2`/`XGM` resources; PCM sound effects via `WAV` resources. Simplest path with SGDK |
| **Echo** (Sik)        | Standalone Z80 driver for asm projects; its own instrument and stream format, tools to convert from trackers                                                          |
| **MDSDRV**            | Driver with an MML compiler, for asm or SGDK                                                                                                                          |
| **GEMS / SMPS**       | Historical Sega drivers in commercial games; disassembly-era projects, not new ones                                                                                   |

Workflow with SGDK: compose in **Furnace** (native macOS, Genesis chip preset) → export VGM → `XGM2 music "music.vgm"` in a `.res` file → `XGM2_play(music)`. See `sgdk.md`.

## Verifying sound headless

`scripts/mame-run.py ... --wav=out.wav` records MAME's mixed output. Compare the peak or RMS per half-second before and after the moment a sound should fire: in the template run, silence measures about 250 peak, the PSG beep about 1,900 (`debugging.md` shows a one-liner).
