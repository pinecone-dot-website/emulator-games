# Sources and how to use them

## Machines and formats

- The comp.sys.sinclair [48K technical reference](https://worldofspectrum.org/faq/reference/48kreference.htm)
  covers port $FE, display layout, tape blocks, interrupts, memory and
  I/O contention. Check the instruction examples for per-access delays.
- The [128K technical reference](https://worldofspectrum.org/faq/reference/128kreference.htm)
  separates the original 128K/+2 and +2A/+3. Check bank numbers, LOCK,
  BANKM, the shadow display and the extra $1FFD paging modes.
- The [Z80 reference](https://worldofspectrum.org/faq/reference/z80reference.htm)
  covers interrupt behaviour, flags and instruction quirks.
  The [peripherals guide](https://www.worldofspectrum.net/faq/reference/peripherals.htm)
  describes Kempston and Sinclair joystick wiring.
- The [AY register reference](https://sinclair.wiki.zxnet.co.uk/wiki/AY-3-8912)
  covers chip clock, addressing, channel controls and the shared I/O port.
  See [hardware and look](hardware-and-look.md) for palette and shader references.
- The [file format reference](https://worldofspectrum.org/faq/reference/formats.htm)
  distinguishes TAP blocks, SNA stack conventions and Z80 snapshot versions.
  Inspect the machine ID and page data before assuming a memory layout.

## Tools

- [SjASMPlus manual](https://z00m128.github.io/sjasmplus/documentation.html)
  covers raw output, labels, DEVICE and SAVESNA. The
  [source repository](https://github.com/z00m128/sjasmplus) has build instructions.
- [SkoolKit commands](https://skoolkit.ca/docs/skoolkit/commands.html)
  documents bin2tap.py, tap2sna.py, tapinfo.py, snapinfo.py and trace.py.
  Check simulated LOAD options when a custom tape loader fails.
- [z88dk Spectrum target](https://github.com/z88dk/z88dk/wiki/Platform---Sinclair-ZX-Spectrum)
  describes the classic runtime, library choices and tape packaging.
- MAME Lua references cover [input fields](https://docs.mamedev.org/luascript/ref-input.html),
  [memory spaces](https://docs.mamedev.org/luascript/ref-mem.html) and
  [screens](https://docs.mamedev.org/luascript/ref-devices.html).
  Verify slot names and media against the installed driver with
  `mame spectrum -listslots` and `mame spec128 -listmedia`. The crop,
  input masks and audio checks in this skill were tested with MAME 0.289.
