; Expand the ROM constants once at startup instead of shipping 13 KiB
; of product, glyph and screen tables in the cartridge.
tables:
    ldy #0
    sty ptr
angleLoop:
    lda advance,y
    sta tmp
    lda #0
    sta tmp+1
    .repeat 3
        asl tmp
        rol tmp+1
    .endrepeat
    lda tmp
    sta tmp+2
    lda tmp+1
    sta tmp+3
    asl tmp
    rol tmp+1
    lda #>PRODUCT
    sta ptr+1
    ldx #16
:   lda tmp+3               ; floor((2*f+1)*advance/32)
    sta (ptr),y
    inc ptr+1
    clc
    lda tmp+2
    adc tmp
    sta tmp+2
    lda tmp+3
    adc tmp+1
    sta tmp+3
    dex
    bne :-
    iny
    bne angleLoop

    ; Each glyph is an ordered pair of four-dot strips. Draw the
    ; lower alphabet with its own floor, flipping only the geometry.
    lda #<SKY
    sta ptr
    sta ptr2
    lda #>SKY
    sta ptr+1
    lda #>GROUND
    sta ptr2+1
    lda #0
    sta tmp
glyph:
    lda tmp
    lsr
    and #$78
    tax
    lda tmp
    asl
    asl
    asl
    and #$78
    sta tmp+1
    ldy #0
:   lda skyHalf,x
    asl
    asl
    asl
    asl
    sta tmp+2
    lda floorHalf,x
    asl
    asl
    asl
    asl
    sta tmp+3
    inx
    stx tmp+4
    ldx tmp+1
    lda skyHalf,x
    ora tmp+2
    sta (ptr),y
    lda floorHalf,x
    ora tmp+3
    sta (ptr2),y
    inc tmp+1
    ldx tmp+4
    iny
    cpy #8
    bne :-
    clc
    lda ptr
    adc #8
    sta ptr
    sta ptr2
    bcc :+
    inc ptr+1
    inc ptr2+1
:   inc tmp
    bne glyph

    ; Install the irregularly numbered empty-space glyphs.
    lda #<gridTiles
    sta ptr
    lda #>gridTiles
    sta ptr+1
    ldx #0
copyGrid:
    lda gridLo,x
    sta ptr2
    lda gridHi,x
    sta ptr2+1
    ldy #7
:   lda (ptr),y
    sta (ptr2),y
    dey
    bpl :-
    clc
    lda ptr
    adc #8
    sta ptr
    bcc :+
    inc ptr+1
:   inx
    cpx #GRID_COUNT
    bne copyGrid

    ; 240 ray states = 6 finishes x 40 heights. A ray indexes ten
    ; pages, one per tile row. Build both nybble positions.
    ldx #0
    stx tmp
finish:
    lda #1
    sta tmp+1
heightLoop:
    lda #>LEFT
    sta ptr+1
    lda #>RIGHT
    sta ptr2+1
    stx ptr
    stx ptr2
    lda #36
    sta tmp+2
rowLoop:
    ldy tmp
    lda tmp+1
    sec
    sbc tmp+2
    bcc blank
    beq blank
    cmp #4
    bcc cap
    lda full,y
    bne storeTile
cap:
    clc
    adc rim,y
    bne storeTile
blank:
    lda #0
storeTile:
    ldy #0
    sta (ptr2),y
    asl
    asl
    asl
    asl
    sta (ptr),y
    inc ptr+1
    inc ptr2+1
    sec
    lda tmp+2
    sbc #4
    sta tmp+2
    bpl rowLoop
    inx
    inc tmp+1
    lda tmp+1
    cmp #41
    bcc heightLoop
    inc tmp
    lda tmp
    cmp #6
    bcc finish
    rts
full: .byte 7,8,9,10,11,12
rim:  .byte 0,3,3,0,3,3
