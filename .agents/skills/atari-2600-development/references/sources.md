# Sources and how to use them

## Console hardware

- Steve Wright's [Stella Programmer's Guide](https://www.atariage.com/2600/programming/2600_101/docs/stella.html)
  ([scan](https://atarihq.com/danb/files/stella.pdf)) covers the TV frame,
  TIA objects, motion, controller latches and 6532 timer. Search for WSYNC,
  horizontal motion and the PIA. The guide uses PIA for the RIOT.
- [Atari 2600 specifications](https://www.astro.physik.uni-potsdam.de/~mwendt/2600scene/specs.html)
  collects the memory map, detailed register fields, controller wiring,
  audio divisors and cartridge switching tables. Compare the specific
  board before applying hotspot addresses.
- Andrew Davie's [horizontal positioning](https://www.randomterrain.com/atari-2600-memories-tutorial-andrew-davie-22.html)
  and [divide-by-15 method](https://www.randomterrain.com/atari-2600-memories-tutorial-andrew-davie-24.html)
  explain how instruction timing becomes a coordinate. Recount the actual
  addressing modes in the linked kernel.
- [TIA sound hardware analysis](https://www.biglist.com/lists/stella/archives/199703/msg00207.html)
  discusses polynomial sequences and divider behavior.
  [SpiceWare's effects tutorial](https://www.randomterrain.com/atari-2600-lets-make-a-game-spiceware-13.html)
  applies them to gameplay. For RGB decode sources see
  [hardware and look](hardware-and-look.md).

## Tools and measurements

- [cc65 Atari 2600 target](https://cc65.github.io/doc/atari2600.html)
  describes the default 4 KiB image, RAM and startup. Check the installed
  linker configuration against the actual map. See the [ca65 manual](https://cc65.github.io/doc/ca65.html)
  for assertions, scopes and addressing modes, or the
  [DASM project](https://dasm-assembler.github.io/) for DASM directives.
- The [Stella debugger manual](https://stella-emu.github.io/docs/debugger.html)
  lists pseudo-registers, conditional breakpoints, traps and symbol formats.
- The MAME Lua references cover [memory taps](https://docs.mamedev.org/luascript/ref-mem.html),
  [input fields](https://docs.mamedev.org/luascript/ref-input.html) and
  [screens](https://docs.mamedev.org/luascript/ref-devices.html).
  Verify machine names, clocks and visible rectangles against the installed
  build with `mame -listxml a2600` and `mame -listxml a2600p`.
  The timing and capture results in [debugging](debugging.md) are emulator
  measurements. Check demanding kernels on the intended hardware when available.
