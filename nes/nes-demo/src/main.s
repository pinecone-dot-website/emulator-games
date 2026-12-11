; OPENEMU SILICON demo for ca65: NROM-256 with 8 KB CHR RAM.
;
;   - A 3D wireframe (cube / octahedron / icosahedron) rotated and projected every frame,
;     drawn with Bresenham lines into a 56x56 1bpp buffer, and uploaded to CHR RAM.
;     Plane double-buffering: the tiles' two bitplanes hold two frames. The palette shows one
;     plane while the other is uploaded, then flips. Multiplies use quarter squares.
;   - A 16x16 text scroller that bounces and wobbles: the NMI rewrites the scroll on each of
;     its 32 scanlines ($2006/$2005/$2005/$2006, timed from a sprite-0 hit).
;   - OPENEMU / SILICON logo with a rainbow cycling through its palette.
;   - 36 sprite stars in three parallax layers, behind the background.
;   - Three-channel music.
;
; Threads: the NMI does everything timing-critical (uploads, palette, raster), then returns.
; The main thread does per-frame bookkeeping once a frame and spends the rest of its time
; on the 3D renderer, which runs as a resumable job: one vertex or one edge per step.

.include "assets.inc"
.include "notes.inc"

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016

CTRL_TOP  = %10011000      ; NMI, sprites + background from table 1 (font)
CTRL_MAIN = %10001000      ; background from table 0 (logo, 3D tiles)
MASK_ON   = %00011110

BTN_A     = $80
BTN_UP    = $08
BTN_DOWN  = $04
BTN_LEFT  = $02
BTN_RIGHT = $01

SPR0_X = 151               ; places the raster writes in hblank (tools/mesen-timing.py checks)
SPR0_Y = 14                ; opaque top row on line 15, over the rule line
RASTER_LINES = 32          ; scroller window: lines 16-47
UP_BUDGET = 13             ; 3D tiles uploaded per vblank (about 100 cycles each)
IRQ_BUDGET = 24            ; more tiles in the blanked bottom of the screen (DMC IRQ)

BUF_A = $0300              ; two 1bpp render buffers, layout (y&7)*64 + tile
BUF_B = $0500

JOB_TRANSFORM = 0
JOB_CLEAR     = 1
JOB_EDGES     = 2
JOB_FINISH    = 3

.segment "HEADER"
    .byte "NES", $1A, 2, 0, $01, $00   ; 32 KB PRG, CHR RAM, vertical mirroring
    .res 8, 0

.segment "ZEROPAGE"
frame_counter: .res 1
last_frame:    .res 1
raster_on:     .res 1
nmi_ready:     .res 1
buttons:       .res 1
pressed:       .res 1
t0:            .res 1
t1:            .res 1
t2:            .res 1
t3:            .res 1
ptr:           .res 2
; scroller
scr_lo:        .res 1      ; scroll position (9 bits: the two nametables are a 512 px ring)
scr_hi:        .res 1
col_next:      .res 1      ; next nametable column to fill (0-63)
msg_ptr:       .res 2      ; next character of the message
msg_half:      .res 1
col_pending:   .res 1
col_lo:        .res 1      ; PPU address of the column's top tile
col_hi:        .res 1
col_t0:        .res 1
col_t1:        .res 1
wave_t:        .res 1
bounce_t:      .res 1
frac:          .res 1
; colours
cube_color:    .res 1
logo_c:        .res 3
; 3D
shape:         .res 1      ; requested
shape_cur:     .res 1      ; being drawn
ang_x_lo:      .res 1
ang_x:         .res 1
ang_y_lo:      .res 1
ang_y:         .res 1
spin_x:        .res 2      ; 8.8 per frame, signed
spin_y:        .res 2
sa:            .res 1
ca:            .res 1
sb:            .res 1
cb:            .res 1
job:           .res 1
vidx:          .res 1
eidx:          .res 1
nverts:        .res 1
nedges:        .res 1
pvx:           .res 2
pvy:           .res 2
pvz:           .res 2
pea:           .res 2
peb:           .res 2
proj_x:        .res 12
proj_y:        .res 12
draw_buf:      .res 1      ; 0 = BUF_A, 1 = BUF_B
draw_plane:    .res 1      ; bitplane the next finished frame goes to (the hidden one)
shown_plane:   .res 1
occ:           .res 14     ; 7 bytes per plane: which tiles hold something
up_pending:    .res 1
up_buf:        .res 1
up_plane8:     .res 1      ; 0 or 8: byte offset of the plane inside a tile
up_pos:        .res 1
up_count:      .res 1
fps_frames:    .res 1      ; 3D frames finished (for the test tools)
nmi_budget:    .res 1      ; NMI/IRQ's own counter: never share scratch bytes with the main thread
irq_blank:     .res 1      ; 1 once the IRQ has blanked this frame (for the test tools)
; maths and lines
ma:            .res 1
mb:            .res 1
p_lo:          .res 1
p_hi:          .res 1
vx:            .res 1
vy:            .res 1
vz:            .res 1
x1:            .res 1
z1:            .res 1
y2:            .res 1
z2:            .res 1
lx0:           .res 1
ly0:           .res 1
lx1:           .res 1
ly1:           .res 1
ldx_:          .res 1
ldy_:          .res 1
lerr:          .res 1
lmask:         .res 1
lyf:           .res 1
lcount:        .res 1
ystep:         .res 1
.include "audio_zp.inc"

.segment "OAM"
oam: .res 256

.segment "BSS"
buf_a:     .res 512
buf_b:     .res 512
r_nt:      .res RASTER_LINES
r_y:       .res RASTER_LINES
r_ctrl:    .res RASTER_LINES
r_x:       .res RASTER_LINES
r_lo:      .res RASTER_LINES
up_list:   .res 49
.assert buf_a = BUF_A, lderror, "BUF_A must match buf_a"
.assert buf_b = BUF_B, lderror, "BUF_B must match buf_b"
.assert >r_nt = >(r_lo + RASTER_LINES - 1), lderror, "raster tables must share one page"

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
    lda #$FF
:   sta oam,x
    inx
    bne :-
:   bit PPUSTATUS
    bpl :-

    ; CHR RAM and nametables from RLE
    lda #$00
    ldx #<chr0_rle
    ldy #>chr0_rle
    jsr unpack
    lda #$10
    ldx #<chr1_rle
    ldy #>chr1_rle
    jsr unpack
    lda #$20
    ldx #<nt_rle
    ldy #>nt_rle
    jsr unpack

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

    jsr audio_init
    lda #<$0180
    sta spin_y
    lda #>$0180
    sta spin_y+1
    lda #<$00A0
    sta spin_x
    lda #>$00A0
    sta spin_x+1
    lda #1
    sta draw_plane
    lda #34
    sta col_next
    lda #<message
    sta msg_ptr
    lda #>message
    sta msg_ptr+1
    lda #$30
    sta cube_color

    lda #SPR0_Y
    sta oam+0
    lda #SPR0_TILE
    sta oam+1
    lda #%00100011         ; behind the background
    sta oam+2
    lda #SPR0_X
    sta oam+3

    ldx #0                 ; stars: y, tile and attribute never change; x lives in OAM
    ldy #4
:   lda star_y,x
    sta oam,y
    lda star_layer,x
    clc
    adc #STAR_TILE
    sta oam+1,y
    lda #%00100000         ; behind the background
    sta oam+2,y
    lda star_x0,x
    sta oam+3,y
    iny
    iny
    iny
    iny
    inx
    cpx #NUM_STARS
    bne :-
    jsr per_frame          ; raster tables and colours for the first NMI
    lda #0
    sta $4011              ; DMC output level 0: the timer sample is silent
    cli                    ; DMC IRQ is the mid-frame timer
    lda #CTRL_TOP
    sta PPUCTRL            ; NMI on; it turns rendering on, then the raster from frame 2

main_loop:
    lda frame_counter
    cmp last_frame
    beq :+
    sta last_frame
    jsr per_frame
:   jsr cube_step
    jmp main_loop
.endproc

; A = PPU address high byte, X/Y = RLE data. Screen must be off.
.proc unpack
    bit PPUSTATUS
    sta PPUADDR
    lda #0
    sta PPUADDR
    stx ptr
    sty ptr+1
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
get_byte:
    ldy #0
    lda (ptr),y
    inc ptr
    bne :+
    inc ptr+1
:   rts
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

; ---------------------------------------------------------------------------
; Once per frame (main thread, right after NMI)

.proc per_frame
    ; controls: D-pad nudges the spin, A changes shape
    lda pressed
    and #BTN_A
    beq spin
    ldx shape
    inx
    cpx #NUM_SHAPES
    bcc :+
    ldx #0
:   stx shape
spin:
    ldx #2                 ; left/right: spin around Y
    lda buttons
    and #BTN_LEFT
    beq :+
    ldy #$F0
    jsr nudge
:   lda buttons
    and #BTN_RIGHT
    beq :+
    ldy #$10
    jsr nudge
:   ldx #0                 ; up/down: spin around X
    lda buttons
    and #BTN_UP
    beq :+
    ldy #$F0
    jsr nudge
:   lda buttons
    and #BTN_DOWN
    beq :+
    ldy #$10
    jsr nudge
:
    clc                    ; angles advance by time, so spin speed doesn't depend on 3D frame rate
    lda ang_y_lo
    adc spin_y
    sta ang_y_lo
    lda ang_y
    adc spin_y+1
    sta ang_y
    clc
    lda ang_x_lo
    adc spin_x
    sta ang_x_lo
    lda ang_x
    adc spin_x+1
    sta ang_x

    jsr scroller
    jsr stars

    ; colours: the 3D object drifts through the rainbow, the logo cycles faster
    lda frame_counter
    lsr a
    lsr a
    lsr a
    lsr a
    and #15
    tax
    lda rainbow,x
    sta cube_color
    lda frame_counter
    lsr a
    lsr a
    sta t0
    ldx #0
:   lda t0
    clc
    adc logo_offsets,x
    and #15
    tay
    lda rainbow,y
    sta logo_c,x
    inx
    cpx #3
    bne :-
    rts

nudge:                     ; X = 0 (spin_x) or 2 (spin_y), Y = signed delta in 1/256 steps
    tya
    clc
    adc spin_x,x
    sta spin_x,x
    tya
    and #$80
    beq :+
    lda #$FF
:   adc spin_x+1,x
    cmp #4                 ; keep it within about +-4 steps per frame
    bcc ok
    cmp #<-4
    bcs ok
    rts
ok:
    sta spin_x+1,x
    rts
.endproc

; Advance the scroll, queue the next column of text, build the per-line raster tables.
.proc scroller
    clc
    lda scr_lo
    adc #2
    sta scr_lo
    lda scr_hi
    adc #0
    and #1
    sta scr_hi
    inc wave_t
    inc wave_t
    inc bounce_t

    ; next column needed = (scroll / 8 + 34) mod 64
    lda scr_hi
    lsr a
    lda scr_lo
    ror a
    lsr a
    lsr a
    clc
    adc #34
    and #63
    cmp col_next
    bne no_col
    ; fill column col_next with half of the current glyph
    ldy #0
    lda (msg_ptr),y
    sec
    sbc #32
    tax
    lda font_map,x
    clc
    adc msg_half           ; glyph tiles: TL TR BL BR
    sta col_t0
    clc
    adc #2
    sta col_t1
    lda col_next
    and #31
    clc
    adc #<($2000 + 2 * 32)
    sta col_lo
    lda col_next
    and #32
    lsr a
    lsr a
    lsr a                  ; 0 or 4
    ora #>($2000 + 2 * 32)
    sta col_hi
    lda #1
    sta col_pending
    inc col_next
    lda col_next
    and #63
    sta col_next
    lda msg_half
    eor #1
    sta msg_half
    bne no_col
    inc msg_ptr
    bne :+
    inc msg_ptr+1
:   ldy #0
    lda (msg_ptr),y
    bne no_col
    lda #<message          ; zero terminator: start over
    sta msg_ptr
    lda #>message
    sta msg_ptr+1
no_col:

    ; bounce: the 16 px text sits b lines down a 32-line window
    ldx bounce_t
    lda bounce_tbl,x
    sta t2                 ; b

    ldy #0
line:
    tya                    ; source row: 16 + (j - b) if it lands on the text, else blank row 4
    sec
    sbc t2
    cmp #16
    bcc :+
    lda #16                ; -> 32 (blank)
:   adc #16                ; carry is clear on both paths
    sta r_y,y
    and #$F8
    asl a
    asl a
    sta t3                 ; coarse Y bits for the second $2006 write
    tya                    ; wobble: x = scroll + 4 sin(j*4 + t)
    asl a
    asl a
    adc wave_t             ; carry clear: j*4 < 128
    tax
    lda wob_tbl,x
    bmi wneg
    adc scr_lo             ; carry clear (adc above can't carry: wave index wraps silently)
    sta r_x,y
    lda scr_hi
    adc #0
    jmp wdone
wneg:
    clc
    adc scr_lo
    sta r_x,y
    lda scr_hi
    adc #$FF
wdone:
    and #1                 ; nametable of this line's scroll. It goes in BOTH the first
    sta t0                 ; $2006 write and $2000: the $2000 write reloads the nametable bits
    ora #CTRL_TOP
    sta r_ctrl,y
    lda t0
    asl a
    asl a
    sta r_nt,y
    lda r_x,y
    lsr a
    lsr a
    lsr a
    ora t3
    sta r_lo,y
    iny
    cpy #RASTER_LINES
    bne line
    rts
.endproc

; Three parallax layers moving left at 0.5, 1 and 2 px per frame: 12 sprites each, in
; OAM slots 1-12, 13-24, 25-36. Only X changes, and it is decremented in place in OAM.
.proc stars
    lda frame_counter
    and #1
    bne mid
    ldx #4 + 11 * 4
:   dec oam+3,x
    dex
    dex
    dex
    dex
    bne :-
mid:
    ldx #4 + 23 * 4
:   dec oam+3,x
    dex
    dex
    dex
    dex
    cpx #4 + 11 * 4
    bne :-
    ldx #4 + 35 * 4
:   dec oam+3,x
    dec oam+3,x
    dex
    dex
    dex
    dex
    cpx #4 + 23 * 4
    bne :-
    rts
.endproc

; ---------------------------------------------------------------------------
; 3D renderer job: called repeatedly; does one small step each time.

.proc cube_step
    lda job
    cmp #JOB_TRANSFORM
    bne :+
    jmp do_transform
:   cmp #JOB_CLEAR
    bne :+
    jmp do_clear
:   cmp #JOB_EDGES
    bne :+
    jmp do_edge
:   jmp do_finish
.endproc

.proc do_transform
    lda vidx
    bne vertex
    ; frame start: latch the shape and the angles
    ldx shape
    stx shape_cur
    lda shape_nv,x
    sta nverts
    lda shape_ne,x
    sta nedges
    lda shape_vx_lo,x
    sta pvx
    lda shape_vx_hi,x
    sta pvx+1
    lda shape_vy_lo,x
    sta pvy
    lda shape_vy_hi,x
    sta pvy+1
    lda shape_vz_lo,x
    sta pvz
    lda shape_vz_hi,x
    sta pvz+1
    lda shape_ea_lo,x
    sta pea
    lda shape_ea_hi,x
    sta pea+1
    lda shape_eb_lo,x
    sta peb
    lda shape_eb_hi,x
    sta peb+1
    ldx ang_y
    lda sin_tbl,x
    sta sa
    txa
    clc
    adc #64
    tax
    lda sin_tbl,x
    sta ca
    ldx ang_x
    lda sin_tbl,x
    sta sb
    txa
    clc
    adc #64
    tax
    lda sin_tbl,x
    sta cb
vertex:
    ldy vidx
    lda (pvx),y
    sta vx
    lda (pvy),y
    sta vy
    lda (pvz),y
    sta vz
    ; x1 = (x*ca + z*sa) / 128
    lda vx
    ldx ca
    jsr smul
    lda p_lo
    sta t0
    lda p_hi
    sta t1
    lda vz
    ldx sa
    jsr smul
    jsr add_shift
    sta x1
    ; z1 = (z*ca - x*sa) / 128
    lda vz
    ldx ca
    jsr smul
    lda p_lo
    sta t0
    lda p_hi
    sta t1
    lda vx
    ldx sa
    jsr smul
    jsr sub_shift
    sta z1
    ; y2 = (y*cb - z1*sb) / 128
    lda vy
    ldx cb
    jsr smul
    lda p_lo
    sta t0
    lda p_hi
    sta t1
    lda z1
    ldx sb
    jsr smul
    jsr sub_shift
    sta y2
    ; z2 = (y*sb + z1*cb) / 128
    lda vy
    ldx sb
    jsr smul
    lda p_lo
    sta t0
    lda p_hi
    sta t1
    lda z1
    ldx cb
    jsr smul
    jsr add_shift
    sta z2
    ; perspective: s = 64*160/(160+z); screen = 28 + coord * s / 64
    clc
    adc #64
    and #127
    tax
    lda persp,x
    sta t2
    lda x1
    ldx t2
    jsr smul
    jsr shift6
    clc
    adc #28
    jsr clamp55
    ldy vidx
    sta proj_x,y
    lda y2
    ldx t2
    jsr smul
    jsr shift6
    clc
    adc #28
    jsr clamp55
    ldy vidx
    sta proj_y,y
    inc vidx
    lda vidx
    cmp nverts
    bne :+
    lda #JOB_CLEAR
    sta job
:   rts
add_shift:                 ; A = (t1:t0 + p) / 128
    clc
    lda t0
    adc p_lo
    sta t0
    lda t1
    adc p_hi
    sta t1
    asl t0
    rol t1
    lda t1
    rts
sub_shift:                 ; A = (t1:t0 - p) / 128
    sec
    lda t0
    sbc p_lo
    sta t0
    lda t1
    sbc p_hi
    sta t1
    asl t0
    rol t1
    lda t1
    rts
shift6:                    ; A = p / 64
    asl p_lo
    rol p_hi
    asl p_lo
    rol p_hi
    lda p_hi
    rts
clamp55:                   ; signed A -> 0..55
    bmi zero
    cmp #56
    bcc :+
    lda #55
:   rts
zero:
    lda #0
    rts
.endproc

; Signed multiply by quarter squares: p = A * X  (both -127..127).
;   a*b = f(a+b) - f(a-b), f(n) = n*n/4 (exact: a+b and a-b have the same parity)
.proc smul
    sta ma
    stx mb
    clc
    adc mb
    bvs ovf1               ; |a+b|: overflow means the true sign is the opposite of N
    bpl :+
    eor #$FF
    adc #1                 ; carry is clear here (no overflow, negative result)
:   tay
    jmp sum
ovf1:
    bmi :+
    eor #$FF
    clc
    adc #1
:   tay
sum:
    lda sq_lo,y
    sta p_lo
    lda sq_hi,y
    sta p_hi
    lda ma
    sec
    sbc mb
    bvs ovf2               ; |a-b|
    bpl :+
    eor #$FF
    clc
    adc #1
:   tay
    jmp diff
ovf2:
    bmi :+
    eor #$FF
    clc
    adc #1
:   tay
diff:
    sec
    lda p_lo
    sbc sq_lo,y
    sta p_lo
    lda p_hi
    sbc sq_hi,y
    sta p_hi
    rts
.endproc

.proc do_clear
    lda #0
    ldx #48
    ldy draw_buf
    bne b
:   .repeat 8, R
        sta BUF_A + R * 64,x
    .endrepeat
    dex
    bpl :-
    bmi done
b:
:   .repeat 8, R
        sta BUF_B + R * 64,x
    .endrepeat
    dex
    bpl :-
done:
    lda #0
    sta eidx
    lda #JOB_EDGES
    sta job
    rts
.endproc

.proc do_edge
    ldy eidx
    lda (pea),y
    tax
    lda proj_x,x
    sta lx0
    lda proj_y,x
    sta ly0
    lda (peb),y
    tax
    lda proj_x,x
    sta lx1
    lda proj_y,x
    sta ly1
    jsr draw_line
    inc eidx
    lda eidx
    cmp nedges
    bne :+
    lda #JOB_FINISH
    sta job
:   rts
.endproc

; When the previous upload is done: work out which tiles to send, hand the buffer to NMI.
.proc do_finish
    lda up_pending
    beq :+
    rts                    ; NMI is still uploading the last frame
:   lda #0
    sta up_count
    ldx #0
tile:
    lda draw_buf
    bne b
    lda BUF_A,x
    .repeat 7, R
        ora BUF_A + (R + 1) * 64,x
    .endrepeat
    jmp got
b:
    lda BUF_B,x
    .repeat 7, R
        ora BUF_B + (R + 1) * 64,x
    .endrepeat
got:
    sta t0                 ; nonzero: the new frame has pixels in this tile
    txa
    lsr a
    lsr a
    lsr a
    ldy draw_plane
    beq :+
    clc
    adc #7
:   tay                    ; occ index for this plane
    txa
    and #7
    sta t1
    stx t2
    ldx t1
    lda bitmask,x
    ldx t2
    sta t1
    and occ,y              ; did this plane already hold pixels here?
    ora t0
    beq skip               ; empty before and after: nothing to send
    txa
    stx t2
    ldx up_count
    sta up_list,x
    inc up_count
    ldx t2
skip:
    lda t0                 ; remember what this plane will hold
    beq clear_bit
    lda occ,y
    ora t1
    sta occ,y
    jmp next
clear_bit:
    lda t1
    eor #$FF
    and occ,y
    sta occ,y
next:
    inx
    cpx #49
    beq :+
    jmp tile               ; loop body is too long for a branch
:

    lda draw_buf
    sta up_buf
    lda draw_plane
    asl a
    asl a
    asl a
    sta up_plane8
    lda #0
    sta up_pos
    lda #1
    sta up_pending         ; NMI takes it from here
    lda draw_buf
    eor #1
    sta draw_buf
    lda draw_plane
    eor #1
    sta draw_plane
    inc fps_frames
    lda #0
    sta vidx
    lda #JOB_TRANSFORM
    sta job
    rts
.endproc

; Bresenham line from (lx0, ly0) to (lx1, ly1), all 0-55, into the draw buffer.
; The pointer walks the buffer: +1 = next tile right, +64 = next row in the tile,
; -441 / +441 = crossing into the tile below / above.
.proc draw_line
    lda lx1
    cmp lx0
    bcs ordered
    ldx lx0
    sta lx0
    stx lx1
    lda ly0
    ldx ly1
    sta ly1
    stx ly0
ordered:
    lda lx1
    sec
    sbc lx0
    sta ldx_
    lda ly1
    sec
    sbc ly0
    bcs down
    eor #$FF
    clc
    adc #1
    sta ldy_
    lda #$FF
    sta ystep
    bne setup
down:
    sta ldy_
    lda #1
    sta ystep
setup:
    ldx ly0
    lda plot_yoff_lo,x
    sta ptr
    lda plot_yoff_hi,x
    clc
    adc #>BUF_A
    ldy draw_buf
    beq :+
    clc
    adc #>(BUF_B - BUF_A)
:   sta ptr+1
    ldx lx0
    lda plot_xtile,x
    clc
    adc ptr
    sta ptr
    bcc :+
    inc ptr+1
:   lda plot_xbit,x
    sta lmask
    lda ly0
    and #7
    sta lyf
    lda ldx_
    cmp ldy_
    bcc ymajor

    sta lcount             ; x-major: dx+1 pixels
    lsr a
    sta lerr
    inc lcount
xloop:
    ldy #0
    lda (ptr),y
    ora lmask
    sta (ptr),y
    dec lcount
    beq done
    lsr lmask
    bcc :+
    lda #$80
    sta lmask
    inc ptr
    bne :+
    inc ptr+1
:   lda lerr
    sec
    sbc ldy_
    sta lerr
    bcs xloop
    adc ldx_
    sta lerr
    jsr step_y
    jmp xloop
done:
    rts

ymajor:
    lda ldy_
    sta lcount
    lsr a
    sta lerr
    inc lcount
yloop:
    ldy #0
    lda (ptr),y
    ora lmask
    sta (ptr),y
    dec lcount
    beq done
    jsr step_y
    lda lerr
    sec
    sbc ldx_
    sta lerr
    bcs yloop
    adc ldy_
    sta lerr
    lsr lmask
    bcc yloop
    lda #$80
    sta lmask
    inc ptr
    bne yloop
    inc ptr+1
    jmp yloop

step_y:
    lda ystep
    bmi up
    inc lyf
    lda lyf
    cmp #8
    beq cross_down
    clc
    lda ptr
    adc #64
    sta ptr
    bcc :+
    inc ptr+1
:   rts
cross_down:
    lda #0
    sta lyf
    sec
    lda ptr
    sbc #<441
    sta ptr
    lda ptr+1
    sbc #>441
    sta ptr+1
    rts
up:
    lda lyf
    beq cross_up
    dec lyf
    sec
    lda ptr
    sbc #64
    sta ptr
    bcs :+
    dec ptr+1
:   rts
cross_up:
    lda #7
    sta lyf
    clc
    lda ptr
    adc #<441
    sta ptr
    lda ptr+1
    adc #>441
    sta ptr+1
    rts
.endproc

; ---------------------------------------------------------------------------

.proc nmi
    pha
    txa
    pha
    tya
    pha

    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
    bit PPUSTATUS

    ; ---- 3D tiles: up to UP_BUDGET tiles of one bitplane ----
    lda #UP_BUDGET
    jsr upload_tiles


    ; ---- palette: 3D colour for the shown plane, rainbow logo ----
    lda #$3F
    sta PPUADDR
    lda #$05
    sta PPUADDR
    ldx cube_color
    lda shown_plane
    bne show1
    stx PPUDATA            ; plane 0 visible: colours 1 and 3
    lda #$0F
    sta PPUDATA
    stx PPUDATA
    jmp logo
show1:
    lda #$0F               ; plane 1 visible: colours 2 and 3
    sta PPUDATA
    stx PPUDATA
    stx PPUDATA
logo:
    lda #$0F
    sta PPUDATA
    lda logo_c+0
    sta PPUDATA
    lda logo_c+1
    sta PPUDATA
    lda logo_c+2
    sta PPUDATA

    ; ---- one column of scroller text ----
    lda col_pending
    beq :+
    lda col_hi
    sta PPUADDR
    lda col_lo
    sta PPUADDR
    lda col_t0
    sta PPUDATA
    lda col_hi
    sta PPUADDR
    lda col_lo
    clc
    adc #32
    sta PPUADDR
    lda col_t1
    sta PPUDATA
    lda #0
    sta col_pending
:
    ; ---- top of the screen: rows 0-1, table 1, no scroll ----
    lda #CTRL_TOP
    sta PPUCTRL
    bit PPUSTATUS
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda #MASK_ON
    sta PPUMASK

    lda raster_on
    bne raster
    lda #1                 ; first frame: rendering starts now, the raster from the next one
    sta raster_on
    jmp after_raster

raster:
:   bit PPUSTATUS          ; wait for last frame's sprite-0 flag to clear (pre-render line)
    bvs :-
:   bit PPUSTATUS          ; then for the hit on line 15
    bvc :-
    ldy #0
line:
    lda r_nt,y             ; 4
    sta PPUADDR            ; 4  temp address only
    lda r_y,y              ; 4
    sta PPUSCROLL          ; 4  Y (temp only)
    ldx r_ctrl,y           ; 4
    lda r_x,y              ; 4
    stx PPUCTRL            ; 4  cycle 28: pattern table, must land at dot >= 241
    sta PPUSCROLL          ; 4  cycle 32: fine X, dot >= 256
    lda r_lo,y             ; 4
    sta PPUADDR            ; 4  cycle 40: copies the address, dot 257-320
    lda frac               ; 3
    clc                    ; 2
    adc #$AA               ; 2
    sta frac               ; 3
    bcs :+                 ; 2/3: 113.67 cycles per line on average
:   bit frac               ; 3
    ldx #10                ; 2
:   dex                    ; 2
    bne :-                 ; 49
    iny                    ; 2
    cpy #RASTER_LINES      ; 2
    bne line               ; 3
line_end:
    .assert >line = >line_end, error, "raster loop crosses a page: timing would drift"
    ; line 48 onward: nametable 0, Y 48, X 0, background table 0. Same timing as a line.
    lda #0                 ; 2
    sta PPUADDR            ; 4
    lda #48                ; 2
    sta PPUSCROLL          ; 4
    ldx #CTRL_MAIN         ; 2
    lda #0                 ; 2
    nop
    nop
    nop
    nop
    nop
    stx PPUCTRL
    sta PPUSCROLL
    lda #<((48 & $F8) << 2)
    sta PPUADDR
after_raster:
    jsr read_pad           ; here, while the DMC is idle (its DMA can corrupt $4016 reads)
    ; DMC timer: 33 silent bytes at 576 cycles each -> IRQ around line 210
    lda #$8E               ; IRQ on, no loop, rate $E (72 cycles per bit)
    sta $4010
    lda #<((dmc_sample - $C000) / 64)
    sta $4012
    lda #2                 ; 2*16+1 = 33 bytes
    sta $4013
    lda #%00010111         ; restart the DMC (plus pulse 1, pulse 2, triangle)
    sta $4015
    jsr audio_update
    inc frame_counter
    pla
    tay
    pla
    tax
    pla
    rti
.endproc


; Sends up to A tiles of the pending 3D frame (one bitplane, 8 bytes each). Called from NMI
; and from the DMC IRQ (which never overlap). When the last tile is in, flips shown_plane.
.proc upload_tiles
    sta nmi_budget
    lda up_pending
    bne :+
    rts
:   bit PPUSTATUS
    ldx up_pos
    lda up_buf
    beq up_a
    jmp up_b
up_a:
    cpx up_count
    bne :+
    jmp up_done
:   ldy up_list,x
    lda cube_addr_hi,y
    sta PPUADDR
    lda cube_addr_lo,y
    ora up_plane8
    sta PPUADDR
    .repeat 8, R
        lda BUF_A + R * 64,y
        sta PPUDATA
    .endrepeat
    inx
    dec nmi_budget
    bne up_a
    stx up_pos
    rts
up_b:
    cpx up_count
    beq up_done
    ldy up_list,x
    lda cube_addr_hi,y
    sta PPUADDR
    lda cube_addr_lo,y
    ora up_plane8
    sta PPUADDR
    .repeat 8, R
        lda BUF_B + R * 64,y
        sta PPUDATA
    .endrepeat
    inx
    dec nmi_budget
    bne up_b
    stx up_pos
    rts
up_done:
    stx up_pos
    lda up_plane8          ; all there: show the new plane (palette is written in NMI)
    lsr a
    lsr a
    lsr a
    sta shown_plane
    lda #0
    sta up_pending
    rts
.endproc

; DMC IRQ, around line 210: the logo is above, only black below. Blank the screen and use
; the rest of the frame as extra vblank for 3D tiles. Must finish before line 241 (NMI).
.proc irq
    pha
    txa
    pha
    tya
    pha
    lda #%00000111         ; acknowledge the DMC IRQ and stop the sample
    sta $4015
    lda #0
    sta PPUMASK            ; rendering off: VRAM is ours until NMI turns it back on
    sta irq_blank
    inc irq_blank
    lda #IRQ_BUDGET
    jsr upload_tiles
    pla
    tay
    pla
    tax
    pla
    rti
.endproc

.include "audio.s"


.segment "RODATA"
palette:
    .byte $0F,$16,$28,$30   ; 0 scroller: orange, yellow, white
    .byte $0F,$30,$0F,$30   ; 1 3D object (rewritten every frame)
    .byte $0F,$16,$27,$28   ; 2 logo (cycled)
    .byte $0F,$00,$10,$30   ; 3 rules
    .byte $0F,$30,$10,$00   ; sprites 0: stars (near white, mid grey, far dark grey)
    .byte $0F,$30,$10,$00
    .byte $0F,$30,$10,$00
    .byte $0F,$0F,$0F,$0F   ; 3: sprite 0 (hidden)
logo_offsets:
    .byte 0, 2, 4
bitmask:
    .byte $01, $02, $04, $08, $10, $20, $40, $80

.segment "DMC"
dmc_sample:                ; silent: all zero bits keep the DMC output at level 0
    .res 33, $00

.segment "VECTORS"
    .addr nmi, reset, irq
