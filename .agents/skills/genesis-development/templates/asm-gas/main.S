// Minimal Sega Genesis / Mega Drive ROM for GNU as (m68k-elf): a 16x16 sprite you move with the
// D-pad over a tiled background. Hitting an edge beeps on the PSG.
// Build: make   (brew install m68k-elf-binutils). Runs in MAME (genesis), BlastEm, Genesis Plus GX.
// Structure follows references/frame-and-vblank.md: the VInt handler only counts frames;
// main waits for the count to change, does game logic, then writes the sprite table while the
// VDP is still in vertical blank.
// This file goes through the C preprocessor (.S), so // comments and #define work.
// Registers are written without % and | is bitwise OR (the Makefile passes
// --register-prefix-optional and --bitwise-or; without the latter, | starts a comment).

#define VDP_DATA    0xC00000
#define VDP_CTRL    0xC00004
#define PSG         0xC00011
#define VERSION     0xA10001
#define PAD1_DATA   0xA10003
#define PAD1_CTRL   0xA10009
#define TMSS        0xA14000

// VDP control-port commands: VRAM/CRAM/VSRAM write address `a` (see references/vdp.md).
#define VRAM_W(a)   (0x40000000 | (((a) & 0x3FFF) << 16) | ((a) >> 14))
#define CRAM_W(a)   (0xC0000000 | ((a) << 16))
#define VSRAM_W(a)  (0x40000010 | ((a) << 16))

#define PLANE_A     0xC000
#define PLANE_B     0xE000
#define SPRITES     0xD800
#define HSCROLL     0xD000

// read_pad bits (1 = held), SGDK order
#define BTN_UP      0
#define BTN_DOWN    1
#define BTN_LEFT    2
#define BTN_RIGHT   3

#define MAX_X       (320 - 16)
#define MAX_Y       (224 - 16)
#define SPR_TILE    2

    .section .text.vectors, "ax"
    .long   0x01000000          // initial SSP: first push lands at $FFFFFC (24-bit bus)
    .long   start               // initial PC
    .rept   26
    .long   exception           // bus error .. spurious interrupt, levels 1-3
    .endr
    .long   hint                // level 4: horizontal interrupt (off; reg 0)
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
    .ascii  "GENESIS TEMPLATE"
    .org    0x150
    .ascii  "GENESIS TEMPLATE"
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
    move.w  #0x2700, sr         // interrupts off
    move.b  VERSION, d0         // TMSS: models with version != 0 lock the VDP until we
    andi.b  #0x0F, d0           // write "SEGA" to $A14000
    beq.s   1f
    move.l  #0x53454741, TMSS
1:
    lea     VDP_CTRL, a0
    lea     VDP_DATA, a1
    tst.w   (a0)                // reading status clears a half-written command

    lea     vdp_regs, a2        // 24 registers, one control-port word each
    moveq   #24-1, d1
2:  move.w  (a2)+, (a0)
    dbra    d1, 2b

    moveq   #0, d0              // clear all 64 KB of VRAM
    move.l  #VRAM_W(0), (a0)
    move.w  #0x4000-1, d1
3:  move.l  d0, (a1)
    dbra    d1, 3b
    move.l  #CRAM_W(0), (a0)    // 64 colors
    moveq   #32-1, d1
4:  move.l  d0, (a1)
    dbra    d1, 4b
    move.l  #VSRAM_W(0), (a0)   // 40 vertical-scroll words
    moveq   #20-1, d1
5:  move.l  d0, (a1)
    dbra    d1, 5b

    lea     PSG, a2             // silence the 4 PSG channels
    move.b  #0x9F, (a2)
    move.b  #0xBF, (a2)
    move.b  #0xDF, (a2)
    move.b  #0xFF, (a2)

    move.l  #CRAM_W(0), (a0)    // palette 0
    lea     palette, a2
    moveq   #16-1, d1
6:  move.w  (a2)+, (a1)
    dbra    d1, 6b

    move.l  #VRAM_W(32), (a0)   // tiles 1..5 (tile 0 stays blank)
    lea     tiles, a2
    move.w  #(tiles_end - tiles) / 4 - 1, d1
7:  move.l  (a2)+, (a1)
    dbra    d1, 7b

    move.l  #VRAM_W(PLANE_B), (a0)  // plane B: 64x32 cells of tile 1, palette 0
    move.w  #64*32-1, d1
8:  move.w  #1, (a1)
    dbra    d1, 8b

    move.b  #0x40, PAD1_CTRL    // pad 1: TH pin is an output

    lea     ram_start, a2       // zero the variables
    moveq   #(ram_end - ram_start) / 2 - 1, d1
9:  clr.w   (a2)+
    dbra    d1, 9b
    move.w  #(320 - 16) / 2, px
    move.w  #(224 - 16) / 2, py

    move.w  #0x8174, (a0)       // reg 1: display on, VInt on, DMA on, mode 5
    move.w  #0x2000, sr         // accept interrupts (VInt is level 6)

main_loop:
    move.l  frame_count, d0     // wait for the next vertical blank
1:  cmp.l   frame_count, d0
    beq.s   1b

    bsr     upload_sprite       // VRAM first, while still in vblank
    bsr     read_pad
    move.w  d0, buttons
    bsr     move_player
    bsr     update_beep
    bra.s   main_loop

// Write sprite 0 (4 words) to the sprite attribute table. Coordinates are offset by 128.
upload_sprite:
    move.l  #VRAM_W(SPRITES), VDP_CTRL
    lea     VDP_DATA, a1
    move.w  py, d0
    addi.w  #128, d0
    move.w  d0, (a1)            // Y
    move.w  #0x0500, (a1)       // size 2x2 cells (%0101), link 0 = last sprite
    move.w  #0x8000 + SPR_TILE, (a1)    // priority, palette 0, tile 2
    move.w  px, d0
    addi.w  #128, d0
    move.w  d0, (a1)            // X
    rts

// d0.w = buttons held (1 = held): bit 0 U, 1 D, 2 L, 3 R, 4 B, 5 C, 6 A, 7 Start
read_pad:
    lea     PAD1_DATA, a1
    move.b  #0x40, (a1)         // TH high: ? 1 C B R L D U
    nop
    nop
    move.b  (a1), d0
    andi.w  #0x3F, d0
    move.b  #0x00, (a1)         // TH low:  ? 0 St A 0 0 D U
    nop
    nop
    move.b  (a1), d1
    andi.w  #0x30, d1
    lsl.w   #2, d1
    or.w    d1, d0
    not.b   d0                  // pins are active low
    rts

move_player:
    move.w  buttons, d1
    move.w  px, d0
    btst    #BTN_LEFT, d1
    beq.s   1f
    subq.w  #1, d0
    bpl.s   1f
    moveq   #0, d0
    bsr     beep
1:  btst    #BTN_RIGHT, d1
    beq.s   2f
    addq.w  #1, d0
    cmpi.w  #MAX_X, d0
    ble.s   2f
    move.w  #MAX_X, d0
    bsr     beep
2:  move.w  d0, px
    move.w  py, d0
    btst    #BTN_UP, d1
    beq.s   3f
    subq.w  #1, d0
    bpl.s   3f
    moveq   #0, d0
    bsr     beep
3:  btst    #BTN_DOWN, d1
    beq.s   4f
    addq.w  #1, d0
    cmpi.w  #MAX_Y, d0
    ble.s   4f
    move.w  #MAX_Y, d0
    bsr     beep
4:  move.w  d0, py
    rts

// PSG tone channel 0 at about 440 Hz for 6 frames. Period N = 3579545 / (32 * f) = 254 = $0FE.
// Preserves d0 and d1.
beep:
    move.b  #0x8E, PSG          // latch ch0 tone, low 4 bits of N
    move.b  #0x0F, PSG          // high 6 bits of N
    move.b  #0x90, PSG          // ch0 volume 0 = loudest
    move.w  #6, beep_timer
    rts

update_beep:
    tst.w   beep_timer
    beq.s   1f
    subq.w  #1, beep_timer
    bne.s   1f
    move.b  #0x9F, PSG          // ch0 volume 15 = off
1:  rts

vint:
    addq.l  #1, frame_count
hint:
    rte

exception:
    move.w  #0x2700, sr
    bra.s   .                   // park here; a debugger shows the PC

    .section .rodata
    .align  2
vdp_regs:
    .word   0x8004              // 0: HInt off
    .word   0x8114              // 1: display off, VInt off, DMA on, mode 5 (display on later)
    .word   0x8200 | (PLANE_A >> 10)    // 2: plane A at $C000
    .word   0x833C              // 3: window at $F000
    .word   0x8400 | (PLANE_B >> 13)    // 4: plane B at $E000
    .word   0x8500 | (SPRITES >> 9)     // 5: sprite table at $D800
    .word   0x8600
    .word   0x8700              // 7: backdrop = palette 0, color 0
    .word   0x8800
    .word   0x8900
    .word   0x8AFF              // 10: HInt counter
    .word   0x8B00              // 11: full-screen scroll, no external interrupt
    .word   0x8C81              // 12: H40 (320 pixels), no interlace, no shadow/highlight
    .word   0x8D00 | (HSCROLL >> 10)    // 13: H-scroll table at $D000
    .word   0x8E00
    .word   0x8F02              // 15: auto-increment 2
    .word   0x9001              // 16: planes 64x32 cells
    .word   0x9100              // 17-18: window off
    .word   0x9200
    .word   0x9300, 0x9400, 0x9500, 0x9600, 0x9700  // 19-23: DMA length/source

// 9-bit color, 0000 BBB0 GGG0 RRR0. Color 0 of palette 0 is the backdrop.
palette:
    .word   0x0620, 0x0842, 0x0A64, 0x0EEE, 0x00EE, 0x0008, 0x0000, 0x0000
    .word   0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000, 0x0000

// 8x8 tiles, 4 bits per pixel, one long per row, leftmost pixel in the high nibble.
tiles:
    // tile 1: brick
    .long   0x11111112, 0x11111112, 0x11111112, 0x22222222
    .long   0x11121111, 0x11121111, 0x11121111, 0x22222222
    // tiles 2-5: a 16x16 face. Multi-cell sprites are column-major: TL, BL, TR, BR.
    .long   0x00000444, 0x00044444, 0x00444444, 0x04444444
    .long   0x04443364, 0x44446664, 0x44446664, 0x44444444
    .long   0x44444444, 0x44464444, 0x44446444, 0x04444666
    .long   0x04444444, 0x00444444, 0x00044444, 0x00000444
    .long   0x44400000, 0x44444000, 0x44444400, 0x44444440
    .long   0x44336440, 0x44666444, 0x44666444, 0x44444444
    .long   0x44444444, 0x44446444, 0x44464444, 0x66644440
    .long   0x44444440, 0x44444400, 0x44444000, 0x44400000
tiles_end:

    .section .bss
    .align  2
ram_start:
frame_count: .space 4
px:          .space 2
py:          .space 2
buttons:     .space 2
beep_timer:  .space 2
ram_end:
