; MMC5 (mapper 5) hardware test. Checks the claims in
; .agents/skills/nes-development/references/mmc5.md against an emulator (Mesen).
;
; Phase 1, rendering off: register self-tests. Each writes 1 (pass) or 0 (fail) to res+N.
;   0 PRG mode 3 (8 KB)   1 PRG mode 2   2 PRG mode 1   3 PRG mode 0
;   4 PRG-RAM four pages  5 PRG-RAM write protect   6 PRG-RAM mapped at $8000
;   7 ExRAM mode %10 R/W  8 ExRAM mode %11 read-only  9 multiplier  10 CHR bank units
; Plus an observation, not a pass/fail: obs_exram_vbl = what an ExRAM write in mode %00 with
; rendering off left behind (the wiki says it may be ignored or corrupt).
;
; Phase 2, rendering on, extended attribute mode (%01):
;   - row 20: tile $40 eight times; ExRAM gives each tile its own 4 KB bank (digit 0-7) and palette.
;   - an 8x16 sprite whose tiles exist only in 1 KB bank 25, selected by $5121 (sprite set).
;   - scanline IRQ 1 at IRQ_LINE1: red emphasis on (PPUMASK). It re-arms $5203 for IRQ_LINE2.
;   - scanline IRQ 2 at IRQ_LINE2: $5105 = $FF, so the rest of the screen is fill mode.
;   NMI restores PPUMASK and $5105 and re-arms the IRQ every frame.

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014

PRG_MODE  = $5100
CHR_MODE  = $5101
RAM_PROT1 = $5102
RAM_PROT2 = $5103
EXRAM_MODE = $5104
NT_MAP    = $5105
FILL_TILE = $5106
FILL_COLOR = $5107
PRG_6000  = $5113
PRG_8000  = $5114
PRG_A000  = $5115
PRG_C000  = $5116
PRG_E000  = $5117
CHR_UPPER = $5130
IRQ_CMP   = $5203
IRQ_STAT  = $5204
MUL_A     = $5205
MUL_B     = $5206
EXRAM     = $5C00

IRQ_LINE1 = 184
IRQ_LINE2 = 208
MASK_ON   = %00011110        ; BG + sprites, left 8 px shown
MASK_RED  = %00111110        ; same, plus red emphasis
CTRL_ON   = %10100000        ; NMI on, 8x16 sprites, BG at $0000

NUM_TESTS = 11
DIGIT_ROW = 20
DIGIT_COL = 12
TILE_DIGIT = $40
TILE_CHECKER = $41
TILE_ARROW = $42

.segment "HEADER"            ; NES 2.0
    .byte "NES", $1A
    .byte 4                  ; PRG ROM: 4 x 16 KB = 64 KB
    .byte 4                  ; CHR ROM: 4 x 8 KB = 32 KB
    .byte $50                ; mapper 5 (low nibble), no battery
    .byte $08                ; mapper high nibble 0, NES 2.0 identifier
    .byte $00                ; submapper 0
    .byte $00                ; size MSBs
    .byte $09                ; PRG-RAM 64 << 9 = 32 KB (EWROM-like), no PRG-NVRAM
    .byte $00                ; no CHR-RAM
    .byte $00                ; NTSC
    .res 3, 0

; Each 8 KB data bank starts with a signature: $B0 + bank number, then $5A.
.macro bank_sig n
    .byte $B0 + n, $5A
.endmacro
.segment "BANK0"
    bank_sig 0
.segment "BANK1"
    bank_sig 1
.segment "BANK2"
    bank_sig 2
.segment "BANK3"
    bank_sig 3
.segment "BANK4"
    bank_sig 4
.segment "BANK5"
    bank_sig 5
.segment "BANK6"
    bank_sig 6

.segment "ZEROPAGE"
ptr:           .res 2
tmp:           .res 1
frame:         .res 1
irq_count:     .res 1        ; IRQs so far this frame
irq_count_last: .res 1       ; IRQs in the previous frame (expect 2)
irq_stat1:     .res 1        ; $5204 read at the start of IRQ 1 (expect $C0: pending + in frame)
irq_stat2:     .res 1        ; same for IRQ 2
nmi_stat:      .res 1        ; $5204 read in NMI (expect bit 6 clear)
res:           .res NUM_TESTS
all_ok:        .res 1        ; 1 if every self-test passed
obs_exram_vbl: .res 1

.segment "OAM"
oam: .res 256

.segment "CODE"

.proc reset
    sei
    cld
    ldx #$40
    stx $4017                ; APU frame IRQ off
    ldx #$FF
    txs
    inx
    stx PPUCTRL
    stx PPUMASK
    stx $4010
    lda #$00
    sta IRQ_STAT             ; MMC5 scanline IRQ off

    bit PPUSTATUS
:   bit PPUSTATUS
    bpl :-
    txa
:   sta $0000,x
    sta $0100,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne :-
    lda #$FF
:   sta oam,x
    inx
    bne :-
:   bit PPUSTATUS
    bpl :-

    ; --- mapper init, as in the skill's init sketch ---
    lda #3
    sta PRG_MODE
    sta CHR_MODE
    lda #$02
    sta RAM_PROT1
    lda #$01
    sta RAM_PROT2
    lda #$44
    sta NT_MAP               ; horizontal mirroring
    lda #$00
    sta CHR_UPPER
    sta PRG_6000

    jsr test_prg_mode3
    jsr test_prg_mode2
    jsr test_prg_mode1
    jsr test_prg_mode0
    jsr test_wram_pages
    jsr test_wram_protect
    jsr test_wram_at_8000
    jsr test_exram_rw
    jsr test_exram_ro
    jsr test_mul
    jsr test_chr_units
    jsr observe_exram_vblank

    ; all_ok = AND of every result
    lda #1
    ldx #NUM_TESTS - 1
:   and res,x
    dex
    bpl :-
    sta all_ok

    jsr setup_chr_banks
    jsr draw_screen
    jsr setup_exram
    jsr setup_sprite

    lda #TILE_CHECKER
    sta FILL_TILE
    lda #2
    sta FILL_COLOR

    lda #CTRL_ON
    sta PPUCTRL              ; NMI turns rendering and the IRQ on
    cli
forever:
    jmp forever
.endproc

; ---------------------------------------------------------------- PRG banking

; A = expected signature, X = page high byte ($80/$A0/$C0). Clears res+Y on mismatch.
.proc expect_sig
    sta tmp
    stx ptr+1
    lda #0
    sta ptr
    sty ptr_y
    ldy #0
    lda (ptr),y
    ldy ptr_y
    cmp tmp
    beq :+
    lda #0
    sta res,y
:   rts
.endproc

.segment "BSS"
ptr_y: .res 1
.segment "CODE"

.macro check_sig sig, page, test
    lda #sig
    ldx #page
    ldy #test
    jsr expect_sig
.endmacro

.proc test_prg_mode3
    lda #1
    sta res+0
    lda #3
    sta PRG_MODE
    ldx #0
loop:
    txa
    ora #$80
    sta PRG_8000
    sta PRG_A000
    sta PRG_C000
    txa
    pha
    clc
    adc #$B0
    pha
    ldx #$80
    ldy #0
    jsr expect_sig
    pla
    pha
    ldx #$A0
    ldy #0
    jsr expect_sig
    pla
    ldx #$C0
    ldy #0
    jsr expect_sig
    pla
    tax
    inx
    cpx #7
    bne loop
    rts
.endproc

.proc test_prg_mode2
    lda #1
    sta res+1
    lda #2
    sta PRG_MODE
    lda #$82                 ; 16 KB at $8000: banks 2,3
    sta PRG_A000
    lda #$85                 ; 8 KB at $C000: bank 5
    sta PRG_C000
    check_sig $B2, $80, 1
    check_sig $B3, $A0, 1
    check_sig $B5, $C0, 1
    lda #$83                 ; bit 0 ignored for a 16 KB window: still banks 2,3
    sta PRG_A000
    check_sig $B2, $80, 1
    check_sig $B3, $A0, 1
    lda #3
    sta PRG_MODE
    rts
.endproc

.proc test_prg_mode1
    lda #1
    sta res+2
    lda #1
    sta PRG_MODE
    lda #$84                 ; 16 KB at $8000: banks 4,5
    sta PRG_A000
    check_sig $B4, $80, 2
    check_sig $B5, $A0, 2
    check_sig $B6, $C0, 2    ; $C000-$FFFF = $5117 ($FF) as 16 KB: banks 6,7
    lda #3
    sta PRG_MODE
    rts
.endproc

.proc test_prg_mode0
    lda #1
    sta res+3
    lda #0
    sta PRG_MODE             ; $8000-$FFFF = $5117 ($FF) as 32 KB: banks 4-7
    check_sig $B4, $80, 3
    check_sig $B5, $A0, 3
    check_sig $B6, $C0, 3
    lda #3
    sta PRG_MODE
    lda #$80
    sta PRG_8000
    rts
.endproc

; ---------------------------------------------------------------- PRG RAM

.proc test_wram_pages
    lda #1
    sta res+4
    ldx #0
wr: stx PRG_6000
    txa
    ora #$C0
    sta $6000
    inx
    cpx #4
    bne wr
    ldx #0
rd: stx PRG_6000
    txa
    ora #$C0
    cmp $6000
    beq :+
    lda #0
    sta res+4
:   inx
    cpx #4
    bne rd
    lda #0
    sta PRG_6000
    rts
.endproc

.proc test_wram_protect
    lda #1
    sta res+5
    lda #0
    sta PRG_6000
    sta RAM_PROT1            ; protect on
    lda #$EE
    sta $6000                ; must be ignored
    lda #$02
    sta RAM_PROT1            ; protect off again
    lda $6000
    cmp #$C0
    beq :+
    lda #0
    sta res+5
:   rts
.endproc

.proc test_wram_at_8000
    lda #1
    sta res+6
    lda #$01                 ; bit 7 clear: RAM page 1 at $8000
    sta PRG_8000
    lda $8000
    cmp #$C1                 ; written through $6000 by test_wram_pages
    beq :+
    lda #0
    sta res+6
:   lda #$D1
    sta $8000                ; write through the $8000 window
    lda #1
    sta PRG_6000
    lda $6000
    cmp #$D1
    beq :+
    lda #0
    sta res+6
:   lda #0
    sta PRG_6000
    lda #$80
    sta PRG_8000
    rts
.endproc

; ---------------------------------------------------------------- ExRAM

.proc test_exram_rw
    lda #1
    sta res+7
    lda #%10
    sta EXRAM_MODE
    jsr exram_pattern_write
    ; read back
    lda #<EXRAM
    sta ptr
    lda #>EXRAM
    sta ptr+1
    ldx #4
    ldy #0
rd: tya
    eor ptr+1
    eor #$5A
    cmp (ptr),y
    beq :+
    lda #0
    sta res+7
:   iny
    bne rd
    inc ptr+1
    dex
    bne rd
    rts
.endproc

; Fills $5C00-$5FFF with (low byte ^ high byte ^ $5A).
.proc exram_pattern_write
    lda #<EXRAM
    sta ptr
    lda #>EXRAM
    sta ptr+1
    ldx #4
    ldy #0
wr: tya
    eor ptr+1
    eor #$5A
    sta (ptr),y
    iny
    bne wr
    inc ptr+1
    dex
    bne wr
    rts
.endproc

.proc test_exram_ro
    lda #1
    sta res+8
    lda #%11
    sta EXRAM_MODE
    lda #$77
    sta EXRAM                ; must be ignored
    lda EXRAM
    cmp #($00 ^ >EXRAM ^ $5A) ; pattern byte at $5C00
    beq :+
    lda #0
    sta res+8
:   lda #%10
    sta EXRAM_MODE
    rts
.endproc

; Mode %00 write with rendering off. Not pass/fail: records what's left at $5C01.
.proc observe_exram_vblank
    lda #%00
    sta EXRAM_MODE
    lda #$33
    sta EXRAM+1
    lda #%10
    sta EXRAM_MODE
    lda EXRAM+1
    sta obs_exram_vbl        ; $33 = write landed; pattern byte = ignored; other = corrupted
    rts
.endproc

; ---------------------------------------------------------------- multiplier

.proc test_mul
    lda #1
    sta res+9
    ldx #0
loop:
    lda mul_cases,x
    sta MUL_A
    lda mul_cases+1,x
    sta MUL_B
    lda MUL_A
    cmp mul_cases+2,x        ; low
    bne bad
    lda MUL_B
    cmp mul_cases+3,x        ; high
    bne bad
next:
    inx
    inx
    inx
    inx
    cpx #mul_cases_end - mul_cases
    bne loop
    rts
bad:
    lda #0
    sta res+9
    jmp next
.endproc

; ---------------------------------------------------------------- CHR bank units

; Reads PPU $03F0 through $2007 (rendering off) into A. That byte is the 1 KB bank number.
.proc read_marker
    bit PPUSTATUS
    lda #$03
    sta PPUADDR
    lda #$F0
    sta PPUADDR
    lda PPUDATA              ; buffered: discard
    lda PPUDATA
    rts
.endproc

.macro chr_case mode, reg, val, expect
    lda #mode
    sta CHR_MODE
    lda #val
    sta reg
    jsr read_marker
    cmp #expect
    beq :+
    lda #0
    sta res+10
:
.endmacro

.proc test_chr_units
    lda #1
    sta res+10
    lda #0
    sta CHR_UPPER
    chr_case 3, $5120, 5, 5      ; 1 KB bank 5            -> marker 5
    chr_case 2, $5121, 3, 6      ; 2 KB bank 3 = 1 KB 6   -> marker 6
    chr_case 1, $5123, 1, 4      ; 4 KB bank 1 = 1 KB 4   -> marker 4
    chr_case 0, $5127, 1, 8      ; 8 KB bank 1 = 1 KB 8   -> marker 8
    lda #3
    sta CHR_MODE
    rts
.endproc

; ---------------------------------------------------------------- phase 2 setup

.proc setup_chr_banks
    lda #3
    sta CHR_MODE
    ; background set (used when extended attributes are off): 1 KB banks 0-3, twice
    ldx #0
:   txa
    sta $5128,x
    inx
    cpx #4
    bne :-
    ; sprite set, written last so $2007 would use it: $5120-$5127 = banks 24-31
    ldx #0
:   txa
    clc
    adc #24
    sta $5120,x
    inx
    cpx #8
    bne :-
    rts
.endproc

; Prints the zero-terminated string at (ptr) to PPUDATA, converting ASCII to tiles.
.proc print
    ldy #0
:   lda (ptr),y
    beq done
    sec
    sbc #$20
    sta PPUDATA
    iny
    bne :-
done:
    rts
.endproc

; Sets PPUADDR to row A, column X of nametable 0.
.proc locate
    sta tmp
    lda #0
    sta ptr_y
    lda tmp                  ; row * 32 = (row << 5); high byte = $20 + (row >> 3)
    lsr a
    lsr a
    lsr a
    clc
    adc #$20
    bit PPUSTATUS
    sta PPUADDR
    lda tmp
    asl a
    asl a
    asl a
    asl a
    asl a
    stx ptr_y
    clc
    adc ptr_y
    sta PPUADDR
    rts
.endproc

.macro print_at row, col, str
    lda #row
    ldx #col
    jsr locate
    lda #<str
    sta ptr
    lda #>str
    sta ptr+1
    jsr print
.endmacro

.proc draw_screen
    ; palettes
    bit PPUSTATUS
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
:   lda palette,x
    sta PPUDATA
    inx
    cpx #32
    bne :-
    ; clear nametable 0 + attributes
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldy #4
    ldx #0
:   sta PPUDATA
    inx
    bne :-
    dey
    bne :-

    print_at 1, 2, s_title
    ; one line per test
    ldx #0
line:
    txa
    pha
    clc
    adc #3                   ; rows 3..13
    pha
    ldx #2
    jsr locate
    pla
    pla
    pha
    asl a
    tax
    lda labels,x
    sta ptr
    lda labels+1,x
    sta ptr+1
    jsr print
    pla
    pha
    clc
    adc #3
    ldx #26
    jsr locate
    pla
    pha
    tax
    lda res,x
    beq fail
    lda #<s_pass
    ldx #>s_pass
    jmp put
fail:
    lda #<s_fail
    ldx #>s_fail
put:
    sta ptr
    stx ptr+1
    jsr print
    pla
    tax
    inx
    cpx #NUM_TESTS
    bne line

    print_at 15, 2, s_obs
    lda obs_exram_vbl        ; two hex digits
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda hex_tiles,x
    sta PPUDATA
    lda obs_exram_vbl
    and #$0F
    tax
    lda hex_tiles,x
    sta PPUDATA

    print_at 17, 2, s_all
    lda all_ok
    beq :+
    lda #<s_pass
    ldx #>s_pass
    jmp :++
:   lda #<s_fail
    ldx #>s_fail
:   sta ptr
    stx ptr+1
    jsr print

    print_at DIGIT_ROW, 2, s_ext
    lda #DIGIT_ROW
    ldx #DIGIT_COL
    jsr locate
    lda #TILE_DIGIT
    ldx #8
:   sta PPUDATA
    dex
    bne :-

    print_at 22, 2, s_irq1
    print_at 24, 2, s_irq2
    rts
.endproc

; ExRAM in mode %10: bank 0 / palette 0 everywhere, digit row gets bank k + palette k&3,
; rows 26-29 (fill band) get palette 2. Then switch to extended attributes (%01).
.proc setup_exram
    lda #%10
    sta EXRAM_MODE
    lda #<EXRAM
    sta ptr
    lda #>EXRAM
    sta ptr+1
    lda #0
    ldx #4
    ldy #0
:   sta (ptr),y
    iny
    bne :-
    inc ptr+1
    dex
    bne :-

    ldx #0
:   txa
    and #3
    lsr a                    ; palette (k & 3) into bits 7-6
    ror a
    ror a
    sta tmp
    txa
    ora tmp
    sta EXRAM + DIGIT_ROW * 32 + DIGIT_COL,x
    inx
    cpx #8
    bne :-

    lda #$80                 ; palette 2, bank 0
    ldx #0
:   sta EXRAM + 26 * 32,x
    inx
    cpx #4 * 32
    bne :-

    lda #%01
    sta EXRAM_MODE
    rts
.endproc

.proc setup_sprite
    lda #DIGIT_ROW * 8 - 1   ; Y (drawn one line lower): beside the digit row
    sta oam+0
    lda #TILE_ARROW          ; 8x16: even tile = pattern table $0000, tiles $42/$43
    sta oam+1
    lda #0
    sta oam+2
    lda #(DIGIT_COL + 10) * 8
    sta oam+3
    rts
.endproc

; ---------------------------------------------------------------- interrupts

.proc nmi
    pha
    txa
    pha
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
    lda IRQ_STAT
    sta nmi_stat
    lda #$44
    sta NT_MAP
    bit PPUSTATUS
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda #CTRL_ON
    sta PPUCTRL
    lda #MASK_ON
    sta PPUMASK
    lda irq_count
    sta irq_count_last
    lda #0
    sta irq_count
    lda #IRQ_LINE1
    sta IRQ_CMP
    lda #$80
    sta IRQ_STAT             ; enable
    inc frame
    pla
    tax
    pla
    rti
.endproc

.proc irq
    pha
    txa
    pha
    lda IRQ_STAT             ; acknowledge; keep the status for the checker
    inc irq_count
    ldx irq_count
    cpx #1
    bne second
    sta irq_stat1
    lda #MASK_RED
    sta PPUMASK
    lda #IRQ_LINE2
    sta IRQ_CMP              ; re-arm for later in the same frame
    jmp done
second:
    sta irq_stat2
    lda #$FF
    sta NT_MAP               ; fill mode for the rest of the frame
done:
    pla
    tax
    pla
    rti
.endproc

.segment "RODATA"
palette:
    .byte $0F,$30,$10,$00,  $0F,$16,$27,$00,  $0F,$2A,$1A,$00,  $0F,$22,$12,$00
    .byte $0F,$28,$38,$30,  $0F,$16,$27,$30,  $0F,$2A,$1A,$30,  $0F,$22,$12,$30

mul_cases:                   ; a, b, product low, product high
    .byte 200, 251, <(200*251), >(200*251)
    .byte 255, 255, <(255*255), >(255*255)
    .byte   0,  77, 0, 0
    .byte  17,  15, <(17*15), >(17*15)
    .byte 128,   2, <(128*2), >(128*2)
mul_cases_end:

hex_tiles:                   ; '0'-'9' and 'A'-'F' as tile numbers (ASCII - $20)
    .byte $10,$11,$12,$13,$14,$15,$16,$17,$18,$19,$21,$22,$23,$24,$25,$26

s_title: .asciiz "MMC5 TEST"
s_pass:  .asciiz "PASS"
s_fail:  .asciiz "FAIL"
s_obs:   .asciiz "EXRAM M0 OFF WRITE: "
s_all:   .asciiz "ALL SELF-TESTS:         "
s_ext:   .asciiz "EXT ATTR:"
s_irq1:  .asciiz "IRQ 1 LINE 184: RED"
s_irq2:  .asciiz "IRQ 2 LINE 208: FILL BELOW"

l0:  .asciiz "PRG MODE 3 8K"
l1:  .asciiz "PRG MODE 2 16K+8K"
l2:  .asciiz "PRG MODE 1 16K"
l3:  .asciiz "PRG MODE 0 32K"
l4:  .asciiz "PRG RAM 4 PAGES"
l5:  .asciiz "PRG RAM PROTECT"
l6:  .asciiz "PRG RAM AT 8000"
l7:  .asciiz "EXRAM MODE 2 R/W"
l8:  .asciiz "EXRAM MODE 3 READ ONLY"
l9:  .asciiz "MULTIPLIER"
l10: .asciiz "CHR BANK UNITS"
labels:
    .addr l0, l1, l2, l3, l4, l5, l6, l7, l8, l9, l10

.segment "VECTORS"
    .addr nmi, reset, irq

.segment "CHARS"
    .incbin "build/chr.bin"
