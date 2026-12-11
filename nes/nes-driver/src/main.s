; First-person driving demo for ca65 (NROM-256).
;
; The road is a raster effect. A sprite-0 hit marks the horizon (line 95); from there a
; cycle-counted loop rewrites the horizontal scroll and PPUCTRL once per scanline for the
; 80 road lines:
;   - horizontal scroll per line bends the road (curves) and slides it (steering)
;   - PPUCTRL bit 4 per line picks the "light" or "dark" copy of the road tiles,
;     which makes the stripes that rush toward you
; Then the dashboard is drawn with scroll 0.
;
; Frame timeline:
;   line 95             sprite-0 hit -> raster loop (lines 95-175)
;   after the raster    read pad, physics, traffic, sprites -> nmi_ready
;                       then build_tables for the next frame (~9.4k cycles, ~83 lines)
;   NMI (line 241)      interrupts build_tables: OAM DMA, digits, mountain scroll, audio

.include "gfx.inc"

PPUCTRL   = $2000
PPUMASK   = $2001
PPUSTATUS = $2002
OAMADDR   = $2003
PPUSCROLL = $2005
PPUADDR   = $2006
PPUDATA   = $2007
OAMDMA    = $4014
JOY1      = $4016

CTRL_BASE = %10001000      ; NMI on, sprites from pattern table 1, BG table 0, +1 increment
CTRL_DARK = %00010000      ; BG from pattern table 1: the dark road stripes
MASK_ON   = %00011110
STRIPE    = $08            ; which bit of (distance + position) picks light/dark

BTN_A      = $80
BTN_B      = $40
BTN_UP     = $08
BTN_DOWN   = $04
BTN_LEFT   = $02
BTN_RIGHT  = $01

SPR0_X = 151               ; sprite-0 hit position; sets when in the line the raster writes land
SPR0_Y = 87                ; its opaque bottom row lands on line 95
WHEEL_X = 128
WHEEL_Y = 186

; Driving, in 8.8 fixed point
SPEED_MAX     = $0300      ; 3 distance units per frame = 240 km/h on the dash
SPEED_OFFROAD = $0100
ACCEL = 4
BRAKE = 16
DRAG  = 2
MAX_CURVE = 9
LAT_LIMIT = 120            ; how far off-centre you can drive, in px at the bottom line
NUM_CARS = 2
HIT_Z    = 56              ; a car closer than this (and beside you) is a crash
CRASH_FRAMES = 40

.segment "HEADER"
    .byte "NES", $1A, 2, 1, $01, $00
    .res 8, 0

.segment "ZEROPAGE"
nmi_ready:     .res 1
frame_counter: .res 1
buttons:       .res 1
rng:           .res 1
speed_lo:      .res 1
speed_hi:      .res 1
pos_sub:       .res 1      ; distance travelled; only the low byte matters (stripes)
pos_lo:        .res 1
lat_lo:        .res 1      ; your sideways position, 8.8, px at the bottom road line
lat_px:        .res 1
curve:         .res 1      ; signed; how hard the road bends right
curve_target:  .res 1
seg_ptr:       .res 1      ; offset into `track`
seg_sub:       .res 1      ; distance left in this track segment (24-bit)
seg_lo:        .res 1
seg_hi:        .res 1
mount_sub:     .res 1      ; mountain panorama scroll (24-bit, wraps at 512)
mount_lo:      .res 1
mount_hi:      .res 1
crash_timer:   .res 1
offroad:       .res 1
passed:        .res 1
engine_hi:     .res 1      ; last value written to $4003 (rewriting it clicks)
digits:        .res 5      ; speed (3) and passed (2) tile ids for NMI
frac:          .res 1      ; raster loop: 2/3-cycle accumulator
frame_at_raster: .res 1    ; frame_counter when the last raster ran
; road table builder: running scroll S and its per-line change D (24-bit each)
s0:            .res 1
s1:            .res 1
s2:            .res 1
d0:            .res 1
d1:            .res 1
d2:            .res 1
cv_hi:         .res 1      ; sign extension of curve
; traffic
car_zs:        .res NUM_CARS   ; distance ahead, 16.8
car_zl:        .res NUM_CARS
car_zh:        .res NUM_CARS
car_x:         .res NUM_CARS   ; lane position, same units as lat_px
car_slo:       .res NUM_CARS   ; speed 8.8
car_shi:       .res NUM_CARS
car_pal:       .res NUM_CARS
; scratch
t0: .res 1
t1: .res 1
t2: .res 1
t3: .res 1
t4: .res 1
t5: .res 1
mul_a:    .res 1
mul_b:    .res 1
mul_sign: .res 1
prod_lo:  .res 1
prod_hi:  .res 1
oam_idx:  .res 1
meta_ptr: .res 2

.segment "OAM"
oam: .res 256

.segment "BSS"
scroll_tbl: .res ROAD_LINES     ; $2005 X: low byte of horizontal scroll per road line
ctrl_tbl:   .res ROAD_LINES     ; $2000: pattern table (stripe) per road line
nt_tbl:     .res ROAD_LINES     ; first $2006 write: nametable << 2
            .res 16             ; pad so lo_tbl starts on the next page (asserts below)
lo_tbl:     .res ROAD_LINES     ; second $2006 write: coarse Y low bits | coarse X
.assert >scroll_tbl = >(scroll_tbl + ROAD_LINES - 1), lderror, "scroll_tbl crosses a page"
.assert >ctrl_tbl = >(ctrl_tbl + ROAD_LINES - 1), lderror, "ctrl_tbl crosses a page"
.assert >nt_tbl = >(nt_tbl + ROAD_LINES - 1), lderror, "nt_tbl crosses a page"
.assert >lo_tbl = >(lo_tbl + ROAD_LINES - 1), lderror, "lo_tbl crosses a page"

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
    lda #$FF
:   sta oam,x
    inx
    bne :-
:   bit PPUSTATUS
    bpl :-

    jsr audio_init

    ; palettes
    bit PPUSTATUS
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

    ; both nametables ($2000-$27FF) from nametables.bin
    lda #$20
    sta PPUADDR
    lda #$00
    sta PPUADDR
    lda #<nametables
    sta meta_ptr
    lda #>nametables
    sta meta_ptr+1
    ldx #8
    ldy #0
:   lda (meta_ptr),y
    sta PPUDATA
    iny
    bne :-
    inc meta_ptr+1
    dex
    bne :-

    ; sprite 0: hidden behind the background, only there for its hit
    lda #SPR0_Y
    sta oam+0
    lda #SPR0_TILE
    sta oam+1
    lda #%00100011
    sta oam+2
    lda #SPR0_X
    sta oam+3

    jsr game_init
    jsr draw_sprites
    jsr update_digits
    jsr build_tables
    lda #1
    sta nmi_ready
    lda frame_counter
    sta frame_at_raster
    lda #CTRL_BASE
    sta PPUCTRL            ; NMI on; NMI turns rendering on

main_loop:
    ; Only poll $2002 after this frame's NMI: a $2002 read right as vblank starts
    ; would cancel the NMI. build_tables usually runs past the NMI, so this is quick.
    lda frame_at_raster
:   cmp frame_counter
    beq :-
:   bit PPUSTATUS          ; wait for the sprite-0 flag from last frame to clear...
    bvs :-
:   bit PPUSTATUS          ; ...then for this frame's hit on line 95
    bvc :-

    ; ---- raster loop: one iteration per scanline, 113 or 114 cycles ----
    ; Iteration Y runs during line 95+Y and sets up line 96+Y with the mid-frame scroll
    ; sequence $2006, $2005, $2005, $2006. The first two writes only touch the PPU's
    ; temporary address, so they can land anywhere. The last three must land in hblank:
    ;   $2000 (pattern table: affects tile fetches)   at dot >= 241
    ;   $2005 X (fine X: affects pixels immediately)  at dot >= 256
    ;   $2006 (copies the address into the PPU now)   at dot 257-320
    ; SPR0_X places them there; tools/mesen-timing.py measures it.
    ldy #0
line:
    lda nt_tbl,y           ; 4
    sta PPUADDR            ; 4
    lda line_y,y           ; 4
    sta PPUSCROLL          ; 4  Y
    ldx ctrl_tbl,y         ; 4
    lda scroll_tbl,y       ; 4
    stx PPUCTRL            ; 4  cycle 28 of the iteration
    sta PPUSCROLL          ; 4  X, cycle 32
    lda lo_tbl,y           ; 4
    sta PPUADDR            ; 4  cycle 40
    lda frac               ; 3
    clc                    ; 2
    adc #$AA               ; 2  carry 2/3 of the time:
    sta frac               ; 3
    bcs :+                 ; 2/3  ...the extra cycle makes 113.67 on average
:   bit frac               ; 3  padding
    ldx #10                ; 2
:   dex                    ; 2
    bne :-                 ; 3/2  10 * 5 - 1 = 49
    iny                    ; 2
    cpy #ROAD_LINES        ; 2
    bne line               ; 3   total 40 + 12 + 3 + 2 + 49 + 7 = 113
line_end:
    .assert >line = >line_end, error, "raster loop crosses a page: timing would drift"
    ; dashboard from line 176: scroll 0, nametable 0, pattern table 0. Same timing as a line.
    lda #0                 ; 2  (replaces the taken branch and table loads)
    sta PPUADDR            ; 4
    lda #176               ; 2
    sta PPUSCROLL          ; 4
    ldx #CTRL_BASE         ; 2
    lda #0                 ; 2
    nop                    ; 2
    nop                    ; 2
    nop                    ; 2
    nop                    ; 2
    nop                    ; 2
    stx PPUCTRL
    sta PPUSCROLL
    lda #<((176 & $F8) << 2)
    sta PPUADDR

    lda frame_counter
    sta frame_at_raster
    jsr read_pad
    jsr update_game
    jsr draw_sprites
    jsr update_digits
    lda #1
    sta nmi_ready          ; OAM and digits are ready for the next NMI
    jsr build_tables       ; ~9.4k cycles: NMI interrupts it partway, which is fine
    jmp main_loop
.endproc

.proc wait_nmi
    lda frame_counter
:   cmp frame_counter
    beq :-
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

; A = signed multiplicand, mul_b = unsigned multiplier. Out: prod_hi:prod_lo signed.
.proc mul_s8_u8
    sta mul_sign
    bpl :+
    eor #$FF
    clc
    adc #1
:   sta mul_a
    lda #0
    ldx #8
    lsr mul_a
loop:
    bcc :+
    clc
    adc mul_b
:   ror a
    ror mul_a
    dex
    bne loop
    sta prod_hi
    lda mul_a
    sta prod_lo
    lda mul_sign
    bpl done
    sec
    lda #0
    sbc prod_lo
    sta prod_lo
    lda #0
    sbc prod_hi
    sta prod_hi
done:
    rts
.endproc

.proc random                ; 8-bit Galois LFSR. Out: A
    lda rng
    asl a
    bcc :+
    eor #$1D
:   sta rng
    rts
.endproc

; ---------------------------------------------------------------------------

.proc game_init
    lda #$5A
    sta rng
    lda #0
    sta seg_ptr
    jsr load_segment
    ldx #0
    jsr spawn_car
    lda #$03               ; stagger the two cars
    sta car_zh+0
    ldx #1
    jsr spawn_car
    lda #$06
    sta car_zh+1
    rts
.endproc

; Loads the segment at seg_ptr (wrapping at the end marker).
.proc load_segment
    ldx seg_ptr
    lda track,x
    cmp #$FF
    bne :+
    ldx #0
    stx seg_ptr
    lda track,x
:   sta seg_hi
    lda track+1,x
    sta curve_target
    lda #0
    sta seg_lo
    sta seg_sub
    rts
.endproc

; X = car. Places it ahead in a random lane at a random traffic speed.
.proc spawn_car
    lda #$04               ; z = $0400: just over the horizon
    sta car_zh,x
    jsr random
    sta car_zl,x
    lda #0
    sta car_zs,x
    jsr random
    and #3
    tay
    lda lanes,y
    sta car_x,x
    jsr random
    and #$3F
    clc
    adc #$80
    sta car_slo,x          ; 0.5 - 0.75 units/frame
    lda #0
    sta car_shi,x
    jsr random
    and #1
    sta car_pal,x
    rts
.endproc

.proc update_game
    lda crash_timer
    beq :+
    dec crash_timer
:
    ; ---- speed ----
    lda buttons
    and #BTN_A | BTN_UP
    beq try_brake
    clc
    lda speed_lo
    adc #ACCEL
    sta speed_lo
    bcc limit
    inc speed_hi
    bne limit
try_brake:
    lda buttons
    and #BTN_B | BTN_DOWN
    beq coast
    lda #BRAKE
    bne slow
coast:
    lda #DRAG
slow:
    sta t0
    sec
    lda speed_lo
    sbc t0
    sta speed_lo
    lda speed_hi
    sbc #0
    sta speed_hi
    bcs limit
    lda #0                 ; don't go backwards
    sta speed_lo
    sta speed_hi
limit:
    ldx #>SPEED_MAX
    lda offroad
    beq :+
    ldx #>SPEED_OFFROAD
:   stx t0                 ; max speed, high byte (low byte is 0)
    lda speed_hi
    cmp t0
    bcc speed_ok
    bne too_fast
    lda speed_lo
    beq speed_ok
too_fast:
    sec                    ; slow down hard toward the limit
    lda speed_lo
    sbc #12
    sta speed_lo
    lda speed_hi
    sbc #0
    sta speed_hi
    cmp t0
    bcs speed_ok
    lda t0                 ; overshot: sit at the limit
    sta speed_hi
    lda #0
    sta speed_lo
speed_ok:

    ; ---- steering: faster = quicker, no steering when stopped ----
    lda speed_hi
    bne can_steer
    lda speed_lo
    cmp #$40
    bcc steer_done
can_steer:
    lda speed_hi           ; amount = $0100 + speed/2
    lsr a
    sta t1
    lda speed_lo
    ror a
    sta t0
    inc t1
    lda buttons
    and #BTN_LEFT
    beq :+
    sec
    lda lat_lo
    sbc t0
    sta lat_lo
    lda lat_px
    sbc t1
    sta lat_px
:   lda buttons
    and #BTN_RIGHT
    beq steer_done
    clc
    lda lat_lo
    adc t0
    sta lat_lo
    lda lat_px
    adc t1
    sta lat_px
steer_done:

    ; ---- curves push you outward: lat -= curve * speed_hi * 16 / 256 ----
    lda speed_hi
    asl a
    asl a
    asl a
    asl a
    sta mul_b
    lda curve
    jsr mul_s8_u8
    sec
    lda lat_lo
    sbc prod_lo
    sta lat_lo
    lda lat_px
    sbc prod_hi
    sta lat_px

    ; clamp to +-LAT_LIMIT (lat_px is signed; never gets near +-128 before this)
    lda lat_px
    bmi lat_neg
    cmp #LAT_LIMIT
    bcc lat_done
    lda #LAT_LIMIT
    sta lat_px
    lda #0
    sta lat_lo
    beq lat_done
lat_neg:
    cmp #<-LAT_LIMIT
    bcs lat_done
    lda #<-LAT_LIMIT
    sta lat_px
    lda #0
    sta lat_lo
lat_done:
    ; off the road?
    ldx #0
    lda lat_px
    bpl :+
    eor #$FF
    clc
    adc #1
:   cmp #ROAD_HALF
    bcc :+
    inx
:   stx offroad

    ; ---- travel ----
    clc
    lda pos_sub
    adc speed_lo
    sta pos_sub
    lda pos_lo
    adc speed_hi
    sta pos_lo

    sec                    ; track segment
    lda seg_sub
    sbc speed_lo
    sta seg_sub
    lda seg_lo
    sbc speed_hi
    sta seg_lo
    lda seg_hi
    sbc #0
    sta seg_hi
    bcs :+
    lda seg_ptr
    clc
    adc #2
    sta seg_ptr
    jsr load_segment
:
    ; ease the curve toward the segment's curve, every 4 frames while moving
    lda frame_counter
    and #3
    bne curve_done
    lda speed_hi
    ora speed_lo
    beq curve_done
    lda curve
    cmp curve_target
    beq curve_done
    bmi :+                 ; signed compare is fine: both are within +-MAX_CURVE
    dec curve
    jmp curve_done
:   inc curve
curve_done:

    ; ---- mountains pan on curves: mount += curve * speed_hi * 8 / 256 ----
    lda speed_hi
    asl a
    asl a
    asl a
    sta mul_b
    lda curve
    jsr mul_s8_u8
    ldx #0
    lda prod_hi
    bpl :+
    dex
:   clc
    lda mount_sub
    adc prod_lo
    sta mount_sub
    lda mount_lo
    adc prod_hi
    sta mount_lo
    txa
    adc mount_hi
    sta mount_hi

    ; ---- traffic ----
    ldx #NUM_CARS - 1
car_loop:
    sec                    ; t0:t1 = your speed - car speed (signed)
    lda speed_lo
    sbc car_slo,x
    sta t0
    lda speed_hi
    sbc car_shi,x
    sta t1
    ldy #0
    lda t1
    bpl :+
    ldy #$FF
:   sty t2                 ; sign extension
    sec                    ; car_z -= relative speed
    lda car_zs,x
    sbc t0
    sta car_zs,x
    lda car_zl,x
    sbc t1
    sta car_zl,x
    lda car_zh,x
    sbc t2
    sta car_zh,x
    bpl not_passed
    inc passed             ; it went under the dashboard: passed
    lda passed
    cmp #100
    bcc :+
    lda #99
    sta passed
:   jsr spawn_car
    jmp next_car
not_passed:
    cmp #$10               ; pulling away beyond the horizon: hold it there
    bcc :+
    lda #$0F
    sta car_zh,x
    lda #$FF
    sta car_zl,x
:
    ; crash: close, beside you, and not already crashing
    lda car_zh,x
    bne next_car
    lda car_zl,x
    cmp #HIT_Z
    bcs next_car
    lda crash_timer
    bne next_car
    sec
    lda car_x,x
    sbc lat_px
    bvs next_car           ; overflowed: far apart
    bpl :+
    eor #$FF
    clc
    adc #1
:   cmp #36
    bcs next_car
    lda #CRASH_FRAMES
    sta crash_timer
    lda car_shi,x          ; you drop to half the car's speed, so it pulls away
    lsr a
    sta speed_hi
    lda car_slo,x
    ror a
    sta speed_lo
    clc
    lda car_zl,x           ; and it gets a little room
    adc #64
    sta car_zl,x
next_car:
    dex
    bmi :+
    jmp car_loop
:   rts
.endproc

; ---------------------------------------------------------------------------
; Road tables: for each line i (0 = horizon), the 9-bit horizontal scroll is
;   S(i) = 128 + lateral(i) - curve(i)
;   lateral(i) = lat_px * (i+1)/80     (shrinks by step = lat_px * 3.25 / 256 px per line up)
;   curve(i)   = curve * k(k+1)/2 / 256, k = 79 - i
; Walking up from the bottom line, both parts fold into one running delta:
;   S -= D; D += curve      with D starting at step.
; S and D are 24-bit (8 fraction bits, 9+ integer bits). About 118 cycles per line.

.proc build_tables
    ; step = lat_px * 3.25 (in 1/256 px), sign-extended to 24 bits in d2:d1:d0
    lda lat_px
    sta t0
    ldx #0
    cmp #$80
    bcc :+
    dex
:   stx t1                 ; t1:t0 = lat_px sign-extended
    stx d2
    lda t0
    asl a
    sta t2
    lda t1
    rol a
    sta t3                 ; t3:t2 = 2 * lat
    clc
    lda t2
    adc t0
    sta d0
    lda t3
    adc t1
    sta d1                 ; 3 * lat
    lda t1
    cmp #$80
    ror a
    sta t3
    lda t0
    ror a
    sta t2
    lda t3
    cmp #$80
    ror a
    sta t3
    lda t2
    ror a                  ; t3:A = lat / 4 (arithmetic shift)
    clc
    adc d0
    sta d0
    lda t3
    adc d1
    sta d1                 ; D = 3.25 * lat

    lda #0                 ; S = 128 + lat_px at the bottom line
    sta s0
    sta s2
    lda lat_px
    clc
    adc #128
    sta s1                 ; lat_px is +-120, so this never leaves 8..248
    ldx #0
    lda curve
    bpl :+
    dex
:   stx cv_hi

    ldy #ROAD_LINES - 1
loop:
    lda s1
    sta scroll_tbl,y       ; $2005 X
    lsr a
    lsr a
    lsr a
    ora line_ylo,y
    sta lo_tbl,y           ; second $2006: coarse Y low bits | coarse X
    lda s2
    and #1                 ; bit 8 of the scroll = which nametable
    sta t0                 ; needed in $2000 too: that write reloads the nametable bits
    asl a
    asl a                  ; leaves carry clear for the adc below
    sta nt_tbl,y
    lda road_z_lo,y
    adc pos_lo
    and #STRIPE
    asl a                  ; STRIPE ($08) -> CTRL_DARK ($10)
    ora t0
    ora #CTRL_BASE
    sta ctrl_tbl,y
    clc                    ; D += curve
    lda d0
    adc curve
    sta d0
    lda d1
    adc cv_hi
    sta d1
    lda d2
    adc cv_hi
    sta d2
    sec                    ; S -= D
    lda s0
    sbc d0
    sta s0
    lda s1
    sbc d1
    sta s1
    lda s2
    sbc d2
    sta s2
    dey
    bpl loop
    rts
.endproc

; ---------------------------------------------------------------------------
; Sprites: sprite 0 stays in slot 0. Cars (nearest first), then the steering wheel.

.proc draw_sprites
    lda #4
    sta oam_idx

    ; nearest car first so it wins on scanlines with too many sprites
    ldx #0
    lda car_zh+0
    cmp car_zh+1
    bne :+
    lda car_zl+0
    cmp car_zl+1
:   bcc :+
    ldx #1
:   stx t5
    jsr draw_car
    lda t5
    eor #1
    tax
    jsr draw_car

    ; steering wheel
    lda #<wheel_center
    ldy #>wheel_center
    ldx buttons
    txa
    and #BTN_LEFT
    beq :+
    lda #<wheel_left
    ldy #>wheel_left
    bne wheel
:   txa
    and #BTN_RIGHT
    beq :+
    lda #<wheel_right
    ldy #>wheel_right
    bne wheel
:   lda #<wheel_center
wheel:
    sta meta_ptr
    sty meta_ptr+1
    lda #<WHEEL_X
    sta t0
    lda #>WHEEL_X
    sta t1
    lda #WHEEL_Y
    sta t2
    lda #2
    sta t3                 ; sprite palette 2: greys
    jsr put_meta

    ldx oam_idx            ; hide the rest
    lda #$FF
:   sta oam,x
    inx
    inx
    inx
    inx
    bne :-
    rts
.endproc

; X = car. Draws it if it is on screen.
.proc draw_car
    lda car_zh,x
    cmp #$10
    bcs hidden
    asl a
    asl a
    asl a
    asl a
    sta t0
    lda car_zl,x
    lsr a
    lsr a
    lsr a
    lsr a
    ora t0
    tay
    lda zline,y            ; which road line is it on?
    cmp #$FF
    beq hidden
    tay
    lda car_size,y
    cmp #$FF
    beq hidden
    stx t4                 ; keep the car index
    sty t2                 ; road line
    tay
    lda car_meta_lo,y
    sta meta_ptr
    lda car_meta_hi,y
    sta meta_ptr+1

    ; horizontal: 128 + (car_x - lat_px) * scale / 128 + curve * T / 256
    ldy t2
    lda road_scale,y
    sta mul_b
    sec
    lda car_x,x
    sbc lat_px
    bvc :+
    lda #$7F               ; overflowed: clamp (the car is far off to the side)
    bcc :+
    lda #$80
:   jsr mul_s8_u8
    asl prod_lo
    rol prod_hi            ; prod_hi = offset in px (signed)
    ldx #0
    lda prod_hi
    bpl :+
    dex
:   clc
    adc #128
    sta t0
    txa
    adc #0
    sta t1                 ; t1:t0 = 128 + lateral offset
    jsr curve_offset       ; A = curve offset in px for line t2 (signed)
    ldx #0
    cmp #$80
    bcc :+
    dex
:   clc
    adc t0
    sta t0
    txa
    adc t1
    sta t1

    lda t2
    clc
    adc #HORIZON
    sta t2                 ; bottom scanline of the car
    ldx t4
    lda car_pal,x
    sta t3
    jmp put_meta
hidden:
    rts
.endproc

; In: t2 = road line. Out: A = (curve * T(line)) / 256, signed. Clobbers mul_*, prod_*, t4 kept.
.proc curve_offset
    ldy t2
    lda curve_t_hi,y
    sta mul_b
    lda curve
    jsr mul_s8_u8          ; curve * T_hi: whole pixels
    lda prod_lo
    pha
    ldy t2
    lda curve_t_lo,y
    sta mul_b
    lda curve
    jsr mul_s8_u8          ; curve * T_lo: 1/256 pixels
    pla
    clc
    adc prod_hi
    rts
.endproc

; Draws the metasprite at meta_ptr with its anchor at x = t1:t0 (16-bit), y = t2,
; OR-ing palette t3 into each attribute. Skips pieces that are off the left or right edge.
.proc put_meta
    ldy #0
    lda (meta_ptr),y
    beq done
    sta mul_a              ; pieces left (mul_a is free here)
    iny
piece:
    ldx oam_idx
    beq done               ; OAM full
    lda (meta_ptr),y       ; dy
    clc
    adc t2
    sta oam+0,x
    iny
    lda (meta_ptr),y       ; tile
    sta oam+1,x
    iny
    lda (meta_ptr),y       ; attribute
    ora t3
    sta oam+2,x
    iny
    lda (meta_ptr),y       ; dx (signed)
    iny
    sta mul_b
    clc
    adc t0
    sta oam+3,x
    lda mul_b
    and #$80
    beq :+
    lda #$FF
:   adc t1
    bne skip               ; off screen horizontally
    txa
    clc
    adc #4
    sta oam_idx
    jmp next
skip:
    lda #$FF
    sta oam+0,x
next:
    dec mul_a
    bne piece
done:
    rts
.endproc

; Speed in km/h = speed * 5 / 16 (3.0 units/frame = 240), and cars passed, as tile ids.
.proc update_digits
    lda speed_lo
    sta t0
    lda speed_hi
    sta t1
    asl t0
    rol t1
    asl t0
    rol t1                 ; *4
    clc
    lda t0
    adc speed_lo
    sta t0
    lda t1
    adc speed_hi
    sta t1                 ; *5
    ldx #4
:   lsr t1
    ror t0
    dex
    bne :-                 ; /16
    lda t0
    ldx #0
    jsr to_decimal
    lda passed
    ldx #3
    jsr two_digits
    rts

to_decimal:                ; A = 0-255 -> digits[X..X+2]
    ldy #0
:   cmp #100
    bcc :+
    sbc #100
    iny
    bne :-
:   pha
    tya
    clc
    adc #DIGIT0
    sta digits,x
    pla
    inx
two_digits:                ; A = 0-99 -> digits[X..X+1]
    ldy #0
:   cmp #10
    bcc :+
    sbc #10
    iny
    bne :-
:   pha
    tya
    clc
    adc #DIGIT0
    sta digits,x
    pla
    clc
    adc #DIGIT0
    sta digits+1,x
    rts
.endproc

; ---------------------------------------------------------------------------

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
    bit PPUSTATUS
    lda #>DASH_SPEED_ADDR
    sta PPUADDR
    lda #<DASH_SPEED_ADDR
    sta PPUADDR
    lda digits+0
    sta PPUDATA
    lda digits+1
    sta PPUDATA
    lda digits+2
    sta PPUDATA
    lda #>DASH_PASSED_ADDR
    sta PPUADDR
    lda #<DASH_PASSED_ADDR
    sta PPUADDR
    lda digits+3
    sta PPUDATA
    lda digits+4
    sta PPUDATA
    lda #0
    sta nmi_ready
skip:
    ; top of the screen: the mountain panorama
    lda mount_hi
    and #1
    ora #CTRL_BASE
    sta PPUCTRL
    bit PPUSTATUS
    lda mount_lo
    sta PPUSCROLL
    lda #0
    sta PPUSCROLL
    lda #MASK_ON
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
    .byte $2A,$00,$30,$1A   ; 0 road: light grass (backdrop), asphalt, white, dark grass
    .byte $2A,$21,$0C,$1C   ; 1 sky, near hills, far mountains
    .byte $2A,$0F,$2D,$30   ; 2 dashboard: black, grey, white
    .byte $2A,$0F,$2D,$30
    .byte $2A,$16,$0F,$27   ; sprites 0: red car (body, black, lights)
    .byte $2A,$12,$0F,$27   ; 1: blue car
    .byte $2A,$0F,$10,$10   ; 2: steering wheel: outline, spokes, rim
    .byte $2A,$21,$21,$21   ; 3: sprite 0 (hidden)

lanes:
    .byte <-66, 0, 66, 0    ; lane centres (index 3 doubles the middle lane)

; Track: (length in 256-unit blocks, curve) pairs, $FF ends and loops. Positive curves bend right.
track:
    .byte 6, 0
    .byte 8, 5
    .byte 4, 0
    .byte 8, <-7
    .byte 3, 0
    .byte 10, 9
    .byte 5, <-3
    .byte 6, 0
    .byte 8, <-9
    .byte 5, 4
    .byte $FF

nametables:
    .incbin "nametables.bin"

.segment "VECTORS"
    .addr nmi, reset, irq

.segment "CHARS"
    .incbin "chr.bin"
