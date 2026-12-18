# cc65 standard library: what to call, what it costs

Source: the cc65 function reference, https://cc65.github.io/doc/funcref.html (read December 2026). It documents cc65's current development version. Notes marked **(skill)** are this skill's. They were checked against the installed toolchain or measured in Mesen. Apple II specifics are in `apple2-development/references/c-and-cc65.md`.

## Check the installed version first (skill)

Homebrew's cc65 is **2.19, and its binaries print `V2.18`**. The web reference is newer than that, so some of what it lists is not installed:

| In the web reference                                                              | Installed 2.19                            |
| --------------------------------------------------------------------------------- | ----------------------------------------- |
| `lz4.h` `decompress_lz4`, `zlib.h` `inflatemem`                                   | Yes                                       |
| `lzsa.h` (`decompress_lzsa1/2`), `zx02.h` (`decompress_zx02`, `_fast`)            | **No**: `Include file 'lzsa.h' not found` |
| `apple2.h` `waitvsync`, `get_tv`, `beep`, `allow_lowercase`; IIgs speed functions | **No**: `Call to undefined function`      |
| `apple2.h` `videomode`                                                            | Only in `apple2enh.h`                     |
| `nes.h` `waitvsync`, `get_tv`; `cc65.h` `mul20`/`mul40`/`_sin`/`_cos`; `6502.h`   | Yes                                       |

Before you rely on a function, run `grep -n name /opt/homebrew/share/cc65/include/*.h`. To list everything a target ships, run `ar65 t /opt/homebrew/share/cc65/lib/nes.lib`.

## Rules from the reference that bite

- **Most functions are fastcall-only:** "it may only be used in presence of a prototype." Always include the header. Without it, cc65 2.19 stops with `Error: Call to undefined function` (checked).
- **Callbacks must be `__fastcall__` too.** This covers the compare function for `qsort` and `bsearch`.
- **`rand()` starts as if `srand(1)` was called,** so a fresh boot always gives the same sequence. Measured: the first value is 13492, every run. `_randomize()` seeds from "fast changing hardware events", which on a console reset is not much entropy. **(skill)** For a game, seed with `srand(frame_counter)` when the player first presses Start.
- **`PEEK` and `POKE` are macros** that compile to a plain `lda`/`sta`. With `PEEKW` and `POKEW`, the order of the two byte accesses is unspecified. Don't use them on registers where order matters, such as `$2006`.
- **`itoa`/`utoa`/`ltoa`/`ultoa`** don't check for buffer overflow. `itoa(INT_MIN)` is undefined.
- **`memcpy` with overlapping areas is undefined.** `memmove` handles overlap and costs more.
- **`abs(INT_MIN)` is undefined.**
- **`set_irq(handler, stack, size)`** installs a C-level IRQ handler. A stub saves the runtime's zero page and switches to the stack you give it. The handler returns `IRQ_HANDLED` or `IRQ_NOT_HANDLED`. **(skill)** On the NES, a C handler is far too slow for scanline-timed writes (MMC3, MMC5). Write those IRQ handlers in assembly.
- **`getcpu()`** returns `CPU_2A0x` (7) on the NES: measured in Mesen.
- **`get_tv()`** returns `TV_NTSC` (0), `TV_PAL` (1) or `TV_OTHER` (2). It read 0 in Mesen's NTSC mode.
- **`_sin(x)`/`_cos(x)`** take degrees 0-360 and return 8.8 fixed point (`$0100` = 1.0, `$FF00` = -1.0). Measured: `_sin(30)` = 128 and `_sin(270)` = -256.

## Cost on the NES (skill)

Measured with installed cc65 2.19, `cl65 -t nes -O`, in Mesen. ROM bytes are the growth of `STARTUP+ONCE+CODE+RODATA+DATA` when one call is added to an empty `main`. That includes the call site and any runtime helpers it drags in. Cycles were measured by reading Mesen's CPU cycle count on writes before and after the call. Budget: a frame is 29,780 cycles (NTSC) and vblank is about 2,270.

| Call                                  | ROM bytes | Cycles                              | Use it?                                                 |
| ------------------------------------- | --------: | ----------------------------------- | ------------------------------------------------------- |
| `rand()` / `srand()` / `_randomize()` |  ~60 each | ~65                                 | Fine. Result is 0 to `RAND_MAX` (`0x7FFF`)              |
| `mul40(b)` / `mul20(b)`               |        45 | ~75                                 | Fine: 8-bit × 40 to 16-bit, for row offsets             |
| `umul8x8r16(a, b)`                    |        85 | ~240                                | Better than `int * int` (187 B, ~310)                   |
| `_sin(x)` / `_cos(x)`                 |       185 | ~65                                 | Fine: table lookup                                      |
| `v / 10`, `v % 10` (unsigned)         |  136, 152 | ~600 (division)                     | Avoid per object per frame                              |
| `utoa(v, buf, 10)`                    |       207 | ~2,370                              | Once per change, not per frame                          |
| `memset(p, 0, 256)`                   |       130 | ~2,360 (~9/byte)                    | Fine outside vblank                                     |
| `memcpy(d, s, 256)`                   |       118 | ~4,170 (~16/byte)                   | Fine outside vblank                                     |
| `decompress_lz4(src, dst, 284)`       |       417 | ~6,270 (~22/byte)                   | Yes, for level data into RAM                            |
| `inflatemem(dst, src)`, 284 bytes out |       577 | **~77,000** (~270/byte, 2.6 frames) | Only behind a loading screen                            |
| `waitvsync()`                         |         8 | up to a frame                       | Fine                                                    |
| `joy_install` + `joy_read`            |       171 | not timed                           | With neslib, use `pad_poll` instead                     |
| `malloc(n)`                           |       313 | not timed                           | No: there's no heap worth having in 2 KB                |
| `qsort(...)`                          |     1,108 | not timed                           | Rarely: an insertion sort over a few objects is smaller |
| `cprintf` / `sprintf`                 |    ~1,960 | not timed                           | No: pulls in the whole printf engine                    |

The compressed test data was very repetitive, so expect slower runs on real data. `inflatemem` builds its Huffman tables on every call, so small inputs don't make it cheaper.

## Decompression (skill)

Both decompressors write to CPU RAM and read back from their own output, so they can't write straight to VRAM. Decompress into RAM (the 2 KB, or 8 KB of WRAM), then copy to the PPU with rendering off or in vblank-sized pieces (`chr-rom-vs-ram.md`).

- **LZ4:** `decompress_lz4(src, dst, size)` takes a raw LZ4 _block_. It has no length field, so pass the uncompressed size yourself. The `lz4` CLI writes a frame instead. Its legacy format is the block behind an 8-byte header:
  ```sh
  lz4 -l -12 -f level.bin build/level.lz4l && tail -c +9 build/level.lz4l > build/level.lz4
  ```
  Verified: 284 bytes became 81, and decompressing in Mesen matched the original. This works for inputs under 8 MB (one block). The reference also suggests `LZ4_compress_HC` at level 16.
- **DEFLATE:** `inflatemem(dst, src)` takes raw DEFLATE with no zlib or gzip header, and returns the decompressed length. Make the data with `zlib.compressobj(9, zlib.DEFLATED, -15)` in Python. It compresses better (284 bytes to 80 here) but is about 12× slower than LZ4.
- **The newer decompressors:** LZSA1 is the fastest and ZX02 the smallest. They need a cc65 newer than 2.19. Until then, use LZ4, or a hand-written asm decompressor (see `chr-rom-vs-ram.md` for other options).

## The stock `nes` runtime (skill)

`cl65 -t nes` with no custom config links cc65's own `crt0` and `nes.cfg`. It is enough for a quick experiment, and the `conio` functions work. In Mesen, `clrscr`, `gotoxy`, `cputs` and `cprintf` drew text using the built-in 4 KB font (`NESfont`). The writes go through a buffer the runtime's NMI uploads. The catches:

- `nes.cfg` puts `DATA`, `BSS` and the heap in **8 KB of WRAM at `$6000`**, and the header sets the battery bit (`flags6 = $03`). Ordinary NROM boards don't have that WRAM.
- Its zero page is `$02-$1B`, only 26 bytes. `$0200-$04FF` is the conio PPU buffer, and the C stack is `$0500-$07FF`.
- It has no OAM DMA, palette control or sprite helpers. TGI (`nes_64_56_2_tgi`) is a 64×56 block-graphics driver.

For a game, use neslib's crt0 and a project linker config (`c-and-cc65.md`).

## Headers worth knowing on the NES

- `nes.h`: the `PPU`/`APU` register structs (`PPU.control`, `APU.pulse[0].control`, ...), `JOYPAD[2]`, `waitvsync()`, `get_tv()`, and the `JOY_*` masks for the stock joystick driver.
- `6502.h`: `SEI()`, `CLI()`, `BRK()` (macros inlining one instruction), `getcpu()`, `set_irq`/`reset_irq`, `set_brk`, and `_sys(&regs)` for calling an address with register values.
- `peekpoke.h`: `PEEK`, `POKE`, `PEEKW`, `POKEW`.
- `cc65.h`: `mul20`, `mul40`, `umul8x8r16`, `imul8x8r16`, `umul16x8r32`, `umul16x16r32`, `udiv32by16r16`, `_sin`, `_cos`.
- `stdlib.h`: `rand`, `srand`, `_randomize`, `div`, `abs`, `itoa`/`utoa`, `qsort`, `bsearch`, `_swap(p, q, n)` (non-overlapping), and `_heapmemavail` (this returns total free heap, not the largest block, so `malloc` can still fail).
- `string.h`: the usual set, plus `bzero` and `strqtok`. Every `mem*`/`str*` function takes a 16-bit `size_t`.
- `lz4.h`, `zlib.h`: see Decompression.

Skip these on the NES. The file functions don't even link: `fopen` gives `Unresolved external '_open'` and `opendir` gives `'_opendir'`. `em.h`, `mouse.h` and `serial.h` drive hardware a stock NES doesn't have. `time.h`'s `clock` and `sleep` do link, but count frames instead.
