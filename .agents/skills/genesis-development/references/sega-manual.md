# Sega's Genesis manual: what's in it, and its errors

The official documentation: **"Genesis Technical Overview"** (system and VDP) plus the **"Genesis Sound Software Manual"** (Z80, YM2612, PSG). Marked "CONFIDENTIAL, property of Sega". The copy read here is the HTML edition "Edited by Nemesis – corrupted images repaired" (`sega2f.htm`, dated November 2000, from the user's `~/Downloads/sega2fhtml.rar`). It is **not** copied into this repo: the facts are folded into the other references, cited as "Sega manual §chapter.section" (for example §2.7 is chapter 2, VDP, section 7, DMA).

Extracting the archive needs `unar` (`brew install unar`). macOS's `bsdtar` lists it, but writes zero-filled files without an error.

## Map of the document

| Part                      | Covers                                                                                                                               | Folded into                     |
| ------------------------- | ------------------------------------------------------------------------------------------------------------------------------------ | ------------------------------- |
| Overview                  | Hardware summary: CPUs, VDP, sound chips, ports                                                                                      | `hardware.md`                   |
| 1. Memory map             | 68000 map, Z80 map, I/O, control and VDP areas (as figures)                                                                          | `hardware.md`                   |
| 2. VDP §1-§4              | Display modes, line counts, structure, the three interrupts, ports, status bits, HV counter                                          | `vdp.md`, `frame-and-vblank.md` |
| 2. VDP §5 registers       | All 24 registers, bit by bit                                                                                                         | `vdp.md` (matched, no changes)  |
| 2. VDP §6 access          | Address commands, byte writes and odd addresses, CRAM/VSRAM access, per-line access slots, FIFO wait, HV counter                     | `vdp.md`, `frame-and-vblank.md` |
| 2. VDP §7 DMA             | The three DMA kinds with byte-order tables, the ROM-source rule, transfer capacity per line                                          | `vdp.md`                        |
| 2. VDP §8-§13             | Scroll sizes and tables, window, sprites, priority, shadow/highlight, palette, interlace                                             | `vdp.md`                        |
| 3. 8/16-bit compatibility | Master System mode differences (no BIOS, no FM unit)                                                                                 | not needed for Genesis games    |
| 4. I/O                    | Version register, the three ports' data, control and serial registers, memory mode, Z80 bus request and reset, bank register         | `hardware.md`                   |
| 5. VRAM mapping           | Table sizes; example layouts for H32 and H40                                                                                         | `vdp.md`                        |
| Appendix                  | Sega's DMA routine, the TMSS code ("U.S. security software"), the ROM header rules, the checksum program, development-hardware notes | `vdp.md`, `hardware.md`         |
| Sound Software Manual     | Z80 map and start-up, YM2612 concepts and every register, timers, a tested init and piano note, PSG                                  | `sound.md`, `hardware.md`       |

**Missing from this edition:** the sprite chapter's text (§10: position, attribute, size, per-line ability). Only its table of contents entries and one figure survive. `vdp.md`'s sprite section comes from community documentation instead.

## Errors and gaps in the manual

| Manual says                                                                      | Actually                                                                        | How we know                                            |
| -------------------------------------------------------------------------------- | ------------------------------------------------------------------------------- | ------------------------------------------------------ |
| YM2612 per-operator registers are operators 1, 2, 3, 4 at `+0`, `+4`, `+8`, `+C` | **1, 3, 2, 4**: `$34` is operator 3, `$38` operator 2                           | **Measured in MAME** (2026-12-18): see `sound.md`      |
| PAL: 312 lines a frame, 98 lines of retrace with 224 visible (82 with 240)       | 313 lines (49.70 Hz = 53.203424 MHz ÷ 3420 ÷ 313). 312 − 224 would be 88 anyway | Arithmetic; `hardware.md` timing table                 |
| Window name table base "designated by REG. #13"                                  | Register 3 (register 13 is the H-scroll table)                                  | The manual's own register chapter                      |
| Z80 bank register "writing 9 times in 0 bit of 8000"                             | `$6000`                                                                         | The manual's own Z80 map and the Sound Software Manual |
| Channel 3 special mode: operator 1 in `$A2/$A6` (page 13) or `$A7/$A6` (page 22) | Contradicts itself. Check a current reference before using special mode         | Not tested here                                        |
| SSG-EG (`$90+`) is "proprietary, set to 0"                                       | A documented envelope-looping mode; 0 is still the safe default                 | Community YM2612 documentation                         |
| Z80 interrupt "generated 16ms period and 64ms length"                            | Read as about 16.7 ms (once a frame) and 64 µs; the units are garbled           | Not tested here                                        |
| Version register: "present hardware version is $0"                               | True when written; TMSS consoles report non-zero                                | Why the TMSS code checks it                            |
| Version register bit 5: FDD unit connected                                       | Expansion port device: the Sega CD in practice                                  | Later hardware                                         |
| H-scroll table "980 bytes in V30"; H40 example "2K bytes from `$AC00`"           | 960 bytes (240 lines × 4) and 1 KB                                              | Arithmetic                                             |

Everything else checked against the skill agreed with it. That covers the register bit layouts, the per-line access and DMA figures (16/18 and 167/205), the command words, the sprite limits in the status-bit description (over 16 in H32, over 20 in H40), the header layout and the TMSS code.
