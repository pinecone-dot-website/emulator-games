; Lawn mower: a CHR RAM demo for ca65 (NROM-256 with 8 KB CHR RAM, no CHR ROM).
;
; Everything on screen is put into CHR RAM by the program:
;   - Lawn: 224 tiles, one per 8x8 patch, generated at runtime. Mowing a 2x2 px cell
;     redraws its tile (the "drawing" technique). Nothing about the lawn is stored in ROM.
;   - Static tiles and level nametables: RLE-compressed in PRG, unpacked at load time.
;   - Text: a variable-width font rendered into tiles in RAM, then uploaded.
;   - Mower: 4 fixed sprite tiles; each animation cel is copied into them (Battletoads-style).
;   - Flowers: one background tile whose pattern is rewritten to animate it.
; All runtime uploads go through one vblank queue capped at QMAX_TILES tiles per frame.
;
; Screen: rows 0-5 HUD (pattern table 1, shared with sprites), row 5 a divider whose tile is
; identical in both tables, then the lawn (pattern table 0). A sprite-0 hit on the divider
; switches the background table; the switch is invisible because the divider looks the same.

.include "assets.inc"

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016

CTRL_TOP = %10011000       ; NMI, sprites and background from pattern table 1 ($1000)
CTRL_PF  = %10001000       ; background from table 0 ($0000): the lawn
MASK_ON  = %00011110

BTN_A      = $80
BTN_B      = $40
BTN_SELECT = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

QMAX_TILES = 8             ; vblank upload budget: 8 tiles = 128 bytes (+ OAM DMA)
SPR0_Y = 42                ; its opaque top row lands on line 43: the divider's bright line
SPR0_X = 200
MAX_X = 120                ; blade box (8x8) top-left limits inside the 128x112 lawn
MAX_Y = 104

ST_TITLE  = 0
ST_PLAY   = 1
ST_CLEAR  = 2
ST_TIMEUP = 3
ST_WIN    = 4

.segment "HEADER"
    .byte "NES", $1A
    .byte 2                ; 32 KB PRG
    .byte 0                ; no CHR ROM: the board has 8 KB of CHR RAM
    .byte $00, $00
    .res 8, 0

.segment "ZEROPAGE"
nmi_ready:     .res 1
frame_counter: .res 1
mask_shadow:   .res 1
buttons:       .res 1
pressed:       .res 1
state:         .res 1
level:         .res 1
mx:            .res 1      ; blade box top-left, in lawn pixels
my:            .res 1
facing:        .res 1      ; 0 up, 1 down, 2 left, 3 right
want_face:     .res 1      ; direction being tried (box_hits_rock uses t0-t3)
anim:          .res 1
moving:        .res 1
blocked:       .res 1
cel_shown:     .res 1      ; cel currently in the sprite tiles ($FF = none)
flower_frame:  .res 1
flower_dirty:  .res 1
mowed_lo:      .res 1      ; 2x2 px cells mowed this level
mowed_hi:      .res 1
pct:           .res 1
time_left:     .res 1
time_frames:   .res 1
msg_pos:       .res 1      ; message tiles uploaded so far (24 = done)
hud:           .res 8      ; tile ids: pct (3) '%', lawn (1), time (3)
rocks_ptr:     .res 2
thr_lo_ptr:    .res 2
thr_hi_ptr:    .res 2
ptr:           .res 2
str:           .res 2
q_len:         .res 1      ; bytes used in qbuf
q_tiles:       .res 1      ; tiles queued this frame
q_n:           .res 1
q_dst:         .res 2      ; lo, hi
changed:       .res 1      ; bit per tile touched by the blade this frame
cx0:           .res 1
cy0:           .res 1
tx0:           .res 1
ty0:           .res 1
gt_t:          .res 1
gt_r:          .res 1
gt_m:          .res 1
gt_tex:        .res 1
nib:           .res 4
pen:           .res 1
g_w:           .res 1
g_bits:        .res 1
g_lo:          .res 1
g_row:         .res 1
t0:            .res 1
t1:            .res 1
t2:            .res 1
t3:            .res 1
; audio
sfx_ptr:       .res 2      ; jingle on pulse 2
sfx_timer:     .res 1
thunk_timer:   .res 1

.segment "OAM"
oam: .res 256

.segment "BSS"
qbuf:     .res 256         ; upload queue: [ntiles, addr hi, addr lo, ntiles*16 bytes]..., 0
mowbits:  .res 448         ; 224 tiles x 2 bytes: 4x4 cells per tile, 1 = mowed
vwf_buf:  .res 192         ; 24 tiles x 8 rows, 1 bit per pixel
.assert <qbuf = 0, lderror, "qbuf must be page-aligned (the NMI copy uses qbuf+k,x)"

.segment "CODE"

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
    jsr hide_sprites
:   bit PPUSTATUS
    bpl :-

    jsr audio_init

    ; ---- CHR RAM starts empty: unpack the static tiles into both pattern tables ----
    bit PPUSTATUS
    lda #$00
    sta PPUADDR
    sta PPUADDR
    lda #<chr_table0_rle
    sta ptr
    lda #>chr_table0_rle
    sta ptr+1
    jsr rle_to_ppu
    lda #$10
    sta PPUADDR
    lda #$00
    sta PPUADDR
    lda #<chr_table1_rle
    sta ptr
    lda #>chr_table1_rle
    sta ptr+1
    jsr rle_to_ppu

    ; palettes
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
:   lda palette,x
    sta PPUDATA
    inx
    cpx #32
    bne :-

    ; HUD labels, drawn once with the variable-width font
    jsr vwf_clear
    lda #0
    ldx #<str_mowed
    ldy #>str_mowed
    jsr vwf_print
    lda #80
    ldx #<str_lawn
    ldy #>str_lawn
    jsr vwf_print
    lda #152
    ldx #<str_time
    ldy #>str_time
    jsr vwf_print
    lda #T1_LABELS
    jsr vwf_upload_now

    lda #0
    sta level
    jsr load_level
    lda #ST_TITLE
    sta state
    ldx #<str_title
    ldy #>str_title
    jsr set_message

    ; sprite 0, behind the background: only its hit matters
    lda #SPR0_Y
    sta oam+0
    lda #T1_SPR0
    sta oam+1
    lda #%00100000
    sta oam+2
    lda #SPR0_X
    sta oam+3

    jsr draw_sprites
    jsr update_hud
    lda #1
    sta nmi_ready          ; the first NMI must upload OAM: no sprite 0, no hit, no frame
    lda #MASK_ON
    sta mask_shadow
    lda #CTRL_TOP
    sta PPUCTRL            ; NMI on

main_loop:
    jsr wait_nmi           ; poll $2002 only after NMI: a read as vblank starts cancels NMI
:   bit PPUSTATUS
    bvs :-                 ; last frame's sprite-0 flag clears at the pre-render line
:   bit PPUSTATUS
    bvc :-                 ; hit on the divider (line 43)
    lda #CTRL_PF
    sta PPUCTRL            ; lawn from pattern table 0

    jsr read_pad
    jsr run_state
    jsr queue_cel          ; lower-priority uploads fill whatever budget is left
    jsr queue_flower
    jsr queue_message
    jsr draw_sprites
    jsr update_hud
    lda #1
    sta nmi_ready
    jmp main_loop
.endproc

.proc wait_nmi
    lda frame_counter
:   cmp frame_counter
    beq :-
    rts
.endproc

.proc read_pad
    lda buttons
    sta t0
    lda #1
    sta JOY1
    sta buttons
    lsr a
    sta JOY1
:   lda JOY1
    lsr a
    rol buttons
    bcc :-
    lda t0
    eor #$FF
    and buttons
    sta pressed
    rts
.endproc

.proc hide_sprites
    lda #$FF
    ldx #4
:   sta oam,x
    inx
    bne :-
    rts
.endproc

; Turn the screen off for bulk VRAM work (and NMI with it), and back on.
.proc screen_off
    lda #0
    sta mask_shadow
    jsr wait_nmi           ; NMI writes PPUMASK = 0
    lda #0
    sta PPUCTRL
    rts
.endproc

.proc screen_on
    lda #MASK_ON
    sta mask_shadow
    lda #CTRL_TOP
    sta PPUCTRL
    rts
.endproc

; ---------------------------------------------------------------------------
; RLE decoder: ptr = source, PPUADDR already set. Format in tools/assets.py.

.proc rle_to_ppu
loop:
    jsr get_byte
    tax
    beq done
    bmi run
lit:
    jsr get_byte
    sta PPUDATA
    dex
    bne lit
    beq loop
run:
    txa
    sec
    sbc #$7E
    tax
    jsr get_byte
:   sta PPUDATA
    dex
    bne :-
    beq loop
done:
    rts
.endproc

.proc get_byte
    ldy #0
    lda (ptr),y
    inc ptr
    bne :+
    inc ptr+1
:   rts
.endproc

; ---------------------------------------------------------------------------
; Upload queue. Entries: [ntiles, hi, lo, data...], terminated by 0. NMI flushes it.

; In: A = tiles, q_dst = PPU address. Out: carry clear and X = where to write the
; ntiles*16 data bytes, or carry set if this frame's budget is used up.
.proc q_alloc
    sta q_n
    clc
    adc q_tiles
    cmp #QMAX_TILES + 1
    bcs full
    sta q_tiles
    ldx q_len
    lda q_n
    sta qbuf,x
    lda q_dst+1
    sta qbuf+1,x
    lda q_dst
    sta qbuf+2,x
    lda q_n
    asl a
    asl a
    asl a
    asl a
    clc
    adc #3
    adc q_len
    sta q_len
    tay
    lda #0
    sta qbuf,y             ; new terminator
    inx
    inx
    inx
    clc
    rts
full:
    sec
    rts
.endproc

; Copies the queue to the PPU. 8 cycles per byte: a tile is about 150 cycles.
.proc flush_queue
    bit PPUSTATUS
    ldx #0
entry:
    ldy qbuf,x
    beq done
    lda qbuf+1,x
    sta PPUADDR
    lda qbuf+2,x
    sta PPUADDR
    inx
    inx
    inx
tile:
    .repeat 16, K
        lda qbuf+K,x
        sta PPUDATA
    .endrepeat
    txa
    clc
    adc #16
    tax
    dey
    bne tile
    jmp entry
done:
    lda #0
    sta q_len
    sta q_tiles
    sta qbuf
    rts
.endproc

; ---------------------------------------------------------------------------
; Lawn tiles. Tile t (0-223) covers lawn pixels (t%16*8, t/16*8). Its 16 cells (2x2 px)
; live in mowbits[t*2..t*2+1]: byte 0 = cell rows 0 (high nibble) and 1, byte 1 = rows 2, 3;
; bit 3 of a nibble is the left column.
; Colours: unmowed = 2/3 (grass with tips), mowed = 1 (short grass).
;   plane0 = tips | mowed mask,  plane1 = ~mowed mask

; A = tile. Builds its pattern into the queue (or returns quietly if the queue is full).
.proc gen_tile
    sta gt_t
    lsr a
    lsr a
    lsr a
    lsr a
    sta q_dst+1            ; t * 16 in pattern table 0
    lda gt_t
    asl a
    asl a
    asl a
    asl a
    sta q_dst
    lda #1
    jsr q_alloc
    bcs done
    lda gt_t               ; ptr = mowbits + t*2
    asl a
    sta ptr
    lda #0
    rol a
    sta ptr+1
    clc
    lda ptr
    adc #<mowbits
    sta ptr
    lda ptr+1
    adc #>mowbits
    sta ptr+1
    ldy #0
    lda (ptr),y
    pha
    lsr a
    lsr a
    lsr a
    lsr a
    sta nib+0
    pla
    and #$0F
    sta nib+1
    iny
    lda (ptr),y
    pha
    lsr a
    lsr a
    lsr a
    lsr a
    sta nib+2
    pla
    and #$0F
    sta nib+3
    lda gt_t               ; alternate two grass textures in a checkerboard
    lsr a
    lsr a
    lsr a
    lsr a
    eor gt_t
    and #1
    asl a
    asl a
    asl a
    sta gt_tex
    lda #0
    sta gt_r
row:
    lda gt_r
    lsr a
    tay
    lda nib,y
    tay
    lda expand2,y          ; 4 cells -> 8 pixels
    sta gt_m
    eor #$FF
    sta qbuf+8,x
    lda gt_r
    clc
    adc gt_tex
    tay
    lda grass_tips,y
    ora gt_m
    sta qbuf,x
    inx
    inc gt_r
    lda gt_r
    cmp #8
    bne row
done:
    rts
.endproc

; Mows the 4x4 cells under the blade (mx..mx+7, my..my+7), counts new ones and queues
; the (up to 4) tiles that changed.
.proc mow
    lda #0
    sta changed
    lda mx
    lsr a
    sta cx0
    lsr a
    lsr a
    sta tx0
    lda my
    lsr a
    sta cy0
    lsr a
    lsr a
    sta ty0
    lda #0
    sta t3                 ; j
row:
    lda cy0
    clc
    adc t3
    sta t1                 ; cy
    lda #0
    sta t2                 ; i
col:
    lda cx0
    clc
    adc t2
    sta t0                 ; cx
    lda t1                 ; tile = (cy/4)*16 + cx/4
    and #%11111100
    asl a
    asl a
    sta gt_t
    lda t0
    lsr a
    lsr a
    ora gt_t
    asl a                  ; ptr = mowbits + tile*2 + (cy&2)/2
    sta ptr
    lda #0
    rol a
    sta ptr+1
    lda t1
    lsr a
    and #1
    clc
    adc ptr
    sta ptr
    bcc :+
    inc ptr+1
:   clc
    lda ptr
    adc #<mowbits
    sta ptr
    lda ptr+1
    adc #>mowbits
    sta ptr+1
    lda t1                 ; bit = cellmask[(cy&1)*4 + (cx&3)]
    and #1
    asl a
    asl a
    sta g_row
    lda t0
    and #3
    ora g_row
    tay
    lda cellmask,y
    sta gt_m
    ldy #0
    and (ptr),y
    bne next               ; already mowed
    lda (ptr),y
    ora gt_m
    sta (ptr),y
    inc mowed_lo
    bne :+
    inc mowed_hi
:   lda t1                 ; mark the tile: slot = (cy/4 - ty0)*2 + (cx/4 - tx0)
    lsr a
    lsr a
    sec
    sbc ty0
    asl a
    sta g_row
    lda t0
    lsr a
    lsr a
    sec
    sbc tx0
    ora g_row
    tay
    lda slotbit,y
    ora changed
    sta changed
next:
    inc t2
    lda t2
    cmp #4
    beq :+
    jmp col                ; loop body is too long for a branch
:   inc t3
    lda t3
    cmp #4
    beq :+
    jmp row
:

    ldy #0                 ; queue every changed tile
qloop:
    lda changed
    and slotbit,y
    beq skip
    sty t3
    lda ty0
    asl a
    asl a
    asl a
    asl a
    clc
    adc tx0
    sta gt_t
    tya
    and #2
    asl a
    asl a
    asl a                  ; slot row * 16
    clc
    adc gt_t
    sta gt_t
    tya
    and #1
    clc
    adc gt_t
    jsr gen_tile
    ldy t3
skip:
    iny
    cpy #4
    bne qloop
    rts
.endproc

; ---------------------------------------------------------------------------
; Levels

; Loads `level` with the screen off: nametable (RLE), fresh lawn tiles, mower, timer.
.proc load_level
    ldx level
    lda level_nt_rle_lo,x
    sta ptr
    lda level_nt_rle_hi,x
    sta ptr+1
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    jsr rle_to_ppu

    ldx level
    lda level_rocks_lo,x
    sta rocks_ptr
    lda level_rocks_hi,x
    sta rocks_ptr+1
    lda level_thr_lo_lo,x
    sta thr_lo_ptr
    lda level_thr_lo_hi,x
    sta thr_lo_ptr+1
    lda level_thr_hi_lo,x
    sta thr_hi_ptr
    lda level_thr_hi_hi,x
    sta thr_hi_ptr+1
    lda level_start_lo,x
    sta ptr
    lda level_start_hi,x
    sta ptr+1
    ldy #0
    lda (ptr),y
    sta mx
    iny
    lda (ptr),y
    sta my
    iny
    lda (ptr),y
    sta time_left

    lda #0                 ; regrow the lawn: 448 bytes = two runs of 224
    tax
:   sta mowbits,x
    sta mowbits+224,x
    inx
    cpx #224
    bne :-
    sta mowed_lo
    sta mowed_hi
    sta pct
    sta time_frames
    sta facing
    sta anim
    lda #$FF
    sta cel_shown
    lda #1
    sta flower_dirty

    lda #0                 ; draw all 224 lawn tiles: reuse the queue, flush per tile
    sta t3
:   lda #0
    sta q_len
    sta q_tiles
    sta qbuf
    lda t3
    jsr gen_tile
    jsr flush_queue
    inc t3
    lda t3
    cmp #224
    bne :-
    rts
.endproc

; Carry set if the 8x8 box at (t0, t1) touches a boulder.
.proc box_hits_rock
    lda t0
    sta t2
    lda t1
    jsr corner
    bcs done
    lda t0
    clc
    adc #7
    sta t2
    lda t1
    jsr corner
    bcs done
    lda t0
    sta t2
    lda t1
    clc
    adc #7
    jsr corner
    bcs done
    lda t0
    clc
    adc #7
    sta t2
    lda t1
    clc
    adc #7
    jsr corner
done:
    rts
corner:                    ; A = y, t2 = x -> carry set if rock. Blocks are 16x16, 8 per row.
    and #%11110000
    lsr a
    sta t3                 ; (y/16)*8
    lda t2
    lsr a
    lsr a
    lsr a
    lsr a
    ora t3
    tay
    lda (rocks_ptr),y
    cmp #1                 ; carry set if 1
    rts
.endproc

; ---------------------------------------------------------------------------
; Game states

.proc run_state
    lda state
    cmp #ST_PLAY
    bne :+
    jmp play
:   lda pressed
    and #BTN_START
    beq done
    lda state
    cmp #ST_TITLE
    beq start_play
    cmp #ST_TIMEUP
    beq retry
    cmp #ST_CLEAR
    beq next_level
    ; ST_WIN: back to the title on lawn 1
    lda #0
    sta level
    jsr reload
    lda #ST_TITLE
    sta state
    ldx #<str_title
    ldy #>str_title
    jmp set_message
next_level:
    inc level
    lda level
    cmp #NUM_LEVELS
    bcc retry
    dec level              ; keep the HUD on the last lawn
    lda #ST_WIN
    sta state
    ldx #<str_win
    ldy #>str_win
    jmp set_message
retry:
    jsr reload
start_play:
    lda #ST_PLAY
    sta state
    ldx #<str_go
    ldy #>str_go
    jmp set_message
done:
    rts
reload:
    jsr screen_off
    jsr load_level
    jmp screen_on
.endproc

.proc play
    ; ---- move: one pixel a frame, each axis separately so you slide along rocks ----
    lda #0
    sta moving
    lda blocked
    sta t3                 ; blocked last frame (for the thunk sound edge)
    lda #0
    sta blocked
    lda buttons
    and #BTN_LEFT
    beq :+
    lda #2
    ldx #$FF
    jsr try_x
:   lda buttons
    and #BTN_RIGHT
    beq :+
    lda #3
    ldx #1
    jsr try_x
:   lda buttons
    and #BTN_UP
    beq :+
    lda #0
    ldx #$FF
    jsr try_y
:   lda buttons
    and #BTN_DOWN
    beq :+
    lda #1
    ldx #1
    jsr try_y
:   lda blocked
    beq :+
    lda t3
    bne :+
    lda #8
    sta thunk_timer        ; just hit a rock
:   lda moving
    beq :+
    lda frame_counter
    and #3
    bne :+
    lda anim
    eor #1
    sta anim
:
    jsr mow

    ; ---- percent: thresholds come precomputed per level ----
pct_loop:
    ldy pct
    cpy #100
    bcs pct_done
    iny
    lda mowed_lo
    cmp (thr_lo_ptr),y
    lda mowed_hi
    sbc (thr_hi_ptr),y
    bcc pct_done
    sty pct
    bcs pct_loop
pct_done:
    lda pct
    cmp #PCT_GOAL
    bcc :+
    lda #ST_CLEAR
    sta state
    lda #<jingle_clear
    ldx #>jingle_clear
    jsr play_jingle
    ldx #<str_clear
    ldy #>str_clear
    jmp set_message
:
    ; ---- timer ----
    inc time_frames
    lda time_frames
    cmp #60
    bcc done
    lda #0
    sta time_frames
    dec time_left
    bne done
    lda #ST_TIMEUP
    sta state
    lda #<jingle_timeup
    ldx #>jingle_timeup
    jsr play_jingle
    ldx #<str_timeup
    ldy #>str_timeup
    jmp set_message
done:
    rts

try_x:                     ; A = facing, X = +1/-1
    sta want_face
    txa
    clc
    adc mx
    cmp #MAX_X + 1
    bcs stop               ; off the lawn (also catches -1 = $FF)
    sta t0
    lda my
    sta t1
    jsr box_hits_rock
    bcs stop
    lda t0
    sta mx
    jmp moved
try_y:
    sta want_face
    txa
    clc
    adc my
    cmp #MAX_Y + 1
    bcs stop
    sta t1
    lda mx
    sta t0
    jsr box_hits_rock
    bcs stop
    lda t1
    sta my
moved:
    lda want_face
    sta facing
    lda #1
    sta moving
    rts
stop:
    lda #1
    sta blocked
    lda want_face
    sta facing
    rts
.endproc

; ---------------------------------------------------------------------------
; Lower-priority uploads: each takes what is left of this frame's budget.

; The mower's current cel -> sprite tiles T1_MOWER..+3 (64 bytes), only when it changes.
.proc queue_cel
    lda facing
    asl a
    ora anim
    cmp cel_shown
    beq done
    sta t0
    lda #<($1000 + T1_MOWER * 16)
    sta q_dst
    lda #>($1000 + T1_MOWER * 16)
    sta q_dst+1
    lda #4
    jsr q_alloc
    bcs done               ; no room this frame: try again next frame
    lda t0
    sta cel_shown
    lsr a                  ; ptr = mower_cels + cel * 64
    lsr a
    sta ptr+1
    lda t0
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    sta ptr
    clc
    adc #<mower_cels
    sta ptr
    lda ptr+1
    adc #>mower_cels
    sta ptr+1
    ldy #0
:   lda (ptr),y
    sta qbuf,x
    inx
    iny
    cpy #64
    bne :-
done:
    rts
.endproc

; Swaps the flower tile's pattern every 32 frames.
.proc queue_flower
    lda frame_counter
    and #31
    bne :+
    lda flower_frame
    eor #1
    sta flower_frame
    lda #1
    sta flower_dirty
:   lda flower_dirty
    beq done
    lda #<(T_FLOWER * 16)
    sta q_dst
    lda #>(T_FLOWER * 16)
    sta q_dst+1
    lda #1
    jsr q_alloc
    bcs done
    lda #0
    sta flower_dirty
    lda flower_frame
    asl a
    asl a
    asl a
    asl a
    tay
    lda #16
    sta t0
:   lda flower_frames,y
    sta qbuf,x
    inx
    iny
    dec t0
    bne :-
done:
    rts
.endproc

; ---------------------------------------------------------------------------
; Variable-width text

.proc vwf_clear
    lda #0
    ldx #191
:   sta vwf_buf,x
    dex
    cpx #$FF
    bne :-
    rts
.endproc

; A = x pen position (pixels), X/Y = string address (lo/hi), zero-terminated.
.proc vwf_print
    sta pen
    stx str
    sty str+1
next_char:
    ldy #0
    lda (str),y
    bne :+
    rts
:   inc str
    bne :+
    inc str+1
:   sec
    sbc #32
    cmp #64
    bcs next_char          ; outside the font
    tax
    lda vwf_width,x
    beq next_char
    sta g_w
    txa                    ; ptr = vwf_rows + glyph * 7
    sta t0
    lda #0
    sta t1
    asl t0                 ; *8
    rol t1
    asl t0
    rol t1
    asl t0
    rol t1
    stx t2                 ; *8 - glyph = *7
    sec
    lda t0
    sbc t2
    sta ptr
    lda t1
    sbc #0
    sta ptr+1
    clc
    lda ptr
    adc #<vwf_rows
    sta ptr
    lda ptr+1
    adc #>vwf_rows
    sta ptr+1
    lda #0
    sta g_row
row:
    ldy g_row
    lda (ptr),y
    sta g_bits
    lda #0
    sta g_lo
    lda pen
    and #7
    tax
    beq placed
:   lsr g_bits
    ror g_lo
    dex
    bne :-
placed:
    lda pen                ; buffer index = (pen/8)*8 + row + 1
    and #%11111000
    clc
    adc g_row
    adc #1
    tax
    lda vwf_buf,x
    ora g_bits
    sta vwf_buf,x
    txa
    clc
    adc #8
    cmp #192
    bcs :+                 ; last tile: nothing to its right
    tax
    lda vwf_buf,x
    ora g_lo
    sta vwf_buf,x
:   inc g_row
    lda g_row
    cmp #7
    bne row
    lda pen
    sec
    adc g_w                ; pen += width + 1
    cmp #192
    bcs :+
    sta pen
    jmp next_char
:   rts
.endproc

; A, X/Y like vwf_print but returns the string's width in A.
.proc vwf_measure
    stx str
    sty str+1
    lda #0
    sta t0
    ldy #0
:   lda (str),y
    beq done
    sec
    sbc #32
    cmp #64
    bcs skip
    tax
    lda vwf_width,x
    beq skip
    sec
    adc t0
    sta t0
skip:
    iny
    bne :-
done:
    lda t0
    rts
.endproc

; X/Y = string: renders it centred into vwf_buf and starts uploading it to the message line.
.proc set_message
    stx t2
    sty t3
    jsr vwf_clear
    ldx t2
    ldy t3
    jsr vwf_measure
    sta t0
    lda #192
    sec
    sbc t0
    lsr a
    ldx t2
    ldy t3
    jsr vwf_print
    lda #0
    sta msg_pos
    rts
.endproc

; Uploads up to 4 message tiles per frame, as the budget allows.
.proc queue_message
    lda msg_pos
    cmp #24
    bcs done
    lda #4
    sta t1
    lda #24
    sec
    sbc msg_pos
    cmp t1
    bcs :+
    sta t1                 ; fewer than 4 left
:   lda msg_pos
    clc
    adc #T1_MSG
    sta t0                 ; first tile id
    asl a
    asl a
    asl a
    asl a
    sta q_dst
    lda t0
    lsr a
    lsr a
    lsr a
    lsr a
    ora #$10
    sta q_dst+1
    lda t1
    sta t2                 ; copy_1bpp counts t1 down to 0: keep the count
    jsr q_alloc
    bcs done
    lda msg_pos
    asl a
    asl a
    asl a
    tay                    ; vwf_buf index
    jsr copy_1bpp
    lda msg_pos
    clc
    adc t2
    sta msg_pos
done:
    rts
.endproc

; Copies t1 tiles of 1bpp text from vwf_buf+Y into the queue at X as colour 3.
.proc copy_1bpp
tile:
    lda #8
    sta t0
:   lda vwf_buf,y
    sta qbuf,x
    sta qbuf+8,x
    inx
    iny
    dec t0
    bne :-
    txa
    clc
    adc #8
    tax
    dec t1
    bne tile
    rts
.endproc

; Screen off only: writes all 24 tiles of vwf_buf to table 1 starting at tile A.
.proc vwf_upload_now
    sta t0
    lsr a
    lsr a
    lsr a
    lsr a
    ora #$10
    bit PPUSTATUS
    sta PPUADDR
    lda t0
    asl a
    asl a
    asl a
    asl a
    sta PPUADDR
    ldx #0
tile:
    ldy #8
:   lda vwf_buf,x
    sta PPUDATA
    inx
    dey
    bne :-
    txa
    sec
    sbc #8
    tax
    ldy #8
:   lda vwf_buf,x
    sta PPUDATA
    inx
    dey
    bne :-
    cpx #192
    bne tile
    rts
.endproc

; ---------------------------------------------------------------------------

.proc draw_sprites
    lda my                 ; mower: 16x16, centred on the 8x8 blade box
    clc
    adc #PF_Y - 4 - 1
    sta oam+4
    sta oam+8
    clc
    adc #8
    sta oam+12
    sta oam+16
    lda mx
    clc
    adc #PF_X - 4
    sta oam+7
    sta oam+15
    clc
    adc #8
    sta oam+11
    sta oam+19
    lda #T1_MOWER
    sta oam+5
    lda #T1_MOWER+1
    sta oam+9
    lda #T1_MOWER+2
    sta oam+13
    lda #T1_MOWER+3
    sta oam+17
    lda #0
    sta oam+6
    sta oam+10
    sta oam+14
    sta oam+18
    rts
.endproc

.proc update_hud
    lda pct
    ldx #0
    jsr three_digits
    lda #T1_PCT
    sta hud+3
    lda level
    clc
    adc #T1_DIGIT0 + 1
    sta hud+4
    lda time_left
    ldx #5
    jmp three_digits
three_digits:              ; A = 0-255 -> hud[X..X+2]
    ldy #0
:   cmp #100
    bcc :+
    sbc #100
    iny
    bne :-
:   pha
    tya
    clc
    adc #T1_DIGIT0
    sta hud,x
    pla
    ldy #0
:   cmp #10
    bcc :+
    sbc #10
    iny
    bne :-
:   pha
    tya
    clc
    adc #T1_DIGIT0
    sta hud+1,x
    pla
    clc
    adc #T1_DIGIT0
    sta hud+2,x
    rts
.endproc

.proc nmi
    pha
    txa
    pha
    tya
    pha
    lda nmi_ready
    beq skip
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
    jsr flush_queue
    lda #$20               ; HUD numbers on row 2
    sta PPUADDR
    lda #$44
    sta PPUADDR
    ldx #0
:   lda hud,x
    sta PPUDATA
    inx
    cpx #4
    bne :-
    lda #$20
    sta PPUADDR
    lda #$4E
    sta PPUADDR
    lda hud+4
    sta PPUDATA
    lda #$20
    sta PPUADDR
    lda #$57
    sta PPUADDR
    lda hud+5
    sta PPUDATA
    lda hud+6
    sta PPUDATA
    lda hud+7
    sta PPUDATA
    lda #0
    sta nmi_ready
skip:
    lda #CTRL_TOP
    sta PPUCTRL
    bit PPUSTATUS
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda mask_shadow
    sta PPUMASK
    jsr audio_update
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

.segment "RODATA"
palette:
    .byte $0F,$27,$16,$30   ; 0 HUD: text is colour 3 (white)
    .byte $0F,$2A,$1A,$0A   ; 1 lawn: mowed, grass, grass tips
    .byte $0F,$00,$10,$1A   ; 2 boulder: grey, highlight, grass around it
    .byte $0F,$17,$07,$28   ; 3 dirt and fence: brown, dark brown, yellow
    .byte $0F,$16,$0F,$30   ; sprites 0: mower red, black, white
    .byte $0F,$16,$0F,$30
    .byte $0F,$16,$0F,$30
    .byte $0F,$16,$0F,$30

expand2:                   ; 4 cells (bit 3 = left) -> 8 pixels
    .repeat 16, N
        .byte ((N >> 3) & 1) * $C0 | ((N >> 2) & 1) * $30 | ((N >> 1) & 1) * $0C | (N & 1) * $03
    .endrepeat
cellmask:                  ; [row&1][col&3]: even cell rows in the high nibble
    .byte $80, $40, $20, $10, $08, $04, $02, $01
slotbit:
    .byte 1, 2, 4, 8
grass_tips:                ; plane 0 of unmowed grass (colour 3 where set): two textures
    .byte %01000100, %00000000, %00010001, %10000000, %00100010, %00000000, %10001000, %00000100
    .byte %00010000, %10000001, %00000000, %00100100, %00000000, %01000010, %00001000, %00000000

str_title:  .byte "MOW THE LAWN!  PRESS START", 0
str_go:     .byte "MOW 95% BEFORE TIME RUNS OUT", 0
str_clear:  .byte "NICE STRIPES! PRESS START", 0
str_timeup: .byte "TIME'S UP! PRESS START", 0
str_win:    .byte "EVERY LAWN IS MOWED. YOU WIN!", 0
str_mowed:  .byte "MOWED", 0
str_lawn:   .byte "LAWN", 0
str_time:   .byte "TIME", 0

.segment "VECTORS"
    .addr nmi, reset, irq
