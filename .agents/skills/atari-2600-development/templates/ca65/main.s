; Sun Skimmer — a 4 KiB cartridge. No C runtime or external assets.
.include "atari2600.inc"

.ifdef PAL
    BLANK = 45
    PAD = 18
    OVER = 36
    SEA = $b4
    HOT = $48
.else
    BLANK = 37
    PAD = 0
    OVER = 30
    SEA = $84
    HOT = $38
.endif

.zeropage
px:     .res 1
fire:   .res 1
ticks:  .res 1

; Wait exactly count lines including the line we're on. Clobbers Y.
.macro lines count
    ldy #count
:   sta WSYNC
    dey
    bne :-
.endmacro

.segment "STARTUP"
reset:
    sei
    cld
    ldx #$ff
    txs
    lda #0
    sta SWACNT
    sta SWBCNT
    ldx #$7f
:   sta $80,x
    dex
    bpl :-
    ldx #CXCLR
:   sta $00,x
    dex
    bpl :-
    lda #1
    sta CTRLPF              ; reflect the right half
    lda #76
    sta px
    lda #12
    sta AUDC0
    lda #11
    sta AUDF0
    lda #2
    sta VBLANK

.code
frame:
    sta WSYNC
    lda #2
    sta VSYNC
    .repeat 3
        sta WSYNC
    .endrepeat
    lda #0
    sta VSYNC

    ; Blank line 1. Only one of left/right may be pressed.
    inc ticks
    lda SWCHA
    and #$c0
    cmp #$40
    bne left
    lda px
    cmp #136
    bcs positioned
    inc px
    jmp positioned
left:
    cmp #$80
    bne positioned
    lda px
    cmp #17
    bcc positioned
    dec px
positioned:
    ldx #0
    lda px
    sta WSYNC

    ; Blank line 2. Keep RESP0 indexed for its four-cycle store.
    sec
coarse:
    sbc #15
    bcs coarse
fine:
    .assert >coarse = >fine, lderror, "position branch crosses a page"
    eor #7
    .repeat 4
        asl
    .endrepeat
    sta HMP0
    sta RESP0,x
    sta WSYNC
    sta HMOVE

    ; Blank line 3 and the remaining wait. Fire changes color and gates a tone.
    lda INPT4
    and #$80
    eor #$80
    sta fire
    beq idle
    lda #4
    ldx #HOT
    bne paint
idle:
    lda #0
    ldx #$0e
paint:
    sta AUDV0
    stx COLUP0
    lda #$0e
    sta COLUPF
    ldx #0
    lines BLANK-2

    ; Picture. PAL adds 18 rows at each end.
    lda #0
    sta VBLANK
.if PAD
    lda sky
    sta COLUBK
    lines PAD
.endif
    ; Sunset, 16 bands of four lines. PF2 bits 7..0 run from center out.
sunset:
    lda sky,x
    sta COLUBK
    lda sun,x
    sta PF2
    inx
    lines 4
    cpx #16
    bne sunset

    ; Ridge, 16 bands of two lines. Update the near edge first.
    ldx #0
ridge:
    lda slope,x
    sta PF0
    lda #$02
    sta COLUPF
    lda peaks,x
    sta PF1
    lda shore,x
    sta PF2
    inx
    lines 2
    cpx #16
    bne ridge

    ; Water, 32 + 16 + 48 lines. Reflect the sun above the ship.
    lda #0
    sta PF0
    sta PF1
    lda #SEA
    sta COLUBK
    lda #HOT
    sta COLUPF
    ldx #0
glint:
    lda ripples,x
    sta PF2
    inx
    lines 2
    cpx #16
    bne glint
    ldx #0
ship:
    lda hull,x
    sta GRP0
    inx
    lines 2
    cpx #8
    bne ship
    lda #0
    sta GRP0
    lines 16
    lda #SEA-2
    sta COLUBK
    lines 32+PAD

    lda #2
    sta VBLANK
    lda #0
    sta PF0
    sta COLUBK
    lines OVER-1          ; frame supplies the last WSYNC
    jmp frame

.rodata
sky:
.ifdef PAL
    .byte $d2,$d4,$d6,$c6,$c8,$68,$68,$66,$66,$48,$48,$4a,$2a,$2a,$28,$28
.else
    .byte $72,$74,$76,$66,$68,$58,$58,$56,$56,$48,$48,$3a,$2a,$2a,$28,$28
.endif
sun:
    .byte 0,0,0,0,0,0,0,0,$80,$c0,$e0,$e0,$e0,$e0,$c0,$80
slope:
    .byte 0,0,0,0,0,$80,$80,$c0,$c0,$d0,$f0,$f0,$f0,$f0,$f0,$f0
peaks:
    .byte 0,0,$08,$0c,$1c,$1e,$3e,$3f,$7f,$7f,$ff,$ff,$ff,$ff,$ff,$ff
shore:
    .byte 0,0,0,0,0,0,0,0,1,1,3,$13,$3b,$7f,$7f,$ff
ripples:
    .byte $e0,$80,$c0,0,$80,0,$c0,0,0,$80,0,0,0,$80,0,0
hull:
    .byte %00011000
    .byte %00011000
    .byte %00111100
    .byte %00100100
    .byte %10111101
    .byte %11111111
    .byte %01111110
    .byte %01000010

.segment "VECTORS"
    .word reset, reset, reset
