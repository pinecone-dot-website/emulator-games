# Wacky Cart NES changes for the Genesis port

The NES branch starts at `33fd6ff`. This log describes player-visible behaviour and the source files to consult when bringing the changes to Genesis. The Genesis project is unchanged.

## Soundtrack

| Scene | Music | Eighth note at 60 Hz |
| --- | --- | --- |
| Title | Pink Slip, a rising fanfare with an answering phrase | 12 frames |
| Driver select | Syncopated melody with gaps for the cursor | 16 frames |
| Track select | Rising fourths over repeated bass notes | 13 frames |
| Sunday Loop | Country bounce in G | 14 frames |
| Moonlight Mile | Keep the existing A minor theme | 14 frames |
| Zigzag | D minor with a 3+3+2 rhythm | 11 frames |

- The new parts are in `tools/notes.py` and the existing Moonlight Mile parts are in `src/music.s`. All loop after eight bars. In the Python score a dash sustains a note and a dot rests. The bass sounds an octave below the written pitch on the NES.
- Start the associated piece on entry. Keep a steady beat independent of rendering speed. Menus add a quiet octave doubling and short percussion. Leave space for engine, skids, countdown and lap sounds in races.
- NES effects temporarily take the melody channel. Genesis can keep the voices separate. Preserve the audible priority of feedback over music.
- Reference checks are `make check` for the menus and `make play` for complete races. Screen compression is specific to the NES cartridge.

## Title

- Replace the placeholder with a two-line, leaning WACKY CART logo in gold and pink. Checkers flank the second line. Pulse the gold highlights and the arrows around PRESS START. Accept Start or A.
- Match the supplied photo and the box art in `shared/wacky-cart/concept-art`. Dusty wears aviators and a white suit in the largest pink kart. Jeff and Bonnie flank him in green and blue. Kip drives the tiny orange kart up front.
- See `tools/title.py` for the composition and `make shots` for a reference frame in `build/shots/01-20.png`. The Genesis port can use its own palette and plane layout.

## Pause, results and track changes

| Screen | Start | Select | B |
| --- | --- | --- | --- |
| Countdown or driving | Pause | No action | Brake or reverse when driving |
| Paused | Resume | Next course | Track picker |
| Results | Retry | Next course | Track picker |
| Track picker | Race | No action | Driver picker |

- Show PAUSED or RESULTS above the button list between the minimap and standings. Hide the countdown or race message during pause and restore it on resume. Keep finish position and standings visible with the results.
- Respond to button presses so a held button cannot immediately dismiss a screen. Freeze simulation, countdown, opponents, spins, lap messages and the music clock. Silence the engine, music and effects. Resume without catching up elapsed time.
- Next preserves the driver and cycles Sunday Loop → Moonlight Mile → Zigzag → Sunday Loop. Both Next and the picker abandon the current run. The track and driver pickers initially highlight the current selections. Left and Right wrap the cards. A or Start confirms.
- Rebuild the starting grid and reset all race state on retry or a course change. Refresh the palette, minimap, sky, opponents, dashboard and song. The NES path is in `src/main.s` at `main_loop`, `leave_race`, `start_grid` and `write_panel`. The HUD copy is in `tools/gfx.py`.
- Genesis controllers lack Select. A possible mapping is C for Next on the pause and results panels. Preserve the port's existing driving controls.

## Acceptance checks for the port

1. Visit all three menu screens. Confirm each loops its own music and that cursor sounds remain audible.
2. Pause once in the countdown and once under acceleration. Wait at least five seconds, then resume without a time jump. Exercise Next while paused, including the last-to-first wrap.
3. Open the picker, change drivers, choose another course and race without a reset. Check that the sky, layout, driver colours and music switch together.
4. Finish three races. Retry Sunday Loop, advance from Moonlight Mile to Zigzag and reopen the picker from Zigzag. Compare the NES captures from `make play` in `build/play{,2,3}/` and the controller sequence in `tools/navigation.py`.
