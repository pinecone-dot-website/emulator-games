# Cycle counting and fixed delays

Source: <https://www.nesdev.org/wiki/Cycle_counting>, read from the wiki source (December 2026), plus the DMA figures from <https://www.nesdev.org/wiki/DMA>. Every number on this page was **measured in Mesen** (marker writes around the code, CPU cycle counter, described under Measuring below), and all of them match the wiki. Notes marked **(skill)** are this skill's.

For per-opcode cycle counts, look up the opcode in `.agents/skills/65xx-docs/references/opcodes-6502.md` (its 6502 base counts were machine-checked against Mesen). For the frame budget (29,780 cycles a frame, about 2,270 of vblank, 113⅔ a scanline), see `frame-and-nmi.md`.

## Rules of thumb

- Every instruction takes at least **2 cycles**.
- Each byte read or written adds **1 cycle**: the opcode, each operand byte, then any memory the instruction touches.
- Indexed **reads** that cross a page add **1 cycle** to fix the address high byte.
- Indexed **stores and read-modify-writes** always pay that cycle, crossing or not.
- Read-modify-write adds **1 cycle** for a dummy write during the modify step.
- Pushes add **1 cycle**. Pulls add **2** (the stack pointer is incremented first).
- Extra cycles usually do an extra read or write that doesn't change the result. **(skill)** On the NES those extra accesses can hit a register with side effects (reading `$2002`, `$2007` or `$4016`), so don't use indexed or read-modify-write instructions on PPU, APU or controller registers.

| Instruction                    | Cycles            | Bytes | Why                                             |
| ------------------------------ | ----------------- | ----- | ----------------------------------------------- |
| `sec`                          | 2                 | 1     | opcode, then the 2-cycle minimum                |
| `and #imm`                     | 2                 | 2     | opcode + operand                                |
| `lda zp`                       | 3                 | 2     | + the zero-page read                            |
| `sta abs`                      | 4                 | 3     | + 2 operand bytes + the write                   |
| `lda abs,x`                    | 4, **5** crossing | 3     | + 1 to fix the high byte on a page cross        |
| `sta abs,x`                    | 5                 | 3     | always takes the extra cycle                    |
| `asl zp`                       | 5                 | 2     | read + modify (dummy write) + write             |
| `lda (zp),y`                   | 5, **6** crossing | 2     | 2 pointer reads + the data read                 |
| `sta (zp),y`                   | 6                 | 2     | always takes the extra cycle                    |
| `pha` / `pla`                  | 3 / 4             | 1     | push +1, pull +2                                |
| `jsr` + `rts`                  | 12                | 4     | 6 + 6; `rts` also increments the pulled address |
| taken branch / crossing a page | 3 / **4**         | 2     | not taken: 2                                    |

**(skill)** Measured page-cross cases: `lda $02F0,x` with X = `$20` costs 5. `lda ($20),y` with Y = `$20` and the pointer at `$02F0` costs 6. A taken `bcc` from `$83FD` to `$8400` costs 4.

## Short fixed delays

A 1-cycle delay doesn't exist. Use `nop` for 2. Every 3-cycle delay is 2 bytes and has some catch. Longer delays combine these.

| Code                       | Cycles | Bytes | Side effects                                             |
| -------------------------- | -----: | ----: | -------------------------------------------------------- |
| `nop`                      |      2 |     1 |                                                          |
| `jmp *+3`                  |      3 |     3 |                                                          |
| `bcc *+2` (any `Bxx *+2`)  |      3 |     2 | Needs that flag in a known state, so the branch is taken |
| `bit zp`                   |      3 |     2 | Clobbers N, V, Z. Reads zp                               |
| `.byte $04, zp` (IGN zp)   |      3 |     2 | Reads zp. Unofficial (`unofficial-opcodes.md`)           |
| `nop` × 2                  |      4 |     2 |                                                          |
| `nop` + any 3-cycle delay  |      5 |     3 | That delay's side effect                                 |
| `clv` / `bvc *+2`          |      5 |     3 | Clears V (or `clc`/`bcc`, `sec`/`bcs`)                   |
| `nop` × 3                  |      6 |     3 |                                                          |
| `php` / `plp`              |      7 |     2 | Writes 1 byte of stack                                   |
| `nop` × 4                  |      8 |     4 |                                                          |
| `php` / `plp` / `nop`      |      9 |     3 | Writes 1 byte of stack                                   |
| `php` / `cmp zp` / `plp`   |     10 |     4 | Writes 1 byte of stack. Reads zp                         |
| `php` / `plp` / `nop` × 2  |     11 |     4 | Writes 1 byte of stack                                   |
| `jsr` to an existing `rts` |     12 |     3 | Writes 2 bytes of stack                                  |

## Delay loops (skill)

```asm
    ldx #N            ; 2
:   dex               ; 2 per pass
    bne :-            ; 3 taken, 2 on the last pass
                      ; total 5N + 1 cycles, N = 1..256 (N = 0 means 256)
```

Measured: N = 1, 10 and 100 give 6, 51 and 501. Nested, with `ldy #M` outside and the `ldx` loop plus `dey`/`bne` inside, the total is **M × (5N + 6) + 1**: M = 4 and N = 50 gave 1,025. Pad with the short delays above to hit an exact count.

**Page crossing:** if the `bne` and its target are on different pages, every taken pass costs 1 more, so the total becomes **6N**. Measured: a 10-pass loop with `dex` at `$xxFF` and `bne` on the next page took 60, not 51. Keep timed loops on one page. The check compares the address _after_ the `bne` with the loop start, the same rule the CPU uses. ld65 reports it at link time, which is when the addresses are known (tested: the error fires exactly when the `bne` ends at `$xxFF` or later):

```asm
delay_loop:
:   dex
    bne :-
    .assert >delay_loop = >*, error, "delay loop crosses a page"
```

## Clockslides: variable delays

A clockslide costs **a constant plus one cycle per byte executed**, whichever byte you enter it at. Built from `cmp`:

```asm
slide:  .byte $C9, $C9, $C9, $C9, $C5, $EA
; from slide+0: cmp #$C9 / cmp #$C9 / cmp $EA  = 6 bytes, 7 cycles
; from slide+1: cmp #$C9 / cmp #$C5 / nop      = 5 bytes, 6 cycles
```

Enter it with `jmp (ptr)` or the RTS trick (`jump-tables.md`) at `slide + k`, so the delay is chosen at run time. That's how to line up a raster write, or a sample's timing, to the cycle.

`cmp` wrecks the flags. Two fixes: substitute official instructions with the same lengths and timings that leave alone the state you need, or use unofficial opcodes that change nothing. Replace `$C9` with `$80` (or `$89`) and `$C5` with `$04`, `$44` or `$64`.

**(skill)** Measured, entering at offsets 0 to 4 through `jmp ($0022)`: both versions take **bytes executed + 1** cycles after the `jmp` (7, 6, 5, 4, 3), plus 5 for the `jmp` itself. Longer slides just repeat `$C9`/`$80`.

## What breaks a counted delay on the NES (skill)

- **DMC samples.** Each sample byte the DMC fetches halts the CPU for **3 or 4 cycles** (DMA page), at times your code doesn't control. Cycle-exact raster code and DMC playback don't mix, unless the DMC is what's timing you (its IRQ, `frame-and-nmi.md`).
- **OAM DMA:** 513 or 514 cycles, depending on whether it starts on an odd or even cycle. Do it before the timed part of NMI, not inside it.
- **Interrupts.** An NMI or IRQ arriving during a timed loop adds its whole handler. `sei` blocks IRQs, but nothing blocks NMI: either finish timed code before the next NMI can arrive, or run it inside the NMI or IRQ handler, where the timing is known.
- **Page crossings** in branches and indexed reads, as above. Use `.assert` to keep them from appearing after an edit.
- **NTSC and PAL differ.** A scanline is 113⅔ CPU cycles on NTSC and 106 9⁄16 (341 dots ÷ 3.2) on PAL (`hardware.md`). Counted code is per-region.

## Measuring (skill)

Don't trust a hand count for anything timed: measure it. In Mesen's test runner, bracket the code with writes to an unused address and read the CPU cycle counter in Lua:

```asm
    sta $6F10          ; start marker (no flags changed)
    ; ... code under test ...
    sta $6F11          ; end marker
```

```lua
local s = 0
emu.addMemoryCallback(function() s = emu.getState()["cpu.cycleCount"] end, emu.callbackType.write, 0x6F10, 0x6F10)
emu.addMemoryCallback(function() print(emu.getState()["cpu.cycleCount"] - s - 4) end, emu.callbackType.write, 0x6F11, 0x6F11)
```

The `- 4` removes the end marker's own `sta abs`. Run it with `Mesen --testRunner script.lua game.nes`. To see where a write lands in the scanline (PPU dot), rather than how long code takes, use `scripts/mesen-timing.py` and the technique in `debugging.md`. `.agents/skills/65xx-docs/scripts/verify_6502.py` uses this harness to time every opcode.

## Generators and longer delays

- [Fixed cycle delay](https://www.nesdev.org/wiki/Fixed_cycle_delay): the shortest code for each fixed count.
- [Delay code](https://www.nesdev.org/wiki/Delay_code): delays chosen at run time.
- [Bisqwit's delay code vending machine](https://bisqwit.iki.fi/utils/nesdelay.php): generates the shortest routine for a given count and constraints.
- [6502 vdelay](https://github.com/bbbradsmith/6502vdelay): a ca65 routine that delays a run-time number of cycles.
