# Programming with unofficial opcodes

Source: <https://www.nesdev.org/wiki/Programming_with_unofficial_opcodes>, read from the wiki source (December 2026). The full opcode matrix is at <https://www.nesdev.org/wiki/CPU_unofficial_opcodes>. Notes marked **(skill)** are this skill's. They were checked by assembling with ca65 2.19 and by a test ROM run in **Mesen and jsnes**. Both emulators gave the expected value and flags for all 21 cases (see Testing).

The NMOS 6502 in the NES (the 2A03/2A07) decodes all 256 opcodes. The undocumented ones are side effects of how its decode logic is compressed. A few are useful. Some are unstable. None are needed to make a game.

## Before you use them

- **Not portable.** They don't exist on the 65C02, HuC6280, 65816 (SNES) or SPC700. If code is shared with another 6502-family port, such as the Apple II (`apple2enh` is a 65C02), keep unofficial opcodes out of the shared part.
- **Emulator support varies.** Some emulators get them wrong. **(skill)** Mesen and the jsnes headless runner both pass the test below. OpenEmu's cores weren't tested, and a famiclone may differ: the wiki reports that `ALR` is unreliable on at least the UM6561AF-2.
- **No official names.** Documents disagree (`SBX` = `AXS`, `ISB` = `ISC`, `ASR` = `ALR`, `DOP`/`SKB` and `TOP`/`IGN` = `NOP`), so the wiki uses hex to be exact.
- **Some are unstable.** `$8B` (`XAA`/`ANE`) depends on analog effects. The "missing" `LAX #imm` (`$AB`) depends on bus noise. Don't use either.
- **(skill)** Save them for hot loops where you have counted the gain (`6502-optimisations.md`). No game in this repo enables `6502X` mode.

## ca65 setup (skill)

Enable them with `.setcpu "6502X"` at the top of the file, or with `ca65 --cpu 6502X`. Checked against ca65 2.19:

| Wiki name                    | ca65 2.19 mnemonic               | Opcodes (main ones)                                |
| ---------------------------- | -------------------------------- | -------------------------------------------------- |
| ALR                          | `alr #i`                         | `$4B`                                              |
| ANC                          | `anc #i`                         | `$0B` (`$2B` too)                                  |
| ARR                          | `arr #i`                         | `$6B`                                              |
| AXS (SBX)                    | `axs #i`                         | `$CB`                                              |
| LAX                          | `lax`                            | `$A7` zp, `$AF` abs, `$B3` (zp),Y, `$BF` abs,Y ... |
| SAX                          | `sax`                            | `$87` zp, `$8F` abs, `$97` zp,Y, `$83` (zp,X)      |
| DCP, ISC, RLA, RRA, SLO, SRE | same names                       | see the RMW table                                  |
| SKB (2-byte NOP)             | `nop #i`                         | `$80`                                              |
| IGN (3-byte NOP)             | `nop abs`, `nop abs,x`; `nop zp` | `$0C`, `$1C`; `$04`                                |
| SBC `$EB`                    | not available: `.byte $EB, imm`  | `$EB`                                              |
| 1-byte NOPs                  | not available: `.byte $1A`       | `$1A $3A $5A $7A $DA $FA`                          |

ca65 rejects `sbx`, `isb`, `asr`, `dop`, `skb`, `top` and `ign`. It **accepts** the unstable ones: `lax #imm` (`$AB`), `ane`, `sha`, `shx`, `shy`, `tas`, `las` and `jam`. Nothing warns you, so check the listing (`-l`) if a typo might have produced one.

## Combined operations

Several of these come from a bus conflict on the 6502's internal "special bus". Two sources drive it at once and the lower voltage wins, which gives an AND.

| Instruction | Bytes/cycles | Does                                                                       | Use                                                                                                          |
| ----------- | ------------ | -------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ |
| `alr #i`    | 2 / 2        | `and #i` then `lsr a`                                                      | Mask and shift in one. `alr #$FE` = `lsr a` + `clc`                                                          |
| `anc #i`    | 2 / 2        | `and #i`, then C = bit 7 of the result                                     | `anc #$FF` sign-extends into C, like `cmp #$80`. `anc #0` = `lda #0` + `clc`                                 |
| `arr #i`    | 2 / 2        | `and #i` then `ror a`, but C = bit 6 and V = bit 6 xor bit 5 of the result | Signed divide by 4: `cmp #$80` / `arr #$FF` / `ror a`                                                        |
| `axs #i`    | 2 / 2        | X = (A AND X) − i, without borrow. Sets N, Z, C like `cmp`                 | Step X by a stride: `txa` / `axs #<-4` moves to the next OAM entry. 1 byte and 4 cycles less than four `inx` |
| `lax`       | like `lda`   | `lda` then `tax`                                                           | 1 byte and 2 cycles saved. Also gives X the `(zp),Y` mode                                                    |
| `sax`       | like `sta`   | Stores A AND X. No flags change                                            | Masked store without touching A                                                                              |

**(skill)** Measured: the signed divide rounds toward minus infinity, like an arithmetic shift. −15 gives −4, and +20 gives 5. For larger powers of two, add more `ror a`. `axs` is the natural way to walk OAM (`hardware.md`) or the 4-byte APU channel blocks:

```asm
    txa
    axs #<-4          ; X += 4; C = carry out of the add
```

**(skill)** Measured: `axs #<-4` (`#$FC`) leaves C set exactly when X + 4 overflowed past `$FF`. With X = `$FE` it gives X = `$02` and C = 1; with X = `$10`, C = 0. So `bcs` after it detects the wrap, which means a 64-entry OAM loop starting at 0 ends on C. N, Z and C are set as by `cmp`, and A is unchanged.

## Read-modify-write combos

The official RMW instructions (`inc dec asl lsr rol ror`) have few addressing modes. These six combine an RMW with an ALU operation on A, and add the `(zp,X)`, `(zp),Y` and `abs,Y` modes. Like stores, the indexed forms always take the page-cross cycle. Like every RMW, they take 2 cycles more than a plain store with the same mode.

| Instruction | Does                  | Useful as                                                                                                                                                       |
| ----------- | --------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `dcp m`     | `dec m`, then `cmp m` | Decrement and compare with A in one. With `lda #$FF` first, Z is set when `m` wrapped from `$00` to `$FF`: the borrow test for multi-byte decrements (measured) |
| `isc m`     | `inc m`, then `sbc m` | Increment, then subtract                                                                                                                                        |
| `rla m`     | `rol m`, then `and m` | `lda #$FF` / `rla m` rotates `m` and loads the result into A                                                                                                    |
| `rra m`     | `ror m`, then `adc m` | A + m/2 (rounded up, with m as a 9-bit value)                                                                                                                   |
| `slo m`     | `asl m`, then `ora m` | `lda #0` / `slo m` shifts `m` and loads the result into A                                                                                                       |
| `sre m`     | `lsr m`, then `eor m` | `lda #0` / `sre m` shifts `m` and loads the result into A                                                                                                       |

Cycles, the same for all six: zp 5, zp,X 6, abs 6, abs,X and abs,Y 7, (zp,X) and (zp),Y 8.

These still write to memory. Everything in `6502-optimisations.md` about RMW on ROM addresses (mapper registers at `$8000+`) applies.

## Duplicate opcode: `$EB` = SBC immediate

`$EB ii` does exactly what `sbc #ii` (`$E9`) does. The wiki suggests using the choice between duplicates to **watermark** builds: encode a tester's ID in which opcode each of a few `sbc #` instructions uses, so a leaked ROM can be traced.

## Unstable stores: SHX `$9E`, SHY `$9C`

These are broken versions of `stx abs,Y` and `sty abs,X`. The value written is ANDed with (high byte of the address + 1). If a DMC DMA lands on the 4th cycle, it isn't. If the index crosses a page, the address itself is corrupted. **(skill)** Don't use them in a game that plays DPCM samples, which means don't use them.

## NOPs and skips

| Opcode(s)                                   | Length | Cycles | Reads memory                            |
| ------------------------------------------- | ------ | ------ | --------------------------------------- |
| `$EA` (official), `$1A $3A $5A $7A $DA $FA` | 1      | 2      | no                                      |
| SKB `$80 $82 $89 $C2 $E2` (`nop #i`)        | 2      | 2      | no                                      |
| IGN zp `$04 $44 $64` (`nop zp`)             | 2      | 3      | yes, the zero-page byte (harmless)      |
| IGN zp,X `$14 $34 $54 $74 $D4 $F4`          | 2      | 4      | yes, `d` and `(d+X)&$FF`                |
| IGN abs `$0C` (`nop abs`)                   | 3      | 4      | **yes, the absolute address**           |
| IGN abs,X `$1C $3C $5C $7C $DC $FC`         | 3      | 4 or 5 | **yes**, plus `a+X−256` on a page cross |

None of them change any register or flag. That makes them better than `bit` for the BIT trick (several entry points into one routine) when the flags have to survive.

- **Skipping one byte:** use `.byte $80` (SKB). It reads nothing, so it's safe anywhere. **(skill)** It skips exactly **one** byte. Put a 2-byte instruction after it and the CPU runs that instruction's operand as an opcode. The first version of this skill's test made exactly that mistake, and the skipped `$99` ran as `sta abs,Y`.
- **Skipping two bytes:** use `.byte $0C` (IGN abs). It reads the address formed by the two skipped bytes, so it has the same hazard as `bit abs` (`6502-optimisations.md`, BIT trick). If the skipped instruction is `ldx #$20-$3F`, the read hits a `$2002` mirror and clears vblank and the `$2005/$2006` latch.
- **Deliberate PPU reads:** `nop $2002` resets the `$2005/$2006` write latch, like `bit $2002` but without changing N, V or Z. `nop $2007` advances the VRAM address by 1 or 32 without loading anything into A. Both come from the wiki.
- **Portable 2-byte skip:** `$89` is `BIT #imm` on the 65C02, HuC6280 and 65816, where it also sets N, V and Z. It's the one to use if the code may run on those CPUs. _Puzznic_ uses `$89`; _Beauty and the Beast_ uses `$80`.
- **`cld`, `sed`, `clv` as NOPs:** the 2A03 has no decimal mode, so `cld`/`sed` only change the D bit, which you can see only after `php` or `brk`. Only `adc`, `sbc`, `bit`, `plp`, `rti`, `arr`, `isc` and `rra` set V, so `clv` is free if nothing reads V.
- **Delays:** a clockslide (a variable-length delay, `cycle-counting.md`) can use `$80` and `$04` in place of `cmp` so the flags survive. Measured there: the same cycles as the `cmp` version.

## Testing (skill)

The test ROM ran 21 cases. Each set registers, ran one opcode, and saved A (or the memory operand) and the flags pushed by `php`:

- `alr` (twice), `anc`, `arr`, and the `arr` divide by 4 with −15 and +20;
- `axs`, `lax`, `sax`;
- `dcp`, `isc`, `rla`, `rra`, `slo`, `sre`;
- `$EB`, the `$80` skip, the `$0C` skip, the `$1A` NOP, the `axs` wrap and the `dcp` underflow.

It's a small NROM ROM with `.setcpu "6502X"` and a Mesen Lua script that reads the results (same pattern as `nes/mmc5-test/tools/check.py`). Mesen (`--testRunner`) and jsnes (`scripts/headless-run.mjs --peek=...`) gave the same expected values for every case. If a game uses any of these opcodes, add a test like this to its own `make test`, and run the game in every emulator it targets.
