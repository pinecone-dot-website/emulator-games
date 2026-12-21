setupVideo:
    ldx #0
:   lda #0
    .repeat 4,i
        sta SCREEN0+i*$100,x
        sta SCREEN1+i*$100,x
    .endrepeat
    lda #10                ; MC character, local red
    .repeat 4,i
        sta $d800+i*$100,x
    .endrepeat
    .repeat (HUD_BYTES+255)/256,i
        lda hudTiles+i*$100,x
        sta PANEL+i*$100,x
    .endrepeat
    inx
    bne :-
    ldx #199
:   lda hudScreen,x
    sta SCREEN0+800,x
    sta SCREEN1+800,x
    lda hudInk,x
    sta $d800+800,x
    dex
    cpx #255
    bne :-
    ldx #191
:   lda disc0,x
    sta SPRITES,x
    dex
    cpx #255
    bne :-
    ldx #2
:   txa
    ora #$80
    sta SCREEN0+$3f8,x
    sta SCREEN1+$3f8,x
    dex
    bpl :-
    lda #3
    sta $d017
    sta $d01b
    sta $d01d
    lda #79
    sta $d001
    sta $d003
    lda #1
    sta $d027
    lda #7
    sta $d029
    sta $d028
    lda #$18
    sta $d016
    lda #0
    sta $d023
    lda #15
    sta $d418
    lda #$05
    sta $d405
    lda #$84
    sta $d406
    lda #$08
    sta $d408
    lda #$03
    sta $d40c
    lda #$42
    sta $d40d
    rts

; Only called before enabling the display or in the bottom border.
present:
    lda front
    eor #$10
    sta front
    lda sunX
    sta $d000
    sta $d002
    ora sunBit
    beq noSun
    lda #7
    bne enable
noSun:
    lda #4
enable:
    sta $d015
    lda sunBit
    asl
    ora sunBit
    sta $d010
    lda pipX
    sta $d004
    lda pipY
    sta $d005
    lda depth+39
    sta range
    ; No second color RAM exists. Unroll the column writes so even
    ; NTSC has time for all 800 cells before the first bad line.
    .repeat 40,col
        lda inks+col
        .repeat 20,r
            sta $d800+40*r+col
        .endrepeat
    .endrepeat
    inc renders
    lda #0
    sta ready
    rts

; At lines +1 and +5 the sky uses just one of its two background
; colors. Change the other without a horizontal tear, even with DMA.
raster:
    pha
    txa
    pha
    lda #1
    sta $d019
    ldx irqIndex
    bne :+
    jmp border
:
    cpx #19
    beq horizon
    cpx #20
    beq dashboard
    lda colors,x
    sta $d021
    inx
    lda colors,x
    sta $d022
schedule:
    stx irqIndex
    lda lines,x
    sta $d012
done:
    pla
    tax
    pla
    rti

; Switch after the final character fetch of the old row. No sprites
; active on either split line. Set the new graphics base before the
; next bad line takes the bus.
horizon:
    lda front
    ora #4
:   ldx $d012
    cpx #130
    bne :-
    .repeat 24
        nop
    .endrepeat
    sta $d018
    lda #0
    sta $d021
    lda gridInk
    sta $d022
    ldx #20
    bne schedule
dashboard:
    lda front
    ora #6
:   ldx $d012
    cpx #210
    bne :-
    .repeat 24
        nop
    .endrepeat
    sta $d018
    ldx #0
    jmp schedule

border:
    inc ticks
    lda $dc00
    eor #255
    and #31
    sta buttons
    bne :+
    jsr keys
:   lda ready
    beq :+
    jsr present
:   lda front
    ora #2
    sta $d018
    lda #0
    sta $d021
    sta $d022
    jsr sound
    ldx #1
    jmp schedule

lines:
    .byte 251
    .repeat 9,i
        .byte 52+i*8,56+i*8
    .endrepeat
    .byte 129,209
colors:
    .byte 0,0,6,6,6,6,14,14,4,4,2,2,8,8,10,10,10,10,10,10

; Port 2 wins when active. Pull one keyboard column low at a
; time via DDRA and leave all other lines floating.
keys:
    lda #0
    sta $dc00
    lda #2
    sta $dc02
    lda $dc01
    eor #$ff
    and #$26
    tax
    lda was,x
    sta buttons
    lda #4
    sta $dc02
    lda $dc01
    eor #$ff
    and #6
    tax
    and #2
    beq :+
    sta resetKey
:   txa
    and #4
    asl
    ora buttons
    sta buttons
    lda #$80
    sta $dc02
    lda $dc01
    eor #$ff
    and #$10
    ora buttons
    sta buttons
    lda #0
    sta $dc02
    rts
was:
    .repeat 39,i
        .byte ((i & 2) >> 1) | (i & 4) | ((i & 32) >> 4)
    .endrepeat

sound:
    lda stepGate
    beq releaseStep
    dec stepGate
    lda #$81
    bne step
releaseStep:
    lda #$80
step:
    sta $d40b
    lda buttons
    and #16
    beq off
    lda sonar
    bne tick
    lda #51
    sec
    sbc range
    sta sonar
    lda #3
    sta tone
    lda range
    clc
    adc #30
    sta $d401
tick:
    dec sonar
    lda tone
    beq release
    dec tone
    lda #$11
    bne gate
off:
    lda #0
    sta sonar
    sta tone
release:
    lda #$10
gate:
    sta $d404
    ldx tone
    lda pulse,x
    sta gridInk
    lda pipColor,x
    sta $d029
    rts
pulse:    .byte 14,14,3
pipColor: .byte 7,7,1
