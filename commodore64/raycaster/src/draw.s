pairIndex:
    .repeat 40,i
        .byte i,i+40
    .endrepeat

; Mix two projected strips into a screen code. The paired row uses
; the same code with a different VIC character set below the horizon.
.macro drawPage screen
    .local nextColumn, cockpit
    ldx #39
nextColumn:
    ldy states,x
    lda paint,y
    cmp #8
    bne :+
    ldy states+40,x        ; when a joint shares a cell, use its neighbor
    lda paint,y
:   sta inks,x
    .repeat 10,r
        ldy states,x
        lda LEFT+r*$100,y
        ldy states+40,x
        ora RIGHT+r*$100,y
        sta screen+r*40,x
        bne :+
        lda gridCode+r*40,x
:       sta screen+(19-r)*40,x
    .endrepeat
    dex
    bmi cockpit
    jmp nextColumn
cockpit:
    ldx direction
    lda compassTiles,x
    sta screen+23*40+12
    lda tens,x
    sta screen+23*40+13
    lda units,x
    sta screen+23*40+14
    ldx depth+39
    lda rangeHi,x
    sta screen+23*40+24
    lda rangeLo,x
    sta screen+23*40+25
    lda rangeFrac,x
    sta screen+23*40+27
    .repeat 9,i
        ldx depth+3+i*9
        lda level0,x
        sta screen+21*40+30+i
        lda level1,x
        sta screen+22*40+30+i
        lda level2,x
        sta screen+23*40+30+i
    .endrepeat
    rts
.endmacro

draw:
    lda front
    bne :+
    jmp secondPage
:
    drawPage SCREEN0
secondPage:
    drawPage SCREEN1

; Signed 1/256-cell movement. Carry four extra fractional bits between
; casts. Test both corners of the leading edge before moving each axis.
.macro tryAxis pos, sub, other, across
    .local neg, lead, blocked, test
    sta delta
    beq blocked
    clc
    adc sub
    sta sub
    and #$f0
    lsr
    lsr
    lsr
    lsr
    cmp #8
    bcc :+
    ora #$f0
:   clc
    adc pos
    sta trial
    lda sub
    and #15
    sta sub
    lda trial
    ldy delta
    bmi neg
    clc
    adc #3
    jmp lead
neg:
    sec
    sbc #3
lead:
    .if across
        lsr
        lsr
        lsr
        lsr
    .else
        and #$f0
    .endif
    sta probe
    ldy #1
test:
    lda other
    clc
    adc corners,y
    .if across
        and #$f0
    .else
        lsr
        lsr
        lsr
        lsr
    .endif
    ora probe
    tax
    lda world,x
    bne blocked
    dey
    bpl test
    lda trial
    cmp pos
    beq blocked
    sta pos
    inc moved
blocked:
.endmacro
corners: .byte 3,253

move:
    lda buttons
    sta tmp
    and #12
    beq forward
    ldx tmp
    cpx #16
    bcs strafe
    and #8
    beq turnLeft
    clc
    lda heading
    adc #6
    sta heading
    bcc forward
    lda heading+1
    eor #1
    sta heading+1
    jmp forward
turnLeft:
    sec
    lda heading
    sbc #6
    sta heading
    bcs forward
    lda heading+1
    eor #1
    sta heading+1
forward:
    lda tmp
    and #3
    bne :+
    rts
:   ldx #0
    and #2
    beq translate
    ldx #128
    bne translate
strafe:
    ldx #64
    and #8
    bne translate
    ldx #192
translate:
    stx tmp
    lda #0
    sta moved
    lda heading+1
    lsr
    lda heading
    ror
    clc
    adc tmp
    sta tmp
    tax
    lda walk,x
    tryAxis px,fx,py,1
    sec
    lda tmp
    sbc #64
    tax
    lda walk,x
    tryAxis py,fy,px,0
    lda moved
    beq :+
    inc stride
    lda stride
    and #7
    bne :+
    lda #3
    sta stepGate
:   rts
