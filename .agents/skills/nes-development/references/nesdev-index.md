# NESdev Wiki: where to look

The [Programming guide](https://www.nesdev.org/wiki/Programming_guide) is an index. It complements the [NES reference guide](https://www.nesdev.org/wiki/NES_reference_guide), which documents the hardware. Map as of 2026-11 (oldid 24614). All URLs are `https://www.nesdev.org/wiki/<Page>` unless given in full.

Some pages block automated fetches (403) or time out. The wiki has an offline snapshot at https://archive.org/details/NesDevWiki.

## Getting started

Before_the_basics · Programming_Basics · Installing_CC65 · Commissioning (for non-programmers looking for help)

## General reference

Registers · PPU_power_up_state#Best_practice · CHR_ROM_vs.\_CHR_RAM (summarized in `chr-rom-vs-ram.md`) · Emulation_Libraries · Catch-up · Category:Flash_Cartridge (PowerPak, Everdrive_N8, Everdrive_N8_Pro) · Music · Category:Expansion_audio · Tools

## Tutorials

- Hardware: CPU · PPU · APU_basics · Limitations · Sample_RAM_map · Sprite_size
- Frame structure: The_frame_and_NMIs (Disch) · NMI_thread · NMI · Interrupt_forwarding
- Scrolling and raster: PPU_scrolling (infinite maps, status-bar splits, parallax) · Palette_change_mid_frame · http://story.monoroch.net/nes_raster.html (Bregalad's raster effects)
- Mappers: Programming_mappers → Programming_NROM · Programming_UNROM · Programming_the_FDS · Programming_MMC1 · Programming_MMC3
- Compression: Compression · [Fixed_Bit_Length_Encoding](fixed-bit-length-encoding.md)
- 6502 techniques: 6502_assembly_optimisations · Cycle_counting · RTS_Trick · Jump_Table · Scanning_Tables · Scanning_Large_Tables · Synthetic_Instructions · Programming_with_unofficial_opcodes · Pointer_table · Multibyte_constant
- Graphics: Don%27t_hardcode_OAM_addresses · Sprite_cel_streaming · Drawing_terrain
- Sound: Nerdy_Nights_sound
- Shipping: Releasing_on_modern_platforms · Emulation_Tutorials

## Libraries and sample code

- System: Init_code
- Input: Controller_reading · Controller_reading_code
- Graphics: Detecting_video_standard · Placeholder_graphics
- Math: Multiplication_by_a_constant_integer · Fast_signed_multiply · 8-bit_Multiply · 8-bit_Divide · Division_by_a_constant_integer · Divide_by_3 · 16-bit_BCD · Base_100 · Random_number_generator
- Audio: APU_period_table · Audio_drivers · Nerdtracker_player_in_NESASM
- Misc: Calculate_CRC32

## Example projects and tutorials (external)

- Projects (wiki list of open-source games)
- Nerdy Nights (assembly from zero): https://nerdy-nights.nes.science/
- Shiru, Programming NES games in C: https://shiru.untergrund.net/articles/programming_nes_games_in_c.htm
- nesdoug, How to program an NES game in C: https://nesdoug.com/
- nes-starter-kit: https://nes-starter-kit.nes.science (repo: https://github.com/igwgames/nes-starter-kit)
- tepples' project template: https://pineight.com/nes/#template
- rainwarrior's minimal ca65 example: https://forums.nesdev.org/viewtopic.php?t=11151

## Reverse-engineered techniques

Bad_Apple (video compression) · forum threads on Codemasters tile compression, Battletoads Huffman text, Rad Racer rendering.

## Reference pages most often needed

PPU_registers · PPU_memory_map · PPU_nametables · PPU_attribute_tables · PPU_palettes · PPU_OAM · PPU_rendering · APU · APU_registers · INES · NES_2.0 · Mapper (list) · CPU_unofficial_opcodes · Errata

## Community

Forums: https://forums.nesdev.org/ · Discord: https://discord.gg/SddKcS6ehE
