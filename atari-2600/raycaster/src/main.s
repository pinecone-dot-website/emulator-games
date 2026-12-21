; Far Beacon • 6507 / TIA • CBS RAM Plus
.include "atari2600.inc"
writePort = $f000
readPort  = $f100

.zeropage
px:          .res 1                 ; Q4.4, sampled in the middle of each bin
py:          .res 1
heading:     .res 1
renders:     .res 1
front:       .res 1                 ; 0 or 128
column:      .res 1
ticks:       .res 1
phase:       .res 1

lit:         .res 6                 ; PF0 PF1 PF2 twice, in beam order
shade:       .res 6
shine:       .res 6
bars:        .res 7
mapX:        .res 1
mapY:        .res 1
compass:     .res 2
backLit:     .res 6
backShade:   .res 6
backShine:   .res 6
backBars:    .res 7

back:        .res 1
cell:        .res 1
sxPos:       .res 2                 ; fraction product pointers
sxNeg:       .res 2
syPos:       .res 2
syNeg:       .res 2
angle:       .res 1
slope:       .res 1
error:       .res 1
face:        .res 1
material:    .res 1
edge:        .res 1
budget:      .res 1
height:      .res 1
mask:        .res 1
offset:      .res 1
stick:       .res 1
stepX:       .res 1
stepY:       .res 1
oldX:        .res 1
oldY:        .res 1
trial:       .res 1
probe:       .res 1
stride:      .res 1
thump:       .res 1
sound:       .res 1
sonar:       .res 1
resetHeld:   .res 1
row:         .res 1
meter:       .res 8
lastRow:     .res 1
palette:     .res 1
switches:    .res 1
warm:        .res 1
cool:        .res 1
glint:       .res 1

.include "tables.inc"
.assert products = $f200, lderror, "sync product pointer tables with CAST"
.assert >arrows = >(arrows+127), lderror, "compass lookup crosses a page"
.assert backBars+7-backLit = 25, error, "publish copy size"
.assert bars+7-lit = 25, error, "published mask size"
.include "cast.s"
.include "game.s"
.include "video.s"

; All three banks decode exactly the same bus instructions here. A read
; swaps the ROM under the PC before the next opcode is fetched.
callRay = $ffd0
callGame = $ffd6
doneRay = $ffdc
doneGame = $ffe0
boot = $ffe4
.macro gates name
    .segment name
    bit $fff8
    jmp ray
    bit $fff9
    jmp work
    bit $fff9
    rts
    bit $fffa
    rts
    bit $fffa
    jmp reset
    .res 18,$ff
    .word boot,boot
.endmacro
gates "GATE0"
gates "GATE1"
gates "GATE2"
