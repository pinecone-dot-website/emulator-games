# Sources and how to use them

## Hardware

- Christian Bauer's [VIC-II article](https://www.cebix.net/VIC-Article.txt)
  covers chip revisions, graphics modes, sprite DMA, priority, bad lines
  and timing diagrams. Check the chip revision above a diagram before
  transferring cycle numbers.
- Commodore's *Programmer's Reference Guide* covers
  [graphics](https://www.commodore.ca/wp-content/uploads/2018/11/c64-programmers_reference_guide-03-programming_graphics.pdf)
  and [I/O](https://www.commodore.ca/wp-content/uploads/2018/11/c64-programmers_reference_guide-06-input_output_guide.pdf).
  Use its BASIC examples to check which registers a setup touches.
- The [Ultimate C64 memory map](https://www.pagetable.com/c64ref/c64mem/)
  and [ROM disassembly](https://www.pagetable.com/c64ref/c64disasm/)
  help trace startup, zero-page ownership, vectors and IRQ exits.
- C64-Wiki has focused tables for
  [CPU banking](https://www.c64-wiki.com/wiki/Bank_Switching),
  [VIC banks](https://www.c64-wiki.com/wiki/VIC_bank),
  [sprites](https://www.c64-wiki.com/wiki/Sprite),
  [CIA registers](https://www.c64-wiki.com/wiki/CIA),
  [control ports](https://www.c64-wiki.com/wiki/Control_Port) and
  [SID](https://www.c64-wiki.com/wiki/SID).
- For RGB previews see [Pepto's PAL values](https://pixelflipbook.com/commodore-64-palette)
  and the [VICE palette options](https://vice-emu.sourceforge.io/vice_7.html).
  Keep index-based tests separate from emulator-specific RGB tests.

## Formats, tools and verification

- Read [cartridge startup](https://www.c64-wiki.com/wiki/Cartridge)
  alongside the [CRT format](https://www.computerbrains.com/crtformat.htm).
  The former describes what the CPU sees and the latter describes the file.
- Check the [cc65 C64 target](https://cc65.github.io/doc/c64.html)
  against the installed `cfg/c64.cfg`, `include/c64.h` and
  `include/joystick.h`. The installed version determines the actual layout.
- [VirtualC64](https://github.com/dirkwhoffmann/virtualc64) supplies the core.
  The runner targets the checkout described in [toolchain-macos.md](toolchain-macos.md).
  If its API changes, check `Core/VirtualC64.h` for frame stepping and input,
  `Core/Infrastructure/Thread.cpp` for pause timing, and
  `Core/Misc/RegressionTester/RegressionTester.cpp` for PRG loading and texture layout.
- The VICE manual documents [autostart settings](https://vice-emu.sourceforge.io/vice_6.html)
  and [C64 cartridge options](https://vice-emu.sourceforge.io/vice_7.html).
