# SID programming and sound design

A stock SID has three oscillators with independent envelopes and a single
routable filter. Start with a voice allocation, including what happens
when a sound effect interrupts a sustained note.

## Note setup

Voice bases are $D400, $D407 and $D40E. Keep software shadows for the
writable registers. SID reads at $D419–1C expose paddles, oscillator 3
and envelope 3. They don't provide a general register readback mechanism.

| Offset | Write |
| --- | --- |
| +0, +1 | Frequency word, low byte first |
| +2, +3 | Pulse width, low byte and low four bits of high byte |
| +4 | Noise $80, pulse $40, saw $20, triangle $10, test $08, ring $04, sync $02, gate $01 |
| +5 | Attack in high nibble, decay in low |
| +6 | Sustain level in high nibble, release in low |

```text
word = round(frequencyHz * 16777216 / chipClockHz)
```

At 440 Hz use $1D45 for PAL (985248 Hz) or $1C32 for NTSC (1022727 Hz).
Generate a table for the intended region. The control update rate is
independent of pitch. A tune can have correct tempo but wrong tuning.

For an isolated PAL test, initialize the writable registers $D400–418 to
zero. Set $D418 to $0F for master volume and no filter modes. Write $45,
$1D to $D400/1, $08 to $D405, $84 to $D406 and $21 to $D404. Wait
several frames then write $20 to release. Retain the waveform during
release. Repeated writes of gate = 1 don't give a new attack. Provide an
actual gate-off interval for retriggers. Check rapid retriggers on the
intended SID model because the ADSR rate counter can delay attacks.

## Shared controls

- $D415 low three bits and $D416 form the 11-bit cutoff. $D417 high
  nibble selects resonance. Low bits route voices 1, 2, 3 and external
  input into the filter.
- $D418 combines voice 3 direct-output mute (bit 7), high/band/low pass
  (bits 6/5/4) and master volume (low nibble). Preserve the other fields
  when changing one. Routing a voice through a filter with no output
  mode enabled can silence it.
- Sync and triangle ring modulation use the preceding oscillator,
  wrapping voice 1 to voice 3. A modulator occupies a voice even if
  muted. Pulse width $800 is a useful square-wave starting point.
  Sweep it for a moving lead. Avoid relying on combined waveform
  behavior across 6581 and 8580 revisions.

## Arrange and verify

Give voice 1 a pulse lead with frame-stepped vibrato, voice 2 a triangle
or saw bass and voice 3 a short noise hit that changes to a falling pitched
tone. To imply chords, cycle note offsets such as 0, 4, 7 on one oscillator
at player ticks. A mixer in a modern synth can enforce the same limit
by reserving three monophonic channels and one filter bus.

Have one routine commit register writes. During an effect, keep advancing
the music and suppress its writes to the borrowed voice. On return,
restore the current note, envelope, pulse width and gate state. Decide
who owns the filter during that interval. Check held notes, repeated
effects, release tails and simultaneous music. Compare 6581 and 8580
filter response by ear when that difference matters.
