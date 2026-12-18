# 6502 assembly optimisations

Source: https://www.nesdev.org/wiki/6502_assembly_optimisations, read from the wiki source (December 2026). Code is converted to ca65 syntax (`.byte`/`.word`, `jmp (ptr)`, `asl a`). Savings are the wiki's; they were rechecked against 6502 cycle counts and hold. Notes marked **(skill)** are this skill's, mostly NES-specific hazards the wiki doesn't spell out. Related wiki pages: [Synthetic instructions](https://www.nesdev.org/wiki/Synthetic_instructions), [RTS Trick](https://www.nesdev.org/wiki/RTS_Trick), [Identity table](https://www.nesdev.org/wiki/Identity_table).

## When it matters on the NES (skill)

- **Vblank is ~2,270 CPU cycles (NTSC)** and OAM DMA takes 513. NMI code is the first place cycles pay off: see `frame-and-nmi.md`.
- **Raster and IRQ code is timed, not just fast.** Any change to a timed path moves every write after it. Re-measure with `scripts/mesen-timing.py` (or the cycle harness in `cycle-counting.md`) after optimising it, and keep timing loops from crossing pages (`mappers.md`, MMC3 notes).
- **Page-crossing penalties** decide whether a "saving" is real: `abs,X`, `abs,Y` and `(zp),Y` reads cost +1 cycle when the index crosses a page; a taken branch costs +1, or +2 if it lands in another page. Read-modify-write (`inc abs,X`) and stores always pay the extra cycle.
- **In C** (`c-and-cc65.md`) none of this applies to the compiler's output directly, but it does to `__fastcall__` assembly helpers, which is where hot code should live.

## Quick index

| Trick                                              | Saves                                          | Costs                              |
| -------------------------------------------------- | ---------------------------------------------- | ---------------------------------- |
| Tail call: `jmp` instead of `jsr` + `rts`          | 9 cycles, 1 byte                               | —                                  |
| Split word tables into low/high byte tables        | 4 cycles, 2 bytes                              | source readability                 |
| RTS trick for jump tables                          | 6 bytes, 1 cycle (abs temp); 4 bytes (zp temp) | 1 cycle with a zp temp             |
| Inline a subroutine called once                    | 12 cycles, 4 bytes                             | structure                          |
| `bit var` to test bits 7 and 6                     | A untouched                                    | —                                  |
| Skip `clc`/`sec` when carry is known               | 2 cycles, 1 byte                               | —                                  |
| Test bits with `asl`/`lsr` + branch                | 1 byte per test                                | A                                  |
| `bit` on an opcode byte as an AND mask             | 2 cycles, 3 bytes                              | —                                  |
| `eor` instead of `cmp` (carry kept)                | 7 cycles, 3 bytes                              | A                                  |
| `eor #$FF` + `and` for "all bits set" (carry kept) | 7 cycles, 3 bytes                              | A                                  |
| Opposite rotates instead of many shifts            | cycles and bytes                               | garbage bits                       |
| Loop counters that end on a flag (no `cpx`)        | 2 cycles, 2 bytes                              | —                                  |
| Skip `cmp` for 0, -1, 1, 2                         | 1-2 bytes                                      | a register                         |
| EOR blend for bitfields                            | operations                                     | —                                  |
| Identity table instead of a temp                   | 2 cycles                                       | 256 bytes of ROM                   |
| Table for `<< 4`                                   | 4 cycles                                       | 16 bytes, X                        |
| Stack instead of a temp                            | 2 bytes (zp temp)                              | 1 cycle                            |
| Inline argument lists after `jsr`                  | bytes, if used often                           | cycles                             |
| Branch on a known flag instead of `jmp`            | 1 byte                                         | —                                  |
| BIT trick: multiple entry points                   | bytes                                          | **(skill)** PPU register hazard    |
| RMW on read-only tables                            | 1-2 bytes                                      | **(skill)** mapper register hazard |

## Faster and smaller

### Tail call

A subroutine that ends with `jsr X / rts` can end with `jmp X` instead. **9 cycles, 1 byte.**

```
my_sub:
    lda foo
    sta bar
    jmp some_routine         ; was: jsr some_routine / rts
```

### Split word tables

Store pointer tables as separate low-byte and high-byte tables, so the index needs no `asl`. **4 cycles, 2 bytes**, and **(skill)** the table can hold 256 entries instead of 128.

```
    ldx index                ; was: lda index / asl a / tax
    lda ptr_lo,x
    sta ptr
    lda ptr_hi,x
    sta ptr+1

ptr_lo: .lobytes target1, target2, target3
ptr_hi: .hibytes target1, target2, target3
```

ca65's `.lobytes`/`.hibytes` build both tables from one list.

### RTS trick for jump tables

Push the target and `rts` to it instead of `jmp (ptr)`. Each table entry must be **target − 1**, because `rts` adds 1.

All the jump-table variants, with measured costs, are in `jump-tables.md`.

```
    ldx state
    lda handlers_hi,x
    pha
    lda handlers_lo,x
    pha
    rts

handlers_lo: .lobytes state_title-1, state_play-1, state_pause-1
handlers_hi: .hibytes state_title-1, state_play-1, state_pause-1
```

**6 bytes and 1 cycle** saved if the temp was outside zero page; **4 bytes saved, 1 cycle lost** if it was in zero page. It also frees the temp and is reentrant, so NMI and IRQ handlers don't need their own pointer variables. Don't use it at peak stack depth.

Combined with a tail call: push the target, then `jmp other_routine`. `other_routine`'s `rts` goes to the table target, whose `rts` returns to the original caller. **9 more cycles, 1 more byte.** The wiki's example: mixing input into the RNG before dispatching on game state. The pushes happen first, so `other_routine` may change the index, but it must leave the stack balanced: it returns through the pushed address.

### Inline a subroutine called once

A routine called from one place can be inlined (a ca65 `.macro`, or `static inline` in C). **12 cycles, 4 bytes.** In a loop, inlining can push a branch target past the ±128-byte limit.

### Test the top two bits

```
    bit var                  ; N = bit 7, V = bit 6; A unchanged
```

or `lda var / asl a` (C = bit 7, N = bit 6). `bit PPUSTATUS` is how vblank (bit 7) and sprite 0 hit (bit 6) get polled.

### Skip clc/sec when carry is known

- Carry known **clear** before `adc #n`: no `clc`.
- Carry known **set** before an add: `adc #n-1`.
- Carry known **clear** before a subtract: `sbc #n-1`, or `adc #<-n`.

### Test bits by shifting

Decreasing order, A kept: `bmi bit7` / `cmp #$40` / `bcs bit6` / `cmp #$20` / `bcs bit5` ... (each `cmp` is valid because the higher bits are known clear by then).

Decreasing order, A destroyed: `bmi bit7` / `asl a` / `bmi bit6` / `asl a` / `bmi bit5` ... **1 byte per test.**

Increasing order, A destroyed: `lsr a` / `bcs bit0` / `lsr a` / `bcs bit1` ...

### BIT against an opcode as an AND mask

`bit` has no immediate mode, but any byte in ROM with the right bits works as the operand. The `bmi` opcode is `$30`:

```
    lda foo
    bit mask_30              ; Z = ((A & $30) == 0); A unchanged
    beq bits_clear
    ...
mask_30:
    bmi somewhere            ; opcode $30
```

**2 cycles, 3 bytes** over `and #$30` plus reloading A. **(skill)** A labelled `.byte $30` in RODATA does the same job and survives edits better.

### Equality test that keeps carry

```
    eor my_val               ; was: php / cmp my_val / beq / plp ...
    beq equal                ; A destroyed; eor my_val again restores it
```

**7 cycles, 3 bytes** with A destroyed. With A restored by a second `eor`: 3 cycles saved, 1 byte more.

### "All of these bits set" test that keeps carry

```
    eor #$FF
    and #%11000011           ; zero only if bits 7, 6, 1 and 0 were all set
    beq all_set
```

**7 cycles, 3 bytes** over `php / and / cmp / beq / plp`.

### Opposite rotates instead of many shifts

Top 3 bits into the bottom 3, other bits don't matter: 4 × `rol a` instead of 5 × `lsr a`. Each `rol` moves the old carry in, so bits 7-3 are garbage.

```
    lda value                ; 76543210 c
    rol a                    ; 6543210c 7
    rol a
    rol a
    rol a                    ; 3210c765: bits 2-0 = old bits 7-5
```

Same for 5 × `asl` → 4 × `ror`. Bottom 2 bits into the top 2: 3 × `ror a` + `and #$C0` instead of 6 × `asl a`.

### Loops that end on a flag

Choose the counter's range so `inx`/`dex` sets the flag the branch needs, and drop the `cpx #n`. **2 cycles, 2 bytes** per iteration's compare.

| Counter runs                      | Loop end           |
| --------------------------------- | ------------------ |
| X up to 127 (from 0-127 or 255)   | `inx` / `bpl loop` |
| X up to 255                       | `inx` / `bne loop` |
| X down to 1                       | `dex` / `bne loop` |
| X down to 0 (from 0-128)          | `dex` / `bpl loop` |
| X down to 128 (from 129-255 or 0) | `dex` / `bmi loop` |

Offset the array base so the counter can end on 0:

```
    ; copy my_array[10..13] to $2007
    ldx #256 - 4
:   lda my_array + 10 - (256 - 4),x
    sta PPUDATA
    inx
    bne :-
```

**(skill)** The offset base usually turns zero-page addressing into absolute, and the indexed read can now cross a page (+1 cycle). Check both before calling it a win.

### Skip compares for 0, -1, 1, 2

- **0:** any load, transfer, `pla`, arithmetic, logic or `inc`/`dec` already set Z and N for the value it produced. `cmp #0` after them is wasted. **2 cycles, 2 bytes.** (Stores don't set flags: after `sta`, the flags are from whatever came before.)
- **−1 (`$FF`):** `ldx var` / `inx` / `beq is_ff`.
- **1:** `ldx var` / `dex` / `beq is_one`.
- **< 2:** `lda var` / `lsr a` / `beq less_than_2`.

Each saves 1 byte and clobbers the register. `inc var` / `dec var` on the variable itself saves another byte, but changes it.

### EOR blend for bitfields

Replacing the bits selected by `mask` in `dst` with those from `src`:

```
    lda src                  ; dst = ((src ^ dst) & mask) ^ dst
    eor dst
    and #mask
    eor dst
    sta dst
```

With the last `eor src` instead, set mask bits keep `dst`'s bits. **(skill)** This is the standard way to change one 16×16 quadrant of an attribute byte (`hardware.md`).

## Faster, but bigger

For NMI handlers and other hot paths.

### Identity table

A 256-byte table where `identity,x = x` lets X take part in arithmetic without a temp:

```
    ldx foo
    lda bar
    clc
    adc identity,x           ; A = foo + bar; was: stx temp / adc temp
```

**2 cycles.** In a big program shared across many routines it can pay back its 256 bytes.

### Table for shift left 4

```
    ldx row                  ; high nibble must be clear
    lda times_16,x           ; was: lda row / asl a x4
times_16: .byte $00,$10,$20,$30,$40,$50,$60,$70,$80,$90,$A0,$B0,$C0,$D0,$E0,$F0
```

**4 cycles**, uses X.

## Smaller, but slower

For code that runs rarely: init, menus, loaders.

### Stack instead of a temp

`pha` / `pla` instead of `sta temp` / `lda temp`. With a zero-page temp: **2 bytes** saved, 1 cycle slower. With an absolute temp: 4 bytes **and** 1 cycle saved.

### Inline argument lists

Put the target routine's address and its arguments right after the `jsr`, and have a shared helper read them through the return address. Apple ProDOS and the FDS BIOS do this. It only saves space if used often enough to pay for the helper. The wiki has a full `PassArguments` routine.

### Branch instead of jmp when a flag is known

```
    lda #1
    bne target               ; Z is known clear: 1 byte shorter than jmp
```

### BIT trick: several entry points

To skip bytes without changing any flag, use the unofficial SKB/IGN NOPs. They're covered in `unofficial-opcodes.md`, along with when a skip is safe.

`.byte $2C` (opcode of `bit abs`) swallows the next 2 bytes as its operand, so a 2-byte instruction becomes a harmless read. That gives one routine several entry points with different preset arguments:

```
sub_5:
    lda #5
    .byte $2C                ; bit $07A9: skips "lda #7"
sub_7:
    lda #7
    .byte $2C                ; bit $0BA9: skips "lda #11"
sub_11:
    lda #11
sub:
    sta PPUDATA
    sta PPUDATA
    rts
```

`.byte $24` (`bit zp`) swallows 1 byte. Super Mario Bros. uses this. It's smaller only if the extra entry points are called more than once.

**(skill) The NES hazard:** the swallowed bytes are **read** as an address: `imm × 256 + opcode`. With `lda #imm` (`$A9`) the address ends in `$A9`, which for `imm` = `$20-$3F` is a mirror of `$2001` (write-only, harmless). With **`ldx #imm` (`$A2`) it ends in `$A2`, a mirror of `$2002`**: reading it clears the vblank flag and resets the `$2005/$2006` latch. With `ldy #imm` (`$A0`) it reads `$2000` (harmless). In general the swallowed opcode is the address's low byte and its operand the high byte, so check that address against every register with read side effects (PPU, `$4015-$4017`, mapper). Avoid `ldx #$20-$3F` here, or use `.byte $24` with 1-byte instructions.

### Read-modify-write on read-only tables

`inc table,x` / `beq is_ff` finds an `$FF` terminator (`$FF + 1` sets Z) without touching A: **2 bytes saved, 1 cycle more** (no page cross). `lsr table,x` / `bcs bit0_set` copies bit 0 into carry: **1 byte, A preserved.** The ROM doesn't change because the write goes nowhere.

**(skill) The NES hazard:** an RMW instruction **writes** to the table's address, twice on the 6502 (old value, then new). On **MMC1, MMC3, UxROM, CNROM and most other mappers, writes to `$8000-$FFFF` are mapper registers**, and on boards with bus conflicts the write can glitch the bus. In this repo that leaves NROM, and MMC5 only when the table is in a ROM bank (a RAM-mapped bank would really be modified). A table in PRG RAM gets changed. When in doubt, don't.
