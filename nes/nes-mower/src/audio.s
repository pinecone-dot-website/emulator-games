; Sound: mower engine (pulse 1), jingles (pulse 2), thunk on rocks (noise).

.proc audio_init
    lda #%00001011
    sta $4015
    lda #$30
    sta $4000
    sta $4004
    sta $400C
    lda #$08
    sta $4001
    sta $4005
    sta $4003
    sta $400F
    lda #0
    sta sfx_timer
    sta thunk_timer
    rts
.endproc

; A/X = jingle address (lo/hi). Format: period lo, period hi, frames; 0 frames ends.
.proc play_jingle
    sta sfx_ptr
    stx sfx_ptr+1
    lda #1
    sta sfx_timer
    rts
.endproc

.proc audio_update
    ; engine: only while playing; rough when moving
    lda state
    cmp #ST_PLAY
    bne engine_off
    lda moving
    beq idle
    lda frame_counter
    and #2
    asl a
    asl a                  ; wobble the pitch by 8
    clc
    adc #$40
    sta $4002
    lda #$0A               ; period $240ish
    sta $4003
    lda #$34
    sta $4000
    jmp jingle
idle:
    lda #$80
    sta $4002
    lda #$0B
    sta $4003
    lda #$32
    sta $4000
    jmp jingle
engine_off:
    lda #$30
    sta $4000

jingle:
    lda sfx_timer
    beq thunk
    dec sfx_timer
    bne thunk
    ldy #2
    lda (sfx_ptr),y        ; frames for the next note
    beq stop
    sta sfx_timer
    ldy #0
    lda (sfx_ptr),y
    sta $4006
    iny
    lda (sfx_ptr),y
    ora #$08
    sta $4007
    lda #$B6               ; duty 50%, volume 6
    sta $4004
    clc
    lda sfx_ptr
    adc #3
    sta sfx_ptr
    bcc thunk
    inc sfx_ptr+1
    bne thunk
stop:
    lda #$30
    sta $4004

thunk:
    lda thunk_timer
    beq quiet
    dec thunk_timer
    ora #$30
    sta $400C
    lda #$0C
    sta $400E
    rts
quiet:
    lda #$30
    sta $400C
    rts
.endproc

.segment "RODATA"
jingle_clear:              ; C5 E5 G5 C6
    .byte $D4,$00,6, $A9,$00,6, $8E,$00,6, $6A,$00,20, 0,0,0
jingle_timeup:             ; G4 E4 C4
    .byte $1C,$01,10, $52,$01,10, $AB,$01,24, 0,0,0
.segment "CODE"
