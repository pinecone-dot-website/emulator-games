    .section .text.vectors, "ax"
    .long   0x01000000          // initial SSP: first push lands at $FFFFFC (24-bit bus)
    .long   start               // initial PC
    .rept   26
    .long   exception           // bus error .. spurious interrupt, levels 1-3
    .endr
    .long   hint                // level 4: horizontal interrupt (raster colours)
    .long   exception           // level 5
    .long   vint                // level 6: vertical interrupt
    .long   exception           // level 7
    .rept   32
    .long   exception           // TRAP #0-15 and reserved
    .endr

    // ROM header at $100. Only "SEGA" at $100 matters to the hardware (TMSS); the rest is
    // read by emulators and flash carts. Field widths are fixed, so every field is .org-checked.
    .org    0x100
    .ascii  "SEGA MEGA DRIVE "
    .org    0x110
    .ascii  "(C)HOME 2026.DEC"
    .org    0x120
    .ascii  "WACKY CART"
    .org    0x150
    .ascii  "WACKY CART"
    .org    0x180
    .ascii  "GM 00000000-00"
    .org    0x18E
    .word   0                   // checksum: scripts/fix-checksum.py fills it in
    .org    0x190
    .ascii  "J               "  // I/O: 3-button pad
    .org    0x1A0
    .long   0, __rom_end - 1    // ROM start, end
    .long   0xFF0000, 0xFFFFFF  // RAM start, end
    .ascii  "            "      // no SRAM
    .ascii  "            "      // modem
    .org    0x1C8
    .ascii  "                                        "
    .org    0x1F0
    .ascii  "JUE             "  // regions
    .org    0x200


    .text
    .global start
start:
    move.w #0x2700, sr
    move.b 0xA10001,d0
    andi.b #15,d0
    beq 1f
    move.l #0x53454741,0xA14000
1:  move.w #0,0xA11200
    lea __bss_start,a0
    lea __bss_end,a1
2:  cmpa.l a1,a0
    bcc 3f
    clr.b (a0)+
    bra 2b
3:  suba.l a4,a4              // a4/a5 belong to the H-interrupt (-ffixed-a4/a5); VInt sets a4
    movea.l #0xC00004,a5
    jsr game_main
    bra exception
    .global enable_interrupts
enable_interrupts:
    move.w #0x2000,sr
    rts
vint:
    addq.l #1,frame_count
    movem.l d0-d1/a0-a1,-(sp)
    jsr raster_vint             // choose this frame's raster program
    movea.l hint_table,a4       // and restart it at the top of the frame
    jsr sample_pad
    tst.w presenting
    bne 1f
    jsr audio_frame
1:  movem.l (sp)+,d0-d1/a0-a1
    rte
    // H-interrupt, every second visible line: write one CRAM colour from the table.
    // Entry: CRAM write command (long), colour (word). ~100 cycles including the exception.
hint:
    move.l (a4)+,(a5)
    move.w (a4)+,-4(a5)
    rte
exception:
    move.w #0x2700,sr
    bra exception
    .section .note.GNU-stack,"",@progbits
