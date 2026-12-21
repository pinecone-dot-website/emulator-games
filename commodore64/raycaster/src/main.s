; Far Beacon, Commodore 64. All mutable data lives in RAM on both boot paths.
.setcpu "6502"
SCREEN0 = $4000
SCREEN1 = $4400
SKY = $4800
GROUND = $5000
PANEL = $5800
SPRITES = $6000
PRODUCT = $c000
LEFT = $e000
RIGHT = $ea00

.zeropage
px:         .res 1
py:         .res 1
heading:    .res 2
buttons:    .res 1
ticks:      .res 1
renders:    .res 1
front:      .res 1       ; $00 or $10 in D018
ready:      .res 1
irqIndex:   .res 1
tone:       .res 1
stepGate:   .res 1
sonar:      .res 1
range:      .res 1
stride:     .res 1
fx:         .res 1       ; movement accumulates four more fraction bits
fy:         .res 1
trial:      .res 1
probe:      .res 1
delta:      .res 1
moved:      .res 1
cell:       .res 1
sxPos:      .res 2
sxNeg:      .res 2
syPos:      .res 2
syNeg:      .res 2
base:       .res 2
angle:      .res 1
slope:      .res 1
error:      .res 1
face:       .res 1
material:   .res 1
column:     .res 1
direction:  .res 1
sunX:       .res 1
sunBit:     .res 1
pipX:       .res 1
pipY:       .res 1
states:     .res 80
depth:      .res 80
inks:       .res 40
resetKey:   .res 1
gridInk:    .res 1
; Also used at boot while the frame loop is stopped.
ptr = states
ptr2 = states+2
tmp = states+4

.include "data.inc"

.segment "HEADER"
    .word $0801
.code
    .word endBasic,10
    .byte $9e,"2061",0
endBasic:
    .word 0
start:
    .assert * = $080d, lderror, "SYS and cartridge entry"
    sei
    cld
    ldx #$ff
    txs
    lda #$7f
    sta $dc0d
    sta $dd0d
    lda $dc0d
    lda $dd0d
    lda #0
    sta $d01a
    sta $d011
    sta $d020
    sta $d021
    sta $d015
    sta $d01c
    sta $dc02
    sta $dc03
    ldx #24
:   sta $d400,x
    dex
    bpl :-
    ldx #$fd
:   sta $02,x
    dex
    cpx #$ff
    bne :-
    lda #<nmi
    sta $fffa
    lda #>nmi
    sta $fffb
    lda #<raster
    sta $fffe
    lda #>raster
    sta $ffff
    lda $01
    and #$f8
    ora #5                 ; I/O visible, RAM vectors and row tables
    sta $01
    lda $dd02
    ora #3
    sta $dd02
    lda $dd00
    and #$fc
    ora #2
    sta $dd00
    jsr tables
    jsr setupVideo
    lda #STARTX
    sta px
    lda #STARTY
    sta py
    jsr render
    ; Install the first finished picture in the bottom border.
:   lda $d012
    cmp #251
    bne :-
    lda #251
    sta $d012
    lda #1
    sta $d019
    sta $d01a
    jsr present
    lda #$1b
    sta $d011
    cli

loop:
    lda ready
    bne loop
    lda resetKey
    beq :+
    lda #STARTX
    sta px
    lda #STARTY
    sta py
    lda #0
    sta heading
    sta heading+1
    sta resetKey
    sta fx
    sta fy
    beq repaint
:   lda buttons
    and #$0f
    beq loop
    jsr move
repaint:
    jsr render
    lda #1
    sta ready
    jmp loop
nmi:
    rti

.include "init.s"
.include "cast.s"
.include "draw.s"
.include "video.s"
