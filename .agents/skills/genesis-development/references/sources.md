# Where to look

Compiled 2026-12 from memory of the standard references, not fetched, except where an entry says it was read; check a link before quoting it to the user.

## Best starting points

- **Plutiedev** (https://plutiedev.com): practical, accurate articles on everything in this skill: VDP commands, DMA, sprites, controllers including 6-button and mouse, Z80 and YM2612, the header, TMSS, region checks. The first place to look.
- **SGDK** (https://github.com/Stephane-D/SGDK): the `sample/` folder, the `inc/` headers (the API docs live in the comments), and the wiki. SGDK's Discord is very active.
- **SpritesMind forums** (https://gendev.spritesmind.net/forum/): decades of hardware research threads; search here for any odd VDP behavior.

## Hardware documents

- _Genesis Technical Overview_ and _Genesis Sound Software Manual_ (Sega, confidential; Nemesis's repaired HTML edition): **read in full 2026-12-18** and folded into these references, cited as "Sega manual §n". Its map, the facts it added and its errors (with the YM2612 operator order measured in MAME) are in `sega-manual.md`. Scans are also on Sega Retro (https://segaretro.org).
- Charles MacDonald's _Sega Genesis VDP documentation_ (genvdp.txt): the classic community VDP reference; DMA, timing, sprite limits.
- Nemesis and Eke's VDP and YM2612 research on SpritesMind (sprite masking rules, DMA bandwidth tables, FIFO behavior).
- _MC68000 Programmer's Reference Manual_ (Motorola/NXP): the instruction set, cycle counts, exceptions.
- _YM2612 Application Manual_ (Yamaha OPN2) and the Sega sound documentation on Sega Retro.

## Tutorials

- Matt Phillips, "Big Evil Corporation" Mega Drive assembly tutorials (blog series): an assembly game from zero.
- ChibiAkumas 68000 tutorials (https://www.chibiakumas.com/68000/): 68000 assembly with Genesis-specific lessons.
- Ohsat Games SGDK tutorials (https://www.ohsat.com/tutorial/): step-by-step SGDK games (Pong, platformer, shmup).

## Tools

- MAME docs: https://docs.mamedev.org/ (Lua scripting reference under "MAME Lua"; debugger commands under "MAME Debugger").
- BlastEm: https://www.retrodev.com/blastem/
- Furnace tracker: https://github.com/tildearrow/furnace
- Echo sound driver: https://github.com/sikthehedgehog/Echo
- GNU as m68k options (`--register-prefix-optional`, `--bitwise-or`): https://sourceware.org/binutils/docs/as/M68K_002dOpts.html

## Disassemblies (to see how commercial games did it)

- Sonic Retro disassemblies (https://github.com/sonicretro): Sonic 1-3 source in asm68k syntax, with the SMPS sound driver and the classic VDP techniques.
