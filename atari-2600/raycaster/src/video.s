.segment "VIDEO"

.ifdef PAL
    PRE = 69
    POST = 62
    SKY = $b0
    STONE = $98
    ICE = $9a
.else
    PRE = 39
    POST = 32
    SKY = $80
    STONE = $78
    ICE = $aa
.endif
    .align 256
; The page index (0/128) selects identical ramps so the visible loop
; needs neither a page adjustment nor a separate vertical counter.
.repeat 2,n
    .if n=0
ceiling:
    .endif
.ifdef PAL
    .byte $b0,$b2,$b2,$b4,$b4,$b4,$d4,$d6,$d6,$d6
    .byte $64,$66,$66,$68,$48,$4a,$4a,$4c,$4e,$4e
.else
    .byte $80,$82,$82,$84,$84,$84,$64,$66,$66,$66
    .byte $44,$46,$46,$48,$38,$3a,$3a,$2c,$2e,$2e
.endif
    .if n=0
sunset:
    .endif
.ifdef PAL
    .byte $b0,$b0,$b2,$b2,$b2,$b4,$b4,$d4,$d4,$d6
    .byte $66,$66,$66,$68,$68,$48,$4a,$4a,$4c,$4c
.else
    .byte $80,$80,$82,$82,$82,$84,$84,$64,$64,$66
    .byte $46,$46,$46,$48,$48,$38,$3a,$3a,$2c,$2c
.endif
    .if n=0
ground:
    .endif
    .byte SKY+2,SKY+2,SKY+2,$0a,SKY+2,SKY+2,SKY+2,SKY+2,$08,SKY+2
    .byte SKY+2,SKY+2,$08,SKY+2,SKY+2,$06,SKY+2,$06,SKY+4,SKY+2
    .if n=0
shadow:
    .endif
    .repeat 20
        .byte SKY
    .endrepeat
    .res 48,0
.endrepeat
.ifdef PAL
hotColors: .byte $4e,$9e,$3a
coldColors: .byte $ba,$5a,$8e
.else
hotColors: .byte $2e,$ae,$ce
coldColors: .byte $9a,$4a,$6c
.endif
accents: .byte $3c,$0c,$0e
.ifdef PAL
gauge: .byte $46,$48,$4a,$4c,$4e,$4e,$4c,$4a,$4c,$4e,$4e,$4c,$4a,$48,$46,$44
.else
gauge: .byte $36,$38,$3a,$3c,$2e,$2e,$2c,$2a,$2c,$2e,$2e,$3c,$3a,$38,$36,$34
.endif

reset:
    sei
    cld
    ldx #255
    txs
    lda #0
    sta SWACNT
    sta SWBCNT
    ldx #$7f
:   sta $80,x
    sta writePort,x
    sta writePort+128,x
    dex
    bpl :-
    ldx #CXCLR
:   sta $00,x
    dex
    bpl :-
    lda #2
    sta VBLANK
    lda #STARTX
    sta px
    lda #STARTY
    sta py
    lda #64 + ((STARTX >> 4) * 2)
    sta mapX
    lda #STARTY >> 4
    sta mapY
    lda #>arrows
    sta compass+1
    lda #<arrows
    sta compass
    lda #5
    sta NUSIZ0
    sta NUSIZ1
    lda #$10
    sta CTRLPF
    lda #ICE
    sta COLUP0
    sta COLUP1
    lda #8
    sta AUDC0
    lda #12
    sta AUDC1
    lda #27
    sta AUDF0

    ldx #0
    lda #60
    jsr position
    inx
    lda #76
    jsr position
    sta WSYNC
    sta HMOVE
    sta WSYNC
    sta HMCLR
    jmp frame

; A = color clock, X = object. 24+5*floor(A/15) cycles to RESP.
position:
    sta WSYNC
    sec
coarse:
    sbc #15
    bcs coarse
fine:
    .assert >coarse = >fine, lderror, "coarse branch"
    eor #7
    asl
    asl
    asl
    asl
    sta HMP0,x
    sta RESP0,x
    rts

frame:
    sta WSYNC
    lda #2
    sta VSYNC
    sta WSYNC
    sta WSYNC
    sta WSYNC
    lda #0
    sta VSYNC
    lda #PRE
    sta TIM64T
    inc ticks
    ; SELECT cycles the wall phosphors. A short ping marks each change.
    lda SWCHB
    eor #255
    lsr
    bcc :+
    inc resetHeld
:   and #1
    tax
    eor switches
    stx switches
    beq noSelect
    txa
    beq noSelect
    inc palette
    lda palette
    cmp #3
    bcc :+
    lda #0
    sta palette
:   lda #10
    sta sound
noSelect:
    ldx palette
    lda hotColors,x
    sta warm
    lda coldColors,x
    sta cool
    lda accents,x
    sta glint
    lda thump
    sta AUDV0
    beq :+
    dec thump
:   ; Sonar uses the center sample in the published range display.
    ; Closer walls shorten the pulse interval and raise the pitch.
    bit INPT4
    bmi quiet
    lda sonar
    bne countDown
    lda #30
    sec
    sbc bars+3
    sta sonar
    lda #7
    sta sound
countDown:
    dec sonar
    lda #25
    sec
    sbc bars+3
    bne playTone
quiet:
    lda #0
    sta sonar
    lda sound
playTone:
    sta AUDF1
    lsr
    sta AUDV1
    lda sound
    beq :+
    dec sound
:   jsr callGame
    ldx #4
:   lda INTIM
    bne :-
    lda mapX
    sec
    sbc #2
    jsr position
    sta WSYNC
    sta HMOVE
    ldx front
    txa
    ora #19
    sta lastRow
    ldy #0
    sty VBLANK
    sta WSYNC
    sta HMCLR

; X walks away from the outside edge. Y carries a color between lines.
.macro band ramp, dither
    sta WSYNC
    lda ramp,x
    sta COLUBK
    lda #STONE
    sta COLUPF
    .repeat 6,i
        lda readPort+i*20,x
        sta PF0+(i .mod 3)           ; 19 26 33 | 40 47 54
    .endrepeat
    ldy warm
    lda readPort,x
    and lit
    sta WSYNC

    sta PF0
    sty COLUPF
    lda #SKY
    sta COLUBK
    .repeat 5,i
        lda readPort+(i+1)*20,x
        and lit+i+1
        sta PF0+((i+1) .mod 3)       ; 21 31 | 41 51 61
    .endrepeat
    ldy dither,x
    lda readPort,x
    and shade
    sta WSYNC

    sta PF0
    sty COLUBK
    lda cool
    sta COLUPF
    .repeat 5,i
        lda readPort+(i+1)*20,x
        and shade+i+1
        sta PF0+((i+1) .mod 3)
    .endrepeat
    ldy glint
    lda readPort,x
    and shine
    sta WSYNC

    sta PF0
    sty COLUPF
    lda #SKY
    sta COLUBK
    .repeat 5,i
        lda readPort+(i+1)*20,x
        and shine+i+1
        sta PF0+((i+1) .mod 3)       ; 21 31 | 41 51 61
    .endrepeat
.endmacro

upper:
    band ceiling,sunset
    cpx lastRow
    beq lower
    inx
    jmp upper
lower:
    band ground,shadow
    cpx front
    beq hud
    dex
    jmp lower
hud:
    sta WSYNC
    lda #0
    sta PF0
    sta PF1
    sta PF2
    lda #ICE
    sta COLUBK
    sta WSYNC
    lda #0
    sta COLUBK
    lda #$0e
    sta COLUPF
    ldx #0

; Each instrument row lasts two lines. P0/P1 make a 32-clock map,
; the ball is the location pip, PF1 is reused on the right for range.
    txa
    lsr
    tay
    lda (compass),y
    sta row
    lda meter,y
    eor #255
    and #$7f
    sta lastRow
instruments:
    lda #0
    cpx mapY
    bne :+
    lda #2
:   sta WSYNC
    sta ENABL
    lda row
    sta PF1
    lda mapHalf0,x
    sta GRP0
    lda mapHalf1,x
    sta GRP1
    lda gauge,x
    sta COLUPF
    nop
    nop
    nop
    nop
    nop
    lda lastRow
    sta PF1
    sta WSYNC
    lda row
    sta PF1
    inx
    txa
    lsr
    tay
    lda (compass),y
    sta row
    .repeat 7
        nop
    .endrepeat
    lda lastRow
    sta PF1
    cpx #16
    beq foot
    lda meter,y
    eor #255
    and #$7f
    sta lastRow
    jmp instruments
foot:

    sta WSYNC
    lda #0
    sta ENABL
    sta GRP0
    sta GRP1
    sta PF1
    sta WSYNC
    lda #STONE
    sta COLUBK
    sta WSYNC
    lda #2
    sta VBLANK
    lda #0
    sta COLUBK
    lda #POST
    sta TIM64T
    jsr callGame
:   lda INTIM
    bne :-
    jmp frame
