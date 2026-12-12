; Apple II raycasting demo: a first-person view of a grid map in hi-res, nothing else.
; Walk with I/K (or up/down arrows), turn with J/L (or left/right). ESC returns to DOS.
;
; The technique is the Genesis Wacky Cart renderer's, cut to fit a 1 MHz 6502:
; - 40 rays, one per hi-res byte column (7 pixels), across a 60-degree field of view.
; - Each ray walks the 16x16 map one grid line at a time (DDA). The distance between lines
;   comes from a 1/|cos| table, so there is no division; multiplies are quarter squares.
; - The hit distance is multiplied by the column's cos (no fisheye) and a table turns it
;   into a wall half-height in rows (0-96), mirrored about the horizon at row 96.
; - Each column has one look: wall material, which face was hit (x lines lit, y lines
;   shaded), and distance (near, mid, far). A look is one byte value per column parity,
;   since hi-res colour is a pixel pattern along the row.
; - Columns are drawn on the hidden page, then the pages flip. Each page remembers every
;   column's height and look, and a column only rewrites the rows that changed, through an
;   unrolled "sta row,y" list per page with an RTS patched in where the span ends.
;
; Any Apple II with 48K: NMOS 6502, no ROM calls, no IIe-only switches. Raw binary at $6000.

KBD      = $C000
KBDSTRB  = $C010
TXTCLR   = $C050
TXTSET   = $C051
MIXCLR   = $C052
LOWSCR   = $C054
HIRES    = $C057

HORIZON  = 96
CEIL     = $00          ; the ceiling is black
TURN     = 4            ; angle units per key press (256 to a turn)
RADIUS   = 64           ; how close (1/256 cells) the player gets to a wall
STA_ABSY = $99          ; opcode of sta abs,y
RTS_OP   = $60

; Zero page: only the locations no Apple II ROM or DOS uses, so ESC can return to DOS.
p_sql    = $06          ; -> sqrlo + a      } the quarter-square multiply's pointers;
p_sqh    = $08          ; -> sqrhi + a      } set_mul sets the low bytes, init the high
p_ngl    = $19          ; -> ngslo + 255-a
p_ngh    = $1B          ; -> ngshi + 255-a
patch    = $1D          ; the unrolled list's slot that gets the RTS
vec      = $EB          ; where fill jumps into the list
midx     = $ED          ; the ray's map cell: y*16 + x
dflags   = $EE          ; bit 7: ray goes -x, bit 6: ray goes -y
mlo      = $EF          ; low byte of a product
sxl      = $FA          ; distance along the ray to the next x line, and y line (8.8)
sxh      = $FB
syl      = $FC
syh      = $FD
dxl      = $FE          ; distance between x lines, and y lines, along the ray
dxh      = $FF
dyl      = $CE
dyh      = $CF

.macro MUL              ; a (from set_mul) * Y: low byte in mlo, high byte in A
    sec
    lda (p_sql),y
    sbc (p_ngl),y
    sta mlo
    lda (p_sqh),y
    sbc (p_ngh),y
.endmacro

.segment "BSS"
posx:    .res 1         ; 8.8: posx+1 (posx_hi) is the cell, posx the fraction
posx_hi: .res 1
posy:    .res 1
posy_hi: .res 1
heading: .res 1
back:    .res 1         ; the page being drawn: 0 = page 1, 1 = page 2
renders: .res 1         ; frames drawn (16 bits), for measuring speed
renders_hi: .res 1
col:     .res 1
dl:      .res 1         ; the hit distance (8.8)
dh:      .res 1
side:    .res 1
mat:     .res 1
nh:      .res 1         ; this column's new half-height and look byte
nb:      .res 1
oh:      .res 1         ; what this page shows there now
ob:      .res 1
f0:      .res 1         ; fill rows f0 to f1-1
f1:      .res 1
fbyte:   .res 1
t:       .res 1
t2:      .res 1
mdelta:  .res 1
nxl:     .res 1
nxh:     .res 1
oldh:    .res 80        ; per page and column: half-height and look byte on screen
oldb:    .res 80
scratch: .res 64        ; row 192's store in the unrolled lists lands here

.segment "CODE"

.proc start
    cld
    lda #>sqrlo
    sta p_sql+1
    lda #>sqrhi
    sta p_sqh+1
    lda #>ngslo
    sta p_ngl+1
    lda #>ngshi
    sta p_ngh+1
    lda #START_X
    sta posx+1
    lda #START_Y
    sta posy+1
    lda #$80
    sta posx
    sta posy
    lda #0
    sta heading
    sta renders
    sta renders+1
    ldx #79
:   sta oldh,x          ; nothing drawn yet: height 0, look 0 (no wall look is 0)
    sta oldb,x
    dex
    bpl :-
    jsr clear_pages
    bit TXTCLR
    bit MIXCLR
    bit HIRES
    bit LOWSCR
    lda #1
    sta back            ; page 1 is shown: draw on page 2

loop:
    jsr read_key
    bcs quit
    jsr cast_all
    ldx back            ; show the page just drawn, draw on the other one next
    lda LOWSCR,x
    txa
    eor #1
    sta back
    inc renders
    bne loop
    inc renders+1
    jmp loop

quit:
    bit TXTSET
    bit LOWSCR
    rts
.endproc

; One key per frame. Carry set = ESC.
.proc read_key
    lda KBD
    bpl none
    sta KBDSTRB
    and #$7F
    cmp #$1B
    beq esc
    cmp #'a'
    bcc :+
    cmp #'z'+1
    bcs :+
    and #$DF
:   cmp #'J'
    beq left
    cmp #$08
    beq left
    cmp #'L'
    beq right
    cmp #$15
    beq right
    cmp #'I'
    beq fwd
    cmp #$0B
    beq fwd
    cmp #'K'
    beq back_
    cmp #$0A
    beq back_
none:
    clc
    rts
esc:
    sec
    rts
left:
    lda heading
    sec
    sbc #TURN
    sta heading
    clc
    rts
right:
    lda heading
    clc
    adc #TURN
    sta heading
    clc
    rts
fwd:
    lda heading
    jmp walk
back_:
    lda heading
    eor #$80            ; the opposite way
walk:
    tax
    lda mvy,x
    pha
    lda mvx,x
    jsr try_x
    pla
    jsr try_y
    clc
    rts
.endproc

; Move posx by the signed step in A unless the probe a RADIUS ahead is in a wall.
.proc try_x
    sta mdelta
    ldx #0
    ora #0
    beq out
    bpl :+
    dex                 ; sign-extend the step into X
:   clc
    adc posx
    sta nxl
    txa
    adc posx+1
    sta nxh
    lda mdelta
    bmi neg
    lda nxl
    clc
    adc #RADIUS
    lda nxh
    adc #0
    jmp probe
neg:
    lda nxl
    sec
    sbc #RADIUS
    lda nxh
    sbc #0
probe:
    and #15
    sta t
    lda posy+1
    asl
    asl
    asl
    asl
    ora t
    tax
    lda map,x
    bne out
    lda nxl
    sta posx
    lda nxh
    sta posx+1
out:
    rts
.endproc

.proc try_y
    sta mdelta
    ldx #0
    ora #0
    beq out
    bpl :+
    dex
:   clc
    adc posy
    sta nxl
    txa
    adc posy+1
    sta nxh
    lda mdelta
    bmi neg
    lda nxl
    clc
    adc #RADIUS
    lda nxh
    adc #0
    jmp probe
neg:
    lda nxl
    sec
    sbc #RADIUS
    lda nxh
    sbc #0
probe:
    asl
    asl
    asl
    asl
    ora posx+1
    tax
    lda map,x
    bne out
    lda nxl
    sta posy
    lda nxh
    sta posy+1
out:
    rts
.endproc

; Point the multiply at a = A.
.proc set_mul
    sta p_sql
    sta p_sqh
    eor #$FF
    sta p_ngl
    sta p_ngh
    rts
.endproc

; Cast and draw all 40 columns on page `back`.
.proc cast_all
    ldx #0
column:
    stx col
    lda heading
    clc
    adc coloff,x
    tax                 ; the ray's angle
    lda invcos_lo,x
    sta dxl
    lda invcos_hi,x
    sta dxh
    lda dirflags,x
    sta dflags
    txa
    sec
    sbc #64             ; 1/|sin a| = 1/|cos (a-64)|
    tax
    lda invcos_lo,x
    sta dyl
    lda invcos_hi,x
    sta dyh
    lda posy+1
    asl
    asl
    asl
    asl
    ora posx+1
    sta midx

    ; Distance to the first x line: the fraction of a cell to cross, times 1/|cos|.
    lda posx
    bit dflags
    bmi :+
    eor #$FF            ; going +x: 1 - frac (as 255 - frac)
:   jsr set_mul
    ldy dxl
    MUL
    sta t
    ldy dxh
    MUL
    tax
    lda mlo
    clc
    adc t
    sta sxl
    txa
    adc #0
    sta sxh
    ; and to the first y line
    lda posy
    bit dflags
    bvs :+
    eor #$FF
:   jsr set_mul
    ldy dyl
    MUL
    sta t
    ldy dyh
    MUL
    tax
    lda mlo
    clc
    adc t
    sta syl
    txa
    adc #0
    sta syh

    ; Step to whichever line is nearer until a cell is solid.
dda:
    lda sxh
    cmp syh
    bne :+
    lda sxl
    cmp syl
:   bcs stepy
    lda sxl
    sta dl
    lda sxh
    sta dh
    clc
    lda sxl
    adc dxl
    sta sxl
    lda sxh
    adc dxh
    sta sxh
    bit dflags
    bmi xneg
    inc midx
    jmp xcell
xneg:
    dec midx
xcell:
    ldx midx
    lda map,x
    beq dda
    ldx #0
    beq hit
stepy:
    lda syl
    sta dl
    lda syh
    sta dh
    clc
    lda syl
    adc dyl
    sta syl
    lda syh
    adc dyh
    sta syh
    lda midx
    bit dflags
    bvs yneg
    clc
    adc #16
    jmp ycell
yneg:
    sec
    sbc #16
ycell:
    sta midx
    tax
    lda map,x
    beq dda
    ldx #1
hit:
    stx side
    sta mat

    ; Perpendicular distance: times the column's cos.
    ldx col
    lda colcos,x
    jsr set_mul
    ldy dl
    MUL
    sta t
    ldy dh
    MUL
    tax
    lda mlo
    clc
    adc t
    sta dl
    txa
    adc #0
    ; Half-height from the distance in 1/16 cells.
    cmp #16
    bcc :+
    lda #255
    bne have            ; always
:   asl
    asl
    asl
    asl
    sta t
    lda dl
    lsr
    lsr
    lsr
    lsr
    ora t
have:
    tax
    lda htab,x
    sta nh

    ; Look: ((material-1)*2 + side)*3 + band, two bytes each (column parity).
    ldx #0
    cmp #NEAR_H
    bcs band
    inx
    cmp #MID_H
    bcs band
    inx
band:
    stx t
    lda mat
    sec
    sbc #1
    asl
    ora side
    sta t2
    asl
    adc t2              ; carry is clear: the values are small
    adc t
    asl
    sta t2
    lda col
    and #1
    ora t2
    tax
    lda lookb,x
    sta nb

    jsr draw_col
    ldx col
    inx
    cpx #40
    beq :+
    jmp column
:   rts
.endproc

; Bring column `col` of page `back` from (oh, ob) to (nh, nb), touching only what changed.
.proc draw_col
    lda col
    ldx back
    beq :+
    clc
    adc #40
:   tax
    lda oldh,x
    sta oh
    lda oldb,x
    sta ob
    lda nh
    sta oldh,x
    lda nb
    sta oldb,x
    cmp ob
    beq same
    lda #HORIZON        ; a new look: redraw the whole wall
    sec
    sbc nh
    sta f0
    lda #HORIZON
    clc
    adc nh
    sta f1
    lda nb
    jsr fill
    lda oh
    cmp nh
    beq done
    bcs shrink          ; it was taller: clear what's left above and below
done:
    rts
same:
    lda nh
    cmp oh
    beq done
    bcc shrink
    lda #HORIZON        ; taller: add rows above and below
    sec
    sbc nh
    sta f0
    lda #HORIZON
    sec
    sbc oh
    sta f1
    lda nb
    jsr fill
    lda #HORIZON
    clc
    adc oh
    sta f0
    lda #HORIZON
    clc
    adc nh
    sta f1
    lda nb
    jmp fill
shrink:
    lda #HORIZON
    sec
    sbc oh
    sta f0
    lda #HORIZON
    sec
    sbc nh
    sta f1
    lda #CEIL
    jsr fill
    lda #HORIZON
    clc
    adc nh
    sta f0
    lda #HORIZON
    clc
    adc oh
    sta f1
    jmp ffill
.endproc

; Store A in rows f0..f1-1 of column `col` on page `back`: patch an RTS into the unrolled
; list at row f1, jump in at row f0, then put the store back.
.proc fill
    sta fbyte
    lda f0
    cmp f1
    bcs out
    ldx f1
    lda back
    bne page2
    lda code1lo,x
    sta patch
    lda code1hi,x
    sta patch+1
    ldx f0
    lda code1lo,x
    sta vec
    lda code1hi,x
    sta vec+1
    jmp go
page2:
    lda code2lo,x
    sta patch
    lda code2hi,x
    sta patch+1
    ldx f0
    lda code2lo,x
    sta vec
    lda code2hi,x
    sta vec+1
go:
    ldy #0
    lda #RTS_OP
    sta (patch),y
    ldy col
    lda fbyte
    jsr jump
    ldy #0
    lda #STA_ABSY
    sta (patch),y
out:
    rts
jump:
    jmp (vec)
.endproc

; Restore the floor in rows f0..f1-1 (96-192) of column `col` on page `back`, the same way
; as fill but through the floor lists, where every row loads its own byte.
.proc ffill
    lda f0
    cmp f1
    bcs out
    sec
    lda f1
    sbc #HORIZON
    tax
    lda back
    bne page2
    lda flo1lo,x
    sta patch
    lda flo1hi,x
    sta patch+1
    lda f0
    sec
    sbc #HORIZON
    tax
    lda flo1lo,x
    sta vec
    lda flo1hi,x
    sta vec+1
    jmp go
page2:
    lda flo2lo,x
    sta patch
    lda flo2hi,x
    sta patch+1
    lda f0
    sec
    sbc #HORIZON
    tax
    lda flo2lo,x
    sta vec
    lda flo2hi,x
    sta vec+1
go:
    ldy #0
    lda (patch),y
    sta fbyte           ; the slot's opcode (lda #): put back afterwards
    lda #RTS_OP
    sta (patch),y
    ldy col
    jsr jump
    ldy #0
    lda fbyte
    sta (patch),y
out:
    rts
jump:
    jmp (vec)
.endproc

; Black both pages, then the floor (rows 96-191) on each.
.proc clear_pages
    lda #0
    sta patch
    tay
    ldx #$20
    stx patch+1
:   sta (patch),y
    iny
    bne :-
    inc patch+1
    ldx patch+1
    cpx #$60
    bne :-
    lda #0
    sta back
pages:
    ldy #0
cols:
    sty col
    lda #HORIZON
    sta f0
    lda #192
    sta f1
    jsr ffill
    ldy col
    iny
    cpy #40
    bne cols
    lda back
    eor #1
    sta back
    bne pages
    rts
.endproc

; The unrolled column writers: one sta abs,y per hi-res row, for each page. Row 192's
; slot is a harmless store so that patching it with an RTS (and restoring it) is safe.
.define ROWADDR(r) ($2000 + ((r) .mod 8) * $400 + (((r) / 8) .mod 8) * $80 + ((r) / 64) * $28)
rows1:
.repeat 192, I
    sta 0 + ROWADDR(I), y
.endrepeat
    sta scratch, y
    rts
rows2:
.repeat 192, I
    sta $2000 + ROWADDR(I), y
.endrepeat
    sta scratch, y
    rts

.segment "RODATA"
code1lo:
.repeat 193, I
    .byte <(rows1 + I * 3)
.endrepeat
code1hi:
.repeat 193, I
    .byte >(rows1 + I * 3)
.endrepeat
code2lo:
.repeat 193, I
    .byte <(rows2 + I * 3)
.endrepeat
code2hi:
.repeat 193, I
    .byte >(rows2 + I * 3)
.endrepeat

; Generated tables and floor writers (last: its CODE must not land on the entry point).
.include "tables.inc"
