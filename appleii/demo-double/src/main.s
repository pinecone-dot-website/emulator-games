; MOO-F-O II: double lo-res (80x48) and double hi-res (140x192), 16 colours each.
; Needs a 128K Apple IIe or later. Loaded with SCENE at $2000 (aux half, then main half).
;
; Memory:  $2000-$3FFF  main+aux  DHGR page 1, on screen
;          $4000-$5FFF  main+aux  the clean picture: sprites are composed over it
;          $6000-$95FF  main+aux  this program, twice: with RAMRD on, code is fetched from aux too
;          zero page    main      every variable the aux half of a loop needs

STORE80OFF = $C000              ; writes: PAGE2 shows page 2 / PAGE2 selects aux
STORE80ON  = $C001
RDMAIN = $C002                  ; writes: which bank $0200-$BFFF is read from
RDAUX  = $C003
WRMAIN = $C004                  ; ... and written to
WRAUX  = $C005
COL80OFF = $C00C
COL80ON  = $C00D
KBD    = $C000
KBDSTRB = $C010
VBLBAR = $C019
SPKR   = $C030
TXTCLR = $C050
TXTSET = $C051
MIXCLR = $C052
PAGE1  = $C054                  ; with 80STORE on: main
PAGE2  = $C055                  ;                  aux
LORES  = $C056
HIRES  = $C057
AN3OFF = $C05E                  ; double resolution on
AN3ON  = $C05F
IOUDISON = $C07E                ; a IIc needs this before it listens to $C05E

scene  = $06                    ; 1 plasma, 2 abduction (the test watches these two)
fidx   = $07                    ; frame of the abduction / plasma frames drawn
dst    = $08
bg     = $19
ma     = $1B                    ; sprite pointers: mask and data, aux and main
da     = $1D
mm     = $CE
dm     = $EB
row    = $ED
cnt    = $EE
col    = $EF
yend   = $FA
clip   = $FB                    ; rows above this one are not drawn
width  = $FC
tmp    = $FD
b0     = $FE
b1     = $FF

.macro advance ptr
        clc
        lda ptr
        adc width
        sta ptr
        bcc *+4                 ; a label here would end the caller's @scope
        inc ptr+1
.endmacro

.segment "CODE"

start:  cld
        jsr check128
        bcc :+
        rts                     ; HELLO prints the bad news
:       jsr setup
loop:   jsr plasma
        bcs quit
        jsr abduction
        bcc loop
quit:   sta RDMAIN
        sta WRMAIN
        sta PAGE1
        sta STORE80OFF
        sta COL80OFF
        sta AN3ON
        sta LORES
        sta TXTSET
        sta KBDSTRB
        lda #99
        sta scene
        rts

; ---- C set unless this is a IIe-family machine with 64K of aux memory ----------------
check128:
        lda #1
        sta result
        lda $FBB3
        cmp #6
        bne @no
        sta STORE80ON
        sta HIRES
        sta PAGE2
        lda #$AA                ; a plain 80-column card has 1K, seen over and over:
        sta $2000               ; there $2400 is the same byte as $2000
        lda #$55
        sta $2400
        lda $2000
        ldx $2400
        sta PAGE1
        sta STORE80OFF
        sta LORES
        cmp #$AA
        bne @no
        cpx #$55
        bne @no
        dec result
@no:    lda result
        cmp #1
        rts

; ---- picture's aux half to aux $4000, program to aux $6000 -----------------------------
setup:  sta STORE80OFF
        sta WRAUX
        lda #$20
        ldy #$40
        ldx #$20
        jsr copy
        lda #$60
        tay
        ldx #$36
        jsr copy
        sta WRMAIN
        rts

; Copy X pages from page A to page Y.
copy:   sta bg+1
        sty dst+1
        ldy #0
        sty bg
        sty dst
:       lda (bg),y
        sta (dst),y
        iny
        bne :-
        inc bg+1
        inc dst+1
        dex
        bne :-
        rts

; Wait for the start of vertical blank. Gives up after about two frames, because $C019 does
; not follow the beam on a IIc.
vsync:  ldx #0
        ldy #12
@in:    lda VBLBAR
        bmi @wait
        dex
        bne @in
        dey
        bne @in
        rts
@wait:  lda VBLBAR
        bpl @done
        dex
        bne @wait
        dey
        bne @wait
@done:  rts

; Key: Z set if none. ESC gives C set.
key:    lda KBD
        bpl @none
        sta KBDSTRB
        cmp #$9B
        beq @esc
        clc
        lda #1
        rts
@esc:   sec
        lda #1
        rts
@none:  clc
        lda #0
        rts

; ======================================================================================
; Double lo-res: plasma behind a cow. colour(x,y) = ring[(a[x] + b[y]) / 16]
; ======================================================================================
PLASMA_FRAMES = 110

plasma: lda #1
        sta scene
        lda #0
        sta fidx
        sta STORE80ON
@frame: jsr waves
        jsr draw_plasma
        lda fidx                ; first frame is drawn before it is shown
        bne :+
        jsr vsync
        sta IOUDISON
        sta COL80ON
        sta AN3OFF
        sta LORES
        sta MIXCLR
        sta TXTCLR
:       inc fidx
        jsr key
        bne @out
        lda fidx
        cmp #PLASMA_FRAMES
        bcc @frame
        clc
@out:   rts

waves:  ldx t1
        ldy t2
        lda #0
        sta cnt
@x:     jsr @sum                ; block 2n: aux column n
        pha
        jsr @sum                ; block 2n+1: main column n
        sty tmp
        ldy cnt
        sta wave_main,y
        pla
        sta wave_aux,y
        ldy tmp
        inc cnt
        lda cnt
        cmp #40
        bcc @x
        ldx t3
        ldy t4
        lda #0
        sta cnt
@y:     lda sine,x
        clc
        adc sine,y
        sty tmp
        ldy cnt
        sta wave_y,y
        ldy tmp
        txa
        clc
        adc #5
        tax
        tya
        sec
        sbc #3
        tay
        inc cnt
        lda cnt
        cmp #48
        bcc @y
        lda t1
        clc
        adc #3
        sta t1
        lda t2
        sec
        sbc #5
        sta t2
        lda t3
        clc
        adc #4
        sta t3
        inc t4
        inc t4
        rts
@sum:   lda sine,x
        clc
        adc sine,y
        pha
        inx
        inx
        inx
        dey
        dey
        pla
        rts

draw_plasma:
        lda #0
        sta row
@row:   tax
        lda text_lo,x
        sta @sa+1
        sta @sm+1
        lda text_hi,x
        sta @sa+2
        sta @sm+2
        lda cow_aux_lo,x
        sta @ca+1
        lda cow_aux_hi,x
        sta @ca+2
        lda cow_main_lo,x
        sta @cm+1
        lda cow_main_hi,x
        sta @cm+2
        txa
        asl
        tax
        lda wave_y,x
        sta b0
        lda wave_y+1,x
        sta b1
        sta PAGE2
        ldx #39
@aux:   lda wave_aux,x
        tay                     ; y = a[x]; add both rows' b
        clc
        adc b0
        sta tmp
        tya
        clc
        adc b1
        tay
        lda ring_aux_hi,y
        ldy tmp
        ora ring_aux_lo,y
@ca:    ora $FFFF,x             ; white cow
@sa:    sta $FFFF,x
        dex
        bpl @aux
        sta PAGE1
        ldx #39
@main:  lda wave_main,x
        tay
        clc
        adc b0
        sta tmp
        tya
        clc
        adc b1
        tay
        lda ring_main_hi,y
        ldy tmp
        ora ring_main_lo,y
@cm:    ora $FFFF,x
@sm:    sta $FFFF,x
        dex
        bpl @main
        inc row
        lda row
        cmp #24
        bcs :+
        jmp @row
:       rts

; ======================================================================================
; Double hi-res: the abduction
; ======================================================================================
abduction:
        lda #0
        sta fidx
        lda #2
        sta scene
        jsr show_picture
        ldx #25
        jsr hold
        bne @out
@frame: jsr vsync
        lda fidx
        cmp #BEAM_ON
        beq @flip
        cmp #BEAM_OFF
        bne @draw
@flip:  jsr beam
@draw:  jsr draw_cow
        jsr draw_saucer
        jsr hum
        jsr key
        bne @undo
        inc fidx
        lda fidx
        cmp #FRAMES
        bcc @frame
        ldx #90
        jsr hold
@out:   rts
@undo:  php                     ; skipped with the beam lit: put the clean picture back
        lda fidx
        cmp #BEAM_ON
        bcc :+
        cmp #BEAM_OFF
        bcs :+
        jsr beam
:       plp
        lda #1
        rts

; Wait X frames; returns like key.
hold:   stx cnt
:       jsr vsync
        jsr key
        bne :+
        dec cnt
        bne :-
        clc
:       rts

show_picture:
        lda #0
        sta STORE80OFF          ; PAGE1 is selected, so page 1 stays on screen
        sta RDAUX               ; from here the code runs from aux
        sta WRAUX
        lda #$40
        ldy #$20
        ldx #$20
        jsr copy
        sta RDMAIN
        sta WRMAIN
        lda #$40
        ldy #$20
        ldx #$20
        jsr copy
        sta STORE80ON
        jsr vsync
        sta HIRES
        rts

; Rising hum while the cow does.
hum:    lda fidx
        cmp #BEAM_ON
        bcc @done
        cmp #BEAM_OFF
        bcs @done
        lda #0
        sec
        sbc fidx                ; shorter wait as fidx grows: higher pitch
        ldy #8
@wave:  bit SPKR
        tax
:       dex
        bne :-
        dey
        bne @wave
@done:  rts

; Toggle the beam: EOR one colour into every other row, in the clean picture, and copy those
; rows to the screen. A second call puts everything back.
beam:   lda #BEAM_TOP
        sta row
@row:   jsr rowptr
        ldx #0                  ; which colour: sky, or ground
        lda row
        cmp #BEAM_GROUND
        bcc :+
        ldx #2
:       stx tmp
        sta RDAUX
        sta WRAUX
        sta PAGE2
        ldy #BEAM_COL
@aux:   tya
        and #1
        ora tmp
        tax
        lda (bg),y
        eor beam_aux,x
        sta (bg),y
        sta (dst),y             ; 80STORE: PAGE2 decides the bank here, not WRAUX
        iny
        cpy #BEAM_COL+BEAM_W
        bcc @aux
        sta RDMAIN
        sta WRMAIN
        sta PAGE1
        ldy #BEAM_COL
@main:  tya
        and #1
        ora tmp
        tax
        lda (bg),y
        eor beam_main,x
        sta (bg),y
        sta (dst),y
        iny
        cpy #BEAM_COL+BEAM_W
        bcc @main
        lda row
        adc #1                  ; carry is set: +2
        sta row
        cmp #BEAM_END
        bcc @row
        rts

; row -> dst (screen) and bg (clean picture)
rowptr: ldx row
        lda hgr_lo,x
        sta dst
        sta bg
        lda hgr_hi,x
        sta dst+1
        ora #$40
        and #$5F                ; $2x/$3x -> $4x/$5x
        sta bg+1
        rts

draw_cow:
        ldx fidx
        lda cow_y,x
        sta row
        lda saucer_y,x          ; nothing above the saucer's lower edge
        clc
        adc #SAUCER_ROWS
        cmp #192
        bcc :+
        lda #0                  ; saucer still above the screen
:       sta clip
        ldx #0
        lda #COW_COL
        ldy #COW_BYTES
        jmp sprite

draw_saucer:
        lda #0
        sta clip
        ldx fidx
        lda saucer_y,x
        sta row
        lda saucer_c,x          ; byte column
        pha
        lda saucer_s,x          ; shift 0-6
        tax
        inx
        pla
        ldy #SAUCER_BYTES
        ; fall through

; Compose sprite X at byte column A, Y bytes wide per bank, top row in `row` (may be off the
; top of the screen, as 256 - n). Each screen byte is written once, so nothing flickers and
; no erase pass is needed: the sprite's own transparent border repairs what it left.
sprite: sta col
        sty width
        tya
        clc
        adc col
        sta yend
        lda sprite_rows,x
        sta cnt
        sec                     ; pointers minus col, so Y indexes screen and sprite alike
        lda ma_lo,x
        sbc col
        sta ma
        lda ma_hi,x
        sbc #0
        sta ma+1
        sec
        lda da_lo,x
        sbc col
        sta da
        lda da_hi,x
        sbc #0
        sta da+1
        sec
        lda mm_lo,x
        sbc col
        sta mm
        lda mm_hi,x
        sbc #0
        sta mm+1
        sec
        lda dm_lo,x
        sbc col
        sta dm
        lda dm_hi,x
        sbc #0
        sta dm+1
@row:   lda row
        cmp #192
        bcs @next
        cmp clip
        bcc @next
        jsr rowptr
        ldy col
        sta PAGE2
        sta RDAUX
@aux:   lda (bg),y
        and (ma),y
        ora (da),y
        sta (dst),y
        iny
        cpy yend
        bcc @aux
        sta RDMAIN
        sta PAGE1
        ldy col
@main:  lda (bg),y
        and (mm),y
        ora (dm),y
        sta (dst),y
        iny
        cpy yend
        bcc @main
@next:  inc row
        advance ma
        advance da
        advance mm
        advance dm
        dec cnt
        bne @row
        rts

.include "data.inc"

.segment "BSS"
result: .res 1
t1:     .res 1
t2:     .res 1
t3:     .res 1
t4:     .res 1
wave_aux:  .res 40
wave_main: .res 40
wave_y:    .res 48
