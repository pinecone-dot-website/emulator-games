; Standard 16 KiB GAME cartridge. The KERNAL checks CBM80 on reset.
.segment "HEADER"
    .byte "C64 CARTRIDGE   "
    .dbyt 0,$40,$0100,0
    .byte 0,0
    .res 6,0
    .byte "FAR BEACON"
    .res 22,0
    .byte "CHIP"
    .dbyt 0,$4010,0,0,$8000,$4000
.code
    .word cold,cold
    .byte $c3,$c2,$cd,$38,$30
cold:
    sei
    cld
    ldx #$ff
    txs
    jsr $ff84
    jsr $ff87
    jsr $ff8a
    jsr $ff81
    sei
    ldx #0
:   .repeat $38,i
        lda payload+i*$100,x
        sta $0801+i*$100,x
    .endrepeat
    inx
    beq :+
    jmp :-
:   jmp $080d
payload:
    .incbin "build/beacon.prg",2
    .assert payload+$3800 <= $c000, lderror, "copy exceeds ROM"
