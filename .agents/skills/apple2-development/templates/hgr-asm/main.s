; Apple II hi-res template for ca65: a 14x8 sprite you move with I J K L (or the arrow keys)
; over a hi-res background, double-buffered by drawing on the hidden page and flipping.
; ESC restores text mode and returns to whatever ran it (DOS 3.3, ProDOS BASIC.SYSTEM, monitor).
; Build: make   (needs cc65: brew install cc65). Raw binary, loads and runs at $6000: BRUN GAME.
; Runs on any Apple II with 48K: no ROM calls, no 65C02 opcodes, no IIe-only switches.

KBD      = $C000        ; bit 7 set = a key is waiting; low 7 bits = ASCII
KBDSTRB  = $C010        ; any access clears the waiting flag
SPKR     = $C030        ; any access toggles the speaker cone
TXTCLR   = $C050        ; graphics
TXTSET   = $C051        ; text
MIXCLR   = $C052        ; full-screen graphics (no 4 text lines at the bottom)
LOWSCR   = $C054        ; show page 1
HISCR    = $C055        ; show page 2 (LOWSCR+1, so "lda LOWSCR,x" with X=0/1 picks the page)
HIRES    = $C057        ; hi-res instead of lo-res

GROUND_Y = 160          ; rows 160-191 are ground
SPR_W    = 2            ; sprite width in bytes (14 pixels)
SPR_H    = 8
MAX_X    = 40 - SPR_W   ; byte column
MAX_Y    = GROUND_Y - SPR_H
STEP_Y   = 4

.segment "ZEROPAGE"     ; $06-$09: free on every Apple II ROM and DOS (see the cfg)
ptr:    .res 2

.segment "BSS"
px:     .res 1          ; byte column 0..38
py:     .res 1          ; row 0..152
back:   .res 1          ; 0 or 1: the page we draw on (the one NOT shown)
old_x:  .res 2          ; per page: where the sprite was drawn last, $FF = nowhere
old_y:  .res 2
draw_x: .res 1
draw_y: .res 1
row:    .res 1
frame:  .res 1

.segment "CODE"

.proc start
    cld
    jsr clear_pages
    lda #19
    sta px
    lda #80
    sta py
    lda #$FF
    sta old_x
    sta old_x+1
    lda #0
    sta frame
    lda #1
    sta back            ; page 1 is shown, draw on page 2
    bit TXTCLR
    bit MIXCLR
    bit HIRES
    bit LOWSCR

loop:
    jsr read_key
    bcs quit

    ldx back            ; erase this page's old sprite
    lda old_x,x
    cmp #$FF
    beq :+
    sta draw_x
    lda old_y,x
    sta draw_y
    jsr erase_sprite
:   ldx back
    lda px
    sta draw_x
    sta old_x,x
    lda py
    sta draw_y
    sta old_y,x
    jsr draw_sprite

    ldx back            ; show what we just drew, draw on the other page next time
    lda LOWSCR,x
    txa
    eor #1
    sta back
    inc frame
    jsr wait_frame
    jmp loop

quit:
    bit TXTSET
    bit LOWSCR
    rts
.endproc

; Read one key. Carry set = ESC. Moves px/py; clicks the speaker at an edge.
.proc read_key
    lda KBD
    bpl none
    sta KBDSTRB
    and #$7F
    cmp #$1B
    beq esc
    cmp #'a'            ; fold lower case to upper case
    bcc :+
    cmp #'z'+1
    bcs :+
    and #$DF
:   cmp #'J'
    beq left
    cmp #$08            ; left arrow
    beq left
    cmp #'L'
    beq right
    cmp #$15            ; right arrow
    beq right
    cmp #'I'
    beq up
    cmp #$0B            ; up arrow (IIe and later)
    beq up
    cmp #'K'
    beq down
    cmp #$0A            ; down arrow (IIe and later)
    beq down
none:
    clc
    rts
esc:
    sec
    rts
left:
    lda px
    beq bump
    dec px
    clc
    rts
right:
    lda px
    cmp #MAX_X
    bcs bump
    inc px
    clc
    rts
up:
    lda py
    cmp #STEP_Y
    bcc bump
    sbc #STEP_Y         ; carry is set here
    sta py
    clc
    rts
down:
    lda py
    cmp #MAX_Y
    bcs bump
    adc #STEP_Y         ; carry is clear here
    sta py
    clc
    rts
bump:
    jsr click
    clc
    rts
.endproc

; ptr = start of hi-res row `row` on page `back`. Preserves X.
.proc row_ptr
    ldy row
    lda rowlo,y
    sta ptr
    lda rowhi,y
    ldy back
    beq :+
    clc
    adc #$20            ; page 2 = page 1 + $2000
:   sta ptr+1
    rts
.endproc

.proc draw_sprite
    ldx #0
    lda draw_y
    sta row
next:
    jsr row_ptr
    ldy draw_x
    lda sprite,x
    sta (ptr),y
    inx
    iny
    lda sprite,x
    sta (ptr),y
    inx
    inc row
    cpx #SPR_W*SPR_H
    bne next
    rts
.endproc

; Restore the background under a SPR_W x SPR_H box at draw_x, draw_y.
.proc erase_sprite
    lda draw_y
    sta row
    ldx #SPR_H
next:
    jsr row_ptr
    ldy draw_x
    jsr bg_byte
    sta (ptr),y
    iny
    jsr bg_byte
    sta (ptr),y
    inc row
    dex
    bne next
    rts
.endproc

; A = background byte for column Y of row `row`. Preserves X and Y.
.proc bg_byte
    lda row
    cmp #GROUND_Y
    bcc sky
    tya
    and #1
    beq even
    lda #$55            ; odd column: bits 0,2,4,6 are the odd screen pixels -> green
    rts
even:
    lda #$2A            ; even column: bits 1,3,5 are the odd screen pixels -> green
    rts
sky:
    lda #0
    rts
.endproc

; Zero both hi-res pages ($2000-$5FFF), then paint the ground on each.
.proc clear_pages
    lda #0
    sta ptr
    ldx #$20
    stx ptr+1
    tay
fill:
    sta (ptr),y
    iny
    bne fill
    inc ptr+1
    ldx ptr+1
    cpx #$60
    bne fill

    lda #0
    sta back
pages:
    lda #GROUND_Y
    sta row
rows:
    jsr row_ptr
    ldy #39
cols:
    jsr bg_byte
    sta (ptr),y
    dey
    bpl cols
    inc row
    lda row
    cmp #192
    bne rows
    lda back
    eor #1
    sta back
    bne pages           ; second pass for page 2, then back = 0 again
    rts
.endproc

; About 10,000 cycles: roughly 60 loop passes a second on a 1.02 MHz machine.
; A II/II+ has no vertical-blank signal to poll; see references/frame-and-timing.md.
.proc wait_frame
    ldx #8
    ldy #0
:   dey
    bne :-
    dex
    bne :-
    rts
.endproc

; A short buzz: toggle the speaker 32 times, 40 loop passes apart.
.proc click
    ldx #32
:   bit SPKR
    ldy #40
:   dey
    bne :-
    dex
    bne :--
    rts
.endproc

.segment "RODATA"

; 2 bytes x 8 rows. Bit 0 is the leftmost pixel; bit 7 picks the palette (0 = violet/green).
sprite:
    .byte $7C, $1F
    .byte $7E, $3F
    .byte $67, $73
    .byte $7F, $7F
    .byte $7F, $7F
    .byte $7B, $6F
    .byte $06, $30
    .byte $7C, $1F

; Hi-res row start addresses for page 1. Row y lives at
; $2000 + (y mod 8)*$400 + ((y/8) mod 8)*$80 + (y/64)*$28.
rowlo:
.repeat 192, I
    .byte <($2000 + (I .mod 8) * $400 + ((I / 8) .mod 8) * $80 + (I / 64) * $28)
.endrepeat
rowhi:
.repeat 192, I
    .byte >($2000 + (I .mod 8) * $400 + ((I / 8) .mod 8) * $80 + (I / 64) * $28)
.endrepeat
