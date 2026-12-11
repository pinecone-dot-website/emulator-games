; Side-scrolling NES demo for ca65 (NROM-256).
; An 8x8 hero runs and jumps through a 256-column level that scrolls to the right.
; Music: pulse 1 melody + triangle bass. Jump sound effect: pulse 2.
;
; Frame structure (see the nes-development skill, frame-and-nmi.md):
;   main loop: read pad -> physics -> camera -> queue one nametable column -> build OAM
;   NMI:       OAM DMA -> write queued column -> scroll/ctrl/mask -> audio
;
; Level: assets/level.txt -> build/level.inc (column-major, 32 bytes per column).
; Tiles: assets/tiles.txt -> build/tiles.chr. Notes: tools/notes.py -> build/notes.inc.

.include "notes.inc"
.include "level.inc"

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016

CTRL_NMI   = %10000000
CTRL_INC32 = %00000100     ; PPUDATA steps down a column instead of across a row
MASK_ON    = %00011110     ; BG + sprites, including the leftmost 8 px

BTN_A      = $80
BTN_B      = $40
BTN_SELECT = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

; Background tiles. Everything >= TILE_SOLID blocks from every side.
TILE_SKY      = $00
TILE_PLATFORM = $04        ; one-way: you can jump up through it and land on it
TILE_SOLID    = $05        ; $05 grass, $06 dirt, $07 brick
; Sprite tiles
SPR_STAND = $10
SPR_WALK  = $11
SPR_JUMP  = $12

; Physics, in 8.8 fixed point (pixels and 1/256 pixels per frame)
WALK_SPEED = $0180         ; 1.5 px/frame
GRAVITY    = $30           ; 0.1875 px/frame^2
JUMP_VEL   = $FB80         ; -4.5 px/frame: about 54 px (6.75 tiles) high
JUMP_CUT   = $FE00         ; releasing A while rising caps speed at -2.0: short hop
MAX_FALL   = $0400         ; 4 px/frame, less than a tile so we never fall through one

CAM_LEAD = 112             ; the camera scrolls once the hero passes this screen x
CAM_MAX  = (LEVEL_COLS - 33) * 8
DEATH_Y  = 232             ; below the bottom row: fell into a pit

.segment "HEADER"
    .byte "NES", $1A
    .byte 2                ; 2 x 16 KB PRG
    .byte 1                ; 1 x 8 KB CHR
    .byte $01              ; mapper 0, vertical mirroring = two nametables side by side
    .byte $00
    .res 8, 0

.segment "ZEROPAGE"
nmi_ready:     .res 1      ; main sets it when OAM and the column queue are ready
frame_counter: .res 1
buttons:       .res 1
pressed:       .res 1      ; buttons that went down this frame
px_sub:        .res 1      ; hero x in the level: 16.8 fixed point
px_lo:         .res 1
px_hi:         .res 1
py_sub:        .res 1      ; hero y on screen: 8.8 fixed point (top of the sprite)
py:            .res 1
vy_lo:         .res 1      ; vertical speed, signed 8.8
vy_hi:         .res 1
old_py:        .res 1
on_ground:     .res 1
facing:        .res 1      ; OAM attribute: $00 right, $40 flipped (left)
moving:        .res 1
cam_lo:        .res 1      ; camera x in the level (16-bit)
cam_hi:        .res 1
next_col:      .res 1      ; next level column to stream into the nametable
; Handed to NMI
ctrl_shadow:   .res 1
mask_shadow:   .res 1
scroll_x:      .res 1
col_pending:   .res 1
col_ptr:       .res 2      ; level_data + column * 32
col_addr:      .res 2      ; nametable address of the column's top tile
; Main-thread scratch (NMI never touches these)
ptr:           .res 2
t0:            .res 1
t1:            .res 1
t2:            .res 1
t3:            .res 1
; Audio state lives in audio.s
.include "audio_zp.inc"

.segment "OAM"
oam: .res 256

.segment "CODE"

.proc reset
    sei
    cld
    ldx #$40
    stx $4017              ; APU frame IRQ off
    ldx #$FF
    txs
    inx
    stx PPUCTRL
    stx PPUMASK
    stx $4010

    bit PPUSTATUS
vblankwait1:
    bit PPUSTATUS
    bpl vblankwait1

    lda #0
clrmem:
    sta $0000,x
    sta $0100,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne clrmem
    jsr hide_sprites

vblankwait2:
    bit PPUSTATUS
    bpl vblankwait2

    jsr audio_init

    bit PPUSTATUS
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
load_palette:
    lda palette,x
    sta PPUDATA
    inx
    cpx #32
    bne load_palette

    ; Clear both nametables and their attribute tables ($2000-$27FF): all palette 0.
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldy #8
    ldx #0
clear_nt:
    sta PPUDATA
    inx
    bne clear_nt
    dey
    bne clear_nt

    jsr init_level
    lda #MASK_ON
    sta mask_shadow
    lda ctrl_shadow
    sta PPUCTRL            ; NMI on; NMI turns rendering on

main_loop:
    jsr read_pad
    jsr update_player
    lda py
    cmp #DEATH_Y
    bcc alive
    jsr restart_level
    jmp main_loop
alive:
    jsr update_camera
    jsr stream_column
    jsr draw_player

    lda cam_lo             ; publish scroll for NMI
    sta scroll_x
    lda cam_hi
    and #1                 ; bit 8 of camera x picks the nametable
    ora #CTRL_NMI
    sta ctrl_shadow

    lda #1
    sta nmi_ready
    jsr wait_frame
    jmp main_loop
.endproc

.proc wait_frame
    lda frame_counter
loop:
    cmp frame_counter
    beq loop
    rts
.endproc

.proc hide_sprites
    lda #$FF
    ldx #0
loop:
    sta oam,x
    inx
    bne loop
    rts
.endproc

; Draws the first screen and puts the hero at the start. Rendering and NMI must be off.
.proc init_level
    lda #0
    sta cam_lo
    sta cam_hi
    sta scroll_x
    sta next_col
    sta px_sub
    sta py_sub
    sta vy_lo
    sta vy_hi
    sta on_ground
    sta facing
    sta ctrl_shadow        ; NMI stays off while write_column uses ctrl_shadow
    lda #<PLAYER_START_X
    sta px_lo
    lda #>PLAYER_START_X
    sta px_hi
    lda #PLAYER_START_Y
    sta py
loop:
    jsr prepare_column
    jsr write_column
    lda next_col
    cmp #33                ; one full screen plus the column just off the right edge
    bne loop
    lda #0
    sta col_pending
    lda #CTRL_NMI
    sta ctrl_shadow
    rts
.endproc

; Fell in a pit: blank the screen for a frame, redraw from the start, carry on.
.proc restart_level
    lda #0
    sta nmi_ready
    sta col_pending
    sta mask_shadow
    jsr wait_frame         ; NMI writes PPUMASK = 0
    lda #0
    sta PPUCTRL            ; NMI off while we write VRAM from main
    jsr hide_sprites
    jsr init_level
    lda #MASK_ON
    sta mask_shadow
    lda ctrl_shadow
    sta PPUCTRL
    rts
.endproc

; Reads controller 1 into `buttons` (A=$80 ... Right=$01) and new presses into `pressed`.
.proc read_pad
    lda buttons
    sta t0
    lda #1
    sta JOY1
    sta buttons
    lsr a
    sta JOY1
loop:
    lda JOY1
    lsr a
    rol buttons
    bcc loop
    lda t0
    eor #$FF
    and buttons
    sta pressed
    rts
.endproc

; ---------------------------------------------------------------------------
; Level lookups

; In: A = level column, Y = row. Out: A = tile id. Rows past the bottom are sky.
; Clobbers ptr.
.proc tile_at
    cpy #30
    bcs empty
.if ::LEVEL_COLS < 256
    cmp #LEVEL_COLS
    bcs wall               ; off the right end of the level: solid
.endif
    pha
    lsr a
    lsr a
    lsr a
    sta ptr+1              ; column * 32, high byte
    pla
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc #<level_data
    sta ptr
    lda ptr+1
    adc #>level_data
    sta ptr+1
    lda (ptr),y
    rts
empty:
    lda #TILE_SKY
    rts
wall:
    lda #TILE_SOLID
    rts
.endproc

; In: A = offset added to px. Out: A = level column of px + offset. Clobbers t1.
.proc column_at
    clc
    adc px_lo
    sta t1
    lda px_hi
    adc #0
    lsr a
    ror t1
    lsr a
    ror t1
    lsr a
    ror t1
    lda t1
    rts
.endproc

; Carry set if column t0 has a solid tile at the hero's top or bottom row.
.proc wall_check
    lda py
    lsr a
    lsr a
    lsr a
    tay
    lda t0
    jsr tile_at
    cmp #TILE_SOLID
    bcs done
    lda py
    clc
    adc #7
    lsr a
    lsr a
    lsr a
    tay
    lda t0
    jsr tile_at
    cmp #TILE_SOLID
done:
    rts
.endproc

; In: A = column, t2 = row under the hero's feet, t3 = row of the feet last frame.
; Carry set if that tile stops a fall. Platforms only count when we came from above.
.proc floor_check
    ldy t2
    jsr tile_at
    cmp #TILE_SOLID
    bcs yes
    cmp #TILE_PLATFORM
    bne no
    lda t3
    cmp t2                 ; carry clear when the feet were above this row
    bcs no
    sec
    rts
no:
    clc
yes:
    rts
.endproc

; ---------------------------------------------------------------------------
; Hero physics. Hitbox: x+1..x+6, y..y+7 (6 x 8 px).

.proc update_player
    lda #0
    sta moving

    ; --- horizontal ---
    lda buttons
    and #BTN_RIGHT
    beq try_left
    lda #$00
    sta facing
    inc moving
    clc
    lda px_sub
    adc #<WALK_SPEED
    sta px_sub
    lda px_lo
    adc #>WALK_SPEED
    sta px_lo
    lda px_hi
    adc #0
    sta px_hi
    lda #6
    jsr column_at
    sta t0
    jsr wall_check
    bcc horizontal_done
    lda t0                 ; blocked: put the right edge just left of the wall
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    sta px_hi
    lda t0
    asl a
    asl a
    asl a
    sec
    sbc #7
    sta px_lo
    bcs :+
    dec px_hi
:   lda #0
    sta px_sub
    jmp horizontal_done

try_left:
    lda buttons
    and #BTN_LEFT
    beq horizontal_done
    lda #$40
    sta facing
    inc moving
    sec
    lda px_sub
    sbc #<WALK_SPEED
    sta px_sub
    lda px_lo
    sbc #>WALK_SPEED
    sta px_lo
    lda px_hi
    sbc #0
    sta px_hi
    bcc clamp_left         ; went below x = 0
    lda px_lo              ; can't walk back past the camera's left edge
    cmp cam_lo
    lda px_hi
    sbc cam_hi
    bcs left_wall
clamp_left:
    lda cam_lo
    sta px_lo
    lda cam_hi
    sta px_hi
    lda #0
    sta px_sub
left_wall:
    lda #1
    jsr column_at
    sta t0
    jsr wall_check
    bcc horizontal_done
    lda t0                 ; blocked: put the left edge just right of the wall
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    sta px_hi
    lda t0
    asl a
    asl a
    asl a
    ora #7
    sta px_lo
    lda #0
    sta px_sub
horizontal_done:

    ; --- jump ---
    lda pressed
    and #BTN_A
    beq no_jump
    lda on_ground
    beq no_jump
    lda #<JUMP_VEL
    sta vy_lo
    lda #>JUMP_VEL
    sta vy_hi
    lda #0
    sta on_ground
    lda #1
    sta sfx_request        ; audio.s plays it on pulse 2 at the next NMI
no_jump:
    lda buttons            ; variable height: let go of A to cut the jump short
    and #BTN_A
    bne gravity
    lda vy_hi
    bpl gravity
    lda vy_lo              ; both negative, so an unsigned compare orders them
    cmp #<JUMP_CUT
    lda vy_hi
    sbc #>JUMP_CUT
    bcs gravity
    lda #<JUMP_CUT
    sta vy_lo
    lda #>JUMP_CUT
    sta vy_hi

gravity:
    clc
    lda vy_lo
    adc #GRAVITY
    sta vy_lo
    lda vy_hi
    adc #0
    sta vy_hi
    bmi apply_vy
    cmp #>MAX_FALL
    bcc apply_vy
    lda #<MAX_FALL
    sta vy_lo
    lda #>MAX_FALL
    sta vy_hi
apply_vy:
    lda py
    sta old_py
    clc
    lda py_sub
    adc vy_lo
    sta py_sub
    lda py
    adc vy_hi
    sta py

    lda vy_hi
    bpl falling

    ; --- rising: bump into ceilings ---
    lda #0
    sta on_ground
    lda py
    cmp old_py
    bcc no_wrap
    beq no_wrap            ; near the apex py can stay put for a frame: not a wrap
    lda #0                 ; wrapped past the top of the screen: stop at y = 0
    sta py
    sta py_sub
    sta vy_lo
    sta vy_hi
    rts
no_wrap:
    lsr a
    lsr a
    lsr a
    sta t2                 ; row of the head
    lda #1
    jsr column_at
    ldy t2
    jsr tile_at
    cmp #TILE_SOLID
    bcs bonk
    lda #6
    jsr column_at
    ldy t2
    jsr tile_at
    cmp #TILE_SOLID
    bcc done
bonk:
    lda t2
    clc
    adc #1
    asl a
    asl a
    asl a
    sta py                 ; top of the hero = bottom of the ceiling tile
    lda #0
    sta py_sub
    sta vy_lo
    sta vy_hi
done:
    rts

    ; --- falling or standing: land on floors ---
falling:
    lda #0
    sta on_ground
    lda py
    clc
    adc #8
    lsr a
    lsr a
    lsr a
    sta t2                 ; row just under the feet
    lda old_py
    clc
    adc #7
    lsr a
    lsr a
    lsr a
    sta t3                 ; row of the feet last frame
    lda #1
    jsr column_at
    jsr floor_check
    bcs land
    lda #6
    jsr column_at
    jsr floor_check
    bcc done
land:
    lda t2
    asl a
    asl a
    asl a
    sec
    sbc #8
    sta py
    lda #0
    sta py_sub
    sta vy_lo
    sta vy_hi
    lda #1
    sta on_ground
    rts
.endproc

; ---------------------------------------------------------------------------
; Camera and nametable streaming

.proc update_camera
    sec                    ; target = px - CAM_LEAD
    lda px_lo
    sbc #CAM_LEAD
    sta t0
    lda px_hi
    sbc #0
    sta t1
    bcc done               ; hero is left of the lead point
    lda cam_lo             ; the camera only moves forward
    cmp t0
    lda cam_hi
    sbc t1
    bcs done
    lda t0
    cmp #<CAM_MAX
    lda t1
    sbc #>CAM_MAX
    bcc set
    lda #<CAM_MAX
    sta t0
    lda #>CAM_MAX
    sta t1
set:
    lda t0
    sta cam_lo
    lda t1
    sta cam_hi
done:
    rts
.endproc

; Keeps the column just past the right edge of the screen drawn. The two nametables
; form a 64-column ring, so that column overwrites one that has scrolled off the left.
.proc stream_column
    lda cam_hi
    sta t1
    lda cam_lo
    lsr t1
    ror a
    lsr t1
    ror a
    lsr t1
    ror a                  ; A = camera column
    clc
    adc #32
    sec
    sbc next_col           ; negative once next_col is already ahead (wrap-safe)
    bmi done
    jsr prepare_column
done:
    rts
.endproc

; Points col_ptr/col_addr at level column next_col and queues it for NMI.
.proc prepare_column
    lda next_col
    lsr a
    lsr a
    lsr a
    sta col_ptr+1
    lda next_col
    asl a
    asl a
    asl a
    asl a
    asl a
    clc
    adc #<level_data
    sta col_ptr
    lda col_ptr+1
    adc #>level_data
    sta col_ptr+1

    lda next_col
    and #31
    sta col_addr
    lda next_col
    and #32                ; columns 32-63 live in the second nametable
    lsr a
    lsr a
    lsr a
    ora #$20               ; $20 or $24
    sta col_addr+1

    inc next_col
    lda #1
    sta col_pending
    rts
.endproc

; Writes 30 tiles down one nametable column. Leaves PPUCTRL in +32 mode; the caller
; restores it. Runs in NMI, or from main with rendering and NMI off.
.proc write_column
    lda ctrl_shadow
    ora #CTRL_INC32
    sta PPUCTRL
    bit PPUSTATUS
    lda col_addr+1
    sta PPUADDR
    lda col_addr
    sta PPUADDR
    ldy #0
loop:
    lda (col_ptr),y
    sta PPUDATA
    iny
    cpy #30
    bne loop
    rts
.endproc

; ---------------------------------------------------------------------------

.proc draw_player
    ldy py
    dey                    ; sprites appear one line lower than their Y
    sty oam+0
    lda on_ground
    bne grounded
    lda #SPR_JUMP
    bne set_tile
grounded:
    lda #SPR_STAND
    ldx moving
    beq set_tile
    lda frame_counter
    and #8                 ; swap frames every 8 frames while walking
    beq stand
    lda #SPR_WALK
    bne set_tile
stand:
    lda #SPR_STAND
set_tile:
    sta oam+1
    lda facing
    sta oam+2
    sec
    lda px_lo
    sbc cam_lo
    sta oam+3
    rts
.endproc

.proc nmi
    pha
    txa
    pha
    tya
    pha

    lda nmi_ready
    beq skip_upload        ; main isn't done: lag frame, keep last frame's picture
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
    lda col_pending
    beq no_column
    jsr write_column
    lda #0
    sta col_pending
no_column:
    lda #0
    sta nmi_ready
skip_upload:

    lda ctrl_shadow        ; nametable bit, +1 increment, NMI on
    sta PPUCTRL
    bit PPUSTATUS
    lda scroll_x
    sta PPUSCROLL
    lda #0
    sta PPUSCROLL
    lda mask_shadow
    sta PPUMASK

    jsr audio_update       ; last: PPU work must finish inside vblank, audio need not
    inc frame_counter

    pla
    tay
    pla
    tax
    pla
    rti
.endproc

.proc irq
    rti
.endproc

.include "audio.s"
.include "music.s"

.segment "RODATA"
palette:
    ; background 0: sky (backdrop), brown, green, white. Only palette 0 is used.
    .byte $21,$17,$1A,$30,  $21,$17,$1A,$30,  $21,$17,$1A,$30,  $21,$17,$1A,$30
    ; sprite 0: hero red, skin, black
    .byte $21,$16,$37,$0F,  $21,$16,$37,$0F,  $21,$16,$37,$0F,  $21,$16,$37,$0F

.segment "VECTORS"
    .addr nmi, reset, irq

.segment "CHARS"
    .incbin "tiles.chr"
