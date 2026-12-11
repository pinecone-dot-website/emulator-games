; Minimal NROM-256 game for ca65: a sprite you move with the D-pad over a tiled background.
; Build: make   (needs cc65: brew install cc65). Verified Dec 2026 with cc65 2.19 and a headless jsnes run.
; Structure follows references/frame-and-nmi.md: main does logic, NMI uploads.

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016

; Button bits as produced by read_pad (A is the high bit)
BTN_A      = $80
BTN_B      = $40
BTN_SELECT = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

TILE_BRICK  = $01
TILE_PLAYER = $02

.segment "HEADER"
    .byte "NES", $1A
    .byte 2              ; 2 x 16 KB PRG
    .byte 1              ; 1 x 8 KB CHR
    .byte $01            ; mapper 0, vertical mirroring
    .byte $00
    .res 8, 0

.segment "ZEROPAGE"
nmi_ready:     .res 1
frame_counter: .res 1
buttons:       .res 1
player_x:      .res 1
player_y:      .res 1

.segment "OAM"
oam: .res 256            ; shadow OAM, DMA'd every frame

.segment "CODE"

.proc reset
    sei
    cld
    ldx #$40
    stx $4017            ; APU frame IRQ off
    ldx #$FF
    txs
    inx                  ; X = 0
    stx PPUCTRL          ; NMI off
    stx PPUMASK          ; rendering off
    stx $4010            ; DMC IRQ off

    bit PPUSTATUS
vblankwait1:
    bit PPUSTATUS
    bpl vblankwait1

    lda #0
clrmem:                  ; clear all RAM except the OAM page
    sta $0000,x
    sta $0100,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne clrmem
    lda #$FF             ; Y=$FF hides every sprite
clroam:
    sta oam,x
    inx
    bne clroam

vblankwait2:
    bit PPUSTATUS
    bpl vblankwait2

    ; --- PPU setup, rendering is off so we can write freely ---
    bit PPUSTATUS        ; reset the address latch
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
load_palette:
    lda palette,x
    sta PPUDATA
    inx
    cpx #32
    bne load_palette

    lda #$20             ; nametable 0 at $2000
    sta PPUADDR
    lda #$00
    sta PPUADDR
    lda #TILE_BRICK
    ldy #4               ; 4 x 256 = 1024 bytes: tiles and attributes
    ldx #0
fill_nt:
    sta PPUDATA
    inx
    bne fill_nt
    dey
    bne fill_nt

    lda #$23             ; then zero the attribute table: all BG palette 0
    sta PPUADDR
    lda #$C0
    sta PPUADDR
    lda #0
    ldx #64
clear_attr:
    sta PPUDATA
    dex
    bne clear_attr

    lda #120
    sta player_x
    lda #112
    sta player_y

    lda #%10000000       ; NMI on; BG and sprites both use pattern table 0
    sta PPUCTRL          ; NMI turns rendering on (PPUMASK) at the next vblank

main_loop:
    jsr read_pad
    jsr move_player
    jsr draw_player

    lda #1
    sta nmi_ready        ; this frame's OAM is ready
    lda frame_counter
wait_frame:
    cmp frame_counter
    beq wait_frame
    jmp main_loop
.endproc

; Reads controller 1 into `buttons` (A=$80 ... Right=$01).
.proc read_pad
    lda #1
    sta JOY1
    sta buttons          ; the 1 shifts out into carry after 8 reads
    lsr a
    sta JOY1
loop:
    lda JOY1
    lsr a
    rol buttons
    bcc loop
    rts
.endproc

.proc move_player
    lda buttons
    and #BTN_RIGHT
    beq :+
    inc player_x
:   lda buttons
    and #BTN_LEFT
    beq :+
    dec player_x
:   lda buttons
    and #BTN_DOWN
    beq :+
    inc player_y
:   lda buttons
    and #BTN_UP
    beq :+
    dec player_y
:   rts
.endproc

.proc draw_player
    lda player_y
    sta oam+0            ; Y (the sprite appears one line lower)
    lda #TILE_PLAYER
    sta oam+1
    lda #%00000000       ; sprite palette 0, in front, no flip
    sta oam+2
    lda player_x
    sta oam+3
    rts
.endproc

.proc nmi
    pha
    txa
    pha
    tya
    pha

    lda nmi_ready
    beq skip_upload      ; main not done: lag frame, keep the old OAM
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA           ; 513 cycles
    lda #0
    sta nmi_ready
skip_upload:

    bit PPUSTATUS        ; always restore scroll after any PPU access
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda #%10000000
    sta PPUCTRL
    lda #%00011110       ; show BG and sprites, including the left 8 px
    sta PPUMASK

    inc frame_counter

    pla
    tay
    pla
    tax
    pla
    rti
.endproc

.proc irq
    rti
.endproc

.segment "RODATA"
palette:
    ; background: 4 palettes of 4 colors (entry 0 = shared backdrop)
    .byte $0F,$07,$17,$27,  $0F,$01,$11,$21,  $0F,$09,$19,$29,  $0F,$00,$10,$30
    ; sprites
    .byte $0F,$16,$27,$28,  $0F,$02,$12,$22,  $0F,$0A,$1A,$2A,  $0F,$00,$10,$30

.segment "VECTORS"
    .addr nmi, reset, irq

.segment "CHARS"
    ; Each tile = 8 bytes of bitplane 0, then 8 bytes of bitplane 1.
    ; Pixel value = plane0 bit + 2*plane1 bit (0 = transparent or backdrop).

    ; $00: blank
    .res 16, $00

    ; $01: brick, color 1
    .byte %11111111, %00010000, %00010000, %00010000
    .byte %11111111, %00000001, %00000001, %00000001
    .res 8, $00

    ; $02: smiley, color 3 (both planes set)
    .byte %00111100, %01000010, %10100101, %10000001
    .byte %10100101, %10011001, %01000010, %00111100
    .byte %00111100, %01000010, %10100101, %10000001
    .byte %10100101, %10011001, %01000010, %00111100

    .res $2000 - 48, $00 ; pad the rest of the 8 KB CHR ROM
