.setcpu "6502"
.export px, buttons, ticks

.segment "BSS"
px:      .res 1                  ; pairs of dots, 0..148
buttons: .res 1                  ; active high after conversion
ticks:   .res 1

.ifdef CART
.segment "HEADER"
    .byte "C64 CARTRIDGE   "
    .dbyt 0, $40, $0100, 0       ; header length, version, normal cartridge
    .byte 0, 1                   ; EXROM low, GAME high
    .res 6, 0
    .byte "ORBIT"
    .res 27, 0
    .byte "CHIP"
    .dbyt 0, $2010, 0, 0, $8000, $2000
.segment "CODE"
    .word cold, cold
    .byte $c3,$c2,$cd,$38,$30    ; CBM80
cold:
    sei
    cld
    ldx #$ff
    txs
    jsr $ff84                    ; IOINIT
    jsr $ff87                    ; RAMTAS
    jsr $ff8a                    ; RESTOR
    jsr $ff81                    ; CINT
.else
.segment "HEADER"
    .word $0801
.segment "CODE"
    .word end_basic, 10
    .byte $9e, "2061", 0         ; 10 SYS2061
end_basic:
    .word 0
    .assert * = $080d, lderror, "SYS target moved"
.endif

start:
    sei                          ; dedicated game loop, no KERNAL keyboard scan
    cld
    lda #$7f
    sta $dc0d
    sta $dd0d
    lda $dc0d
    lda $dd0d
    lda $dd02
    ora #3
    sta $dd02
    lda $dd00
    ora #3
    sta $dd00                    ; VIC bank 0
    lda #0
    sta $dc02                    ; CIA1 port A inputs, joystick 2
    sta $dc03
    sta $d011                    ; blank during setup
    sta $d01a
    sta $d015
    sta $d017
    sta $d01b
    sta $d01c
    sta $d01d
    sta $d021
    sta ticks
    ldx #24
clear_sid:
    sta $d400,x
    dex
    bpl clear_sid
    lda #$14                     ; screen $0400, ROM font at VIC $1000
    sta $d018
    lda #8
    sta $d016
    lda #6
    sta $d020
    ldx #0
clear:
    lda #32
    .repeat 4, page
        sta $0400 + page*$100,x
    .endrepeat
    lda #14
    .repeat 4, page
        sta $d800 + page*$100,x
    .endrepeat
    inx
    bne clear
    lda #46                      ; stars
    .repeat 47, n
        sta $0400 + ((n*137 + n*n*13 + 7) .mod 1000)
    .endrepeat
    ldx #62
copy:
    lda ship,x
    sta $2000,x
    dex
    bpl copy
    lda #$80                     ; $2000 / 64
    sta $07f8
    lda #140
    sta $d001
    lda #74
    sta px
    lda #$1b
    sta $d011
    lda #1
    sta $d015
    lda #15
    sta $d418                    ; voice 1, sawtooth on fire
    lda #$1d
    sta $d401
    lda #$08
    sta $d405
    lda #$84
    sta $d406

frame:
    bit $d011                    ; wait for raster 256, then for wrap to 0
    bpl frame
wrap:
    bit $d011
    bmi wrap
    inc ticks
    lda $dc00
    eor #$ff
    and #$1f
    sta buttons
    and #4
    beq right
    lda px
    beq draw
    dec px
    jmp draw
right:
    lda buttons
    and #8
    beq draw
    lda px
    cmp #148
    bcs draw
    inc px
draw:
    lda px
    clc
    adc #12                      ; sprite origin X = 24 + 2*px
    asl
    sta $d000
    lda #0
    rol
    sta $d010                    ; only sprite 0 enabled
    ldx #3                       ; cyan
    lda buttons
    and #16
    beq quiet
    ldx #7                       ; yellow
    lda #$21
    bne sound
quiet:
    lda #$20
sound:
    sta $d404
    stx $d027
    jmp frame

ship:
    .byte $00,$18,$00, $00,$18,$00, $00,$3c,$00
    .byte $00,$3c,$00, $00,$7e,$00, $00,$7e,$00
    .byte $00,$e7,$00, $00,$c3,$00, $10,$c3,$08
    .byte $11,$e7,$88, $33,$ff,$cc, $37,$ff,$ec
    .byte $7f,$ff,$fe, $7f,$ff,$fe, $fc,$ff,$3f
    .byte $f0,$7e,$0f, $c0,$00,$03, $00,$66,$00
    .byte $00,$24,$00, $00,$24,$00, $00,$00,$00
    .assert * - ship = 63, error, "sprite must be 21 rows"
