# Wacky Cart on NES and Genesis

This comparison uses the NES version merged in `d5060c5` and its [Genesis handoff](../../nes/wacky-cart/GENESIS-HANDOFF.md). Keep this file with the Genesis port. When changing either game, update the corresponding row and the test that exercises it.

## Player experience

| Feature | NES | Genesis |
| --- | --- | --- |
| Title | Two-line gold and pink logo, checkerboards, four racers, flashing gold | Same logo outlines and lineup, shaded karts, animated highlights and a scrolling sunset city behind the grid |
| Driver cards | Four 48×48 portraits | Four 64×64 shaded portraits. B also returns to the title |
| Track picker | Three course diagrams and the selected description | All three diagrams with a yellow frame on the selection. Shows a personal best after a completed race |
| Pause | Start pauses or resumes during countdown or driving | Same, with button edges sampled at every vertical interrupt. The clock, music, controls, effects and simulation stop together |
| Results | Start retries, Select advances, B opens tracks | Start retries, **C advances**, B opens tracks. The final view and time freeze. The NES kart coasts after finishing |
| Course changes | Sunday Loop → Moonlight Mile → Zigzag → Sunday Loop. Next retains the driver | Same order. C and B also work while paused and abandon the run. B on track select reopens the driver cards. Both pickers start on the current choice |
| HUD | Standings, minimap, wheel, place, lap, messages | Adds speed, elapsed time and best three-lap time per course, shared by all drivers for this session. The clock runs from GO to the finish. Reset clears records |
| Oil | Two turns over 128 ticks, slide along entry heading | Same duration and turn count. Genesis uses its own speed units and friction. The wheel swings during a skid |
| Course geometry | Source of the grids, waypoints, sectors, oil and diagonal barriers | Imported from the NES generator. The port computes its own collisions, steering, speed, AI pace and ranking. Times and replays are not interchangeable |
| Turn visibility | Four-pixel striped near edge when neighbouring wall feet differ by at least 12 px and the nearer height reaches 32 px | Same thresholds, eight-pixel warning stripe with a yellow and charcoal diagonal pattern. Both preserve the underlying depth for sprite clipping |
| Rivals | Three opponents in roster order, five sprite sizes up to 40 px. Standings wait for a stable change | Cyclic order starting after the selected driver, six sizes up to 48 px. Standings update immediately. The 68000 uses simpler pacing and lane adjustments |
| World | 256×240, 64 rays, two columns per tile. Moonlight Mile has a star field, other tracks have clouds | 320×224, 40 rays with pixel-height edges. Per-course palettes and plane B panoramas (hills, lit skyline with stars and moon, desert mesas with a sun). Shaded, capped walls with world-anchored panels and distance fog. Per-line sky, floor and HUD gradients from an H-interrupt; floor stripes move at the display rate. Kart shadows and sprite-letter messages |
| Timing | NTSC, about 19–21 drawn frames/s in the NES bot races | About 24–29 drawn frames/s in MAME. Input and simulation use display ticks independently of drawing. On PAL, gameplay uses 50 ticks/s, the race clock counts real seconds and music compensates for the refresh rate |

## Music

The NES supplies the notes and rests for both parts. `tools/score.py` reads the output of `nes/wacky-cart/tools/notes.py` and the Moonlight Mile score in `nes/wacky-cart/src/music.s`. The eight-bar loops have 64 eighth notes each. A 60 Hz tick is the unit below.

| Scene | Eighth note | Song ID |
| --- | ---: | ---: |
| Title (Pink Slip) | 12 | 3 |
| Driver select | 16 | 4 |
| Track select | 13 | 5 |
| Sunday Loop | 14 | 0 |
| Moonlight Mile | 14 | 1 |
| Zigzag | 11 | 2 |

The NES pulse lead yields to effects. The Genesis uses five YM2612 voices for lead (with LFO vibrato), bass, left and right chord stabs and a delayed echo of the lead, plus sampled kick, snare, hat and tom on the DAC, played by a Z80 driver. The PSG handles the engine (periodic noise following speed), tyre squeal and effects independently. The NES effect sequences and Genesis cues differ. On pause the Genesis mutes the FM and DAC outputs and stops sequencing. FM envelopes continue internally, so a sustained note may be softer on resume.

## Recheck after a port change

- `make navigation` holds each menu past a loop, records stereo sound, pauses at the countdown and at speed using one-frame taps, resumes, advances, changes drivers and tracks, and wraps back to Sunday Loop. It uses controller input only.
- `make test` drives three full races through controller input. Sunday Loop retries, Moonlight Mile advances and Zigzag reopens the picker. A separate RAM fixture after each race places the kart on oil and verifies pause and heading recovery.
- Compare Genesis captures under `build/navigation/` and `build/test/genesis-{0,1,2}/` with NES `make shots` and `make play`. Check the corners, sky and HUD, including the selected driver's colour and the correct course after each transition.
