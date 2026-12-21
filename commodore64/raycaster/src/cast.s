; Adapted from atari-2600/raycaster. The 6510 uses 512 headings.


; Each octant pair has its own loop so neither the step directions nor
; the crossing axis need to be decoded in the inner loop. X = 16*y + x.
; Before ADC the accumulator holds c*distanceY + (256-c)*(1-distanceX).
; A carry means we hit the X plane first. The low byte already contains
; the next error. LDY tests the map without disturbing it.
.macro quadrant east, south
    .local next, stepYLine, hitX, hitY
    ldy angle
    .if south
        lda (syPos),y
    .else
        lda (syNeg),y
    .endif
    sta error
    tya
    eor #128
    tay
    .if east
        lda (sxPos),y
    .else
        lda (sxNeg),y
    .endif
    clc
    adc error
    ldx cell
next:
    clc
    adc slope
    bcc stepYLine
    .if east
        inx
    .else
        dex
    .endif
    ldy world,x
    beq next
hitX:
    sta error
    sty material
    txa
    .repeat 4
        asl
    .endrepeat
    .if east
        clc                         ; floor(boundary - (pos + .5))
        sbc px
    .else
        eor #$ff
        clc
        adc px
        sbc #15                     ; carry set as px >= boundary
    .endif
    tax
    jmp vertical
stepYLine:
    sta error
    txa                             ; carry clear from BCC
    .if south
        adc #16
    .else
        adc #$f0
    .endif
    tax
    lda error
    ldy world,x
    beq next
hitY:
    sta error
    sty material
    txa
    and #$f0
    .if south
        clc
        sbc py
    .else
        eor #$ff
        clc
        adc py
        sbc #15
    .endif
    tax
    jmp horizontal
.endmacro

render:
    lda px
    lsr
    lsr
    lsr
    lsr
    sta cell
    asl
    clc
    adc #168                ; 24 + 144
    sta pipX
    lda py
    and #$f0
    ora cell
    sta cell
    lda py
    and #$f0
    lsr
    lsr
    lsr
    clc
    adc #214
    sta pipY

    .macro pointers pos, direct, reverse
        lda pos
        and #15
        ora #>PRODUCT
        sta direct+1
        eor #15
        sta reverse+1
    .endmacro
    pointers px,sxPos,sxNeg
    pointers py,syNeg,syPos

    lda heading+1
    lsr
    lda heading
    ror
    sta direction
    tax
    lda sunLo,x
    sta sunX
    lda sunHi,x
    sta sunBit
    sec
    lda heading
    sbc #64
    sta base
    lda heading+1
    sbc #0
    sta base+1
    ldx #79
ray:
    stx column
    lda angles,x
    clc
    adc base
    sta angle
    tay
    lda advance,y
    sta slope
    lda base+1
    adc #0
    and #1
    beq south
    jmp north
south:
    cpy #128
    bcs sw
    quadrant 1,1
sw:
    quadrant 0,1
north:
    cpy #128
    bcs ne
    quadrant 0,0
ne:
    quadrant 1,0

horizontal:
    lda angle
    eor #128
    tay
    lda error
    eor #255
    sta error
    lda #40
    bne hit
vertical:
    ldy angle
    lda #0
hit:
    sta face
    lda logDelta,x
    clc
    adc logSec,y
    bcc :+
    lda #255
:   ldx column
    sec
    sbc fish,x
    bcs :+
    lda #0
:   tax
    lda project,x
    ldx column
    sta depth,x
    cmp #8
    bcc fog
    ; At impact the DDA residual spans the struck face. Use both
    ; ends so the joint stays put when a ray changes quadrants.
    lda error
    cmp seamWidth,y
    bcc seam
    lda advance,y
    sec
    sbc error
    cmp seamWidth,y
    bcc seam
    lda material
    cmp #2
    beq pylon
    lda face
    jmp classify
seam:
    lda #80
    bne classify
fog:
    lda #200
    bne classify
pylon:
    lda face
    clc
    adc #120
classify:
    clc
    adc depth,x               ; 1..240. Tables start at 0.
    sec
    sbc #1
    ldy pairIndex,x
    sta states,y
    dex
    bmi allRays
    jmp ray
allRays:
    jmp draw
