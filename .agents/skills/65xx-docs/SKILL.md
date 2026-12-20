---
name: 65xx-docs
description: Opcode-level reference for the whole 6502 family (NMOS 6502 and NES 2A03, 65C02, Rockwell R65C02, HuC6280, 65CE02, 65816), from Mark Ormston's "65xx Processor Data" (romhacking.net document 318). Use to look up an opcode byte, instruction length, cycle count, flags affected, addressing mode or C-style pseudo-code; to check which CPU has an instruction (for example whether it runs on the Apple IIe's 65C02 or only the NES); to decode a hex dump; or to translate undocumented-opcode names (ASO/SLO, LSE/SRE, DCM/DCP, SKB/SKW). The 6502 table is machine-checked against ca65 and Mesen, with its known errors listed.
---

# 65xx processor data

Source: <https://www.romhacking.net/documents/318/>, "65xx Processor Data" v0.1 by Mark Ormston (Zolaerla / MeMSO), 2006. The three original files in `references/` are unmodified. Keep them that way, and keep the author's notice. Everything else here is derived from them by `scripts/`, or written for this skill.

It was written to emulate these CPUs, not to teach them. It gives every opcode's flags, timing and pseudo-code for six CPU families side by side. The author had no hardware to test on, and marks guesses with `???` and `KERBLUH`. Treat anything for the 65CE02 and HuC6280 as unverified (section A1 says so itself). The **6502 data has been machine-checked here** (see below).

For _how to program_ the NES or Apple II, start with `nes-development` or `apple2-development`. Come here for the instruction-level facts.

## Files (load on demand)

| File                                 | Read it when                                                                                                                                        |
| ------------------------------------ | --------------------------------------------------------------------------------------------------------------------------------------------------- |
| `references/opcodes-6502.md`         | NES (2A03), Atari 2600 (6507), Apple II/II+ code: all 256 opcodes in opcode order, with flags, bytes, cycles, ca65 `6502X` mnemonic and other names |
| `references/opcodes-65c02.md`        | Enhanced Apple IIe, IIc, IIc Plus (65C02): all 256 opcodes, including which ones became NOPs                                                        |
| `references/verification-6502.md`    | Before trusting a 6502 number: what was checked against ca65 and Mesen, and what disagreed                                                          |
| `references/footnotes.md`            | Decoding the Ref column: extra cycles for page crossing, taken branches, decimal mode, 16-bit 65816 modes                                           |
| `references/processor-data-index.md` | Finding a section or opcode in the big text file: line numbers for `Read` with `offset`                                                             |
| `references/65xx Processor Data.txt` | The full text, 6,824 lines: per-opcode pseudo-code, flag rules, where sources disagree, registers, interrupts, addressing modes, CPU differences    |
| `references/65xx Opcode List.txt`    | All CPUs side by side, grouped by mnemonic: which CPU has each opcode and mode, with bytes and cycles (no flags)                                    |
| `references/opcode-chart.csv`        | Every row of the spreadsheet's `Opcodes` sheet (all six CPUs), for scripts                                                                          |
| `references/65xx Opcode Chart.xls`   | The original Excel 2003 workbook (per-CPU sheets, sort orders). Use the generated files instead; reading it needs `xlrd`                            |

## Looking things up

```sh
R=.agents/skills/65xx-docs/references
grep -n '^| `B1`' $R/opcodes-6502.md                  # what is $B1 on the NES?
grep -n '| LAX\*' $R/opcodes-6502.md                  # every LAX encoding
grep -n '^LSR ' "$R/65xx Processor Data.txt"         # the LSR entry (then Read with offset)
grep -n ' BIT ' "$R/65xx Opcode List.txt"            # BIT on every CPU
```

In the big file, each opcode entry has the same parts: the name and its aliases, a Description (with notes on where sources disagree), the Flags with a reason for each, the Code (C-like pseudo-code covering every CPU), and the Opcodes table. Entries are alphabetical. Some undocumented names appear twice, because different sources gave one name to different opcodes (`AXS*` is both `$87` SAX and `$CB` SBX).

## Names for undocumented 6502 opcodes

The chart uses the Atari800 emulator's names. ca65 (`--cpu 6502X`) and the NESdev wiki use others:

| Chart  | ca65 / NESdev       | Opcodes                              |
| ------ | ------------------- | ------------------------------------ |
| `ASO*` | `slo`               | `$03 $07 $0F $13 $17 $1B $1F`        |
| `LSE*` | `sre`               | `$43 $47 $4F $53 $57 $5B $5F`        |
| `DCM*` | `dcp`               | `$C3 $C7 $CF $D3 $D7 $DB $DF`        |
| `INS*` | `isc` (ISB)         | `$E3 $E7 $EF $F3 $F7 $FB $FF`        |
| `SBX*` | `axs`               | `$CB`                                |
| `SKB*` | `nop #i`/`nop zp`   | `$80 $82 $89 $C2 $E2`, `$04 $14 ...` |
| `SKW*` | `nop abs`           | `$0C $1C $3C ...`                    |
| `SHS*` | `tas`               | `$9B`                                |
| `ANX*` | `lax #i` (unstable) | `$AB`                                |
| `HLT*` | `jam` (KIL)         | `$02 $12 ... $F2`                    |

`opcodes-6502.md` has a ca65 column and an "Also called" column for every row. How to _use_ these opcodes on the NES, and which ones are unsafe, is in `nes-development/references/unofficial-opcodes.md`.

## Known errors

Machine check of the `6502` sheet (`references/verification-6502.md`):

- **Bytes and opcodes:** all 249 rows that ca65 can assemble match. BRK is listed as 2 bytes because of the signature byte (footnote 17); ca65 emits 1.
- **Cycles:** Mesen ran all 232 straight-line opcodes (every official one except BRK, JSR, RTS and RTI, plus the stable undocumented ones). **No mismatches.** That covers base counts and the +1 for a taken branch. Page-crossing extras and the four control-flow opcodes were not exercised.
- **Flags:** **ANC (`$0B`, `$2B`) also sets Z.** The sheet and the text's Flags line both say only N and C, and the text's pseudo-code never computes Z. Everything else matched over six start states.

From reading the text:

- Section 1.1 says the 2A07 (PAL NES) is "the 2A03 but with a different speed ???". It runs at 1.662607 MHz, against 1.789773 MHz NTSC (`nes-development/references/hardware.md`).
- "d flag is simply ignored" on the 2A03 means ADC and SBC never do BCD. `sed`/`cld` still set and clear the bit, and `php` shows it.
- Where the text gives a decimal-mode result for an undocumented opcode (ARR, ISC, RRA), only the binary path applies on the NES. On an NMOS Apple II with D set, the decimal path is the one the author pieced together from conflicting sources: test it before relying on it.

## Regenerating and rechecking

```sh
cd .agents/skills/65xx-docs
python3 -m pip install --target /tmp/xlrd xlrd       # once; only build_tables.py needs it
PYTHONPATH=/tmp/xlrd python3 scripts/build_tables.py # rewrites the derived files in references/
python3 scripts/verify_6502.py                       # ca65 + Mesen; rewrites verification-6502.md
```

`verify_6502.py` builds small NROM ROMs, one per start state, and reads cycles and flags back through Mesen's `--testRunner` Lua API. That's the same harness pattern as `nes/mmc5-test/tools/check.py`. It needs `ca65`/`ld65` and Mesen 2 at `/Applications/Mesen.app` (or pass `--mesen PATH`). A full run takes a few seconds.

## Relation to this repo

- `nes-development`: the 2A03 is an NMOS 6502 without decimal mode. Use `opcodes-6502.md`, and see `6502-optimisations.md`, `jump-tables.md` and `unofficial-opcodes.md` there.
- `apple2-development`: the II and II+ have a 6502. Use `opcodes-6502.md`. The enhanced IIe, IIc and IIc Plus have a 65C02. Use `opcodes-65c02.md`, and the 65c02 column (not R65c02) of the Opcode List. Undocumented NMOS opcodes behave differently there: most become NOPs of various lengths (footnote 21). Code for every Apple II must avoid them, and must avoid 65C02-only instructions such as `bra`, `phx`, `stz` and `(zp)` mode. The IIgs has a 65816. In emulation mode it runs 65C02 code, but it defines every opcode: the 65C02's NOP slots are real instructions there (`$02` is `COP`, `$42` is `WDM`), and it lacks the Rockwell `BBR`/`BBS`/`RMB`/`SMB` (section 1.3). Check the 65c816 column of `opcode-chart.csv` or the Opcode List.
- `atari-2600-development`: the 6507 is a 6502 in a 28-pin package (13 address lines, no IRQ or NMI pins). The instruction set is identical, so use `opcodes-6502.md`.
- `genesis-development` and `zx-spectrum-development`: different CPUs (68000, Z80). Not covered here.
