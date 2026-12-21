# Where to look

Compiled 2026-12 from memory of the standard references, not fetched unless noted; check a link before quoting it to the user. Most of the Apple manuals below are scanned on archive.org and on the Asimov archive (https://www.apple.asimov.net/documentation/).

## Hardware and firmware

- _Apple IIe Technical Reference Manual_ (Apple, 1985): the soft switches, aux memory, 80 columns, vertical blank. The single most useful book. For the II/II+ use the _Apple II Reference Manual_; the IIc has its own _Apple IIc Technical Reference Manual_.
- _Understanding the Apple II_ and _Understanding the Apple IIe_, Jim Sather: the video timing, floating bus, and why artifact color works, cycle by cycle.
- _Apple II Monitors Peeled_ and the firmware listings in the reference manuals: ROM entry points.

## Graphics and games

- _Apple Graphics & Arcade Game Design_, Jeffrey Stanton (1982): hi-res layout, pre-shifted sprites, page flipping, collision, game loops. Written for exactly this job.
- William H. DeWitt, _HiRes/Double HiRes Graphics for the Apple IIc and Apple II Family_ (Wiley, 1986): Applesoft hi-res, shape tables, Beagle Graphics `&` commands, picture converters. Fetched Dec 2026: https://archive.org/details/hdhgfta2c (text: https://archive.org/stream/hdhgfta2c/HiResDoubleHiResGraphics_djvu.txt). Condensed, with corrections, in `applesoft-graphics.md`; the rest of the book is 1986 software tours and how to photograph a monitor. The OCR garbles listings (`0` as `O`, `$` as `S`): check a page image, `https://archive.org/download/hdhgfta2c/page/n<N>_w900.jpg` (N is the printed page plus an offset that drifts: n59 is p. 46, n170 is p. 155; read the number printed on the scan), before trusting a number.
- Roger Wagner, _Assembly Lines: The Complete Book_ (Softalk columns): 6502 on the Apple II from zero.

## Disks and operating systems

- _Beneath Apple DOS_ (Worth & Lechner): DOS 3.3 internals, RWTS, the disk format.
- _Beneath Apple ProDOS_: the MLI, file types, the block format.
- _ProDOS 8 Technical Reference Manual_: MLI calls (https://prodos8.com/docs/techref/).
- ProDOS 2.4.x: https://prodos8.com

## Tools

- cc65 Apple II docs: https://cc65.github.io/doc/apple2.html and https://cc65.github.io/doc/apple2enh.html; the headers `apple2.h`, `apple2enh.h`, `tgi.h` in `/opt/homebrew/share/cc65/include/`; samples in `/opt/homebrew/share/cc65/samples/`.
- AppleCommander: https://applecommander.github.io/
- MAME Apple II driver notes: https://docs.mamedev.org/
- py65 (the headless runner's CPU): https://github.com/mnaberez/py65

## Community

- comp.sys.apple2 (Usenet / Google Groups) and its FAQ.
- KansasFest (annual Apple II conference) talks on YouTube.
- 6502.org for 6502 techniques shared with the NES and C64 world.
- 4am's work and the Apple II preservation community for disk formats and loaders.
