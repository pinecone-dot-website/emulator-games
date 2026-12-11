; nes-raycaster: a grid-map raycaster in the style of early-90s PC shooters, on MMC3.
;
; 64 rays, one per 4-px screen column, are walked through a 16x16 map cell by cell (DDA).
; Each hit becomes a wall half-height (2 px units) and a side (lit or shaded). The view is
; 32 x 16 tiles; every tile is a pre-drawn pair of half-columns (left ray's state x right
; ray's state), so a frame is 512 nametable bytes.
;
; 512 bytes don't fit in vblank. The MMC3's scanline IRQ, at the end of the view (line 183),
; turns rendering off and uploads the whole frame into the black area under the view, finishing
; well before NMI. No tearing: the whole frame changes between two displayed views. Three
; earlier IRQs switch CHR banks between groups of tile rows, so each group of 4 rows gets its
; own 256 tiles: enough for every ray to keep one look from top to bottom (see tools/gfx.py).
;
; Math without multiply or divide: quarter-square multiplies (sq1/sq2 tables through zero-page
; pointers) and lookup tables for 1/cos, 1/sin and distance -> height.
;
; Area 1 has a key and a locked door. Doors sit half a cell deep in their cell; where a ray
; crosses the door plane gives its position across the door, which picks the door's shading
; (frame, two panels) and lets it slide open. The key is a sprite placed by perspective
; projection, at one of four sizes, hidden per 8-px column behind nearer walls. Through the
; door: a fade, and area 2 (its own map, minimap and colours).

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016

CTRL      = %10001000      ; NMI on, background from table 0, 8x8 sprites from table 1 (the
                           ; MMC3 counts lines on A12 rising: background low, sprites high)
CTRL16    = %10101000      ; the same with 8x16 sprites, for the view (the first split IRQ
                           ; to the upload IRQ). Their table is bit 0 of the tile number, so
                           ; every sprite tile is odd. Outside the view the sprites are 8x8:
                           ; the pre-render line fetches leftover sprite bytes as tiles, and
                           ; in 8x16 an even one reads $0000, an extra clock for the counter.
MASK      = %00011110      ; background + sprites, left column shown
; MMC3 registers
MMC3_SEL    = $8000        ; bank select: 0/1 = background 2 KB banks (tiles 0-127, 128-255),
MMC3_DATA   = $8001        ;   2-5 = sprite 1 KB banks, 6/7 = PRG at $8000/$A000
MMC3_MIRROR = $A000
MMC3_LATCH  = $C000
MMC3_RELOAD = $C001
MMC3_IRQ_OFF = $E000       ; also acknowledges
MMC3_IRQ_ON = $E001
FIRST_LATCH = 87           ; the first split's IRQ: line 86, the line before row 4's last line
SPLIT_WAIT  = 12           ; IRQ wait (5 cycles each): the bank write lands in the next hblank
VIEW_ADDR = $2100          ; nametable row 8: top of the view
TURN      = 7              ; angle units (1024 to a circle) per frame
RADIUS    = 64             ; player collision radius, 1/256 cell
APU_ON    = %00001001      ; pulse 1 + noise for sound effects

BTN_A      = $80
BTN_B      = $40
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

; OAM slots (8x16 sprites in the view, 8x8 in the HUD: see CTRL16). Row 0 (slots 0 and 1) is
; always hidden: switching rendering off mid-frame (the upload IRQ) can copy row 0 over a row
; around 23-30 the next frame, and a copy of hidden sprites only hides two sprites for a frame.
SPR_FIST   = 8             ; both fists: FIST_MAX slots, first so they're drawn in front
SPR_OBJ    = SPR_FIST + FIST_MAX * 4   ; the key and the puffballs, nearest first
OBJ_END    = 216
SPR_PLAYER = OBJ_END       ; the HUD
SPR_DOTS   = SPR_PLAYER + 4            ; 5 ray hits
NUM_DOTS   = 5
SPR_KEYDOT = SPR_DOTS + NUM_DOTS * 4
SPR_ICON   = SPR_KEYDOT + 4            ; the key in the HUD once collected
.assert SPR_ICON + 4 <= 256, error, "OAM is full"
; puffballs
EN_HP      = 3             ; punches to knock one out
EN_SPEED   = 6             ; 1/256 cell per move (they move every other tick)
EN_R       = 80            ; how close (1/256 cell) one gets to a wall
HIT_FLASH  = 14            ; ticks
KB_TICKS   = 7             ; knockback: ticks moving along the punch
KO_LEN     = 20            ; ticks to shrink away
OFF_DELAY  = 11            ; IRQ waits (5 cycles each): rendering off in hblank (dots ~300-320),
BD_DELAY   = 18            ; then the backdrop write in the next line's hblank

.segment "HEADER"
    .byte "NES", $1A, 2, 4, $40, $00, 0, 0, 0, 0, 0, 0, 0, 0   ; mapper 4, 32 KB PRG + CHR ROM

.include "tables.inc"         ; tables (TABLES, RODATA) and constants

.segment "ZEROPAGE"
; multiply pointer sets: +0 sq1_lo+a, +2 sq2_lo+(255-a), +4 sq1_hi+a, +6 sq2_hi+(255-a)
p_fx:   .res 8             ; a = frac(x)
p_nfx:  .res 8             ; a = 1 - frac(x)
p_fy:   .res 8
p_nfy:  .res 8
p_c:    .res 8             ; a = anything else (column cosine, door, projection)
px_lo:  .res 1             ; player, 8.8 cells
px_hi:  .res 1
py_lo:  .res 1
py_hi:  .res 1
pa_lo:  .res 1             ; heading, 10 bits
pa_hi:  .res 1
q:      .res 1             ; ray angle within its quadrant
ray:    .res 1
side:   .res 1
mi0:    .res 1             ; player's map index
dxl:    .res 1             ; ray length per x grid line, 8.8
dxh:    .res 1
dyl:    .res 1
dyh:    .res 1
sxl:    .res 1             ; ray length to the next x grid line
sxh:    .res 1
syl:    .res 1
syh:    .res 1
dl:     .res 1             ; hit distance
dh:     .res 1
pl:     .res 1             ; perpendicular distance
tm:     .res 1
t0:     .res 1
t1:     .res 1
t2:     .res 1
t3:     .res 1
mdx:    .res 1             ; move vector
mdy:    .res 1
nx_lo:  .res 1
nx_hi:  .res 1
ptr_l:  .res 2
ptr_r:  .res 2
; key projection
rx:     .res 2
ry:     .res 2
dep:    .res 2
lat:    .res 2
sm_r:   .res 2
sm_o:   .res 2
sm_neg: .res 1
cneg:   .res 1
sneg:   .res 1
kh:     .res 1             ; key: wall half-height at its depth
kn:     .res 1             ; key: size in tiles
kx0:    .res 2             ; key: left edge on screen (signed)
ky0:    .res 1
num:    .res 3
; game state
area:        .res 1        ; 1 or 2
have_key:    .res 1
door_open:   .res 1        ; 0 shut .. 255 open (how far it has slid)
door_state:  .res 1        ; 0 shut, 1 sliding, 2 open
door_bump:   .res 1        ; set when the player walks into the locked door
fade_phase:  .res 1        ; 0 none, 1 fading out, 2 fading in
fade_level:  .res 1        ; 0 full colour .. 4 black
fade_tick:   .res 1
msg_timer:   .res 1
src:         .res 2
sfx_ptr:     .res 2        ; NMI's pulse-1 sequence (hi byte 0: none)
sfx_wait:    .res 1
mm_pending:  .res 1        ; IRQ: write area 2's minimap into the nametable
irq_phase:   .res 1        ; 0-2: next IRQ is a bank split, 3: the upload
buttons:     .res 1
oam_busy:    .res 1        ; place_sprites is writing OAM: NMI skips the DMA
nmi_btn:     .res 1        ; buttons at the last NMI
pressed:     .res 1        ; buttons newly pressed at an NMI, until the main loop takes them
punch_t:     .res 1        ; 0 no punch, else 1..PUNCH_LEN: the tick of the punch
punch_side:  .res 1        ; 0 right fist punches, 1 left
walk_ph:     .res 1        ; the fists' sway while walking, 0..31
oam_i:       .res 1        ; fists: next OAM byte
fx_ox:       .res 1        ; draw_pose: x offset, y offset, attributes, $FF to mirror
fx_oy:       .res 1
fx_attr:     .res 1
fx_flip:     .res 1
hd:          .res 1        ; objects: heading >> 2 this frame
cx:          .res 2        ; project: screen x of the centre
krow:        .res 1        ; draw_obj: rows (8x16), first tile, attributes, any column drawn
ktile:       .res 1
kattr:       .res 1
kvis:        .res 1
ei:          .res 1        ; a puffball
ob_cur:      .res 1
ob_n:        .res 1        ; objects projected this frame
nmi_count:   .res 1
last_count:  .res 1
steps:       .res 1
ready:       .res 1        ; 1: buf holds a finished frame for the IRQ to upload
frames_done: .res 1
fps_tick:    .res 1
fps_d1:      .res 1
fps_d0:      .res 1

.segment "OAM"
oam: .res 256

.segment "BSS"
buf:     .res 512          ; the view: rows 0-7 top half, 8-15 bottom half, 32 tiles each
map:     .res 256          ; the current area (page-aligned: buf is 512 bytes from $0300)
rcode:   .res RAYS         ; per ray: height*2 + side (1 shaded)
rinfo:   .res RAYS         ; per ray: quadrant*2 + side (for the minimap dots)
rmi:     .res RAYS         ; per ray: map index of the wall it hit
rh:      .res RAYS         ; per ray: wall half-height (hides the key behind walls)
pal_buf: .res 32           ; written to the PPU every NMI
msg_buf: .res MSG_LEN      ; written to the PPU every NMI
; puffballs: position (8.8), punches left (0: knocked out), flash, knockback, shrink timers
en_xl:   .res MAX_EN
en_xh:   .res MAX_EN
en_yl:   .res MAX_EN
en_yh:   .res MAX_EN
en_hp:   .res MAX_EN
en_hit:  .res MAX_EN
en_kb:   .res MAX_EN
en_kbx:  .res MAX_EN       ; knockback step (signed, the punch's direction)
en_kby:  .res MAX_EN
en_ko:   .res MAX_EN
en_phase: .res MAX_EN      ; bob phase
en_vis:  .res MAX_EN       ; drawn last frame: its depth and screen x, for the punch
en_dl:   .res MAX_EN
en_dh:   .res MAX_EN
en_sx:   .res MAX_EN
; objects projected this frame (the key and the puffballs)
ob_id:   .res MAX_EN + 1   ; $FF the key, else a puffball
ob_dl:   .res MAX_EN + 1
ob_dh:   .res MAX_EN + 1
ob_kh:   .res MAX_EN + 1
ob_cxl:  .res MAX_EN + 1
ob_cxh:  .res MAX_EN + 1
order:   .res MAX_EN + 1
.assert <map = 0, lderror, "map must start a page"

.segment "CODE"

.macro SETP set
    sta set
    sta set+4
    eor #$FF
    sta set+2
    sta set+6
.endmacro

; Y = b. a*b using pointer set P: X = low byte, A = high byte.
.macro MUL16 P
    sec
    lda (P),y
    sbc (P+2),y
    tax
    lda (P+4),y
    sbc (P+6),y
.endmacro

; Y = b. A = high byte of a*b.
.macro MULHI P
    sec
    lda (P),y
    sbc (P+2),y
    lda (P+4),y
    sbc (P+6),y
.endmacro

; A = whole part, pl = fraction of a perpendicular distance -> A = wall half-height * 2.
; Clobbers X and pl.
.macro HEIGHT
    .local far, farther, got
    cmp #4
    bcs far
    lsr a
    ror pl
    lsr a
    ror pl
    ldx pl
    lda ht_a,x
    jmp got
far:
    cmp #16
    bcs farther
    lsr a
    ror pl
    lsr a
    ror pl
    lsr a
    ror pl
    lsr a
    ror pl
    ldx pl
    lda ht_b,x
    jmp got
farther:
    tax
    lda ht_c,x
got:
.endmacro

.proc reset
    sei
    cld
    ldx #$40
    stx $4017
    ldx #$FF
    txs
    inx
    stx PPUCTRL
    stx PPUMASK
    stx $4010
    bit PPUSTATUS
:   bit PPUSTATUS
    bpl :-
    txa
:   sta $0000,x
    sta $0100,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne :-
    lda #$FF
:   sta oam,x
    inx
    bne :-
:   bit PPUSTATUS
    bpl :-

    lda #0                 ; MMC3: vertical mirroring, no IRQ, sprite banks, area 1's banks
    sta MMC3_MIRROR
    sta MMC3_IRQ_OFF
    ldx #2
:   stx MMC3_SEL
    txa
    clc
    adc #BK_SPR - 2
    sta MMC3_DATA
    inx
    cpx #6
    bne :-
    jsr set_view_banks

    lda #$24               ; nametable 1: zeros (black). Nothing shows it, but for a few dots
    sta PPUADDR            ; the IRQ's palette pointer makes the PPU fetch from it.
    lda #$00
    sta PPUADDR
    ldx #0
    ldy #4
:   sta PPUDATA
    inx
    bne :-
    dey
    bne :-

    lda #$20               ; nametable 0 + attributes
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
:   lda nt_data,x
    sta PPUDATA
    inx
    bne :-
:   lda nt_data+256,x
    sta PPUDATA
    inx
    bne :-
:   lda nt_data+512,x
    sta PPUDATA
    inx
    bne :-
:   lda nt_data+768,x
    sta PPUDATA
    inx
    bne :-

    ; multiply pointer high bytes never change
    ldx #0
:   lda #>sq1_lo
    sta p_fx+1,x
    lda #>sq2_lo
    sta p_fx+3,x
    lda #>sq1_hi
    sta p_fx+5,x
    lda #>sq2_hi
    sta p_fx+7,x
    txa
    clc
    adc #8
    tax
    cpx #40
    bne :-

    ldx #0                 ; area 1
:   lda map1,x
    sta map,x
    inx
    bne :-
    lda #1
    sta area
    lda #<START1_X
    sta px_lo
    lda #>START1_X
    sta px_hi
    lda #<START1_Y
    sta py_lo
    lda #>START1_Y
    sta py_hi
    lda #<START1_A
    sta pa_lo
    lda #>START1_A
    sta pa_hi
    lda #1
    jsr spawn_enemies
    jsr make_palette

    lda #T_PLAYER          ; sprite tiles and attributes
    sta oam+SPR_PLAYER+1
    lda #0
    sta oam+SPR_PLAYER+2
    ldx #SPR_DOTS
:   lda #T_DOT
    sta oam+1,x
    lda #0
    sta oam+2,x
    inx
    inx
    inx
    inx
    cpx #SPR_DOTS + NUM_DOTS * 4
    bne :-
    lda #T_KEYDOT
    sta oam+SPR_KEYDOT+1
    lda #0
    sta oam+SPR_KEYDOT+2
    lda #KEY_DOT_X
    sta oam+SPR_KEYDOT+3
    lda #KEY_DOT_Y
    sta oam+SPR_KEYDOT+0
    lda #KEY_ICON
    sta oam+SPR_ICON+1
    lda #1
    sta oam+SPR_ICON+2
    lda #160
    sta oam+SPR_ICON+3

    lda #60
    sta fps_tick
    lda #DIGIT0
    sta fps_d1
    sta fps_d0
    lda #<msg_find
    ldx #>msg_find
    jsr show_message

    lda #$08               ; pulse 1: sweep off (negate set, so low notes aren't muted)
    sta $4001
    lda #$30
    sta $4000
    lda #APU_ON
    sta $4015
    lda nmi_count
    sta last_count
    cli                    ; the MMC3 IRQ is the mid-frame timer
    lda #CTRL
    sta PPUCTRL            ; NMI on; it turns rendering on

main_loop:
    jsr move_player
    jsr game_events
    jsr cast_rays
:   lda ready              ; the IRQ still has the last frame to send
    bne :-
    jsr build_view
    jsr place_sprites
    lda #1
    sta ready
    inc frames_done
    jmp main_loop
.endproc

; ---------------------------------------------------------------------------
; Player: once per drawn frame, apply the controls once for every 60 Hz frame that passed.

.proc move_player
:   lda nmi_count
    sec
    sbc last_count
    beq :-
    cmp #5
    bcc :+
    lda #4
:   sta steps
    lda nmi_count
    sta last_count
step:
    jsr tick
    jsr fist_tick
    jsr enemy_tick
    lda fade_phase         ; no control while the screen fades
    beq :+
    jmp next
:   lda buttons
    and #BTN_B
    bne strafe
    lda buttons
    and #BTN_LEFT
    beq :+
    lda pa_lo
    sec
    sbc #TURN
    sta pa_lo
    lda pa_hi
    sbc #0
    and #3
    sta pa_hi
:   lda buttons
    and #BTN_RIGHT
    beq :+
    lda pa_lo
    clc
    adc #TURN
    sta pa_lo
    lda pa_hi
    adc #0
    and #3
    sta pa_hi
:   jmp walk
strafe:
    lda buttons
    and #BTN_LEFT
    beq :+
    lda #256-64            ; heading - 90 degrees
    jsr move_heading
:   lda buttons
    and #BTN_RIGHT
    beq walk
    lda #64
    jsr move_heading
walk:
    lda buttons
    and #BTN_UP
    beq :+
    lda #0
    jsr move_heading
:   lda buttons
    and #BTN_DOWN
    beq next
    lda #128
    jsr move_heading
next:
    dec steps
    beq :+
    jmp step
:   rts
.endproc

; Fists, once per 60 Hz tick: A starts a punch (alternating fists; a new one can start on the
; way back of the last), the punch runs PUNCH_LEN ticks, and walking sways them.
.proc fist_tick
    lda pressed            ; A pressed since the last tick?
    and #BTN_A
    beq advance
    lda pressed
    and #$FF ^ BTN_A
    sta pressed
    lda punch_t
    beq start
    cmp #PUNCH_CHAIN
    bcc advance
start:
    lda #1
    sta punch_t
    lda punch_side
    eor #1
    sta punch_side
    lda #$02               ; noise: a short hiss with a fast decay, a whoosh
    sta $400C
    lda #$05
    sta $400E
    lda #$18
    sta $400F
    jmp sway
advance:
    lda punch_t
    beq sway
    inc punch_t
    lda punch_t
    cmp #PUNCH_HIT
    bne :+
    jsr punch_hit
    lda punch_t
:   cmp #PUNCH_LEN + 1
    bcc sway
    lda #0
    sta punch_t
sway:
    lda buttons
    and #BTN_UP | BTN_DOWN ; walking (or strafing): sway; standing: settle back to centre
    bne :+
    lda buttons
    and #BTN_B
    beq settle
    lda buttons
    and #BTN_LEFT | BTN_RIGHT
    bne :+
settle:
    lda walk_ph
    and #15
    beq done
:   lda walk_ph
    clc
    adc #1
    and #31
    sta walk_ph
done:
    rts
.endproc

; The punch lands: the nearest puffball drawn last frame, within reach and near the middle of
; the screen, loses a punch, flashes and is knocked back along the punch.
.proc punch_hit
    lda #$FF
    sta t0                 ; the best so far
    sta t1                 ; its depth
    sta t2
    ldx #0
loop:
    lda en_hp,x
    beq next
    lda en_vis,x
    beq next
    lda en_dh,x            ; within 1.25 cells
    beq :+
    cmp #1
    bne next
    lda en_dl,x
    cmp #$40
    bcs next
:   lda en_sx,x            ; within 48 px of the middle
    sec
    sbc #128
    bcs :+
    eor #$FF
    adc #1
:   cmp #48
    bcs next
    lda en_dl,x            ; nearer than the best?
    cmp t2
    lda en_dh,x
    sbc t1
    bcs next
    stx t0
    lda en_dl,x
    sta t2
    lda en_dh,x
    sta t1
next:
    inx
    cpx #MAX_EN
    bne loop
    ldx t0
    bpl hit
    rts
hit:
    dec en_hp,x
    lda #HIT_FLASH
    sta en_hit,x
    lda #KB_TICKS
    sta en_kb,x
    jsr heading
    tay
    lda mv_x,y
    sta en_kbx,x
    lda mv_y,y
    sta en_kby,x
    lda #$0A               ; noise: a low thump over the whoosh
    sta $400C
    lda #$0D
    sta $400E
    lda #$18
    sta $400F
    lda en_hp,x
    bne done
    lda #KO_LEN            ; knocked out
    sta en_ko,x
    ldx #MAX_EN - 1        ; the last one?
:   lda en_hp,x
    bne some
    dex
    bpl :-
    lda #<msg_clear
    ldx #>msg_clear
    jsr show_message
    jmp sfx
some:
    lda #<msg_ko
    ldx #>msg_ko
    jsr show_message
sfx:
    lda #<sfx_ko
    ldx #>sfx_ko
    jmp play_sfx
done:
    rts
.endproc

; Puffballs, once per 60 Hz tick: timers, knockback, and drifting toward the player when
; they're within 5 cells (stopping 3/4 of a cell away).
.proc enemy_tick
    ldx #0
loop:
    lda en_hit,x
    beq :+
    dec en_hit,x
:   lda en_hp,x
    bne alive
    lda en_ko,x
    beq next
    dec en_ko,x
    jmp next
alive:
    stx ei
    lda en_kb,x
    beq chase0
    dec en_kb,x
    lda en_kbx,x
    sta mdx
    lda en_kby,x
    sta mdy
    jsr en_move
    jmp next2
chase0:
    txa                    ; every other tick, half of them each time
    eor nmi_count
    lsr a
    bcc chase
    jmp next2
chase:
    lda px_lo
    sec
    sbc en_xl,x
    sta t0
    lda px_hi
    sbc en_xh,x
    sta t1
    jsr axis
    bcs :+                 ; too far on x: stay put
    sta mdx
    lda t3
    sta t2                 ; near on x?
    lda py_lo
    sec
    sbc en_yl,x
    sta t0
    lda py_hi
    sbc en_yh,x
    sta t1
    jsr axis
    bcs :+
    sta mdy
    lda t2                 ; within 3/4 cell both ways: close enough
    and t3
    bne :+
    jsr en_move
:
next2:
    ldx ei
next:
    inx
    cpx #MAX_EN
    bne loop
    rts
.endproc

; t1:t0 = player - puffball on one axis (signed 8.8) -> A = step toward the player (0 within
; 1/4 cell), t3 = 1 if within 3/4 cell, C set if 5 cells or more.
.proc axis
    lda #0
    sta t3
    lda t1
    bmi neg
    beq :+
    cmp #5
    bcs far
    bcc pos_go
:   lda t0
    cmp #192
    bcs pos_go
    inc t3
    cmp #64
    bcc zero
pos_go:
    lda #EN_SPEED
    clc
    rts
neg:
    cmp #$FB
    bcc far
    cmp #$FF
    bne neg_go
    lda t0
    cmp #65                ; > -3/4
    bcc neg_go
    inc t3
    cmp #193               ; > -1/4
    bcs zero
neg_go:
    lda #256 - EN_SPEED
    clc
    rts
zero:
    lda #0
    clc
    rts
far:
    sec
    rts
.endproc

; Puffball ei moves by mdx, then mdy (signed, 1/256 cell), each only if it stays EN_R clear
; of walls and doors.
.proc en_move
    ldx ei
    lda mdx
    beq do_y
    ldy #0
    lda mdx
    bpl :+
    dey
:   clc
    adc en_xl,x
    sta nx_lo
    tya
    adc en_xh,x
    sta nx_hi
    lda mdx
    bmi :+
    lda nx_lo
    clc
    adc #EN_R
    lda nx_hi
    adc #0
    jmp :++
:   lda nx_lo
    sec
    sbc #EN_R
    lda nx_hi
    sbc #0
:   and #15
    sta t0
    lda en_yh,x
    asl a
    asl a
    asl a
    asl a
    ora t0
    tay
    lda map,y
    bne do_y
    lda nx_lo
    sta en_xl,x
    lda nx_hi
    sta en_xh,x
do_y:
    lda mdy
    beq done
    ldy #0
    lda mdy
    bpl :+
    dey
:   clc
    adc en_yl,x
    sta nx_lo
    tya
    adc en_yh,x
    sta nx_hi
    lda mdy
    bmi :+
    lda nx_lo
    clc
    adc #EN_R
    lda nx_hi
    adc #0
    jmp :++
:   lda nx_lo
    sec
    sbc #EN_R
    lda nx_hi
    sbc #0
:   asl a
    asl a
    asl a
    asl a
    ora en_xh,x
    tay
    lda map,y
    bne done
    lda nx_lo
    sta en_yl,x
    lda nx_hi
    sta en_yh,x
done:
    rts
.endproc

; A = area: its puffballs, at their cells' centres
.proc spawn_enemies
    cmp #1
    bne a2
    ldx #EN1_N
    lda #<en1_cx
    sta src
    lda #>en1_cx
    sta src+1
    lda #<en1_cy
    sta rx
    lda #>en1_cy
    sta rx+1
    jmp go
a2:
    ldx #EN2_N
    lda #<en2_cx
    sta src
    lda #>en2_cx
    sta src+1
    lda #<en2_cy
    sta rx
    lda #>en2_cy
    sta rx+1
go:
    stx t0
    ldy #0
loop:
    lda #0
    sta en_hit,y
    sta en_kb,y
    sta en_ko,y
    sta en_hp,y
    cpy t0
    bcs next
    lda (src),y
    sta en_xh,y
    lda (rx),y
    sta en_yh,y
    lda #$80
    sta en_xl,y
    sta en_yl,y
    lda #EN_HP
    sta en_hp,y
    tya
    asl a
    asl a
    asl a
    sta en_phase,y
next:
    iny
    cpy #MAX_EN
    bne loop
    rts
.endproc

; A = heading >> 2 (256 to a circle)
.proc heading
    lda pa_lo
    lsr a
    lsr a
    sta t1
    lda pa_hi              ; 000000ba -> ba000000
    lsr a
    ror a
    ror a
    ora t1
    rts
.endproc

; A = heading offset (256 to a circle). Moves one step that way, sliding along walls.
.proc move_heading
    sta t0
    jsr heading
    clc
    adc t0
    tax
    lda mv_x,x
    sta mdx
    lda mv_y,x
    sta mdy
    jsr try_x
    jmp try_y
.endproc

; X = map index -> A = cell, Z set if it's empty. Notes bumps into the locked door.
.proc probe
    lda map,x
    cmp #2
    bne :+
    sta door_bump
:   lda map,x
    rts
.endproc

; x += mdx unless the leading edge would enter a wall (checked at y - r and y + r)
.proc try_x
    lda mdx
    bne :+
    rts
:   ldx #0
    lda mdx
    bpl :+
    dex
:   clc
    adc px_lo
    sta nx_lo
    txa
    adc px_hi
    sta nx_hi
    lda mdx
    bmi neg
    lda nx_lo
    clc
    adc #RADIUS
    lda nx_hi
    adc #0
    jmp got
neg:
    lda nx_lo
    sec
    sbc #RADIUS
    lda nx_hi
    sbc #0
got:
    sta t1                 ; probe column
    lda py_lo
    sec
    sbc #RADIUS
    lda py_hi
    sbc #0
    jsr cell
    bne blocked
    lda py_lo
    clc
    adc #RADIUS
    lda py_hi
    adc #0
    jsr cell
    bne blocked
    lda nx_lo
    sta px_lo
    lda nx_hi
    sta px_hi
blocked:
    rts
.endproc

.proc try_y
    lda mdy
    bne :+
    rts
:   ldx #0
    lda mdy
    bpl :+
    dex
:   clc
    adc py_lo
    sta nx_lo
    txa
    adc py_hi
    sta nx_hi
    lda mdy
    bmi neg
    lda nx_lo
    clc
    adc #RADIUS
    lda nx_hi
    adc #0
    jmp got
neg:
    lda nx_lo
    sec
    sbc #RADIUS
    lda nx_hi
    sbc #0
got:
    asl a                  ; probe row * 16
    asl a
    asl a
    asl a
    sta t2
    lda px_lo
    sec
    sbc #RADIUS
    lda px_hi
    sbc #0
    ora t2
    tax
    jsr probe
    bne blocked
    lda px_lo
    clc
    adc #RADIUS
    lda px_hi
    adc #0
    ora t2
    tax
    jsr probe
    bne blocked
    lda nx_lo
    sta py_lo
    lda nx_hi
    sta py_hi
blocked:
    rts
.endproc

; A = row, t1 = column -> A = map cell (Z set if empty)
.proc cell
    asl a
    asl a
    asl a
    asl a
    ora t1
    tax
    jmp probe
.endproc

; ---------------------------------------------------------------------------
; Game: timers (every 60 Hz frame) and events (every drawn frame)

.proc tick
    lda msg_timer
    beq :+
    dec msg_timer
    bne :+
    lda #<msg_blank
    ldx #>msg_blank
    jsr set_message
:   lda door_state         ; the door slides open
    cmp #1
    bne door_done
    lda door_open
    clc
    adc #5
    bcc :+
    lda #255
:   sta door_open
    cmp #255
    bne door_done
    lda #2
    sta door_state
    lda #0
    sta map+DOOR_IDX       ; open: now it's floor
door_done:
    lda fade_phase
    beq fade_done
    dec fade_tick
    bne fade_done
    lda #3
    sta fade_tick
    lda fade_phase
    cmp #1
    bne fade_in
    inc fade_level         ; fading out
    lda fade_level
    cmp #4
    bne :+
    jsr enter_area2        ; black: swap areas
    lda #2
    sta fade_phase
:   jmp make_palette
fade_in:
    dec fade_level
    bne :+
    lda #0
    sta fade_phase
:   jmp make_palette
fade_done:
    rts
.endproc

.proc game_events
    lda door_bump
    beq no_bump
    lda #0
    sta door_bump
    lda door_state
    bne no_bump
    lda have_key
    beq locked
    lda #1                 ; unlock
    sta door_state
    lda #<msg_open
    ldx #>msg_open
    jsr show_message
    lda #$0C               ; noise: a rumble with a slow decay
    sta $400C
    lda #$0A
    sta $400E
    lda #$F8
    sta $400F
    lda #<sfx_unlock
    ldx #>sfx_unlock
    jsr play_sfx
    jmp no_bump
locked:
    lda msg_timer          ; don't buzz every frame while pushing on it
    cmp #90
    bcs no_bump
    lda #<msg_locked
    ldx #>msg_locked
    jsr show_message
    lda #<sfx_locked
    ldx #>sfx_locked
    jsr play_sfx
no_bump:
    lda area
    cmp #1
    bne done
    lda have_key           ; pick up the key within half a cell
    bne through
    lda px_lo
    sec
    sbc #<KEY_X
    sta t0
    lda px_hi
    sbc #>KEY_X
    jsr near
    bcc through
    lda py_lo
    sec
    sbc #<KEY_Y
    sta t0
    lda py_hi
    sbc #>KEY_Y
    jsr near
    bcc through
    lda #1
    sta have_key
    lda #<msg_got
    ldx #>msg_got
    jsr show_message
    lda #<sfx_key
    ldx #>sfx_key
    jsr play_sfx
through:
    lda fade_phase         ; walked into the doorway: fade to area 2
    bne done
    lda px_hi
    cmp #DOOR_X
    bne done
    lda #1
    sta fade_phase
    lda #3
    sta fade_tick
done:
    rts
.endproc

; A:t0 = signed 8.8 difference -> carry set if it's within (-0.5, 0.5)
.proc near
    cmp #0
    beq pos
    cmp #$FF
    bne no
    lda t0                 ; -1 + t0/256 > -0.5  <=>  t0 > 128
    cmp #129
    rts
pos:
    lda t0
    cmp #128
    bcs no
    sec
    rts
no:
    clc
    rts
.endproc

.proc enter_area2
    ldx #0
:   lda map2,x
    sta map,x
    inx
    bne :-
    lda #2
    sta area
    lda #<START2_X
    sta px_lo
    lda #>START2_X
    sta px_hi
    lda #<START2_Y
    sta py_lo
    lda #>START2_Y
    sta py_hi
    lda #<START2_A
    sta pa_lo
    lda #>START2_A
    sta pa_hi
    lda #2
    jsr spawn_enemies
    lda #1                 ; the IRQ rewrites the minimap's nametable bytes; NMI picks its bank
    sta mm_pending
    lda #$FF
    sta oam+SPR_KEYDOT
    lda #<msg_area2
    ldx #>msg_area2
    jsr show_message
    lda #<sfx_area
    ldx #>sfx_area
    jmp play_sfx
.endproc

; A/X = message: shown for 3 seconds
.proc show_message
    jsr set_message
    lda #180
    sta msg_timer
    rts
.endproc

.proc set_message
    sta src
    stx src+1
    ldy #MSG_LEN-1
:   lda (src),y
    sta msg_buf,y
    dey
    bpl :-
    rts
.endproc

; A/X = sequence for NMI to play on pulse 1
.proc play_sfx
    pha
    lda #0
    sta sfx_ptr+1          ; NMI ignores it while the high byte is 0
    pla
    sta sfx_ptr
    lda #1
    sta sfx_wait
    stx sfx_ptr+1
    rts
.endproc

; pal_buf = this area's palette, darkened by fade_level steps
.proc make_palette
    lda area
    cmp #2
    beq :+
    lda #<palette1
    ldx #>palette1
    jmp :++
:   lda #<palette2
    ldx #>palette2
:   sta src
    stx src+1
    lda fade_level
    asl a
    asl a
    asl a
    asl a
    sta t0
    ldy #31
loop:
    lda (src),y
    sec
    sbc t0
    bcc black
    sta t1
    cmp #$0D               ; $0D is "blacker than black": never use it
    beq black
    and #$0F
    cmp #$0E               ; columns E and F are black anyway
    bcs black
    lda t1
    jmp put
black:
    lda #$0F
put:
    sta pal_buf,y
    dey
    bpl loop
    rts
.endproc

; ---------------------------------------------------------------------------
; The raycaster

; One quadrant's ray: Q = quadrant, step tables, multiply sets for the first boundary,
; how the map index moves (inx/dex for x, +/-16 for y), and |sin| for door hits.
.macro RAYQ Q, DXLO, DXHI, DYLO, DYHI, PX, PY, XSTEP, YDOWN, SINT
    .local loop, xadd, ystep, hitx, wallx, hity, pass, show
    ldy q
    lda DXLO,y
    sta dxl
    lda DXHI,y
    sta dxh
    lda DYLO,y
    sta dyl
    lda DYHI,y
    sta dyh
    ; distance to the first x line = frac * dx
    ldy dxl
    MULHI PX
    sta tm
    ldy dxh
    MUL16 PX
    sta sxh
    txa
    clc
    adc tm
    sta sxl
    bcc :+
    inc sxh
:   ldy dyl
    MULHI PY
    sta tm
    ldy dyh
    MUL16 PY
    sta syh
    txa
    clc
    adc tm
    sta syl
    bcc :+
    inc syh
:   ldx mi0
loop:
    lda sxl                ; next boundary: x or y, whichever is nearer
    cmp syl
    lda sxh
    sbc syh
    bcs ystep
    XSTEP                  ; carry is clear from here to the add
    lda map,x
    bne hitx
xadd:
    lda sxl
    adc dxl
    sta sxl
    lda sxh
    adc dxh
    sta sxh
    jmp loop
ystep:                     ; carry is set
    txa
    .if YDOWN
        adc #15            ; +16
    .else
        sbc #16
    .endif
    tax
    lda map,x
    bne hity
    clc
    lda syl
    adc dyl
    sta syl
    lda syh
    adc dyh
    sta syh
    jmp loop
hity:                      ; doors are only entered along x: from y it's a door jamb
    lda syl
    sta dl
    lda syh
    sta dh
    lda #Q*2+1
    jmp finish_ray
hitx:
    cmp #1
    beq wallx
    ; A door: its plane is half a cell in, at sx + dx/2. If the ray leaves the cell through
    ; a y line first, it misses the door (and hits a jamb next).
    sta t1
    lda dxh
    lsr a
    sta t0
    lda dxl
    ror a
    clc
    adc sxl
    sta dl
    lda t0
    adc sxh
    sta dh
    lda dl
    cmp syl
    lda dh
    sbc syh
    bcs pass
    ; where across the door: u = frac(py +- dist * |sin|)
    stx t0
    ldy q
    lda SINT,y
    SETP p_c
    ldy dl
    MULHI p_c
    sta tm
    ldy dh
    MUL16 p_c
    txa
    clc
    adc tm
    .if YDOWN
        clc
        adc py_lo
    .else
        sta tm
        lda py_lo
        sec
        sbc tm
    .endif
    ldx t0
    ldy t1
    cpy #3                 ; sealed doors never open
    beq show
    sec
    sbc door_open          ; the open part has slid away
    bcc pass
show:
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    tay
    lda door_pat,y
    ora #Q*2
    jmp finish_ray
pass:
    clc
    jmp xadd
wallx:
    lda sxl
    sta dl
    lda sxh
    sta dh
    lda #Q*2
    jmp finish_ray
.endmacro

.proc cast_rays
    ; per frame: multiply sets for the player's position, and the start cell
    lda px_lo
    SETP p_fx
    lda px_lo
    eor #$FF
    SETP p_nfx
    lda py_lo
    SETP p_fy
    lda py_lo
    eor #$FF
    SETP p_nfy
    lda py_hi
    asl a
    asl a
    asl a
    asl a
    ora px_hi
    sta mi0
    lda #0
    sta ray
::next_ray:
    ldx ray
    lda pa_lo
    clc
    adc col_off_lo,x
    sta q
    lda pa_hi
    adc col_off_hi,x
    and #3
    beq quad0
    cmp #2
    beq to2
    bcc to1
    jmp quad3
to1:
    jmp quad1
to2:
    jmp quad2
quad0:  RAYQ 0, invc_lo, invc_hi, invs_lo, invs_hi, p_nfx, p_nfy, inx, 1, sin8
quad1:  RAYQ 1, invs_lo, invs_hi, invc_lo, invc_hi, p_fx,  p_nfy, dex, 1, cos8
quad2:  RAYQ 2, invc_lo, invc_hi, invs_lo, invs_hi, p_fx,  p_fy,  dex, 0, sin8
quad3:  RAYQ 3, invs_lo, invs_hi, invc_lo, invc_hi, p_nfx, p_fy,  inx, 0, cos8
.endproc

; A = quadrant*2 + side, X = hit cell, dl/dh = distance along the ray
.proc finish_ray
    ldy ray
    sta rinfo,y
    and #1
    sta side
    txa
    sta rmi,y
    lda col_cos,y          ; perpendicular distance = distance * cos(column angle)
    SETP p_c
    ldy dl
    MULHI p_c
    sta tm
    ldy dh
    MUL16 p_c
    sta t0                 ; t0:X + tm
    txa
    clc
    adc tm
    sta pl
    lda t0
    adc #0
    HEIGHT
    ldy ray
    sta t0
    lsr a
    sta rh,y
    lda t0
    ora side
    sta rcode,y
    iny
    sty ray
    cpy #RAYS
    beq :+
    jmp next_ray
:   rts
.endproc

; Rays -> 512 tile numbers. Tile column c shows rays 2c (left half) and 2c+1 (right half).
; The background switches pattern table at the horizon, and both tables number their tiles
; the same way (table 1's are flipped), so each top row and its mirror below the horizon get
; the same byte. Per row (0 = top of the view, 7 = next to the horizon):
; The tables (tools/gfx.py) give each ray code a value per row such that left + right is the
; tile: which tiles depends on the row group, whose CHR banks the IRQs switch in.
.proc build_view
    ldx #0
col:
    txa
    asl a
    tay
    sty t0
    lda rcode,y
    tay
    lda ls_lo,y
    sta ptr_l
    lda ls_hi,y
    sta ptr_l+1
    ldy t0
    lda rcode+1,y
    tay
    lda rs_lo,y
    sta ptr_r
    lda rs_hi,y
    sta ptr_r+1
    clc                    ; sums stay under 256: carry stays clear
    .repeat 8, R
        ldy #R
        lda (ptr_l),y
        adc (ptr_r),y
        sta buf + R * 32,x
        sta buf + (15 - R) * 32,x
    .endrepeat
next:
    inx
    cpx #32
    beq :+
    jmp col
:   rts
.endproc

; Background banks for the top of the frame: group A (HUD, view rows 0-3), this area's minimap.
.proc set_view_banks
    lda #0
    sta MMC3_SEL
    lda #BK_A0
    ldx area
    cpx #2
    bne :+
    lda #BK_A0_2
:   sta MMC3_DATA
    lda #1
    sta MMC3_SEL
    lda #BK_A1
    sta MMC3_DATA
    rts
.endproc

; ---------------------------------------------------------------------------
; Sprites

.proc place_sprites
    lda #1                 ; NMI leaves OAM alone until it's all done (no torn poses)
    sta oam_busy
    lda px_lo              ; minimap player: x = 16 + 3 * px - 1
    ldy px_hi
    jsr times3
    clc
    adc #15
    sta oam+SPR_PLAYER+3
    lda py_lo              ; y = 8 + 3 * py - 1, minus 1 for the sprite's line delay
    ldy py_hi
    jsr times3
    clc
    adc #6
    sta oam+SPR_PLAYER
    ldx #0                 ; minimap: where 5 of the rays hit
    ldy #SPR_DOTS
dots:
    stx t1
    lda dot_ray,x
    tax
    lda rinfo,x
    sta t0
    lda rmi,x
    pha
    and #$0F
    tax
    lda mul3,x
    ldx t0
    clc
    adc dot_ox,x
    adc #16
    sta oam+3,y
    pla
    lsr a
    lsr a
    lsr a
    lsr a
    tax
    lda mul3,x
    ldx t0
    clc
    adc dot_oy,x
    adc #7
    sta oam,y
    iny
    iny
    iny
    iny
    ldx t1
    inx
    cpx #NUM_DOTS
    bne dots
    lda #$FF               ; the key in the HUD
    ldx have_key
    beq :+
    lda #15
:   sta oam+SPR_ICON
    jsr place_fists
    jsr place_objects
    lda #0
    sta oam_busy
    rts
.endproc

; The fists: idle, or one punching (drawn first, so it's in front) while the other drops.
.proc place_fists
    lda #SPR_FIST
    sta oam_i
    ldx punch_t
    bne punching
    lda #0
    sta t2
    sta t3
    ldy #0
    lda #FIST_IDLE
    jsr one_fist
    lda #0
    sta t2
    sta t3
    ldy #1
    lda #FIST_IDLE
    jsr one_fist
    jmp rest
punching:
    dex                    ; the punch's tick, from 0
    stx t1
    lda punch_ox,x
    sta t2
    lda punch_oy,x
    sta t3
    ldy punch_side
    lda punch_pose,x
    jsr one_fist
    ldx t1
    lda #0
    sta t2
    lda other_oy,x
    sta t3
    lda punch_side
    eor #1
    tay
    lda other_pose,x
    jsr one_fist
rest:
    ldx oam_i              ; hide the slots left over
    lda #$FF
:   cpx #SPR_FIST + FIST_MAX * 4
    beq :+
    sta oam,x
    inx
    inx
    inx
    inx
    bne :-
:   rts
.endproc

; A = pose, t2 = x offset (outward), t3 = y offset (down), Y = 0 right fist, 1 left (the
; right one's sprites mirrored about the screen's centre). Both sway the same way.
.proc one_fist
    pha
    ldx walk_ph
    lda sway_y,x
    clc
    adc t3
    sta fx_oy
    cpy #0
    bne left
    lda sway_x,x
    clc
    adc t2
    sta fx_ox
    lda #2                 ; sprite palette 2
    sta fx_attr
    lda #0
    sta fx_flip
    pla
    jmp draw_pose
left:
    lda sway_x,x           ; x = 248 - (x + ox) + sway = (255 - x) + (sway - ox - 7)
    sec
    sbc t2
    sec
    sbc #7
    sta fx_ox
    lda #$42               ; palette 2, flipped
    sta fx_attr
    lda #$FF
    sta fx_flip
    pla
    jmp draw_pose
.endproc

; A = pose: its sprites (y, tile, x) into OAM from oam_i, moved by fx_ox, fx_oy.
.proc draw_pose
    tax
    lda fist_lo,x
    sta src
    lda fist_hi,x
    sta src+1
    ldy #0
    lda (src),y
    sta t0
    iny
    ldx oam_i
loop:
    lda (src),y
    clc
    adc fx_oy
    sta oam,x
    iny
    lda (src),y
    sta oam+1,x
    iny
    lda fx_attr
    sta oam+2,x
    lda (src),y
    eor fx_flip
    clc
    adc fx_ox
    sta oam+3,x
    iny
    inx
    inx
    inx
    inx
    dec t0
    bne loop
    stx oam_i
    rts
.endproc

; A = fraction, Y = whole cells (< 16) -> A = whole part of 3 * value
.proc times3
    sta t0
    lda #0
    sta t1
    lda t0
    asl a                  ; 2 * frac: low byte in A, high bit into t1
    rol t1
    clc
    adc t0                 ; + frac
    lda t1
    adc #0                 ; = whole part of 3 * frac
    clc
    adc mul3,y
    rts
.endproc

; sm_r (signed 8.8) * A/256 (magnitude), negated if bit 7 of sm_neg -> sm_o (signed 8.8)
.proc smul
    sta t0
    lda sm_r+1
    eor sm_neg
    sta t1                 ; sign of the result
    lda sm_r+1
    bpl :+
    lda #0
    sec
    sbc sm_r
    sta sm_r
    lda #0
    sbc sm_r+1
    sta sm_r+1
:   lda t0
    SETP p_c
    ldy sm_r
    MULHI p_c
    sta tm
    ldy sm_r+1
    MUL16 p_c
    sta sm_o+1
    txa
    clc
    adc tm
    sta sm_o
    bcc :+
    inc sm_o+1
:   bit t1
    bpl :+
    lda #0
    sec
    sbc sm_o
    sta sm_o
    lda #0
    sbc sm_o+1
    sta sm_o+1
:   rts
.endproc

.macro LOADR v
    lda v
    sta sm_r
    lda v+1
    sta sm_r+1
.endmacro

; Objects in the 3D view: the key and the puffballs. Each is projected (rotated into depth and
; across, one division for its screen x), given a size from its depth, and drawn nearest first
; (in front, and first to get OAM slots), each 8-px column hidden behind nearer walls.

; heading and the signs of its cos and sin, once a frame
.proc view_setup
    jsr heading
    sta hd
    clc
    adc #64                ; cos < 0 for headings 65..191
    and #$80
    sta cneg
    lda hd
    and #$80               ; sin < 0 for headings 129..255
    sta sneg
    rts
.endproc

; rx, ry = object - player (8.8) -> C clear: dep (8.8), kh (wall half-height at that depth),
; cx (16-bit screen x of its centre). C set: behind, nearer than 3/8 cell, 12+ away, or off
; to the side.
.proc project
    ; depth = rx cos + ry sin
    LOADR rx
    lda cneg
    sta sm_neg
    ldx hd
    lda cmag,x
    jsr smul
    lda sm_o
    sta dep
    lda sm_o+1
    sta dep+1
    LOADR ry
    lda sneg
    sta sm_neg
    ldx hd
    lda smag,x
    jsr smul
    lda dep
    clc
    adc sm_o
    sta dep
    lda dep+1
    adc sm_o+1
    sta dep+1
    ; in front, and not too far?
    lda dep+1
    bmi far_hide
    cmp #12
    bcs far_hide
    bne in_range
    lda dep
    cmp #96
    bcs in_range
far_hide:
    sec
    rts
in_range:
    ; across = ry cos - rx sin
    LOADR ry
    lda cneg
    sta sm_neg
    ldx hd
    lda cmag,x
    jsr smul
    lda sm_o
    sta lat
    lda sm_o+1
    sta lat+1
    LOADR rx
    lda sneg
    eor #$80
    sta sm_neg
    ldx hd
    lda smag,x
    jsr smul
    lda lat
    clc
    adc sm_o
    sta lat
    lda lat+1
    adc sm_o+1
    sta lat+1
                  ; height at that depth
    lda dep
    sta pl
    lda dep+1
    HEIGHT
    lsr a
    sta kh
    ; screen offset = |across| * FOCAL / depth
    lda lat+1
    sta t3                 ; sign
    bpl :+
    lda #0
    sec
    sbc lat
    sta lat
    lda #0
    sbc lat+1
    sta lat+1
:   lda #FOCAL
    SETP p_c
    ldy lat
    MUL16 p_c
    stx num
    sta num+1
    ldy lat+1
    MUL16 p_c
    sta num+2
    txa
    clc
    adc num+1
    sta num+1
    bcc :+
    inc num+2
:   lda num+1              ; quotient would be 256 or more: off screen
    cmp dep
    lda num+2
    sbc dep+1
    bcc :+
    sec                    ; off to the side
    rts
:   ldx #8                 ; num+1..2 = remainder, num = dividend bits, then the quotient
div:
    asl num
    rol num+1
    rol num+2
    bcs sub
    lda num+1
    cmp dep
    lda num+2
    sbc dep+1
    bcc nosub
sub:
    lda num+1
    sec
    sbc dep
    sta num+1
    lda num+2
    sbc dep+1
    sta num+2
    inc num
nosub:
    dex
    bne div
    lda t3
    bmi left
    lda #128
    clc
    adc num
    sta cx
    lda #0
    adc #0
    sta cx+1
    clc
    rts
left:
    lda #128
    sec
    sbc num
    sta cx
    lda #0
    sbc #0
    sta cx+1
    clc
    rts
.endproc

; X = object slot: keep its projection
.proc keep_obj
    lda dep
    sta ob_dl,x
    lda dep+1
    sta ob_dh,x
    lda kh
    sta ob_kh,x
    lda cx
    sta ob_cxl,x
    lda cx+1
    sta ob_cxh,x
    inc ob_n
    rts
.endproc

.proc place_objects
    jsr view_setup
    lda #0
    sta ob_n
    ldx #MAX_EN - 1
:   sta en_vis,x
    dex
    bpl :-
    lda area               ; the key, until it's taken
    cmp #1
    bne enemies
    lda have_key
    bne enemies
    lda #<KEY_X
    sec
    sbc px_lo
    sta rx
    lda #>KEY_X
    sbc px_hi
    sta rx+1
    lda #<KEY_Y
    sec
    sbc py_lo
    sta ry
    lda #>KEY_Y
    sbc py_hi
    sta ry+1
    jsr project
    bcs enemies
    ldx ob_n
    lda #$FF
    sta ob_id,x
    jsr keep_obj
enemies:
    lda #0
    sta ei
en_loop:
    ldx ei
    lda en_hp,x
    ora en_ko,x
    beq en_next
    lda en_xl,x
    sec
    sbc px_lo
    sta rx
    lda en_xh,x
    sbc px_hi
    sta rx+1
    lda en_yl,x
    sec
    sbc py_lo
    sta ry
    lda en_yh,x
    sbc py_hi
    sta ry+1
    jsr project
    bcs en_next
    ldx ob_n
    lda ei
    sta ob_id,x
    jsr keep_obj
en_next:
    inc ei
    lda ei
    cmp #MAX_EN
    bne en_loop
    ; nearest first: insertion sort of order[] by depth
    ldx #0
:   cpx ob_n
    beq :+
    txa
    sta order,x
    inx
    bne :-
:   lda #1
    sta t2                 ; i
outer:
    lda t2
    cmp ob_n
    bcs sorted
    sta t0                 ; j
    tax
    lda order,x
    sta t1                 ; the object being placed
inner:
    ldx t0
    beq put
    ldy order-1,x
    ldx t1
    lda ob_dl,x            ; this - previous
    cmp ob_dl,y
    lda ob_dh,x
    sbc ob_dh,y
    bcs put                ; not nearer: it goes here
    ldx t0
    lda order-1,x
    sta order,x
    dec t0
    jmp inner
put:
    ldx t0
    lda t1
    sta order,x
    inc t2
    jmp outer
sorted:
    lda #SPR_OBJ
    sta oam_i
    lda #0
    sta t2
draw_loop:
    lda t2
    cmp ob_n
    beq hide_rest
    tax
    lda order,x
    sta ob_cur
    jsr draw_one
    inc t2
    jmp draw_loop
hide_rest:
    ldx oam_i
    lda #$FF
:   cpx #OBJ_END
    beq :+
    sta oam,x
    inx
    inx
    inx
    inx
    bne :-
:   rts
.endproc

; ob_cur = object slot: pick its size, picture and place, and draw it
.proc draw_one
    ldx ob_cur
    lda ob_kh,x
    sta kh
    lda ob_cxl,x
    sta kx0
    lda ob_cxh,x
    sta kx0+1
    lda ob_id,x
    bmi key
    jmp enemy
key:
    ldx #1                 ; size 1..4 tiles
    lda kh
    cmp #10
    bcc :+
    inx
    cmp #17
    bcc :+
    inx
    cmp #25
    bcc :+
    inx
:   stx kn
    lda key_base-1,x
    sta ktile
    lda key_rows-1,x
    sta krow
    lda #1                 ; sprite palette 1
    sta kattr
    ; top = 120 + kh - 4n + bob, minus 1 for the sprite line delay
    lda nmi_count
    lsr a
    and #31
    tay
    lda kn
    asl a
    asl a
    sta t0                 ; 4n
    lda #119
    clc
    adc kh
    sec
    sbc t0
    clc
    adc bob,y
    sta ky0
    jmp draw_obj
enemy:
    sta ei
    tay
    ldx kh
    lda en_size,x
    sta kn
    lda en_hp,y            ; knocked out: it shrinks away
    bne :+++
    lda #KO_LEN
    sec
    sbc en_ko,y
    lsr a
    lsr a
    sta t0
    lda kn
    sec
    sbc t0
    beq :+
    bcs :++
:   rts                    ; shrunk to nothing
:   sta kn
:   ldx kn
    lda en_base-1,x
    sta ktile
    lda en_rows-1,x
    sta krow
    lda #3                 ; sprite palette 3; palette 0 flashes it when hit or popping
    sta kattr
    lda en_hit,y
    ora en_ko,y
    and #2
    beq :+
    lda #0
    sta kattr
    ; top = 120 + 1.5 kh - 8n (it floats, a bit below eye level), no lower than 112 (the
    ; fists' lines are below), + bob, - 1 for the sprite line delay
:   lda kn
    asl a
    asl a
    asl a
    sta t0                 ; 8n
    lda kh
    lsr a
    clc
    adc kh
    adc #120
    sec
    sbc t0
    cmp #112
    bcc :+
    lda #112
:   sta ky0
    lda nmi_count
    lsr a
    clc
    adc en_phase,y
    and #31
    tax
    lda ky0
    clc
    adc bob,x
    sec
    sbc #1
    sta ky0
    jsr draw_obj
    lda kvis               ; drawn: the punch can hit it
    beq gone
    ldx ob_cur
    ldy ei
    lda #1
    sta en_vis,y
    lda ob_dl,x
    sta en_dl,y
    lda ob_dh,x
    sta en_dh,y
    lda ob_cxh,x           ; screen x of its centre, clamped to 0..255
    beq :+
    and #$80
    eor #$80               ; $FF.. (left of the screen) -> 0, $01.. -> 255
    beq @lo
    lda #255
    bne @put
@lo:
    lda #0
    beq @put
:   lda ob_cxl,x
@put:
    sta en_sx,y
gone:
    rts
.endproc

; Draw kn columns of krow 8x16 sprites: first tile ktile (+2 a sprite, column by column),
; attributes kattr, centre kx0 (16-bit), top ky0. A column is skipped if it's off screen or a
; ray under it hit a wall nearer than kh; drawing stops when the object slots run out.
; -> kvis: 1 if any column was drawn.
.proc draw_obj
    lda kn                 ; left edge = centre - 4n
    asl a
    asl a
    sta t0
    lda kx0
    sec
    sbc t0
    sta kx0
    lda kx0+1
    sbc #0
    sta kx0+1
    lda #0
    sta kvis
    sta t3                 ; column
col:
    lda krow               ; room for this column?
    asl a
    asl a
    clc
    adc oam_i
    bcs full
    cmp #OBJ_END + 1
    bcs full
    lda kx0+1
    bne hidecol
    lda kx0
    cmp #249
    bcs hidecol
    lsr a
    lsr a
    tax                    ; ray under the left half
    lda rh,x
    cmp kh
    beq :+
    bcs hidecol
:   cpx #RAYS-1
    beq :+
    lda rh+1,x
    cmp kh
    beq :+
    bcs hidecol
:   ldy oam_i
    lda ky0
    sta t0
    ldx krow
row:
    lda t0
    sta oam,y
    lda ktile
    sta oam+1,y
    lda kattr
    sta oam+2,y
    lda kx0
    sta oam+3,y
    iny
    iny
    iny
    iny
    lda t0
    clc
    adc #16
    sta t0
    inc ktile
    inc ktile
    dex
    bne row
    sty oam_i
    lda #1
    sta kvis
    jmp nextcol
hidecol:
    lda krow
    asl a
    clc
    adc ktile
    sta ktile
nextcol:
    lda kx0
    clc
    adc #8
    sta kx0
    lda kx0+1
    adc #0
    sta kx0+1
    inc t3
    lda t3
    cmp kn
    beq full
    jmp col
full:
    rts
.endproc

; ---------------------------------------------------------------------------
; Interrupts

.proc nmi
    pha
    txa
    pha
    tya
    pha
    ; Rendering back on before the OAM DMA: turning it off mid-frame (in the IRQ) can make the
    ; PPU copy one OAM row over another when it comes back on. The DMA then rewrites it all.
    lda #MASK
    sta PPUMASK
    lda oam_busy           ; the main loop is halfway through OAM: show the last one again
    bne :+
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
:
    bit PPUSTATUS
    lda #$3F               ; the palette (it fades)
    sta PPUADDR
    lda #$00
    sta PPUADDR
    .repeat 32, I
        lda pal_buf+I
        sta PPUDATA
    .endrepeat
    lda #>FPS_ADDR
    sta PPUADDR
    lda #<FPS_ADDR
    sta PPUADDR
    lda fps_d1
    sta PPUDATA
    lda fps_d0
    sta PPUDATA
    lda #>MSG_ADDR
    sta PPUADDR
    lda #<MSG_ADDR
    sta PPUADDR
    .repeat ::MSG_LEN, I
        lda msg_buf+I
        sta PPUDATA
    .endrepeat
    lda #CTRL
    sta PPUCTRL
    lda #0
    sta PPUSCROLL
    lda #8                 ; scroll down a tile: the view sits at lines 56-183
    sta PPUSCROLL
    ; Banks and the first split's IRQ. After the last PPUADDR write: moving v across $1000
    ; can clock the MMC3's counter.
    jsr set_view_banks
    lda #FIRST_LATCH
    sta MMC3_LATCH
    sta MMC3_RELOAD        ; reloaded at the pre-render line, then counts down a line at a time
    sta MMC3_IRQ_ON
    lda #0
    sta irq_phase
    jsr read_pad
    lda nmi_btn            ; presses since the main loop last looked (a tap can be shorter
    eor #$FF               ; than a drawn frame)
    and buttons
    ora pressed
    sta pressed
    lda buttons
    sta nmi_btn
    ; nothing below here changes when the IRQ fires
    inc nmi_count
    dec fps_tick
    bne :+
    lda #60
    sta fps_tick
    ldx frames_done
    lda #0
    sta frames_done
    lda tens,x
    sta fps_d1
    lda ones,x
    sta fps_d0
:   jsr sfx_update
    pla
    tay
    pla
    tax
    pla
    rti
.endproc

.proc read_pad
    lda #1
    sta JOY1
    sta buttons
    lsr a
    sta JOY1
:   lda JOY1
    lsr a
    rol buttons
    bcc :-
    rts
.endproc

; Pulse 1 sequences: [frames, $4000, period low, period high] ..., 0
.proc sfx_update
    lda sfx_ptr+1
    beq done
    dec sfx_wait
    bne done
    ldy #0
    lda (sfx_ptr),y
    beq stop
    sta sfx_wait
    iny
    lda (sfx_ptr),y
    sta $4000
    iny
    lda (sfx_ptr),y
    sta $4002
    iny
    lda (sfx_ptr),y
    sta $4003
    lda sfx_ptr
    clc
    adc #4
    sta sfx_ptr
    bcc done
    inc sfx_ptr+1
done:
    rts
stop:
    lda #$30
    sta $4000
    lda #0
    sta sfx_ptr+1
    rts
.endproc

; MMC3 IRQs. Phases 0-2, the line before rows 4, 8 and 12 begin: switch one background bank
; in that line's hblank (dots ~249-324: after its last tile fetch, before the next line's
; first), then the other one, whose tiles the next few rows don't use. Phase 3, in the view's
; last line: rendering off at its end, and the finished frame goes into the nametable while the bottom of the
; screen is black anyway. 512 bytes, ~4.1k cycles.
; Its own page-aligned segment: a delay loop's branch that crosses a page takes a cycle more
; per pass, and an edit anywhere above once moved the blanking ~30 dots late that way.
.segment "IRQCODE"
.proc irq
    pha
    txa
    pha
    ldx irq_phase
    cpx #3
    bne split
    jmp upload
split:
    sta MMC3_IRQ_OFF       ; acknowledge
    sta MMC3_IRQ_ON
    lda split_latch,x      ; the next IRQ (the next line's clock reloads the counter)
    sta MMC3_LATCH
    sta MMC3_RELOAD
    lda split_sel,x
    sta MMC3_SEL
    lda split_bank,x
    ldx #SPLIT_WAIT
wait_split:
    dex
    bne wait_split
    .assert >wait_split = >*, error, "SPLIT_WAIT loop crosses a page"
    sta MMC3_DATA          ; the bank the next row needs, in hblank
    ldx irq_phase
    lda split_sel,x
    eor #1
    sta MMC3_SEL
    lda split_bank2,x      ; the other one: unused for a few rows either side
    sta MMC3_DATA
    lda #CTRL16            ; 8x16 sprites from here (nothing in the view is above line 100)
    sta PPUCTRL
    inc irq_phase
    pla
    tax
    pla
    rti
upload:
    sta MMC3_IRQ_OFF       ; acknowledge, and no more IRQs (the blanking below moves v across
    pla                    ; $1000, which clocks the counter) until NMI
    tax
    ; Rendering off shows the backdrop, and the backdrop is the haze: it has to turn black
    ; (NMI writes the palette back) without the haze ever reaching the screen. The PPU also
    ; draws one backdrop pixel on the dot rendering goes off, and switching off during sprite
    ; evaluation or fetches (dots 0-63, 256-319) copies OAM row 0 over another row next frame.
    ; 1. This IRQ comes from line 182's clock, so it starts early in line 183, the view's
    ;    last. Delay into that line's hblank, point v at $3F1C (sprite palette 3: all black)
    ;    and switch off at dots ~300-320: that pixel isn't drawn, and the corruption (if any)
    ;    hits rows 23-30, which are unused (OAM bytes 184-247). Nothing below the view is
    ;    drawn, sprites included, so the fists can run off the bottom.
    ;    With v inside palette RAM, the screen shows that entry instead of the backdrop.
    ; 2. A line later, in hblank again, write the backdrop: the haze shows only while
    ;    v = $3F00, then v = $3F01 is black.
    txa
    pha
    tya
    pha
    lda #CTRL              ; back to 8x8 sprites before the blanking
    sta PPUCTRL
    nop
    ldx #$3F
    lda #$20               ; for PPUMASK below
    ldy #OFF_DELAY
wait_off:
    dey
    bne wait_off
    .assert >wait_off = >*, error, "OFF_DELAY loop crosses a page"
    stx PPUADDR
    ldy #$1C
    sty PPUADDR            ; v = $3F1C (black, and so are the three after it)
    sta PPUMASK            ; $20: rendering off (red emphasis, which leaves black black)
    ldy #BD_DELAY
wait_bd:
    dey
    bne wait_bd
    .assert >wait_bd = >*, error, "BD_DELAY loop crosses a page"
    lda #0
    stx PPUADDR
    sta PPUADDR            ; v = $3F00, in hblank
    ldy #$0F
    sty PPUDATA            ; backdrop black; v = $3F01, black too
    pla
    tay
    pla
    tax
    lda mm_pending         ; entering area 2: its minimap first (the screen is black)
    beq frame
    jmp minimap
frame:
    lda ready
    bne :+
    jmp done
:   bit PPUSTATUS
    lda #>VIEW_ADDR
    sta PPUADDR
    lda #<VIEW_ADDR
    sta PPUADDR
    .repeat 512, I
        lda buf + I
        sta PPUDATA
    .endrepeat
    lda #0
    sta ready
    jmp done
minimap:                   ; area 2's minimap: its tiles come with its bank (NMI)
    bit PPUSTATUS
    .repeat 6, R
        lda #>($2000 + (2 + R) * 32 + 2)
        sta PPUADDR
        lda #<($2000 + (2 + R) * 32 + 2)
        sta PPUADDR
        .repeat 6, C
            lda mm2_nt + R * 6 + C
            sta PPUDATA
        .endrepeat
    .endrepeat
    dec mm_pending
done:
    pla
    rti
.endproc

.segment "RODATA"
; The backdrop (first byte, and the first byte of the sprite palettes, which mirror it) is the
; haze: the colour between the ceiling/floor and black. The IRQ turns it black below the view.
palette1:
    .byte $2D,$0F,$21,$11   ; 0 horizon rows (haze/black) and the HUD (black, title, walls)
    .byte $2D,$00,$21,$11   ; 1 ceiling: grey
    .byte $2D,$2D,$21,$11   ; 2 haze
    .byte $0F,$17,$21,$11   ; 3 floor: brown (its first byte is never shown as a colour, but
                            ;   $3F1C mirrors it: black, for the IRQ's palette pointer)
    .byte $2D,$30,$28,$27   ; sprites 0: player white, ray hits yellow, key dot orange
    .byte $2D,$38,$28,$17   ; sprites 1: the key
    .byte $2D,$07,$27,$37   ; sprites 2: the fists (outline, skin, highlight)
    .byte $0F,$0F,$25,$30   ; sprites 3: puffballs (dark, pink, white). Its first byte
                            ;   mirrors $3F0C, black: the IRQ's palette pointer shows it
palette2:
    .byte $02,$0F,$27,$16   ; area 2: purple sky, dark blue haze, orange stone, green floor
    .byte $02,$13,$27,$16
    .byte $02,$02,$27,$16
    .byte $0F,$1A,$27,$16
    .byte $02,$30,$28,$27
    .byte $02,$38,$28,$17
    .byte $02,$07,$27,$37
    .byte $0F,$0F,$25,$30
dot_ray:
    .byte 0, 16, 32, 47, 63
; offset of a hit dot inside its 3x3 cell, by quadrant*2 + side (face the ray came through)
dot_ox:
    .byte 0, 1,   2, 1,   2, 1,   0, 1
dot_oy:
    .byte 1, 0,   1, 0,   1, 2,   1, 2
tens:
    .repeat 61, I
        .byte DIGIT0 + I / 10
    .endrepeat
ones:
    .repeat 61, I
        .byte DIGIT0 + I .mod 10
    .endrepeat

; NTSC pulse period = 1789773 / (16 f) - 1. Duty in bits 6-7, $30 = halt + constant volume.
.macro NOTE frames, duty, vol, period
    .byte frames, (duty << 6) | $30 | vol, <period, (>period) | $08
.endmacro
sfx_key:                    ; C6 E6 G6 C7
    NOTE 4, 2, 10, 106
    NOTE 4, 2, 10, 84
    NOTE 4, 2, 10, 70
    NOTE 12, 2, 8, 52
    .byte 0
sfx_locked:                 ; two low buzzes
    NOTE 6, 1, 12, 1016
    NOTE 4, 1, 0, 1016
    NOTE 8, 1, 12, 1140
    .byte 0
sfx_unlock:                 ; C5 G5
    NOTE 6, 2, 10, 213
    NOTE 14, 2, 8, 142
    .byte 0
sfx_ko:                     ; a falling blip: knocked out
    NOTE 3, 2, 10, 142
    NOTE 3, 2, 9, 213
    NOTE 6, 2, 7, 319
    .byte 0
sfx_area:                   ; G4 C5 E5 G5, slower
    NOTE 8, 2, 9, 284
    NOTE 8, 2, 9, 213
    NOTE 8, 2, 9, 169
    NOTE 20, 2, 7, 142
    .byte 0

; Split IRQs, phases 0-2: the register switched in hblank and its bank, the other register's
; bank, and the next IRQ's latch (lines from the line after this IRQ).
split_sel:   .byte 0, 1, 0
split_bank:  .byte BK_B0, BK_B1D, BK_A0D
split_bank2: .byte BK_B1, BK_B0D, BK_A1D
split_latch: .byte 31, 31, 31

.segment "STARTUP"         ; in the fixed last 8 KB: the MMC3 maps $8000-$BFFF at reset
.proc reset_stub
    sei
    cld
    ldx #6                 ; $8000 = PRG bank 0, $A000 = bank 1 ($C000, $E000: 2, 3 fixed)
    stx MMC3_SEL
    ldx #0
    stx MMC3_DATA
    ldx #7
    stx MMC3_SEL
    ldx #1
    stx MMC3_DATA
    jmp reset
.endproc

.segment "CHARS"
    .incbin "chr.bin"

.segment "VECTORS"
    .addr nmi, reset_stub, irq
