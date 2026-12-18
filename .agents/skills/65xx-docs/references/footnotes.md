# Footnotes for the Ref column

From the `Reference Values` sheet of `65xx Opcode Chart.xls`. The same list is in `65xx Processor Data.txt` section 5.

- `*`: Undocumented instruction.
- `1`: 65c816- Add 1 cycle if m=0 (16-bit memory/accumulator)
- `2`: 65c816- Add 1 cycle if low byte of Direct Page (zero page) register is other than zero (DL<>0)
- `3`: Add 1 cycle if adding index crosses a page boundary HuC6280 & 65ce02- No additional cycles (Some documentation says add 1 cycle for HuC6280)
- `4`: 65c02 & R65c02 Family- Add 1 cycle if CPU is 65C02 and d=1 (decimal mode only) (ADC and SBC only) HuC6280 and 65ce02 also add 1 cycle in decimal mode
- `5`: 65c816- Add 2 cycles if m=0 (16-bit memory/accumulator)
- `6`: 65c02 & R65c02 Family- Subtract 1 cycle if no page boundary crossed (R&W AbsX opcodes)
- `7`: Add 1 cycle if branch is taken HuC6280- Add 2 cycle if branch is taken (Some documents say 1 cycle) 65ce02- No additional cycles if branch is taken
- `8`: Add 1 cycle if branch taken crosses page boundary on pre-65c816, or in 65c816 emulation mode (e=1) HuC6280 & 65ce02- No additional cycles (Some documentation says add 1 cycle for HuC6280)
- `9`: 65c816- Add 1 cycle for 65802/65816 native mode (e=0)
- `10`: 65c816- Add 1 cycle if x=0 (16-bit index registers)
- `11`: UNUSED
- `12`: 6502- if low byte of operand is $FF (ie. operand is $xxFF): yields incorrect result 65c02 & R65c02- Add 1 cycle 65ce02 & HuC6280- No additional cycle
- `13`: 7 cycles per byte moved
- `14`: Uses 3 cycles to shut the processor down; additional cycles are required by reset to restart CPU
- `15`: Uses 3 cycles to shut the processor down; additional cycles are required by interrupt to restart it
- `16`: Byte and cycle counts subject to change in future processors which expand WDM into 2-byte opcode portions of instructions of varying lengths
- `17`: The opcode is 1 byte, but the PC value pushed onto the stack is incremented by 2, allowing for an optional signature byte
- `18`: 65c816- Add 1 byte if m=0 (16 bit memory/accumulator)
- `19`: 65c816- Add 1 byte if x=0 (16 bit index registers)
- `20`: These opcodes were observed on the Atari800, their names and behavior are taken from the source of Atari800Win PLuS v4.0 They are called "illegal" or "undocumented" opcodes because they were not specifically designed in the processor Other versions of the 6502 may operate differently
- `21`: These opcodes are basically NOP commands for the 65c02 and R65c02 families The SKB and SKW opcodes are due to the number of bytes they skip The addressing mode is only listed to show that the values are 8bit or 16bit, and should be ignored completely. The number of bytes and cycles required are taken from Neil Parker's "6502 Instruction Set Decoded" documentation
- `22`: HuC6280- Add 1 cycle
- `23`: HuC6280- Add 2 cycles
- `24`: 17 cycles plus 6 cycles per byte transferred
- `25`: 65ce02- Remove 1 cycle
- `26`: 65ce02- Remove 2 cycles
- `27`: 65ce02- Exact information is not available for these opcodes on the 65ce02, the values listed are guesses based on the existing 65ce02 data
