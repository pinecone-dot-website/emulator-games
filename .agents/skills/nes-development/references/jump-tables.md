# Jump tables

Source: <https://www.nesdev.org/wiki/Jump_table>, read from the wiki source (December 2026). The code is in ca65 syntax. Notes marked **(skill)** are this skill's. The cycle and byte counts were measured: every variant was assembled with ca65 2.19 and timed in Mesen.

A jump table is a list of code addresses indexed by a selector, the assembly version of `switch`. Use one for game states, enemy AI per type, menu actions, or anything else you'd otherwise write as a long chain of `cmp`/`beq`. That chain is tedious to write and slower.

## Choosing a variant (skill)

Each count runs from the index in A to the first instruction of the target. They assume `ptr` is in zero page and the table reads don't cross a page.

| Variant                                 | Cycles |  Bytes | Entries | Needs         |
| --------------------------------------- | -----: | -----: | ------: | ------------- |
| `jmp (ptr)`, one word table             |     23 |     15 |     128 | 2-byte `ptr`  |
| `jmp (ptr)`, split lo/hi tables         |     21 |     14 |     256 | 2-byte `ptr`  |
| `rts`, one word table (entries − 1)     |     24 |     11 |     128 | 2 stack bytes |
| `rts`, split lo/hi tables (entries − 1) | **22** | **10** |     256 | 2 stack bytes |
| `rti`, one word table                   |     27 |     12 |     128 | 3 stack bytes |

The default choice is **split tables with `rts`**. It is the smallest, uses no pointer variable, and is safe in NMI and IRQ code. Use split `jmp (ptr)` when you need the single fastest dispatch and can spare a zero-page pointer per thread. A one-word table makes sense only if the table is shared with other code that wants words. Indexing with `lda table,x` costs 1 more cycle on each read that crosses a page, so keep tables page-aligned or small.

## Indirect jump: `jmp (ptr)`

```asm
; Jump to the routine selected by A (0-127).
do_action:
    asl a
    tax
    lda table,x
    sta ptr
    lda table+1,x
    sta ptr+1
    jmp (ptr)

table: .word action0, action1, action2
```

Two rules:

- **`ptr` must not sit at `$xxFF`.** The original 6502, including the NES's 2A03, has a bug here: it fetches the high byte from `$xx00` of the _same_ page instead of the next one. A zero-page pointer at `$00-$FE` is safe. **(skill)** ca65 2.19 catches it at assembly time with `Warning: "jmp (abs)" across page border`, but only when it knows the address. Treat that warning as an error.
- **One `ptr` per thread.** If the main loop and NMI (or IRQ) both dispatch through `ptr`, an interrupt between the `sta` and the `jmp` sends the main loop somewhere random. Give each interrupt handler its own pointer, or use the stack-based form below.

## Indirect call: no `jsr (ptr)`

The 6502 has no indirect `jsr`. Imitate one by calling a one-instruction trampoline:

```asm
    ; ... ptr loaded as above ...
    jsr call_ptr          ; returns here when the target's rts runs
    ; carry on
    rts

call_ptr:
    jmp (ptr)
```

**(skill)** Measured cost: `jsr call_ptr` plus `jmp (ptr)` is 11 cycles, against 6 for a direct `jsr`. Keep one shared `call_ptr` in the fixed bank.

## Stack-based dispatch: `rts` and `rti`

`rts` and `rti` are indirect jumps too: they jump to an address pulled from the stack. That removes the pointer variable entirely, so the code is reentrant.

**`rts`** adds 1 to the address it pulls, so every table entry must be **target − 1**. Do the subtraction in the table source. It's awkward in code, because the low byte must be decremented first but the high byte is pushed first.

```asm
do_action:
    tax
    lda table_hi,x       ; high byte first
    pha
    lda table_lo,x
    pha
    rts

table_lo: .lobytes action0-1, action1-1, action2-1
table_hi: .hibytes action0-1, action1-1, action2-1
```

**`rti`** pulls the flags, then the address, and adds nothing. Push the address, then `php`. The entries don't need the −1. It costs 3 more cycles than `rts` (the `php`) and 1 more byte.

```asm
do_action:
    asl a
    tax
    lda table+1,x        ; high byte first
    pha
    lda table,x
    pha
    php                  ; rti expects the flags on top
    rti

table: .word action0, action1, action2
```

`6502-optimisations.md` (RTS trick) covers chaining this with a tail call: push the target, then `jmp` to a routine whose `rts` lands on it.

## Split tables

One table of words holds at most 128 entries for an 8-bit index, and needs `asl a` first. Separate low-byte and high-byte tables hold 256 entries, and the index is used directly:

```asm
do_action:
    tax
    lda table_lo,x
    sta ptr
    lda table_hi,x
    sta ptr+1
    jmp (ptr)

table_lo: .lobytes action0, action1, action2
table_hi: .hibytes action0, action1, action2
```

ca65's `.lobytes`/`.hibytes` build both tables from one list, so they can't drift apart. With a macro or `.define` holding the list, you write each entry once.

## On the NES (skill)

- **Banking:** the targets must be in a bank that's mapped when the jump happens. The safest layout keeps the dispatcher and its tables in the fixed bank (`mappers.md`). If a target lives in a switchable bank, switch first, then dispatch, and remember the bank when the routine returns. The nes-starter-kit's `banked_call` (`starter-kit-engine.md`) wraps this pattern.
- **Bounds:** an index past the end of the table jumps into whatever bytes follow it. For a state variable, a bad value crashes the game far from the bug. A `cmp #COUNT` / `bcs bad_state` that `brk`s or loops forever makes it fail where you can see it in Mesen.
- **NMI dispatch:** the stack forms are the natural fit for NMI-time dispatch (for example, per-state vblank uploads). They're reentrant, and 22 cycles is a small slice of the ~2,270-cycle vblank.
- **Testing:** set a Mesen breakpoint on the dispatcher's final `jmp`/`rts`. Then step once and check that you land at the routine the label file says you should (`debugging.md`).
