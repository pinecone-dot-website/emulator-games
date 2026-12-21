.segment "GAME"
; Two calls per TV field. Check the RIOT clock before starting each
; indivisible job. A border hit takes at most 14 steps on each axis.
work:
    lda phase
    beq beginView
    cmp #1
    bne :+
    jmp moreRays
:
    jmp integrate
yield:
    jmp doneGame

beginView:
    lda INTIM
    cmp #22
    bcc yield
    ; From rest respond to the very next blank. Avoid spending a whole
    ; additional render waiting for an identical view to finish.
    lda renders
    beq :+
    lda resetHeld
    bne :+
    lda SWCHA
    and #$f0
    cmp #$f0
    beq yield
:   jsr controls
    lda px
    lsr
    lsr
    lsr
    lsr
    sta cell
    lda py
    and #$f0
    ora cell
    sta cell
    tax
    lda rayTicks,x
    sta budget

    ; Fractions are constant for all 40 rays. Flipping the low nibble
    ; measures to the opposite cell boundary.
    .macro pointers pos, direct, reverse
        lda pos
        and #15
        tax
        lda ptrLo,x
        sta direct
        lda ptrHi,x
        sta direct+1
        txa
        eor #15
        tax
        lda ptrLo,x
        sta reverse
        lda ptrHi,x
        sta reverse+1
    .endmacro
    pointers px,sxPos,sxNeg
    pointers py,syNeg,syPos

    lda front
    eor #128
    sta back
    tax
    lda #0
    sta column
    .repeat 120,i
        sta writePort+i,x
    .endrepeat
    .repeat 18,i
        sta backLit+i
    .endrepeat
    inc phase
moreRays:
    lda INTIM
    cmp budget
    bcs :+
    jmp doneGame
:
    ldx column
    lda angles,x
    clc
    adc heading
    jsr callRay
    ; Logarithms turn perpendicular projection into one subtraction.
    ldx column
    sec
    sbc fish,x
    bcs :+
    lda #0
:   tay
    lda project,y
    sta height
    ; Sample the center of each six-ray bundle for the proximity meter.
    lda barIndex,x
    bmi :+
    tay
    lda height
    sta backBars,y
:
    lda bits,x
    sta mask
    ; Scatter ONE bit into the first row a wall reaches. The prefix
    ; pass extends that bit to the horizon once every ray is in.
    lda planeBase,x
    ora back
    clc
    adc #20
    sec
    sbc height
    tay
    lda readPort,y
    ora mask
    sta writePort,y

    ldy planes,x
    lda height
    cmp #3
    bcc nextRay                     ; fog
    lda face
    bne side
    lda mask
    ora backLit,y
    sta backLit,y
side:
    lda edge
    bne nextRay
    lda mask
    ora backShade,y
    sta backShade,y
highlight:
    lda height
    cmp #6
    bcc nextRay
    lda material
    cmp #2
    beq stripe
    lda face
    bne nextRay
stripe:
    lda mask
    ora backShine,y
    sta backShine,y
nextRay:
    inc column
    lda column
    cmp #40
    beq finish
    jmp moreRays
finish:
    lda back
    sta offset
    inc phase
integrate:
    lda phase
    cmp #8
    bne :+
    jmp publish
:
    lda INTIM
    cmp #5
    bcs :+
    jmp doneGame
:
    ldx offset
    lda readPort,x
    .repeat 19,i
        ora readPort+1+i,x
        sta writePort+1+i,x
    .endrepeat
    txa
    clc
    adc #20
    sta offset
    inc phase
    jmp integrate

publish:
    lda INTIM
    cmp #14
    bcs :+
    jmp doneGame
:
    lda back
    sta front
    .repeat 25,i
        lda backLit+i
        sta lit+i
    .endrepeat
    lda px
    lsr
    lsr
    lsr
    and #$1e
    clc
    adc #64
    sta mapX
    lda py
    lsr
    lsr
    lsr
    lsr
    sta mapY
    lda heading
    clc
    adc #8
    and #$f0
    lsr
    clc
    adc #<arrows
    sta compass
    lda #>arrows
    sta compass+1
    .repeat 8,j
        lda #(14-2*j)
        .repeat 7,i
            cmp bars+i
            rol meter+j
        .endrepeat
    .endrepeat
    inc renders
    lda #0
    sta phase
    jmp beginView

barIndex:
    .repeat 40,i
        .if i .mod 6 = 1
            .byte i / 6
        .else
            .byte $ff
        .endif
    .endrepeat

; Sample the stick once per view. Sliding is two independent axis moves.
controls:
    lda resetHeld
    beq :+
    lda #STARTX
    sta px
    lda #STARTY
    sta py
    lda #0
    sta heading
    sta resetHeld
    sta stride
    rts
:   lda SWCHA
    eor #$ff
    sta stick
    ldx heading
    bit INPT4
    bpl strafe
    lda stick
    and #$c0
    beq walkDirection
    bmi turnRight
    txa
    sec
    sbc #TURN
    jmp turned
turnRight:
    txa
    clc
    adc #TURN
turned:
    sta heading
    tax
walkDirection:
    lda stick
    and #$30
    beq still
    and #$20
    beq move
    txa
    eor #128
    tax
    jmp move
strafe:
    lda stick
    and #$c0
    beq walkDirection
    bmi right
    txa
    sec
    sbc #64
    tax
    jmp move
right:
    txa
    clc
    adc #64
    tax
    jmp move
still:
    rts
move:
    lda walk,x
    sta stepX
    txa
    sec
    sbc #64
    tax
    lda walk,x
    sta stepY

    ; Test both corners of the leading edge of a 7x7 subcell box.
    .macro tryAxis pos, other, delta, horizontalMove
        .local negative, lead, blocked, test
        lda delta
        beq blocked
        clc
        adc pos
        sta trial
        ldx delta
        bmi negative
        clc
        adc #3
        jmp lead
negative:
        sec
        sbc #3
lead:
        .if horizontalMove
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
        .if horizontalMove
            and #$f0
        .else
            lsr
            lsr
            lsr
            lsr
        .endif
        ora probe
        tax
        lda collision,x
        bne blocked
        dey
        bpl test
        lda trial
        sta pos
blocked:
    .endmacro
    lda px
    sta oldX
    lda py
    sta oldY
    tryAxis px,py,stepX,1
    tryAxis py,px,stepY,0
    lda px
    cmp oldX
    bne moved
    lda py
    cmp oldY
    beq :+
moved:
    inc stride
    lda stride
    and #3
    bne :+
    lda #5
    sta thump
:   rts
corners: .byte 3,253
