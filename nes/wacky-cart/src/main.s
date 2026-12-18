; nes-racing: a first-person kart race on the nes-raycaster engine, on MMC3.
;
; 64 rays, one per 4-px screen column, are walked through a 16x16 map cell by cell (DDA).
; Each hit becomes a wall half-height (2 px units) and a colour (the barrier's red and white
; blocks). The view is 32 x 16 tiles; every tile is a pre-drawn pair of half-columns (left
; ray's state x right ray's state), so a frame is 512 nametable bytes.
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
; The race: three laps of a track carved from a centre line (tools/gfx.py), against three
; karts that follow its corners in their own lanes. Each kart is a sprite object placed by
; perspective projection, at one of five sizes and three views (rear, side, front), hidden per
; 8-px column behind nearer walls. Laps and places come from a sector number per road cell.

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
FIRST_LATCH = 55           ; the first IRQ: line 55, the HUD's last (the sky's scroll)
SPLIT_WAIT  = 7            ; IRQ wait (5 cycles each): the bank write lands in the next hblank
VIEW_ADDR = $21C0          ; nametable row 14: view row 6, the first the walls reach (0-5 sky)
TURN      = 9              ; steering: angle units (1024 to a circle) per tick
RADIUS    = 64             ; the player's collision radius, 1/256 cell
APU_ON    = %00001111      ; pulse 1 (effects, and the lead), pulse 2 (engine), triangle (bass), noise
OFF_DELAY  = 11            ; IRQ waits (5 cycles each): rendering off in hblank (dots ~300-320),
BD_DELAY   = 18            ; then the backdrop write in the next line's hblank
NR_WAIT    = 55            ; frame not ready: the rest of the upload's time (see not_ready)
DASH_DELAY = 19            ; IRQ wait (5 cycles each): the dashboard on in line 199's hblank

BTN_A      = $80
BTN_B      = $40
BTN_SELECT = $20
BTN_START  = $10
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

; OAM slots (8x16 sprites in the view, 8x8 in the HUD: see CTRL16). Row 0 (slots 0 and 1) is
; always hidden: switching rendering off mid-frame (the upload IRQ) can copy row 0 over a row
; around 23-30 the next frame, and a copy of hidden sprites only hides two sprites for a frame.
SPR_OBJ    = 8             ; the karts and slicks, nearest first (the wheel is the dashboard's)
UP_A       = 6             ; the view's rows the upload IRQ sends (the rest go at NMI)
DASH_MASK  = %00001010     ; the dashboard: background only (stale sprite fetches can't show)
OBJ_END    = 224
SPR_ICONS  = OBJ_END       ; the HUD: the leaderboard's faces (4), the minimap dots
SPR_PLAYER = SPR_ICONS + 16
SPR_OPDOT  = SPR_PLAYER + 4
.assert SPR_OPDOT + NUM_OP * 4 <= 256, error, "OAM is full"
PLAYER     = NUM_OP        ; the player's index in the per-kart race arrays
CONTACT    = $60           ; karts this close (1/256 cell, each axis) bump
COUNT_GO   = 240           ; ticks of countdown
LB_HOLD    = 12            ; drawn frames a new leaderboard order has to hold to be shown
RB_GAP     = 6             ; opponents more than this many sectors ahead of you ease off, as
RB_SLOW    = 3             ;   far behind push on (1/256 cell a tick)
RB_PUSH    = 2
OP_SPIN    = 90            ; an opponent on an oil slick: ticks spinning at a crawl
NUM_OBJ    = NUM_OP + NOIL ; things on the road to draw: the karts, then the oil slicks
OIL_R      = $50           ; on a slick within this (1/256 cell, each axis) of its middle
SPIN_LEN   = 128           ; just over two seconds without control
SPIN_RATE  = 2048 / SPIN_LEN  ; two whole turns
SLIDE_MIN  = 6             ; oil drag stops here (slower entries keep their speed)
REV_MAX    = 9             ; top speed in reverse

.segment "HEADER"
    .byte "NES", $1A, 2, 8, $40, $00, 0, 0, 0, 0, 0, 0, 0, 0   ; mapper 4, 32 KB PRG, 64 KB CHR ROM

.include "tables.inc"         ; tables (TABLES, RODATA) and constants
.include "notes.inc"          ; note names and periods (tools/notes.py)

.segment "ZEROPAGE"
mus_ptr:     .res 4        ; the music's place: +0 the lead, +2 the bass
split_bk:    .res 4        ; split_bank and split_latch, the track's (low walls: row 8's bank from
split_lt:    .res 4        ;   line 103, and the switch to row 9's at 127)
; multiply pointer sets: +0 sq1_lo+a, +2 sq2_lo+(255-a), +4 sq1_hi+a, +6 sq2_hi+(255-a)
p_fx:   .res 8             ; a = frac(x)
p_nfx:  .res 8             ; a = 1 - frac(x)
p_fy:   .res 8
p_nfy:  .res 8
p_c:    .res 8             ; a = anything else (column cosine, speed, projection)
px_lo:  .res 1             ; player, 8.8 cells
px_hi:  .res 1
py_lo:  .res 1
py_hi:  .res 1
pa_lo:  .res 1             ; heading, 10 bits
pa_hi:  .res 1
q:      .res 1             ; ray angle within its quadrant
ray:    .res 1
side:   .res 1
mi0:    .res 1             ; the player's map index (low byte; the page is mp0_hi)
mp0_hi: .res 1
mp:     .res 2             ; the map, for the rays (the page moves as a ray steps in y)
cp:     .res 2             ; a cell's map or sector byte (cell_index)
ci_t:   .res 1
level:  .res 1             ; 0 Sunday Loop, 1 Moonlight Mile, 2 Zigzag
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
; kart projection
rx:     .res 2
ry:     .res 2
dep:    .res 2
lat:    .res 2
sm_r:   .res 2
sm_o:   .res 2
sm_neg: .res 1
cneg:   .res 1
sneg:   .res 1
kh:     .res 1             ; kart: wall half-height at its depth
kn:     .res 1             ; kart: size in 8-px columns
kx0:    .res 2             ; kart: left edge on screen (signed)
ky0:    .res 1
num:    .res 3
; game state
qx_l:        .res 1        ; solid_at: the point
qx_h:        .res 1
qy_l:        .res 1
qy_h:        .res 1
du:          .res 1        ; diag: where the ray enters the cell (fractions), its value, ...
dv:          .res 1
dcell:       .res 1
dmi:         .res 1        ;   the map index to go on from
exl:         .res 1        ;   where it would leave
exh:         .res 1
dface:       .res 1        ;   0 entered across an x line, 1 a y line
dquad:       .res 1        ;   the ray's quadrant
dpar:        .res 1        ;   the cell's colour bit
dneg:        .res 1        ;   $FF: the entry is below the diagonal (u + v < 1)
menu:        .res 1        ; 0 race, 1 drivers, 2 tracks, 3 title
sel:         .res 1        ; driver select: the highlighted card
driver:      .res 1        ; the driver chosen
mt_dirty:    .res 1        ; NMI: write mtext (the highlighted driver's name and tagline)
tsel:        .res 1        ; track select: the highlighted card
menu_bk0:    .res 1        ; load_menu: the screen's R0 bank
cur_l:       .res 1        ; place_cursor: the card's left, width, top, height
cur_w:       .res 1
cur_t:       .res 1
cur_h:       .res 1
speed:       .res 1        ; the player's, 1/256 cell per tick (signed: negative reversing)
steer:       .res 1        ; 0 straight, 1 left, 2 right: the wheel's pose
hit_wall:    .res 1        ; set by try_x/try_y when blocked
rng:         .res 1        ; random numbers (rand); never 0
lb_hold:     .res 1        ; drawn frames the leaderboard has differed from what's shown
twinkle_t:   .res 1        ; ticks to the night sky's next twinkle
mus_timer:   .res 4        ; frames left of each part's note
song_id:     .res 1        ; race songs 0-2, menu songs 3-5
mus_loop:    .res 4
lead_duty:   .res 1
beat:        .res 1
beat_timer:  .res 1
vol_lead:    .res 1        ; the lead's volume as it decays
sky_rep:     .res 1        ; the sky's scroll: which time round its strip (0-2)
moon_shown:  .res 1        ; the moon's tiles are in the nametable
spin_t:      .res 1        ; spinning out: ticks left (0: driving)
slide_hd:    .res 1        ; the way the kart slides while it spins (heading >> 2)
on_oil:      .res 1        ; on a slick last tick (it takes leaving one to be caught again)
bump_t:      .res 1        ; ticks until the next bump can sound
panel:       .res 1        ; offset into panel_tiles, zero during normal driving
panel_shown: .res 1        ; last panel sent to the PPU
bass_gate:   .res 1        ; triangle and pulse settings to restore on resume
pulse_gate:  .res 1
race_state:  .res 1        ; 0 countdown, 1 racing, 2 finished
count_t:     .res 1        ; countdown ticks
lap_d:       .res 1        ; HUD digits (NMI writes them)
pos_d:       .res 1
eng_last:    .res 1        ; the engine's last period high byte ($4007 restarts the wave)
msg_timer:   .res 1
src:         .res 2
sfx_ptr:     .res 2        ; NMI's pulse-1 sequence (hi byte 0: none)
sfx_wait:    .res 1
irq_phase:   .res 1        ; 0-3 race splits, 4 upload, 5+ title strips
sp_ctrl:     .res 4        ; per split: PPUCTRL and the scroll's x for what's below it (NMI
sp_x:        .res 4        ;   sets the sky's, split 0)
nmi_t:       .res 1
buttons:     .res 1
oam_busy:    .res 1        ; place_sprites is writing OAM: NMI skips the DMA
nmi_btn:     .res 1        ; buttons at the last NMI
pressed:     .res 1        ; buttons newly pressed at an NMI, until the main loop takes them
oam_i:       .res 1        ; next OAM byte
up_b:        .res 1        ; the upload IRQ sent this frame's top rows: NMI sends the rest
kbase:       .res 1        ; draw_obj: added to the list's tile numbers (an opponent's slot)
hd:          .res 1        ; karts: heading >> 2 this frame
cx:          .res 2        ; project: screen x of the centre
krow:        .res 1        ; draw_obj: rows (8x16), list index, attributes, rows left
ktile:       .res 1
kattr:       .res 1
kvis:        .res 1
kcol:        .res 1        ; draw_obj: this column's place in the tile list, and the step
kstep:       .res 1
ei:          .res 1        ; a kart
ob_cur:      .res 1
ob_n:        .res 1        ; karts projected this frame
flick:       .res 1        ; last frame had more than 8 sprites on a line
flick_n:     .res 1        ; drawn frames, for taking turns
flick_r:     .res 1        ; this frame's first kart in the order
nmi_count:   .res 1
last_count:  .res 1
steps:       .res 1
ready:       .res 1        ; 1: buf holds a finished frame for the IRQ to upload

.segment "OAM"
oam: .res 256

.segment "BSS"
lv:      .res LV_SIZE      ; the level's data, copied in from ROM (names: tools/gfx.py)
buf:     .res NROWS * 32   ; the view's rows 6-15 (0-5 are sky), 32 tiles each
rcode:   .res RAYS         ; per ray: height*2 + colour, or a post code
rh:      .res RAYS         ; per ray: wall half-height (hides karts behind walls)
pal_buf: .res 32           ; written to the PPU every NMI
msg_buf: .res MSG_LEN      ; written to the PPU every NMI
mtext:   .res MT_LEN * 2   ; driver select: two lines of text for NMI
op_drv:  .res NUM_OP       ; each opponent's driver (the ones not picked, in roster order)
lb_order: .res NUM_OP + 1  ; the leaderboard shown: racers (PLAYER or an opponent) from first
lb_new:  .res NUM_OP + 1   ; and as it is this frame
kbank:   .res NUM_OP       ; each opponent slot's kart chunk this frame (R2-R4, set by NMI)
; opponents: position (8.8), the corner they're heading for, their direction of travel
k_xl:    .res NUM_OP
k_xh:    .res NUM_OP
k_yl:    .res NUM_OP
k_yh:    .res NUM_OP
k_wp:    .res NUM_OP
k_dir:   .res NUM_OP       ; heading, 256 to a circle
k_mood:  .res NUM_OP       ; a pace change (signed) for a while, and ticks until the next
k_moodt: .res NUM_OP
k_spin:  .res NUM_OP       ; spinning on oil: ticks left
k_onoil: .res NUM_OP       ; on a slick last tick
; everyone (the player last, at PLAYER): sector and lap (1 behind the start line)
k_sec:   .res NUM_OP + 1
k_lap:   .res NUM_OP + 1
; karts projected this frame
ob_id:   .res NUM_OBJ
ob_dl:   .res NUM_OBJ
ob_dh:   .res NUM_OBJ
ob_kh:   .res NUM_OBJ
ob_cxl:  .res NUM_OBJ
ob_cxh:  .res NUM_OBJ
order:   .res NUM_OBJ
NBANDS = 65                ; 4-line bands (a sprite at y = 239 reaches band 64)
bands:   .res NBANDS
.assert LV_SIZE <= 256, error, "load_level copies up to 256 bytes"
.assert <map0 = 0, error, "a level's map must start a page"
.assert <sec0 = 0, error, "a level's sectors must start a page"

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

    lda #0                 ; MMC3: vertical mirroring, no IRQ, sprite banks, view banks
    sta MMC3_MIRROR
    sta MMC3_IRQ_OFF
    ldx #2                 ; R2-R4: kart chunks (each frame's are set by NMI); R5: the HUD's
:   stx MMC3_SEL
    lda #KART_BK0
    sta MMC3_DATA
    sta kbank-2,x
    inx
    cpx #5
    bne :-
    jsr set_view_banks

    lda #$08               ; sound first: the menus make some
    sta $4001
    sta $4005
    lda #$30
    sta $4000
    sta $4004
    lda #APU_ON
    sta $4015
    jsr title_screen
    jsr select_screen
pick_track:
    jsr track_screen       ; (all three leave the screen off)
start_grid:
    jsr set_view_banks
    ldx #0                 ; no menu sprites in the race
    lda #$FF
:   sta oam,x
    inx
    bne :-
    stx menu
    stx panel
    stx panel_shown
    stx pressed
    stx flick
    stx flick_n
    stx flick_r
    stx sky_rep
    stx msg_timer
    stx twinkle_t
    dex
    stx eng_last

    lda #$24               ; nametable 1: zeros, but for the sky's right half (the sky scrolls
    sta PPUADDR            ;   across both). For a few dots the IRQ's palette pointer makes
    lda #$00               ;   the PPU fetch from row 24 of it: zero.
    sta PPUADDR
    ldx #0
    ldy #4
:   sta PPUDATA
    inx
    bne :-
    dey
    bne :-
    lda #$27               ; the sky rows' attributes (the sky itself is the track's:
                           ;   load_level)
    sta PPUADDR
    lda #$D0
    sta PPUADDR
    ldx #0
:   lda attr1,x
    sta PPUDATA
    inx
    cpx #16
    bne :-
    ldx #3                 ; below the sky: 8x16 sprites, no scroll
:   lda #CTRL16
    sta sp_ctrl,x
    lda #0
    sta sp_x,x
    dex
    bne :-

    lda #$20               ; nametable 0 + attributes
    sta PPUADDR
    lda #$00
    sta PPUADDR
    lda #<nt_data
    sta src
    lda #>nt_data
    sta src+1
    jsr unpack_screen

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

    jsr load_level         ; the track's data, minimap and colours
    ldx #31
:   lda palette,x
    sta pal_buf,x
    dex
    bpl :-
    ldx #15
:   lda lv_bg,x
    sta pal_buf,x
    dex
    bpl :-
    ldx #0                 ; the opponents: the drivers not picked, in roster order
    ldy #0
:   cpy driver
    beq :+
    tya
    sta op_drv,x
    inx
:   iny
    cpy #NUM_DRIVERS
    bne :--
    ldy driver             ; everyone's colour: yours in sprite palette 0 (your face on the
    lda drv_colour,y       ;   leaderboard) and background palette 0 (the dashboard, the
    sta pal_buf+16+2       ;   minimap's infield), the opponents' karts in 1-3
    sta pal_buf+3
    .repeat ::NUM_OP, K
        ldy op_drv+K
        lda drv_colour,y
        sta pal_buf+16+4*(K+1)+2
    .endrepeat

    lda #T_PLAYER          ; minimap dots: the player white, the others in their colours
    sta oam+SPR_PLAYER+1
    lda #0
    sta oam+SPR_PLAYER+2
    ldx #0
:   txa
    asl a
    asl a
    tay
    lda #T_OPDOT
    sta oam+SPR_OPDOT+1,y
    txa
    clc
    adc #1
    sta oam+SPR_OPDOT+2,y
    inx
    cpx #NUM_OP
    bne :-

    jsr race_init

    lda #$08               ; pulses: sweep off (negate set, so low notes aren't muted)
    sta $4001
    sta $4005
    lda #$30
    sta $4000
    sta $4004
    lda #APU_ON
    sta $4015
    lda nmi_count
    sta last_count
    cli                    ; the MMC3 IRQ is the mid-frame timer
    bit PPUSTATUS          ; NMI on at the start of a vblank: switched on late in one, the
:   bit PPUSTATUS          ;   first NMI fires at once and its PPU writes run into the frame
    bpl :-                 ;   (they once put stray bytes in the HUD). Reading the flag clears
    lda #CTRL              ;   it, so the first NMI is the next vblank's.
    sta PPUCTRL            ; it turns rendering on

main_loop:
    lda pressed
    beq drive_frame
    ldx #0
    stx pressed
    ldx panel
    bne options
    and #BTN_START
    beq drive_frame
    lda #PAUSE_PANEL       ; NMI keeps displaying the last frame and polling the pad
    sta panel
    jsr silence
paused:
    jsr wait_nmi
    lda pressed
    beq paused
    ldx #0
    stx pressed
options:
    tax
    and #BTN_START
    beq choose
    lda panel
    cmp #FINISH_PANEL
    beq retry
    lda bass_gate
    sta $4008
    lda pulse_gate
    sta $4000
    lda nmi_count          ; ignore every tick spent paused, including counter wraps
    sta last_count
    lda #0
    sta panel
    jmp drive_frame
choose:
    txa
    and #BTN_SELECT
    bne advance
    txa
    and #BTN_B
    bne tracks
    lda panel
    cmp #PAUSE_PANEL
    beq paused
drive_frame:
    jsr move_karts
    jsr race_update
    jsr cast_rays
:   lda ready              ; the IRQ still has the last frame to send
    bne :-
    jsr build_view
    jsr place_sprites
    lda #1
    sta ready
    jmp main_loop

; All transitions leave the main loop at the same stack depth. Rebuild both
; nametables, the minimap, and the split schedule even when retrying.
tracks:
    jsr leave_race
    jmp pick_track
advance:
    jsr leave_race
    inc level
    lda level
    cmp #NUM_LEVELS
    bcc :+
    lda #0
    sta level
:   jmp start_grid
retry:
    jsr leave_race
    jmp start_grid
.endproc

.proc leave_race
:   lda ready              ; let the two-part view upload complete before blanking
    bne :-
    jsr screen_off
    lda #0
    sta sfx_ptr+1
    sta panel
    jmp silence
.endproc

.proc silence
    lda #$30
    sta $4000
    sta $4004
    sta $400C
    lda #$80
    sta $4008
    rts
.endproc

; ---------------------------------------------------------------------------
; Title and driver select. Static screens with their own banks; the race's NMI work, splits
; and upload all wait until the race. Title uses its own CHR splits.

; Expand a static nametable to PPUDATA with rendering off. 1..127 literals,
; $81..$FF repeat the next byte 1..127 times. Y walks across page boundaries.
.proc unpack_screen
    ldy #0
block:
    jsr read
    tax
    beq done
    bmi run
literal:
    jsr read
    sta PPUDATA
    dex
    bne literal
    beq block
run:
    and #$7F
    tax
    jsr read
:   sta PPUDATA
    dex
    bne :-
    beq block
read:
    lda (src),y
    iny
    bne done
    inc src+1
done:
    rts
.endproc

; Load a menu screen (rendering off): src = its nametable and attributes (1024 bytes), A/X =
; its palette. Menu banks for the background, no sprites.
.proc load_menu
    sta ptr_l
    stx ptr_l+1
    ldy #31
:   lda (ptr_l),y
    sta pal_buf,y
    dey
    bpl :-
    lda #0
    sta MMC3_SEL
    lda menu_bk0
    sta MMC3_DATA
    lda #1
    sta MMC3_SEL
    lda #BK_M1
    sta MMC3_DATA
    bit PPUSTATUS
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    jsr unpack_screen
    ldy #0
    lda #$FF
:   sta oam,y
    iny
    bne :-
    rts
.endproc

; NMI on at the start of a vblank (see reset), for a menu: it turns rendering on
.proc screen_on
    lda #1
    sta menu
    bit PPUSTATUS
:   bit PPUSTATUS
    bpl :-
    lda #CTRL16
    sta PPUCTRL
    rts
.endproc

; Just after an NMI (so in vblank): NMI and rendering off
.proc screen_off
    jsr wait_nmi
    sei
    lda #0
    sta MMC3_IRQ_OFF
    sta PPUCTRL
    sta PPUMASK
    rts
.endproc

.proc wait_nmi
    lda nmi_count
:   cmp nmi_count
    beq :-
    rts
.endproc

; The title uses both background banks, with no sprites.
.proc title_screen
    lda #TITLE_SONG
    jsr music_start
    lda #<title_nt
    sta src
    lda #>title_nt
    sta src+1
    lda #BK_M0
    sta menu_bk0
    lda #<title_pal
    ldx #>title_pal
    jsr load_menu
    jsr screen_on
    lda #3
    sta menu
    cli
    lda #0
    sta pressed
loop:
    jsr wait_nmi
    lda nmi_count          ; flash the gold paint and START chevrons
    and #$1F
    cmp #5
    lda #$27
    bcs :+
    lda #$37
:   sta pal_buf+2
    lda pressed
    and #BTN_START | BTN_A
    beq loop
    lda #0
    sta pressed
    lda #<sfx_go
    ldx #>sfx_go
    jsr play_sfx
    jmp screen_off
.endproc

; Driver select: Left/Right move the cursor along the four cards, A or START picks: Dusty, Jeff,
; Kip or Bonnie. (A card whose driver isn't ready, drv_ready 0, just says so.)
.proc select_screen
    lda #DRIVER_SONG
    jsr music_start
    lda #<select_nt
    sta src
    lda #>select_nt
    sta src+1
    lda #BK_M0
    sta menu_bk0
    lda #<select_pal
    ldx #>select_pal
    jsr load_menu
    lda driver
    sta sel
    jsr show_driver
    jsr screen_on
    lda #0
    sta pressed
loop:
    jsr wait_nmi
    ldx sel                ; the cursor round the highlighted card
    lda card_x,x
    sta cur_l
    lda #48
    sta cur_w
    sta cur_h
    lda #CARD_Y
    sta cur_t
    jsr place_cursor
    lda pressed
    ldx #0
    stx pressed
    sta t0
    and #BTN_LEFT
    beq :+
    dec sel
    jmp moved
:   lda t0
    and #BTN_RIGHT
    beq :+
    inc sel
    jmp moved
:   lda t0
    and #BTN_A | BTN_START
    beq loop
    ldx sel
    lda drv_ready,x
    beq locked
    stx driver
    lda #<sfx_go
    ldx #>sfx_go
    jsr play_sfx
    jmp screen_off
locked:
    ldx #MT_LEN - 1        ; the tagline line: not yet
:   lda locked_text,x
    sta mtext + MT_LEN,x
    dex
    bpl :-
    lda #1
    sta mt_dirty
    lda #<sfx_wrong
    ldx #>sfx_wrong
    jsr play_sfx
    jmp loop
moved:
    lda sel
    and #NUM_DRIVERS - 1
    sta sel
    jsr show_driver
    lda #<sfx_beep
    ldx #>sfx_beep
    jsr play_sfx
    jmp loop
.endproc

; Track select: Left/Right between the tracks, A or START races there (level = the choice)
.proc track_screen
    lda #TRACK_SONG
    jsr music_start
    lda #<track_nt
    sta src
    lda #>track_nt
    sta src+1
    lda #BK_M2
    sta menu_bk0
    lda #<track_pal
    ldx #>track_pal
    jsr load_menu
    lda level
    sta tsel
    jsr show_track
    jsr screen_on
    lda #2                 ; (menu 2: this screen, for the tests)
    sta menu
    lda #0
    sta pressed
loop:
    jsr wait_nmi
    ldx tsel               ; the cursor round the highlighted card
    lda tcard_x,x
    sta cur_l
    lda tcard_w,x
    sta cur_w
    lda #TCARD_Y
    sta cur_t
    lda #TCARD_H
    sta cur_h
    jsr place_cursor
    lda pressed
    ldx #0
    stx pressed
    sta t0
    and #BTN_LEFT | BTN_RIGHT
    beq :+
    and #BTN_LEFT          ; round the cards, either way
    beq right
    dec tsel
    bpl moved
    lda #NUM_LEVELS - 1
    sta tsel
    bpl moved
right:
    inc tsel
    lda tsel
    cmp #NUM_LEVELS
    bcc moved
    lda #0
    sta tsel
moved:
    jsr show_track
    lda #<sfx_beep
    ldx #>sfx_beep
    jsr play_sfx
    jmp loop
:   lda t0
    and #BTN_B
    beq :+
    jsr screen_off
    jsr select_screen
    jmp track_screen
:   lda t0
    and #BTN_A | BTN_START
    beq loop
    lda tsel
    sta level
    lda #<sfx_go
    ldx #>sfx_go
    jsr play_sfx
    jmp screen_off
.endproc

.proc show_track
    ldx tsel
    lda trk_text_lo,x
    sta ptr_l
    lda trk_text_hi,x
    sta ptr_l+1
    ldy #MT_LEN * 2 - 1
:   lda (ptr_l),y
    sta mtext,y
    dey
    bpl :-
    lda #1
    sta mt_dirty
    rts
.endproc

; The highlighted driver's name and tagline into mtext, for NMI
.proc show_driver
    ldx sel
    lda drv_text_lo,x
    sta ptr_l
    lda drv_text_hi,x
    sta ptr_l+1
    ldy #MT_LEN * 2 - 1
:   lda (ptr_l),y
    sta mtext,y
    dey
    bpl :-
    lda #1
    sta mt_dirty
    rts
.endproc

; The cursor: four corner brackets round a card (cur_l, cur_w, cur_t, cur_h; one tile,
; flipped), blinking
.proc place_cursor
    lda cur_l
    sec
    sbc #3
    sta oam+8+3            ; top left
    sta oam+16+3           ; bottom left
    clc
    adc cur_w
    sec
    sbc #2
    sta oam+12+3           ; top right
    sta oam+20+3           ; bottom right
    lda nmi_count          ; blink: hidden 8 frames in 32
    and #$18
    bne :+
    lda #$FF
    tay
    bne :++
:   lda cur_t              ; (the bottom ones: their 8x16 tile flipped, the bracket at rows 10-15)
    clc
    adc cur_h
    sec
    sbc #14
    tay
    lda cur_t
    sec
    sbc #4
:   sta oam+8
    sta oam+12
    sty oam+16
    sty oam+20
    lda #T_CORNER
    sta oam+8+1
    sta oam+12+1
    sta oam+16+1
    sta oam+20+1
    lda #$00
    sta oam+8+2
    lda #$40
    sta oam+12+2
    lda #$80
    sta oam+16+2
    lda #$C0
    sta oam+20+2
    rts
.endproc

; Everyone to the start grid, and the countdown.
.proc race_init
    lda lv_startx
    sta px_lo
    lda lv_startx+1
    sta px_hi
    lda lv_starty
    sta py_lo
    lda lv_starty+1
    sta py_hi
    lda lv_starta
    sta pa_lo
    lda lv_starta+1
    sta pa_hi
    lda nmi_count          ; random numbers seeded from how long the menus took
    ora #1
    sta rng
    lda #LB_HOLD           ; the first order shows at once
    sta lb_hold
    lda #0
    sta speed
    sta steer
    sta spin_t
    sta on_oil
    sta race_state
    sta count_t
    sta bump_t
    lda level
    jsr music_start
    ldx #NUM_OP - 1
:   lda op_xl,x
    sta k_xl,x
    lda op_xh,x
    sta k_xh,x
    lda op_yl,x
    sta k_yl,x
    lda op_yh,x
    sta k_yh,x
    lda #0
    sta k_wp,x
    sta k_mood,x
    sta k_spin,x
    sta k_onoil,x
    txa                    ; first moods soon, at different times
    asl a
    asl a
    asl a
    adc #20
    sta k_moodt,x
    lda #192               ; facing north, like the player
    sta k_dir,x
    dex
    bpl :-
    ldx #PLAYER            ; everyone behind the line: lap 1 (the line makes it 2), and
:   lda #1                 ;   the sector they're in
    sta k_lap,x
    jsr sector_of
    sta k_sec,x
    dex
    bpl :-
    lda #DIGIT0 + 1
    sta lap_d
    lda #DIGIT0 + NUM_OP + 1
    sta pos_d
    lda #<msg_ready
    ldx #>msg_ready
    jmp set_message        ; (no timer: it stays until the count)
.endproc

; X = kart (PLAYER for the player) -> A = its map index. Keeps X.
.proc kart_cell
    cpx #PLAYER
    beq player
    ldy k_xh,x
    lda k_yh,x
    jmp cell_index
player:
    ldy px_hi
    lda py_hi
    jmp cell_index
.endproc

; A = row (0-15), Y = column (0-31) -> its index in a level's map or sectors (MW = 32 a row):
; Y = the low byte, A = the high byte (0 or 1). Keeps X.
.proc cell_index
    sty ci_t
    pha
    asl a
    asl a
    asl a
    asl a
    asl a
    ora ci_t
    tay
    pla
    lsr a
    lsr a
    lsr a
    rts
.endproc

; X = kart -> A = the sector it's in ($FF: a barrier cell). Keeps X.
.proc sector_of
    jsr kart_cell
    clc
    adc lv_sec_hi
    sta cp+1
    lda #0
    sta cp
    lda (cp),y
    rts
.endproc

; The level's block into lv (tools/gfx.py's layout), and its minimap into the nametable
; (rendering off)
.proc load_level
    ldx level
    lda lv_lo,x
    sta src
    lda lv_hi,x
    sta src+1
    ldy #0
:   lda (src),y
    sta lv,y
    iny
    cpy #LV_SIZE
    bne :-
    lda lv_sky_lo,x        ; its sky (clouds, or stars): rows 8-12 of both nametables
    sta src
    lda lv_sky_hi,x
    sta src+1
    bit PPUSTATUS
    lda #>SKY_ADDR0
    sta PPUADDR
    lda #<SKY_ADDR0
    sta PPUADDR
    ldy #0
:   lda (src),y
    sta PPUDATA
    iny
    cpy #160
    bne :-
    lda #>SKY_ADDR1
    sta PPUADDR
    lda #<SKY_ADDR1
    sta PPUADDR
:   lda (src),y
    sta PPUDATA
    iny
    cpy #320 & 255
    bne :-
    lda #1                 ; (with its moon)
    sta moon_shown
    ldx #3                 ; the splits' banks and lines, the track's
:   lda split_bank,x
    sta split_bk,x
    lda split_latch,x
    sta split_lt,x
    dex
    bpl :-
    lda lv_codeoff         ; low walls: R1 from line 103 is row 8's bank (rows 6-7 are sky:
    beq :+                 ;   its tile 128 is blank), and row 9's comes in at line 127
    lda #BK_B8L
    sta split_bk+1
    lda #LOW_LATCH
    sta split_lt+1
    sta split_lt+2
:
    ldx level
    lda lv_mm_lo,x
    sta src
    lda lv_mm_hi,x
    sta src+1
    ldy #0
    .repeat ::MM_TH, R
        lda #>(MM_ADDR + R * 32)
        sta PPUADDR
        lda #<(MM_ADDR + R * 32)
        sta PPUADDR
:       lda (src),y
        sta PPUDATA
        iny
        cpy #(R + 1) * ::MM_TW
        bne :-
    .endrepeat
    rts
.endproc

; ---------------------------------------------------------------------------
; Once per drawn frame, run every 60 Hz tick that passed (up to 4).

.proc move_karts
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
    jsr drive
    jsr op_tick
    jsr contact
    jsr oil_check
    dec steps
    bne step
    rts
.endproc

; Timers, the countdown and the engine note.
.proc tick
    lda lv_stars           ; the night sky's dim stars twinkle: their colour (background
    beq :+                 ;   palette 3's last) flips between two greys now and then
    dec twinkle_t
    bne :+
    lda #23
    sta twinkle_t
    lda pal_buf+15
    eor #$10 ^ $00
    sta pal_buf+15
:   lda bump_t
    beq :+
    dec bump_t
:   lda msg_timer
    beq msg_done
    dec msg_timer
    bne msg_done
    lda #<msg_blank
    ldx #>msg_blank
    jsr set_message
msg_done:
    lda race_state         ; 3, 2, 1, GO! a second apart
    bne count_done
    inc count_t
    lda count_t
    ldx #2
:   cmp count_at,x
    beq beep
    dex
    bpl :-
    cmp #COUNT_GO
    bne count_done
    lda #1
    sta race_state
    lda #<msg_go
    ldx #>msg_go
    jsr show_message
    lda #<sfx_go
    ldx #>sfx_go
    jsr play_sfx
    jmp count_done
beep:
    lda count_lo,x
    pha
    lda count_hi,x
    tax
    pla
    jsr set_message
    lda #<sfx_beep
    ldx #>sfx_beep
    jsr play_sfx
count_done:
    lda speed              ; the engine: pitch and volume with the speed's size
    bpl :+
    eor #$FF
    clc
    adc #1
:   tax
    lda eng_lo,x
    sta $4006
    lda eng_hi,x
    cmp eng_last
    beq :+
    sta eng_last
    sta $4007
:   txa
    lsr a
    lsr a
    lsr a
    clc
    adc #$33               ; duty 12.5%, constant volume 3..6
    sta $4004
    rts
.endproc

; The player's kart: steer, gas (A or Up), brake (B or Down: once stopped, it reverses), coast;
; move, scraping speed off on the barriers. No controls in the countdown; once finished, it coasts.
.proc drive
    lda race_state
    bne :+
    rts
:   lda spin_t             ; spinning out (an oil slick): no control
    beq control
    dec spin_t
    lda pa_lo
    clc
    adc #SPIN_RATE
    sta pa_lo
    lda pa_hi
    adc #0
    and #3
    sta pa_hi
    lda spin_t             ; the wheel flails
    lsr a
    lsr a
    and #1
    clc
    adc #1
    sta steer
    lda spin_t             ; ease off every fourth physics tick, even on batched frames
    and #3
    bne spin_move
    lda speed
    bmi spin_up
    cmp #SLIDE_MIN + 1
    bcc spin_move
    dec speed
    jmp spin_move
spin_up:
    cmp #256 - SLIDE_MIN
    bcs spin_move
    inc speed
spin_move:
    jmp move
control:
    lda #0
    sta steer
    lda buttons
    and #BTN_LEFT
    beq :+
    lda #1
    sta steer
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
    lda #2
    sta steer
    lda pa_lo
    clc
    adc #TURN
    sta pa_lo
    lda pa_hi
    adc #0
    and #3
    sta pa_hi
:   lda race_state
    cmp #1
    bne coast
    lda buttons
    and #BTN_B | BTN_DOWN
    bne brake
    lda buttons
    and #BTN_A | BTN_UP
    beq coast
    lda speed              ; gas while reversing: brakes first
    bpl :+
    clc
    adc #2
    sta speed
    jmp move
:   lda nmi_count          ; gas: +1 every other tick, flat out in a second
    and #1
    bne move
    lda speed
    cmp #MAX_SPEED
    bcs move
    inc speed
    bne move
brake:
    lda speed              ; going forward: brake (-2 a tick, to a stop)
    beq reverse
    bmi reverse
    sec
    sbc #2
    bpl :+
    lda #0
:   sta speed
    jmp move
reverse:
    lda nmi_count          ; stopped or reversing: back up, -1 every other tick
    and #1
    bne move
    lda speed
    cmp #256 - REV_MAX
    beq move
    dec speed
    jmp move
coast:
    lda nmi_count          ; toward 0 by 1 every 4 ticks
    and #3
    bne move
    lda speed
    beq move
    bmi :+
    dec speed
    jmp move
:   inc speed
move:
    lda speed
    bne :+
    rts
:   lda spin_t             ; which way: the heading, or while spinning the way it was going
    beq own                ;   (reversing: backward, by the speed's size)
    lda slide_hd
    jmp got_hd
own:
    jsr heading
got_hd:
    sta t3
    lda speed
    bpl :+
    eor #$FF
    clc
    adc #1
    pha
    lda t3
    eor #$80
    sta t3
    pla
:   SETP p_c
    ldx t3
    ldy cmag,x             ; dx = |speed| * cos (high byte)
    MULHI p_c
    sta mdx
    lda t3
    clc
    adc #64                ; cos < 0 for headings 65..191
    bpl :+
    lda #0
    sec
    sbc mdx
    sta mdx
:   ldx t3
    ldy smag,x
    MULHI p_c
    sta mdy
    lda t3                 ; sin < 0 for headings 129..255
    bpl :+
    lda #0
    sec
    sbc mdy
    sta mdy
:   lda #0
    sta hit_wall
    jsr try_x
    jsr try_y
    lda hit_wall
    beq done
    lda speed              ; scraping: lose an eighth, and 1 (reversing: just stop)
    bpl :+
    lda #0
    sta speed
    beq done
:   lsr a
    lsr a
    lsr a
    sta t0
    lda speed
    sec
    sbc t0
    sec
    sbc #1
    bcs :+
    lda #0
:   sta speed
    cmp #8
    bcc done
    lda bump_t
    bne done
    lda #12
    sta bump_t
    lda #$09               ; noise: a short scrape
    sta $400C
    lda #$0E
    sta $400E
    lda #$18
    sta $400F
done:
    rts
.endproc

; Running into an opponent halves the player's speed (they don't block: karts pass through).
.proc contact
    lda bump_t
    bne done
    ldx #NUM_OP - 1
loop:
    lda k_xl,x
    sec
    sbc px_lo
    sta t0
    lda k_xh,x
    sbc px_hi
    jsr close
    bcc next
    lda k_yl,x
    sec
    sbc py_lo
    sta t0
    lda k_yh,x
    sbc py_hi
    jsr close
    bcc next
    lda speed              ; half the speed (signed)
    cmp #$80
    ror a
    sta speed
    lda #20
    sta bump_t
    lda #$0A               ; noise: a thump
    sta $400C
    lda #$0C
    sta $400E
    lda #$18
    sta $400F
    rts
next:
    dex
    bpl loop
done:
    rts
.endproc

; Onto an oil slick (moving, and not on one last tick): a spin-out. The kart turns twice
; around while sliding along its entry heading. Control returns facing the way it was.
.proc oil_check
    lda race_state
    beq done
    ldy #0                 ; on a slick?
    ldx #NOIL - 1
loop:
    lda oil_xl,x
    sec
    sbc px_lo
    sta t0
    lda oil_xh,x
    sbc px_hi
    jsr near_oil
    bcc next
    lda oil_yl,x
    sec
    sbc py_lo
    sta t0
    lda oil_yh,x
    sbc py_hi
    jsr near_oil
    bcc next
    iny
next:
    dex
    bpl loop
    ldx on_oil
    tya
    sta on_oil
    beq done               ; not on one
    cpx #0
    bne done               ; still on the same one
    lda spin_t
    bne done
    lda speed
    beq done
    lda #SPIN_LEN
    sta spin_t
    jsr heading
    sta slide_hd
    lda #$0E               ; noise: a long hiss
    sta $400C
    lda #$04
    sta $400E
    lda #$F8
    sta $400F
    lda #<msg_spin
    ldx #>msg_spin
    jsr set_message
    lda #SPIN_LEN
    sta msg_timer
    lda #<sfx_spin
    ldx #>sfx_spin
    jmp play_sfx
done:
    rts
.endproc

; A:t0 = signed 8.8 difference -> carry set if it's within OIL_R either way
.proc near_oil
    cmp #0
    beq pos
    cmp #$FF
    bne no
    lda t0
    cmp #256 - OIL_R + 1
    rts
pos:
    lda t0
    cmp #OIL_R
    bcs no
    sec
    rts
no:
    clc
    rts
.endproc

; A:t0 = signed 8.8 difference -> carry set if it's within CONTACT either way
.proc close
    cmp #0
    beq pos
    cmp #$FF
    bne no
    lda t0
    cmp #256 - CONTACT + 1
    rts
pos:
    lda t0
    cmp #CONTACT
    bcs no
    sec
    rts
no:
    clc
    rts
.endproc

; Opponents, once per tick (after the countdown): each heads for its next corner (in its lane)
; one axis at a time, at its own speed (3/4 of it on each axis when going diagonally), and
; takes the next corner once it's there.
.proc op_tick
    lda race_state
    bne :+
    rts
:   ldx #NUM_OP - 1
loop:
    stx ei
    ldy k_wp,x             ; dx, dy to the corner it's heading for, its lane added (the corner
    lda op_lane,x          ;   x 256 + the lane, a signed fraction: the high byte is the
    sec                    ;   corner's, less the kart's, plus the lane's sign)
    sbc k_xl,x
    sta mdx
    lda lv_wpx,y
    sbc k_xh,x
    clc
    adc op_lane_hi,x
    sta nx_hi
    lda op_lane,x
    sec
    sbc k_yl,x
    sta mdy
    lda lv_wpy,y
    sbc k_yh,x
    clc
    adc op_lane_hi,x
    sta nx_lo
    jsr op_pace
    lda mdx                ; both far: diagonal, 3/4 speed
    sta t0
    lda nx_hi
    sta t1
    jsr ax_step
    bcs straight
    lda mdy
    sta t0
    lda nx_lo
    sta t1
    jsr ax_step
    bcs straight
    lda t2
    lsr a
    lsr a
    eor #$FF
    sec
    adc t2
    sta t2
straight:
    lda mdx
    sta t0
    lda nx_hi
    sta t1
    jsr ax_step
    sta mdx
    sty t3                 ; x sign: 0 -, 1 none, 2 +
    ror nx_hi              ; C (there on x) into bit 7
    lda mdy
    sta t0
    lda nx_lo
    sta t1
    jsr ax_step
    sta mdy
    ror nx_lo              ; there on y
    tya                    ; direction of travel: dir_tbl[x sign * 3 + y sign]
    clc
    adc t3
    adc t3
    adc t3
    cmp #4                 ; not moving: keep the last
    beq :+
    ldy k_spin,x           ; (spinning: op_pace turns it)
    bne :+
    tay
    lda dir_tbl,y
    sta k_dir,x
:   lda mdx                ; move
    ldy #0
    cmp #$80
    bcc :+
    dey
:   clc
    adc k_xl,x
    sta k_xl,x
    tya
    adc k_xh,x
    sta k_xh,x
    lda mdy
    ldy #0
    cmp #$80
    bcc :+
    dey
:   clc
    adc k_yl,x
    sta k_yl,x
    tya
    adc k_yh,x
    sta k_yh,x
    lda nx_hi              ; there on both: the next corner
    and nx_lo
    bpl next
    inc k_wp,x
    lda k_wp,x
    cmp lv_nwp
    bne next
    lda #0
    sta k_wp,x
next:
    ldx ei
    jsr op_oil
    ldx ei
    dex
    bmi :+
    jmp loop
:   rts
.endproc

; Opponent X's speed this tick -> t2 (keeps X). Its own speed, plus a mood (-3..4, a new one
; every 1.5-2.5 s), less when well ahead of you and more when well behind (so the pack
; stays close and they pass each other), 3/4 of that coming into a corner (both axes within
; about 1.5 cells of the one it's heading for: mdx/nx_hi, mdy/nx_lo hold the distance).
; Spinning on oil: a crawl, turning round.
.proc op_pace
    lda k_spin,x
    beq :+
    dec k_spin,x
    lda k_dir,x
    clc
    adc #12
    sta k_dir,x
    lda #4
    sta t2
    rts
:   dec k_moodt,x
    bne :+
    jsr rand
    and #63
    clc
    adc #90
    sta k_moodt,x
    jsr rand
    and #7
    sec
    sbc #3
    sta k_mood,x
:   lda op_speed,x
    clc
    adc k_mood,x
    sta t2
    lda k_lap,x            ; how far round it is against you, in sectors (signed)
    sec
    sbc k_lap+PLAYER
    beq same
    bmi behind_lap
    cmp #2
    bcs far_ahead
    lda k_sec,x            ; a lap ahead: the lap's sectors + its sector - yours (128 or more:
    clc                    ;   far ahead)
    adc lv_nsec
    sec
    sbc k_sec+PLAYER
    bmi far_ahead
    jmp judge
behind_lap:
    cmp #$FF
    bne far_behind
    lda k_sec+PLAYER       ; a lap behind, by the lap's sectors + yours - its sector
    clc
    adc lv_nsec
    sec
    sbc k_sec,x
    bmi far_behind
    eor #$FF               ; (negative)
    clc
    adc #1
    jmp judge
same:
    lda k_sec,x
    sec
    sbc k_sec+PLAYER
judge:
    bmi neg
    cmp #RB_GAP + 1
    bcc corner
far_ahead:
    lda t2
    sec
    sbc #RB_SLOW
    sta t2
    jmp corner
neg:
    cmp #256 - RB_GAP
    bcs corner
far_behind:
    lda t2
    clc
    adc #RB_PUSH
    sta t2
corner:
    lda nx_hi              ; |dx| and |dy| both under 2 cells: braking for the corner
    clc
    adc #1
    cmp #3
    bcs done
    lda nx_lo
    clc
    adc #1
    cmp #3
    bcs done
    lda t2
    lsr a
    lsr a
    eor #$FF
    sec
    adc t2
    sta t2
done:
    rts
.endproc

; Opponent X onto an oil slick (not on one last tick): it spins (keeps X)
.proc op_oil
    lda #0
    sta t1
    ldy #NOIL - 1
loop:
    lda oil_xl,y
    sec
    sbc k_xl,x
    sta t0
    lda oil_xh,y
    sbc k_xh,x
    jsr near_oil
    bcc next
    lda oil_yl,y
    sec
    sbc k_yl,x
    sta t0
    lda oil_yh,y
    sbc k_yh,x
    jsr near_oil
    bcc next
    inc t1
next:
    dey
    bpl loop
    lda t1
    beq off
    lda k_onoil,x
    bne done
    lda #1
    sta k_onoil,x
    lda k_spin,x
    bne done
    lda #OP_SPIN
    sta k_spin,x
    rts
off:
    lda #0
    sta k_onoil,x
done:
    rts
.endproc

; A = a random byte (an 8-bit LFSR: every value but 0, then round again)
.proc rand
    lda rng
    asl a
    bcc :+
    eor #$1D
:   sta rng
    rts
.endproc

; t1:t0 = signed distance on one axis, t2 = the most to move -> A = the step (signed), Y = its
; sign (0 -, 1 none, 2 +), C set if the distance is within t2 (the step reaches it).
.proc ax_step
    lda t1
    bmi neg
    bne pfar
    lda t0
    beq zero
    cmp t2
    beq pnear
    bcs pfar
pnear:
    ldy #2
    sec
    rts
pfar:
    lda t2
    ldy #2
    clc
    rts
zero:
    ldy #1
    sec
    rts
neg:
    cmp #$FF
    bne nfar
    lda t0
    beq nfar               ; -256
    eor #$FF               ; |d| - 1
    cmp t2
    bcs nfar
    lda t0
    ldy #0
    sec
    rts
nfar:
    lda #0
    sec
    sbc t2
    ldy #0
    clc
    rts
.endproc

; Once per drawn frame: sectors and laps for everyone, the player's place, the finish.
; A kart's sector moving on by up to a quarter of the lap is driving forward (past the last
; sector into the first: a lap), back by as much is the wrong way; bigger jumps are ignored.
.proc race_update
    ldx #PLAYER
loop:
    jsr sector_of
    cmp #$FF               ; (an opponent cutting over a barrier corner)
    beq next
    sta t0
    sec
    sbc k_sec,x
    beq next
    bcs :+
    adc lv_nsec            ; (carry is clear)
:   cmp lv_nsecq1
    bcc fwd
    cmp lv_nsecb
    bcs back
    bcc next
fwd:
    lda t0
    cmp k_sec,x
    sta k_sec,x
    bcs next
    inc k_lap,x            ; over the line
    cpx #PLAYER
    bne next
    jsr new_lap
    ldx #PLAYER
    jmp next
back:
    lda t0
    cmp k_sec,x
    sta k_sec,x
    bcc :+
    dec k_lap,x            ; back over the line
:   cpx #PLAYER
    bne next
    jsr wrong_way
    ldx #PLAYER
next:
    dex
    bpl loop
    lda race_state         ; places: the leaderboard, and POS from it (frozen at the finish)
    cmp #2
    beq done
    jsr leaderboard
    lda race_state         ; three laps done: the finish, at the places as they are now
    beq done
    lda k_lap+PLAYER
    cmp #LAPS + 2
    bcc done
    lda #2
    sta race_state
    jsr board_now
    lda pos_d
    sec
    sbc #DIGIT0 + 1
    tax
    ldy msg_fin_hi,x
    lda msg_fin_lo,x
    pha
    tya
    tax
    pla
    jsr set_message        ; keep the placing visible until the player chooses
    lda #0
    sta msg_timer
    sta pressed
    lda #FINISH_PANEL
    sta panel
    lda #<sfx_finish
    ldx #>sfx_finish
    jmp play_sfx
done:
    rts
.endproc

; The leaderboard: everyone's place by (lap, sector), ties to you, then the opponents in order:
; lb_new[place] = racer (an opponent's index, or PLAYER). Karts side by side in different
; lanes can sit in neighbouring sectors and swap back and forth, so what's shown (lb_order,
; and POS from it) only changes once a new order has held for LB_HOLD drawn frames.
.proc leaderboard
    jsr rank
    ldx #NUM_OP
:   lda lb_new,x
    cmp lb_order,x
    bne differs
    dex
    bpl :-
    lda #0
    sta lb_hold
    jmp board_pos
differs:
    inc lb_hold
    lda lb_hold
    cmp #LB_HOLD
    bcs board_now
    jmp board_pos
.endproc

; Show the order as it is now (the finish; or a change that has held)
.proc board_now
    jsr rank
    ldx #NUM_OP
:   lda lb_new,x
    sta lb_order,x
    dex
    bpl :-
    lda #0
    sta lb_hold
    jmp board_pos
.endproc

; POS from the leaderboard shown: your row
.proc board_pos
    ldx #NUM_OP
:   lda lb_order,x
    cmp #PLAYER
    beq :+
    dex
    bpl :-
:   txa
    clc
    adc #DIGIT0 + 1
    sta pos_d
    rts
.endproc

; lb_new = the order now
.proc rank
    ldx #PLAYER
iloop:
    stx t0
    lda #0
    sta t1                 ; how many are ahead of racer X
    ldy #PLAYER
jloop:
    cpy t0
    beq next
    lda k_lap,y
    cmp k_lap,x
    bcc next
    bne ahead
    lda k_sec,y
    cmp k_sec,x
    bcc next
    bne ahead
    lda lb_prio,y
    cmp lb_prio,x
    bcs next
ahead:
    inc t1
next:
    dey
    bpl jloop
    ldy t1
    txa
    sta lb_new,y
    dex
    bpl iloop
    rts
.endproc

; The player crossed the line: the lap counter, and a word about it
.proc new_lap
    lda k_lap+PLAYER
    sec
    sbc #1                 ; lap number
    cmp #LAPS + 1
    bcs done               ; (the finish: race_update)
    tax
    clc
    adc #DIGIT0
    sta lap_d
    lda race_state
    cmp #1
    bne done
    cpx #2
    bcc done
    beq second
    cpx #LAPS
    bne done
    lda #<msg_final
    ldx #>msg_final
    jmp :+
second:
    lda #<msg_lap2
    ldx #>msg_lap2
:   jsr show_message
    lda #<sfx_lap
    ldx #>sfx_lap
    jmp play_sfx
done:
    rts
.endproc

.proc wrong_way
    lda race_state
    cmp #1
    bne done
    lda msg_timer          ; once in a while, not every frame
    cmp #120
    bcs done
    lda #<msg_wrong
    ldx #>msg_wrong
    jsr show_message
    lda #<sfx_wrong
    ldx #>sfx_wrong
    jmp play_sfx
done:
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


; x += mdx unless the leading edge would enter a barrier (checked at y - r and y + r)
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
    sta qx_l
    lda nx_hi
    adc #0
    jmp got
neg:
    lda nx_lo
    sec
    sbc #RADIUS
    sta qx_l
    lda nx_hi
    sbc #0
got:
    sta qx_h
    lda py_lo
    sec
    sbc #RADIUS
    sta qy_l
    lda py_hi
    sbc #0
    sta qy_h
    jsr solid_at
    bne blocked
    lda py_lo
    clc
    adc #RADIUS
    sta qy_l
    lda py_hi
    adc #0
    sta qy_h
    jsr solid_at
    bne blocked
    lda nx_lo
    sta px_lo
    lda nx_hi
    sta px_hi
blocked:
    rts
.endproc

; y += mdy unless the leading edge would enter a barrier (checked at x - r and x + r)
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
    sta qy_l
    lda nx_hi
    adc #0
    jmp got
neg:
    lda nx_lo
    sec
    sbc #RADIUS
    sta qy_l
    lda nx_hi
    sbc #0
got:
    sta qy_h
    lda px_lo
    sec
    sbc #RADIUS
    sta qx_l
    lda px_hi
    sbc #0
    sta qx_h
    jsr solid_at
    bne blocked
    lda px_lo
    clc
    adc #RADIUS
    sta qx_l
    lda px_hi
    adc #0
    sta qx_h
    jsr solid_at
    bne blocked
    lda nx_lo
    sta py_lo
    lda nx_hi
    sta py_hi
blocked:
    rts
.endproc

; Is the point (qx, qy) (8.8) inside a barrier? Z clear if so (and hit_wall goes up). In a
; diagonal cell it's which side of the diagonal (u, v = the point's place in the cell).
.proc solid_at
    ldy qx_h
    lda qy_h
    jsr cell_index
    clc
    adc lv_map_hi
    sta cp+1
    lda #0
    sta cp
    lda (cp),y
    beq done               ; road: Z set
    cmp #3
    bcc solid
    sec
    sbc #3
    lsr a                  ; the kind
    beq nw
    cmp #1
    beq se
    cmp #2
    beq ne
    lda qx_l               ; 3, solid SW: u < v
    cmp qy_l
    bcc solid
    bcs clear
ne:
    lda qy_l               ; solid NE: v < u
    cmp qx_l
    bcc solid
    bcs clear
nw:
    lda qx_l               ; solid NW: u + v < 1
    clc
    adc qy_l
    bcc solid
    bcs clear
se:
    lda qx_l               ; solid SE: u + v >= 1
    clc
    adc qy_l
    bcs solid
clear:
    lda #0
done:
    rts
solid:
    inc hit_wall
    rts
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
; ---------------------------------------------------------------------------
; The raycaster

; One quadrant's ray: Q = quadrant, step tables, multiply sets for the first boundary, how
; the map index moves (Y: iny/dey for x, +/-32 for y, the page in mp), |sin| and |cos| tables for where it enters
; a cell, and which way it goes on x. A barrier cell is 1 or 2 (its x + y parity): its colour,
; swapped on y faces so a block's two faces differ at its corner. 3-10 is a diagonal cell
; (see diag).
.macro RAYQ Q, DXLO, DXHI, DYLO, DYHI, PX, PY, XSTEP, YDOWN, SINT, COST, XPLUS
    .local loop, xadd, ystep, ypage, yadd, hitx, hity, diagx, diagy
    ; a cell's edges: 1 N, 2 E, 4 S, 8 W. Going +x it comes in at W and leaves at E, etc.
    XEDGE_IN  .set (XPLUS * 8) | ((1 - XPLUS) * 2)
    XEDGE_OUT .set (XPLUS * 2) | ((1 - XPLUS) * 8)
    YEDGE_IN  .set (YDOWN * 1) | ((1 - YDOWN) * 4)
    YEDGE_OUT .set (YDOWN * 4) | ((1 - YDOWN) * 1)
    lda #Q
    sta dquad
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
:   lda mp0_hi             ; the map from the player's cell (Y: the index's low byte; the
    sta mp+1               ;   page in mp moves as the ray crosses rows 7/8)
    ldy mi0
    lda (mp),y             ; standing in a diagonal cell's open half: it hits the slant if
    beq loop               ;   it leaves through one of the solid half's edges
    sta dcell
    tax
    lda sxl                ; it leaves at the nearer of the first x and y lines
    sta exl
    lda sxh
    sta exh
    lda sxl
    cmp syl
    lda sxh
    sbc syh
    bcs :+
    lda #XEDGE_OUT
    bne :++
:   lda syl
    sta exl
    lda syh
    sta exh
    lda #YEDGE_OUT
:   and dsolid-3,x
    beq :+
    lda px_lo
    sta du
    lda py_lo
    sta dv
    lda #0
    sta dl
    sta dh
    sta dface
    lda dcell
    jsr slant
    jmp finish_ray
:   ldy mi0
loop:
    lda sxl                ; next boundary: x or y, whichever is nearer
    cmp syl
    lda sxh
    sbc syh
    bcs ystep
    XSTEP                  ; carry is clear from here to the add
    lda (mp),y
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
    tya                    ; a row is MW = 32: down 32 (or up), the next page at rows 7/8
    .if YDOWN
        adc #31            ; +32
        tay
        bcc ypage
        inc mp+1
    .else
        sbc #32
        tay
        bcs ypage
        dec mp+1
    .endif
ypage:
    lda (mp),y
    bne hity
yadd:
    clc
    lda syl
    adc dyl
    sta syl
    lda syh
    adc dyh
    sta syh
    jmp loop
hity:
    cmp #3
    bcc :+
    jmp diagy
:   and #1
    eor #1
    tax
    lda syl
    sta dl
    lda syh
    sta dh
    txa
    jmp finish_ray
hitx:
    cmp #3
    bcs diagx
    and #1
    tax
    lda sxl
    sta dl
    lda sxh
    sta dh
    txa
    jmp finish_ray
diagx:                     ; into a diagonal cell across an x line
    sta dcell
    sty dmi
    tax
    lda dsolid-3,x
    sta t2                 ; the solid half's edges
    and #XEDGE_IN
    beq :+
    lda sxl                ; came in through a solid edge: a block's face
    sta dl
    lda sxh
    sta dh
    lda dcell              ; (its low bit, as an x face of a block: see slant)
    and #1
    jmp finish_ray
:   clc                    ; it leaves at the nearer of the next x line and the next y line
    lda sxl
    adc dxl
    sta exl
    lda sxh
    adc dxh
    sta exh
    lda exl
    cmp syl
    lda exh
    sbc syh
    bcs :+
    lda #XEDGE_OUT
    bne :++
:   lda syl
    sta exl
    lda syh
    sta exh
    lda #YEDGE_OUT
:   and t2
    bne :+
    ldy dmi                ; out through the open half: on to the next cell
    clc
    jmp xadd
:   ldy q                  ; out through a solid edge: it met the slant. v from how far on
    lda SINT,y             ;   the next y line is: w = (sy - sx) |sin|, so v = 1 - w going
    SETP p_c               ;   +y, w going -y (from the stepper's own numbers: py + dist
    lda syl                ;   |sin| can round across a cell edge and wrap)
    sec
    sbc sxl
    sta t0
    lda syh
    sbc sxh
    sta t1
    ldy t0
    MULHI p_c
    ldy t1                 ; under a cell apart (mostly): that's all of it
    beq :+
    sta tm
    MUL16 p_c
    sta t1
    txa
    clc
    adc tm
    bcc :+
    inc t1
:   ldy t1
    beq :+
    lda #255               ; a whole cell or more
:
    .if YDOWN
        eor #$FF
    .endif
    sta dv
    lda #<(XPLUS - 1)      ; u: 0 going +x, 255 going -x
    sta du
    lda sxl
    sta dl
    lda sxh
    sta dh
    lda #0
    sta dface
    lda dcell
    jsr slant
    jmp finish_ray
diagy:                     ; across a y line
    sta dcell
    sty dmi
    tax
    lda dsolid-3,x
    sta t2
    and #YEDGE_IN
    beq :+
    lda syl                ; a block's face
    sta dl
    lda syh
    sta dh
    lda dcell              ; (y faces: the other colour)
    and #1
    eor #1
    jmp finish_ray
:   clc
    lda syl
    adc dyl
    sta exl
    lda syh
    adc dyh
    sta exh
    lda exl
    cmp sxl
    lda exh
    sbc sxh
    bcs :+
    lda #YEDGE_OUT
    bne :++
:   lda sxl
    sta exl
    lda sxh
    sta exh
    lda #XEDGE_OUT
:   and t2
    bne :+
    ldy dmi
    jmp yadd
:   ldy q                  ; u from the next x line: w = (sx - sy) |cos|, u = 1 - w going +x
    lda COST,y
    SETP p_c
    lda sxl
    sec
    sbc syl
    sta t0
    lda sxh
    sbc syh
    sta t1
    ldy t0
    MULHI p_c
    ldy t1                 ; under a cell apart (mostly): that's all of it
    beq :+
    sta tm
    MUL16 p_c
    sta t1
    txa
    clc
    adc tm
    bcc :+
    inc t1
:   ldy t1
    beq :+
    lda #255
:
    .if XPLUS
        eor #$FF
    .endif
    sta du
    lda #<(YDOWN - 1)
    sta dv
    lda syl
    sta dl
    lda syh
    sta dh
    lda #1
    sta dface
    lda dcell
    jsr slant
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
    ldy px_hi              ; the player's cell in the level's map
    lda py_hi
    jsr cell_index
    sty mi0
    clc
    adc lv_map_hi
    sta mp0_hi
    lda #0
    sta mp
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
quad0:  RAYQ 0, invc_lo, invc_hi, invs_lo, invs_hi, p_nfx, p_nfy, iny, 1, sin8, cos8, 1
quad1:  RAYQ 1, invs_lo, invs_hi, invc_lo, invc_hi, p_fx,  p_nfy, dey, 1, cos8, sin8, 0
quad2:  RAYQ 2, invc_lo, invc_hi, invs_lo, invs_hi, p_fx,  p_fy,  dey, 0, sin8, cos8, 0
quad3:  RAYQ 3, invs_lo, invs_hi, invc_lo, invc_hi, p_nfx, p_fy,  iny, 0, cos8, sin8, 1
.endproc

; A ray that met a diagonal cell's slant (it leaves the cell through one of the solid half's
; edges): where. A = the cell (3 + 2 kind + colour bit; kinds 0 solid NW: u + v < 1, 1 solid
; SE, 2 solid NE: u > v, 3 solid SW), du/dv = where the ray is in the cell (fractions),
; dl/dh = its distance there, exl/exh = where it leaves, dface = 0 it came in across an x
; line, 1 a y line, dquad and q = its direction. Kinds 2 and 3 mirror u (u = v becomes
; a + v = 1), so it's always the line a + v = 1. f = a + v - 1 changes by (+-|cos| +- |sin|)
; per unit of ray, so the distance to the line is |f| x dsum or ddif (1 / that). Where the
; rounding disagrees with the stepper, the hit goes at the nearest end: where it came in, or
; where it leaves. -> dl/dh the hit's distance, A its colour.
.proc slant
    sec
    sbc #3
    tax
    and #1
    sta dpar
    txa
    lsr a
    sta t3                 ; kind
    lda du
    cpx #4                 ; kinds 2, 3: mirror
    bcc :+
    eor #$FF
:   clc
    adc dv
    sta t0                 ; a + v, 9 bits
    lda #0
    rol a
    sta t1
    lda t0                 ; f = a + v - 255
    sec
    sbc #255
    sta t2
    lda t1
    sbc #0
    sta dneg               ; 0: f >= 0, $FF: f < 0
    bpl pos
    lda t2                 ; |f| = 256 - t2, at most 255
    eor #$FF
    clc
    adc #1
    bne got
    lda #255
    bne got
pos:
    lda t2
got:
    sta t2                 ; |f|
    beq entry              ; on the line: a hit where it came in
    lda t3                 ; in the solid half? kinds 0, 2: f < 0; 1, 3: f > 0
    and #1
    beq solid_neg
    lda dneg
    beq entry
    bne open
solid_neg:
    lda dneg
    beq open
entry:
    lda dpar               ; on the solid side already (rounding): a face where it came in,
    eor dface              ;   coloured like a block's (dpar is the cell's low bit inverted)
    eor #1
    rts
pass:
    lda exl                ; (rounding: the far end)
    sta dl
    lda exh
    sta dh
    lda dpar
    rts
open:
    ldx dquad              ; the signs of the x and y rates (x mirrored for kinds 2, 3)
    lda qxneg,x
    ldy t3
    cpy #2
    bcc :+
    eor #$80
:   sta t0
    lda qyneg,x
    sta t1
    eor t0
    bne differ
    lda t0                 ; the same: the rate has their sign, |cos| + |sin|
    eor dneg
    bpl pass               ; (heading away from the line)
    ldy q
    lda dsum_lo,y
    sta t0
    lda dsum_hi,y
    sta t1
    jmp far
differ:
    lda dquad              ; different: the larger of |cos| and |sin| decides. |cos| is the
    lsr a                  ; larger when q's top bit matches the quadrant's odd bit
    lda #0
    ror a
    eor q
    bmi ysign
    lda t0
    jmp :+
ysign:
    lda t1
:   eor dneg
    bpl pass
    ldy q
    lda ddif_lo,y
    sta t0
    lda ddif_hi,y
    sta t1
far:
    lda t2                 ; t = |f| * (1 / rate), 8.8
    SETP p_c
    ldy t0
    MULHI p_c
    sta tm
    lda t1                 ; the high byte is mostly 0 or 1: skip that multiply
    beq @lo
    cmp #1
    beq @one
    tay
    MUL16 p_c
    sta t1
    txa
    clc
    adc tm
    sta t0
    bcc @sum
    inc t1
    bcs @sum
@one:
    lda tm
    clc
    adc t2
    sta t0
    lda #0
    adc #0
    sta t1
    beq @sum
@lo:
    lda tm
    sta t0
@sum:
    lda dl                 ; hit = here + t, if that's before it leaves
    clc
    adc t0
    sta t0
    lda dh
    adc t1
    sta t1
    bcs pass2
    lda t0
    cmp exl
    lda t1
    sbc exh
    bcs pass2
    lda t0
    sta dl
    lda t1
    sta dh
    lda dpar               ; the slant's colour: alternating along it
    rts
pass2:
    lda exl
    sta dl
    lda exh
    sta dh
    lda dpar
    rts
.endproc

; A = colour (0 white, 1 red), dl/dh = distance along the ray
.proc finish_ray
    sta side
    ldy ray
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
    ora side
    sta rcode,y
    lsr a
    sta rh,y

    ; Mark the near edge of a depth jump as soon as both rays are known. Only
    ; change the tile code. The next comparison and kart occlusion use true rh.
    GAP = 6                ; 12 px at the road, beyond a normal slope
    cpy #1                 ; skip the first ray, otherwise carry is set for SBC
    bcc next
    sbc rh-1,y
    cmp #GAP
    bcc next
    cmp #257 - GAP         ; skip differences -5..-1 too
    bcs next
    cmp #128
    bcc :+
    dey                    ; negative difference: the previous ray is closer
:   lda rh,y
    cmp #POST_MIN
    bcc restore
    clc
    adc #POST_BASE - POST_MIN
    sta rcode,y
restore:
    ldy ray
next:
    iny
    sty ray
    cpy #RAYS
    beq :+
    jmp next_ray
:   rts
.endproc

; Rays -> 320 tile numbers. Tile column c shows rays 2c (left half) and 2c+1 (right half).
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
    clc                    ; low walls use the second set of tables
    adc lv_codeoff
    tay
    lda ls_lo,y
    sta ptr_l
    lda ls_hi,y
    sta ptr_l+1
    ldy t0
    lda rcode+1,y
    clc
    adc lv_codeoff
    tay
    lda rs_lo,y
    sta ptr_r
    lda rs_hi,y
    sta ptr_r+1
    clc                    ; sums stay under 256: carry stays clear
    .repeat 8, R           ; 0-7: view rows 15 down to 8 (the bottom half)
        ldy #R
        lda (ptr_l),y
        adc (ptr_r),y
        sta buf + (9 - R) * 32,x
    .endrepeat
    lda lv_flat            ; walls only to the horizon (a track's choice): rows 6 and 7 are
    bne flat               ;   all sky, the tiles for no wall in either half
    .repeat 2, R           ; 8, 9: view rows 6, 7 (the walls' tops)
        ldy #8 + R
        lda (ptr_l),y
        adc (ptr_r),y
        sta buf + R * 32,x
    .endrepeat
next:
    inx
    cpx #32
    beq :+
    jmp col
:   rts
flat:
    lda #W6_EMPTY
    sta buf,x
    lda #W7_EMPTY
    sta buf + 32,x
    jmp next
.endproc

; Banks for the top of the frame: background group A (HUD and minimap, view rows 0-3), and
; sprite tiles 192-255 (R5) back to the karts' (the last split gives them to the wheel)
.proc set_view_banks
    lda #0
    sta MMC3_SEL
    lda #BK_A0
    sta MMC3_DATA
    lda #1
    sta MMC3_SEL
    lda #BK_A1
    sta MMC3_DATA
    lda #5
    sta MMC3_SEL
    lda #BK_HUD
    sta MMC3_DATA
    rts
.endproc

; ---------------------------------------------------------------------------
; Sprites

.proc place_sprites
    lda #1                 ; NMI leaves OAM alone until it's all done (no torn frames)
    sta oam_busy
    lda px_lo              ; minimap: x = 16 + 2 * x - 1, y = 8 + 2 * y - 1 (- 1 more for
    ldy px_hi              ;   the sprite's line delay)
    jsr times2
    clc
    adc #15
    sta oam+SPR_PLAYER+3
    lda py_lo
    ldy py_hi
    jsr times2
    clc
    adc #6
    sta oam+SPR_PLAYER
    ldx #0
:   stx ei
    txa
    asl a
    asl a
    sta t2
    lda k_xl,x
    ldy k_xh,x
    jsr times2
    clc
    adc #15
    ldy t2
    sta oam+SPR_OPDOT+3,y
    ldx ei
    lda k_yl,x
    ldy k_yh,x
    jsr times2
    clc
    adc #6
    ldy t2
    sta oam+SPR_OPDOT,y
    ldx ei
    inx
    cpx #NUM_OP
    bne :-
    ldx #0                 ; the leaderboard: each racer's face by place, in their palette
lb:
    stx t2
    ldy lb_order,x
    cpy #PLAYER
    bne opp
    lda #0
    sta t3
    ldy driver
    jmp face
opp:
    tya
    clc
    adc #1
    sta t3
    lda op_drv,y
    tay
face:
    lda icon_tile,y
    pha
    txa
    asl a
    asl a
    tax
    pla
    sta oam+SPR_ICONS+1,x
    lda t3
    sta oam+SPR_ICONS+2,x
    lda #LB_X
    sta oam+SPR_ICONS+3,x
    lda t2
    asl a
    asl a
    asl a
    clc
    adc #LB_Y
    sta oam+SPR_ICONS,x
    ldx t2
    inx
    cpx #NUM_OP + 1
    bne lb
    jsr place_objects
    lda #0
    sta oam_busy
    rts
.endproc


; A = fraction, Y = whole cells (< 32) -> A = whole part of 2 * value (the minimap: 2 px a cell)
.proc times2
    asl a
    tya
    rol a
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

; Karts in the 3D view. Each is projected (rotated into depth and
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
    sta ei
loop:
    ldx ei
    cpx #NUM_OP
    bcs oil
    lda k_xl,x
    sec
    sbc px_lo
    sta rx
    lda k_xh,x
    sbc px_hi
    sta rx+1
    lda k_yl,x
    sec
    sbc py_lo
    sta ry
    lda k_yh,x
    sbc py_hi
    sta ry+1
    jmp proj
oil:
    lda oil_xl-NUM_OP,x
    sec
    sbc px_lo
    sta rx
    lda oil_xh-NUM_OP,x
    sbc px_hi
    sta rx+1
    lda oil_yl-NUM_OP,x
    sec
    sbc py_lo
    sta ry
    lda oil_yh-NUM_OP,x
    sbc py_hi
    sta ry+1
proj:
    jsr project
    bcs next
    ldx ob_n
    lda ei
    sta ob_id,x
    jsr keep_obj
next:
    inc ei
    lda ei
    cmp #NUM_OBJ
    bne loop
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
    sta t1                 ; the kart being placed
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
    ; Nearest first, unless last frame had more than 8 sprites on some line: then the kart
    ; that goes first (and keeps all its sprites) takes turns, so what the PPU drops becomes
    ; flicker instead of missing columns.
    inc flick_n
    lda #0
    sta flick_r            ; first kart in the order
    lda flick
    beq @first
    lda ob_n
    beq @first
    lda flick_n
@mod:
    cmp ob_n               ; flick_n mod ob_n (ob_n <= 3)
    bcc @got
    sbc ob_n
    bcs @mod
@got:
    sta flick_r
@first:
    lda #SPR_OBJ
    sta oam_i
    lda #0
    sta t2
draw_loop:
    lda t2
    cmp ob_n
    beq hide_rest
    clc
    adc flick_r
    cmp ob_n
    bcc :+
    sbc ob_n
:   tax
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
:   jmp count_lines
.endproc

; Sprites per line, in 4-line bands, for the wheel and the karts just placed: flick = 1 if any
; band has more than 8 (a band over-counts a little: it can flicker when it needn't). Only with
; two karts or more on screen: the turns are between karts.
.proc count_lines
    ldy #0                 ; taking turns needs two karts: skip it with fewer
    lda ob_n
    cmp #2
    bcs :+
    sty flick
    rts
:   ldx #NBANDS - 1
    lda #0
:   sta bands,x
    dex
    bpl :-
    ldx #SPR_OBJ
loop:
    cpx oam_i
    beq counted
    lda oam,x              ; covers lines y+1 .. y+16: 4 bands, 5 if it doesn't start on one
    cmp #240
    bcs next
    stx t1
    adc #1
    sta t0
    lsr a
    lsr a
    tax
    inc bands,x
    inc bands+1,x
    inc bands+2,x
    inc bands+3,x
    lda t0
    and #3
    beq :+
    inc bands+4,x
:   ldx t1
next:
    inx
    inx
    inx
    inx
    bne loop
counted:
    ldy #0
    ldx #NBANDS - 1
:   lda bands,x
    cmp #9
    bcs over
    dex
    bpl :-
    sty flick
    rts
over:
    iny
    sty flick
    rts
.endproc

; ob_cur = slot: pick the kart's size, view and place, and draw it
.proc draw_one
    ldx ob_cur
    lda ob_kh,x
    sta kh
    lda ob_cxl,x
    sta kx0
    lda ob_cxh,x
    sta kx0+1
    ldy ob_id,x
    sty ei
    cpy #NUM_OP
    bcc kart
    ldx kh                 ; an oil slick: one row, palette 0, flat on the road with the road's
    lda oil_size,x         ;   line for its depth (120 + 2 kh) through its middle
    sta kn
    tax
    lda oil_lo-1,x
    sta src
    lda oil_hi-1,x
    sta src+1
    lda #1
    sta krow
    lda #0
    sta kattr
    sta kbase              ; (whole tile numbers, in R5)
    lda kh
    asl a
    adc #119
    clc
    adc oil_dy-1,x
    sta ky0
    jmp draw_obj
kart:
    ldx kh
    lda kart_size,x
    sta kn
    iny                    ; palette = kart + 1
    sty kattr
    ; which side we see: its direction of travel against the direction we see it in (our
    ; heading + its screen x offset / 6.4, about the angle), in eighths centred on 0 rear,
    ; 32 rear 3/4 (going right), 64 side, 96 front 3/4, 128 front; 160-224 mirror 96-32
    lda kx0                ; x offset from the centre, clamped to -128..127
    sec
    sbc #128
    tay
    lda kx0+1
    sbc #0
    beq pos
    cmp #$FF
    beq neg
    and #$80               ; far off: clamp
    bne :+
    ldy #127
    bpl got_off
:   ldy #128
    bne got_off
pos:
    cpy #128
    bcc got_off
    ldy #127
    bpl got_off
neg:
    cpy #128
    bcs got_off
    ldy #128
got_off:
    tya                    ; off/8 + off/32
    cmp #$80
    ror a
    cmp #$80
    ror a
    cmp #$80
    ror a
    sta t0
    cmp #$80
    ror a
    cmp #$80
    ror a
    clc
    adc t0
    clc
    adc hd
    sta t0                 ; the direction we see it in
    ldy ei
    lda k_dir,y
    sec
    sbc t0
    clc
    adc #16
    lsr a
    lsr a
    lsr a
    lsr a
    lsr a
    cmp #5
    bcc :+
    eor #7                 ; 5, 6, 7 -> 3, 2, 1 (8 - o), flipped
    clc
    adc #1
    tax
    lda kattr
    ora #$40
    sta kattr
    txa
:   sta t0                 ; the view, 0-4
    ldy ei                 ; its driver's chunk for that view: in this opponent's slot
    lda op_drv,y
    sta t1
    asl a
    asl a
    adc t1
    adc t0
    sta t1                 ; driver x 5 + view
    clc
    adc #KART_BK0
    sta kbank,y
    lda t1                 ; its list: (driver x 5 + view) x 5 + size - 1
    asl a
    asl a
    adc t1
    adc kn
    tax
    lda kart_lo-1,x
    sta src
    lda kart_hi-1,x
    sta src+1
    tya                    ; tile numbers: + 64 x the slot (R2, R3, R4)
    asl a
    asl a
    asl a
    asl a
    asl a
    asl a
    sta kbase
    ldx kn
    lda kart_rows-1,x
    sta krow
    ; on the road: its bottom at the floor's line for its depth, 120 + 2 kh, so the top is
    ; 16 lines a row above that, - 1 for the sprite line delay; and it judders while racing
    lda krow
    asl a
    asl a
    asl a
    asl a
    sta t0
    lda kh
    asl a
    adc #119
    sec
    sbc t0
    sta ky0
    lda race_state
    beq :+
    lda nmi_count
    lsr a
    lsr a
    adc ei
    and #1
    eor #$FF
    sec
    adc ky0
    sta ky0
:   jmp draw_obj
.endproc

; Draw kn columns of krow 8x16 sprites from the tile list at src (column by column; from the
; last column back if kattr flips it; 0 is a blank sprite, not drawn), attributes kattr, centre
; kx0 (16-bit), top ky0. A column is skipped if it's off screen or a ray under it hit a wall
; nearer than kh; drawing stops when the kart slots run out.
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
    lda #0                 ; first column's place in the list, and the step to the next
    sta kcol
    lda krow
    sta kstep
    bit kattr
    bvc :+
    ldx kn
    lda #0
    dex
    beq :+
@last:
    clc
    adc krow
    dex
    bne @last
    sta kcol
    lda #0
    sec
    sbc krow
    sta kstep
:   lda #0
    sta t3                 ; column
    beq col                ; (always: A is 0)
no_room:
    rts
col:
    lda krow               ; room for this column?
    asl a
    asl a
    clc
    adc oam_i
    bcs no_room
    cmp #OBJ_END + 1
    bcs no_room
    lda kx0+1
    bne nextcol
    lda kx0
    cmp #249
    bcs nextcol
    lsr a
    lsr a
    tax                    ; ray under the left half
    lda rh,x
    cmp kh
    beq :+
    bcs nextcol
:   cpx #RAYS-1
    beq :+
    lda rh+1,x
    cmp kh
    beq :+
    bcs nextcol
:   ldx oam_i
    lda ky0
    sta t0
    lda kcol
    sta ktile              ; (the list index)
    lda krow
    sta kvis               ; (rows left)
row:
    ldy ktile
    lda (src),y
    beq skip
    ora kbase
    sta oam+1,x
    lda t0
    sta oam,x
    lda kattr
    sta oam+2,x
    lda kx0
    sta oam+3,x
    inx
    inx
    inx
    inx
skip:
    lda t0
    clc
    adc #16
    sta t0
    inc ktile
    dec kvis
    bne row
    stx oam_i
nextcol:
    lda kcol
    clc
    adc kstep
    sta kcol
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
    lda menu
    beq race
    jmp menu_nmi
race:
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
    .repeat ::NUM_OP, K    ; and the opponents' kart chunks that go with it
        lda #2 + K
        sta MMC3_SEL
        lda kbank + K
        sta MMC3_DATA
    .endrepeat
:
    bit PPUSTATUS
    lda #$3F               ; the palette (the upload IRQ blacks out the backdrop)
    sta PPUADDR
    lda #$00
    sta PPUADDR
    .repeat 32, I
        lda pal_buf+I
        sta PPUDATA
    .endrepeat
    lda #>LAP_ADDR
    sta PPUADDR
    lda #<LAP_ADDR
    sta PPUADDR
    lda lap_d
    sta PPUDATA
    lda #>POS_ADDR
    sta PPUADDR
    lda #<POS_ADDR
    sta PPUADDR
    lda pos_d
    sta PPUDATA
    lda #>MSG_ADDR
    sta PPUADDR
    lda #<MSG_ADDR
    sta PPUADDR
    lda panel
    cmp #PAUSE_PANEL
    beq hide_message       ; keep GO! and countdown prompts out of the pause panel
    .repeat ::MSG_LEN, I
        lda msg_buf+I
        sta PPUDATA
    .endrepeat
    jmp message_done
hide_message:
    lda #0                 ; leave msg_buf and its timer intact for resume
    .repeat ::MSG_LEN
        sta PPUDATA
    .endrepeat
message_done:
    lda up_b               ; the view's bottom rows, if the upload IRQ sent its top ones: the
    bne :+                 ;   frame is whole before the next is shown
    ldx panel
    cpx panel_shown
    bne panel_changed
    jmp moon
panel_changed:
    jsr write_panel        ; no view upload or moon update in this vblank
    jmp no_b
:   lda #>(VIEW_ADDR + UP_A * 32)
    sta PPUADDR
    lda #<(VIEW_ADDR + UP_A * 32)
    sta PPUADDR
    .repeat (::NROWS - ::UP_A) * 32, I
        lda buf + ::UP_A * 32 + I
        sta PPUDATA
    .endrepeat
    lda #0
    sta up_b
    sta ready
    jmp no_b
moon:                      ; no frame to finish this time: the moon, if it has to change. Its
    ldx lv_stars           ;   tiles are in a full turn's first third only (sky_rep 0: the
    beq no_b               ;   sky strip goes round three times), swapped as the strip wraps
    ldx #0                 ;   (it's off screen then)
    lda sky_rep
    bne :+
    inx
:   cpx moon_shown
    beq no_b
    stx moon_shown
    ldy #MOON_N - 1
mloop:
    lda moon_hi,y
    sta PPUADDR
    lda moon_lo,y
    sta PPUADDR
    lda moon_on,y
    cpx #0
    bne :+
    lda moon_off,y
:   sta PPUDATA
    dey
    bpl mloop
no_b:
    lda #CTRL
    sta PPUCTRL
    lda #0
    sta PPUSCROLL
    lda #8                 ; scroll down a tile: the view sits at lines 56-183
    sta PPUSCROLL
    ; Banks and the first split's IRQ. After the last PPUADDR write: moving v across $1000
    ; can clock the MMC3's counter.
    jsr set_view_banks
    ; The sky's scroll for split 0: 1.5 px per angle unit (256 px is the 60-degree view: the
    ; clouds keep pace with the walls), on the 512-px strip; whole tiles only, so the split
    ; changes nothing in the line it lands in
    lda pa_hi
    lsr a
    sta nmi_t
    lda pa_lo
    ror a
    clc
    adc pa_lo
    and #$F8
    sta sp_x
    lda nmi_t
    adc pa_hi
    tax
    lsr a                  ; which time round the strip (0-2) a full turn is in: the moon's
    sta sky_rep            ;   next NMI
    txa
    and #1
    ora #CTRL
    sta sp_ctrl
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
    lda panel
    cmp #PAUSE_PANEL
    beq quiet
    jsr sfx_update
    jsr music_update
quiet:
    pla
    tay
    pla
    tax
    pla
    rti
.endproc

; Four 14-tile rows in the empty centre of the HUD. Unroll the row to
; finish well inside vblank, including the OAM DMA and regular HUD writes.
.proc write_panel
    stx panel_shown
    ldy #<PANEL_ADDR
row:
    lda #>PANEL_ADDR
    sta PPUADDR
    sty PPUADDR
    .repeat ::MSG_LEN, I
        lda panel_tiles+I,x
        sta PPUDATA
    .endrepeat
    txa
    clc
    adc #MSG_LEN
    tax
    tya
    clc
    adc #32
    tay
    cpy #<(PANEL_ADDR + 4*32)
    bne row
    rts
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

; NMI on a menu screen: sprites, palette, the driver text when it changes, pad, sound.
.proc menu_nmi
    lda #MASK
    sta PPUMASK
    lda #0
    sta OAMADDR
    lda #>oam
    sta OAMDMA
    bit PPUSTATUS
    lda #$3F
    sta PPUADDR
    lda #$00
    sta PPUADDR
    ldx #0
:   lda pal_buf,x
    sta PPUDATA
    inx
    cpx #32
    bne :-
    lda mt_dirty
    beq text_done
    lda #>MT_ADDR1
    sta PPUADDR
    lda #<MT_ADDR1
    sta PPUADDR
    ldx #0
:   lda mtext,x
    sta PPUDATA
    inx
    cpx #MT_LEN
    bne :-
    lda #>MT_ADDR2
    sta PPUADDR
    lda #<MT_ADDR2
    sta PPUADDR
:   lda mtext,x
    sta PPUDATA
    inx
    cpx #MT_LEN * 2
    bne :-
    lda #0
    sta mt_dirty
text_done:
    lda #CTRL16
    sta PPUCTRL
    lda #0
    sta PPUSCROLL
    sta PPUSCROLL
    lda menu
    cmp #3
    bne :+
    lda #0
    sta MMC3_SEL
    lda #BK_TITLE
    sta MMC3_DATA
    lda #1
    sta MMC3_SEL
    lda #BK_TITLE+2
    sta MMC3_DATA
    lda #5
    sta irq_phase
    lda #TITLE_LATCH
    sta MMC3_LATCH
    sta MMC3_RELOAD
    sta MMC3_IRQ_ON
:   jsr read_pad
    lda nmi_btn
    eor #$FF
    and buttons
    ora pressed
    sta pressed
    lda buttons
    sta nmi_btn
    inc nmi_count
    jsr sfx_update
    jsr music_update
    pla
    tay
    pla
    tax
    pla
    rti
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
    sta pulse_gate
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
    sta vol_lead           ; (the music's lead, if any: silent to its next note, the period's
    rts                    ;   the effect's now)
.endproc

.include "music.s"

.proc title_irq
    sta MMC3_IRQ_OFF
    txa                    ; phase 5 replaces slot 0 with strip 2, then 1 with 3, etc.
    eor #1
    and #1
    sta MMC3_SEL
    txa
    asl a
    clc
    adc #BK_TITLE-6
    sta MMC3_DATA
    inc irq_phase
    lda title_delays-5,x
    beq done
    sta MMC3_LATCH
    sta MMC3_RELOAD
    sta MMC3_IRQ_ON
done:
    pla
    tax
    pla
    rti
.endproc

; Race IRQs 0-3 switch banks in hblank. Phase 4 blanks the view at line 183
; and uploads up to 320 bytes. Page-align the timing loops so edits to CODE
; can't change cycles by pushing a loop branch across a page.
.segment "IRQCODE"
.proc irq
    pha
    txa
    pha
    ldx irq_phase
    cpx #4
    bcc split
    beq upload
    jmp title_irq
split:
    sta MMC3_IRQ_OFF       ; acknowledge
    sta MMC3_IRQ_ON
    lda split_lt,x         ; the next IRQ (the next line's clock reloads the counter)
    sta MMC3_LATCH
    sta MMC3_RELOAD
    lda sp_ctrl,x          ; sprite size, nametable and x scroll for what's below (written
    sta PPUCTRL            ;   before dot 257, where the PPU copies the scroll's horizontal
    bit PPUSTATUS          ;   part, so they hold from the next line: split 0 scrolls the sky,
    lda sp_x,x             ;   split 1 puts it back and turns on 8x16 sprites for the view)
    sta PPUSCROLL
    lda #8                 ; (y is only copied at the pre-render line: this just resets the
    sta PPUSCROLL          ;   write toggle)
    lda split_sel,x
    sta MMC3_SEL
    lda split_bk,x         ; (zero page: the same 4 cycles as the ROM table's abs,x)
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
    inc irq_phase
    pla
    tax
    pla
    rti
upload:
    sta MMC3_IRQ_OFF       ; acknowledge, and no more IRQs (the blanking below moves v across
    pla                    ; $1000, which clocks the counter) until NMI
    tax
    ; Rendering off shows the backdrop. It's black here already, but the trick (from the
    ; raycaster, whose backdrop was a haze colour) is kept: it costs nothing. The PPU also
    ; draws one backdrop pixel on the dot rendering goes off, and switching off during sprite
    ; evaluation or fetches (dots 0-63, 256-319) copies OAM row 0 over another row next frame.
    ; 1. This IRQ comes from line 182's clock, so it starts early in line 183, the view's
    ;    last. Delay into that line's hblank, point v at $3F1C (sprite palette 3: all black)
    ;    and switch off at dots ~300-320: that pixel isn't drawn, and the corruption (if any)
    ;    hits rows 23-30 (OAM bytes 184-247): kart and HUD slots, a one-frame blink at worst.
    ;    Nothing below the view is drawn, sprites included, so the wheel runs off the bottom.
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
    ; 3. The view's top UP_A rows into the nametable (NMI sends the rest, before the next frame
    ;    shows). Not ready: as long a wait instead, so the dashboard still comes on in time.
    lda ready
    bne :+
    jmp not_ready
:   bit PPUSTATUS
    lda #>VIEW_ADDR
    sta PPUADDR
    lda #<VIEW_ADDR
    sta PPUADDR
    .repeat ::UP_A * 32, I
        lda buf + I
        sta PPUDATA
    .endrepeat
    lda #1
    sta up_b
    jmp dash
not_ready:                 ; (as long as the other path: 3 + 4 + 12 + 8 x 192 + 5 + 3 = 1563
                           ;   cycles from here: 1276 + 276 + 6 + the jmp's 3 + 2 not taken)
    ldx #255
wait_a1:
    dex
    bne wait_a1
    .assert >wait_a1 = >*, error, "wait_a1 crosses a page"
    ldx #NR_WAIT
wait_a2:
    dex
    bne wait_a2
    .assert >wait_a2 = >*, error, "wait_a2 crosses a page"
    nop
    nop
    nop
    ; 4. The dashboard: its banks (the wheel's pose by the steering), v to its first row, and
    ;    at line 199's hblank background rendering back on: lines 200-239 show nametable rows
    ;    26-29 and then row 0. (Rendering's been off since 183, so the PPU's prefetch at dots
    ;    321-336 picks up from v, and line 200 starts clean.)
dash:
    lda #0
    sta MMC3_SEL
    lda #BK_D0
    sta MMC3_DATA
    lda #1
    sta MMC3_SEL
    ldx steer
    lda dash_bank,x
    sta MMC3_DATA
    lda #>DASH_ADDR
    sta PPUADDR
    lda #<DASH_ADDR
    sta PPUADDR
    lda #DASH_MASK
    ldy #DASH_DELAY
wait_dash:
    dey
    bne wait_dash
    .assert >wait_dash = >*, error, "DASH_DELAY loop crosses a page"
    sta PPUMASK
done:
    pla
    tay
    pla
    tax
    pla
    rti
.endproc

.segment "RODATA"
; Colour 0 is the backdrop, black. The upload IRQ shows $3F1C (a mirror of background palette
; 3's first byte) and then $3F01 (palette 0's colour 1) below the view: both must stay black.
palette:
    .byte $0F,$0F,$30,$0A   ; 0 the HUD: black, white text, the infield dark green on the minimap
    .byte $0F,$21,$30,$16   ; 1 sky blue; the barriers' white and red
    .byte $0F,$00,$30,$16   ; 2 grey road
    .byte $0F,$21,$30,$31   ; 3 the sky and its clouds: white, a pale blue shade
    .byte $0F,$0F,$25,$30   ; sprites 0, laid out like the karts' (black, colour, white): the
                            ;   wheel, oil, your minimap dot and face; colour 2 is set to yours
    .byte $0F,$0F,$12,$30   ; sprites 1-3: the karts (tyres, body, white): blue, green, orange
    .byte $0F,$0F,$1A,$30
    .byte $0F,$0F,$27,$30
dsolid:                     ; per diagonal cell value 3-10: the solid half's edges (1 N, 2 E,
    .byte 9, 9, 6, 6, 3, 3, 12, 12  ;   4 S, 8 W): NW, SE, NE, SW
qxneg:                      ; per quadrant: $80 if the ray goes -x, -y
    .byte $00, $80, $80, $00
qyneg:
    .byte $00, $00, $80, $80
track_pal:                  ; track select: text, then each track's card (road white, barriers
    .byte $0F,$0F,$30,$0F, $0F,$0F,$30,$1A, $0F,$0F,$30,$12, $0F,$0F,$30,$27   ; in a colour)
    .byte $0F,$30,$2D,$0F, $0F,$0F,$12,$30, $0F,$0F,$1A,$30, $0F,$0F,$27,$30
select_pal:                 ; driver select: text and Kip's card (orange), Dusty's, Bonnie's,
    .byte $0F,$0F,$30,$27, $0F,$30,$25,$0F, $0F,$30,$12,$0F, $0F,$30,$2A,$0F   ; Jeff's
    .byte $0F,$30,$2D,$0F, $0F,$0F,$12,$30, $0F,$0F,$1A,$30, $0F,$0F,$27,$30
count_at:                   ; countdown ticks for 3, 2, 1 (GO at COUNT_GO)
    .byte 180, 120, 60
count_lo:
    .lobytes msg_1, msg_2, msg_3
count_hi:
    .hibytes msg_1, msg_2, msg_3
lb_prio:                    ; leaderboard ties: you first, then the opponents in order
    .byte 1, 2, 3, 0

; NTSC pulse period = 1789773 / (16 f) - 1. Duty in bits 6-7, $30 = halt + constant volume.
.macro NOTE frames, duty, vol, period
    .byte frames, (duty << 6) | $30 | vol, <period, (>period) | $08
.endmacro
sfx_beep:                   ; the count: A4
    NOTE 12, 2, 10, 253
    .byte 0
sfx_go:                     ; A5, long
    NOTE 40, 2, 11, 126
    .byte 0
sfx_lap:                    ; C6 E6 G6 C7
    NOTE 4, 2, 10, 106
    NOTE 4, 2, 10, 84
    NOTE 4, 2, 10, 70
    NOTE 12, 2, 8, 52
    .byte 0
sfx_wrong:                  ; two low buzzes
    NOTE 6, 1, 12, 1016
    NOTE 4, 1, 0, 1016
    NOTE 8, 1, 12, 1140
    .byte 0
sfx_spin:                   ; a squealing wobble, falling away
    NOTE 3, 1, 9, 63
    NOTE 3, 1, 9, 80
    NOTE 3, 1, 9, 63
    NOTE 3, 1, 9, 80
    NOTE 3, 1, 8, 71
    NOTE 3, 1, 8, 90
    NOTE 3, 1, 8, 71
    NOTE 3, 1, 8, 90
    NOTE 4, 1, 6, 100
    NOTE 4, 1, 6, 127
    NOTE 6, 1, 4, 160
    .byte 0
sfx_finish:                 ; G4 C5 E5 G5 C6
    NOTE 8, 2, 9, 284
    NOTE 8, 2, 9, 213
    NOTE 8, 2, 9, 169
    NOTE 8, 2, 9, 142
    NOTE 30, 2, 8, 106
    .byte 0

; Split IRQs, phases 0-3: the register switched in hblank and its bank, the other register's
; bank, the next IRQ's latch (lines from the line after this IRQ), and sprite tiles 192-255.
; 0 (line 55) scrolls the sky and keeps the banks; 1 (103) view row 6's walls (W1, tiles
; 128+), then row 7's (W0); 2 (119) the bottom half's B' group; 3 (151) its A' group, and the
; wheel's sprite tiles.
split_sel:   .byte 0, 1, 1, 0
split_bank:  .byte BK_A0, BK_B1, BK_B1D, BK_A0D
split_bank2: .byte BK_A1, BK_B0, BK_B0D, BK_A1D
split_latch: .byte 47, 15, 31, 31
LOW_LATCH = 23             ; (low walls: 103 -> 127 -> 151)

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
