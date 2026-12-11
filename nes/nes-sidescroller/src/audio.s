; Tiny sound driver, called once per frame from NMI.
;   Pulse 1  : melody, 25% duty, plucky software volume decay
;   Triangle : bass, cut 2 frames before each new note so repeated notes are distinct
;   Pulse 2  : jump sound effect (rising chirp). Music never uses it, so no arbitration.
;
; Song format (music.s): pairs of (note, frames). Note 0 is a rest, SONG_LOOP jumps back
; to the start of that channel. Note constants come from build/notes.inc. The triangle
; sounds an octave below the written note.

SONG_LOOP     = $FF
PULSE_VOL_MAX = 10
PULSE_VOL_MIN = 3
TRI_GATE      = 2
SFX_FRAMES    = 14
SFX_START     = $D0        ; pulse period: lower = higher pitch
SFX_STEP      = 8

APU_PULSE1 = $4000
APU_PULSE2 = $4004
APU_TRI    = $4008
APU_STATUS = $4015

.proc audio_init
    lda #%00000111         ; enable pulse 1, pulse 2, triangle
    sta APU_STATUS
    lda #$30               ; constant volume 0: silent
    sta APU_PULSE1
    sta APU_PULSE2
    lda #$08               ; sweep off; negate set so low notes aren't muted
    sta APU_PULSE1+1
    sta APU_PULSE2+1
    lda #$80               ; triangle linear counter 0: silent
    sta APU_TRI
    lda #<song_pulse
    sta mus_ptr+0
    lda #>song_pulse
    sta mus_ptr+1
    lda #<song_triangle
    sta mus_ptr+2
    lda #>song_triangle
    sta mus_ptr+3
    lda #1                 ; the first update fetches the first note
    sta mus_timer+0
    sta mus_timer+2
    rts
.endproc

.proc audio_update
    jsr update_pulse
    jsr update_triangle
    jmp update_sfx
.endproc

; In: X = 0 (pulse) or 2 (triangle). Reads the next (note, frames) pair.
; Out: A = note, Z set for a rest.
.proc fetch_note
    lda (mus_ptr,x)
    cmp #SONG_LOOP
    bne play
    lda song_starts,x
    sta mus_ptr,x
    lda song_starts+1,x
    sta mus_ptr+1,x
    lda (mus_ptr,x)
play:
    pha
    jsr advance
    lda (mus_ptr,x)
    sta mus_timer,x
    jsr advance
    pla
    rts
advance:
    inc mus_ptr,x
    bne :+
    inc mus_ptr+1,x
:   rts
.endproc

.proc update_pulse
    dec mus_timer+0
    bne sustain
    ldx #0
    jsr fetch_note
    beq rest
    tax
    lda note_lo-1,x
    sta APU_PULSE1+2
    lda note_hi-1,x
    ora #$08               ; nonzero length-counter load (the counter is halted)
    sta APU_PULSE1+3
    lda #PULSE_VOL_MAX
    sta pulse_vol
    bne write_vol
rest:
    lda #0
    sta pulse_vol
    beq write_vol
sustain:
    lda frame_counter      ; decay one step every 4 frames
    and #3
    bne write_vol
    lda pulse_vol
    cmp #PULSE_VOL_MIN+1
    bcc write_vol
    dec pulse_vol
write_vol:
    lda pulse_vol
    ora #$70               ; duty 25%, length counter halted, constant volume
    sta APU_PULSE1
    rts
.endproc

.proc update_triangle
    dec mus_timer+2
    beq new_note
    lda mus_timer+2
    cmp #TRI_GATE
    bne done
    lda #$80               ; cut the note just before the next one
    sta APU_TRI
done:
    rts
new_note:
    ldx #2
    jsr fetch_note
    beq rest
    tax
    lda #$FF               ; linear counter held at max: sounds until we cut it
    sta APU_TRI
    lda note_lo-1,x
    sta APU_TRI+2
    lda note_hi-1,x
    ora #$08
    sta APU_TRI+3
    rts
rest:
    lda #$80
    sta APU_TRI
    rts
.endproc

.proc update_sfx
    lda sfx_request
    beq running
    lda #0
    sta sfx_request
    lda #SFX_FRAMES
    sta sfx_timer
    lda #SFX_START
    sta sfx_period
    sta APU_PULSE2+2
    lda #$08               ; period high bits 0; restarts the waveform
    sta APU_PULSE2+3
running:
    lda sfx_timer
    beq silent
    dec sfx_timer
    lda sfx_timer          ; volume falls with the timer: 13 .. 0
    ora #$B0               ; duty 50%, halted, constant volume
    sta APU_PULSE2
    lda sfx_period         ; pitch slides up
    sec
    sbc #SFX_STEP
    sta sfx_period
    sta APU_PULSE2+2
    rts
silent:
    lda #$30
    sta APU_PULSE2
    rts
.endproc
