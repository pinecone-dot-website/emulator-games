.segment "CAST"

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
    eor #64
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

ray:
    ; Enter with full angle in A
    tax
    and #127
    sta angle
    tay
    lda advance,y
    sta slope
    txa
    bpl :+
    jmp north
:
    cpy #64
    bcs sw
    quadrant 1,1
sw:
    quadrant 0,1
north:
    cpy #64
    bcs ne
    quadrant 0,0
ne:
    quadrant 1,0

horizontal:
    lda angle
    eor #64
    tay
    lda error
    eor #255
    sta error                       ; distance to next vertical jamb
    lda #1
    bne depth
vertical:
    ldy angle
    lda #0
depth:
    sta face
    ; Error is now the fractional distance along the struck face,
    ; scaled by that axis's advance. A narrow recess at each block join.
    lda advance,y
    lsr
    lsr
    lsr
    lsr
    cmp error
    lda #0
    rol
    sta edge
    lda logDelta,x
    clc
    adc logSec,y
    bcc :+
    lda #255
:   jmp doneRay
