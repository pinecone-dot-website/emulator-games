/* Linker script for a flat Genesis cartridge: ROM from $000000, work RAM at $FF0000. */
OUTPUT_ARCH(m68k)
ENTRY(start)

MEMORY {
    rom (rx)  : ORIGIN = 0x000000, LENGTH = 4M
    ram (rwx) : ORIGIN = 0xFF0000, LENGTH = 64K
}

SECTIONS {
    .text : {
        KEEP(*(.text.vectors))      /* vectors + header must come first, at $000000 */
        *(.text .text.*)
        *(.rodata .rodata.*)
        . = ALIGN(2);
    } > rom
    __rom_end = .;

    .bss (NOLOAD) : {
        __bss_start = .;
        *(.bss .bss.*)
        *(COMMON)
        __bss_end = .;
    } > ram
}
