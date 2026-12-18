; Called at 60 Hz after sound effects. Pulse 1 yields to effects, triangle plays
; bass. The menus also use pulse 2 for a short doubling voice and noise for drums.
; The engine and scrapes own those two channels throughout a race.
; Stream: (note, frames) pairs, 0 rests, $FF loops to the start of this voice.
SONG_LOOP = $FF
TITLE_SONG = 3
DRIVER_SONG = 4
TRACK_SONG = 5

; A = song index. Called with NMI off when changing screens.
.proc music_start
    sta song_id
    tay
    lda duty,y
    sta lead_duty
    lda #0
    sta vol_lead
    sta beat
    lda #1
    sta beat_timer
    sta mus_timer
    sta mus_timer+2
    lda #$80
    sta bass_gate
    sta $4008
    lda #$30
    sta $4004
    sta $400C
    tya
    asl a
    asl a
    tay
    ldx #0
:   lda song_starts,y
    sta mus_ptr,x
    sta mus_loop,x
    iny
    inx
    cpx #4
    bne :-
    rts
.endproc

; X = 0 (lead) or 2 (bass). Out: A = note (Z set for a rest), the timer reloaded. Y kept.
.proc fetch_note
    lda (mus_ptr,x)
    cmp #SONG_LOOP
    bne :+
    lda mus_loop,x
    sta mus_ptr,x
    lda mus_loop+1,x
    sta mus_ptr+1,x
    lda (mus_ptr,x)
:   pha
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

.proc music_update
    lda menu
    beq lead
    jsr menu_beat
lead:
    dec mus_timer
    bne lead_hold
    ldx #0
    jsr fetch_note
    beq lead_rest
    ldy sfx_ptr+1          ; an effect playing: this note's lost under it
    bne lead_rest
    tax
    lda note_lo-1,x
    sta $4002
    lda note_hi-1,x
    ora #$08
    sta $4003
    lda #9
    sta vol_lead
    bne lead_out
lead_rest:
    lda #0
    sta vol_lead
    beq lead_out
lead_hold:
    lda nmi_count
    and #3
    bne lead_out
    lda vol_lead
    cmp #4
    bcc lead_out
    dec vol_lead
lead_out:
    lda sfx_ptr+1
    bne bass
    lda vol_lead
    ora lead_duty
    sta pulse_gate
    sta $4000

    ; the bass: cut 2 frames before each note so repeats are heard separately
bass:
    dec mus_timer+2
    beq bass_new
    lda mus_timer+2
    cmp #2
    bne done
    lda #$80
    sta bass_gate
    sta $4008
done:
    rts
bass_new:
    ldx #2
    jsr fetch_note
    beq bass_rest
    tax
    lda #$FF
    sta bass_gate
    sta $4008
    lda note_lo-1,x
    sta $400A
    lda note_hi-1,x
    ora #$08
    sta $400B
    lda menu
    beq done
    lda #$B4               ; soft, one octave above the triangle
    sta $4004
    lda note_lo-1,x
    sta $4006
    lda note_hi-1,x
    ora #$08
    sta $4007
    rts
bass_rest:
    lda #$80
    sta bass_gate
    sta $4008
    rts
.endproc

; Hiss on the offbeats, backbeat on 2 and 4. Hardware envelope decays.
.proc menu_beat
    dec beat_timer
    beq hit
    lda beat_timer
    cmp #6
    bne done
    lda #$30
    sta $4004
done:
    rts
hit:
    ldx song_id
    lda tempo-TITLE_SONG,x
    sta beat_timer
    lda beat
    and #7
    tax
    inc beat
    lda #$20
    sta $400C
    lda drums,x
    sta $400E
    lda #$08
    sta $400F
    rts
.endproc

; ---- Moonlight Mile, from nes-demo: 8 bars, Am F C G | Am F G E, 16th = 7 frames (about 128 BPM) ----
E8  = 14
Q4  = 28
DQ  = 42
H2  = 56

.macro BASS root, octave    ; one bar of eighths
    .repeat 4
        .byte root, E8, octave, E8
    .endrepeat
.endmacro

.pushseg
.segment "RODATA"
song_starts:
    .addr sunday_lead, sunday_bass, song_lead, song_bass, zigzag_lead, zigzag_bass
    .addr title_lead, title_bass, driver_lead, driver_bass, track_lead, track_bass
duty:  .byte $B0,$70,$30,$70,$B0,$70
tempo: .byte 12,16,13
drums: .byte 12,2,7,2,12,2,7,3
song_lead:
    .byte N_A4,Q4, N_C5,E8, N_E5,E8, N_A5,Q4, N_G5,Q4
    .byte N_F5,DQ, N_E5,E8, N_C5,Q4, N_A4,Q4
    .byte N_G4,Q4, N_C5,E8, N_E5,E8, N_G5,Q4, N_E5,Q4
    .byte N_D5,H2, N_B4,Q4, N_G4,Q4
    .byte N_A4,E8, N_C5,E8, N_E5,E8, N_A5,E8, N_C6,Q4, N_B5,Q4
    .byte N_A5,Q4, N_F5,Q4, N_C5,Q4, N_F5,Q4
    .byte N_G5,Q4, N_D5,Q4, N_B4,Q4, N_D5,Q4
    .byte N_GS5,H2, N_E5,Q4, N_B4,Q4
    .byte SONG_LOOP
song_bass:
    BASS N_A2, N_A3
    BASS N_F2, N_F3
    BASS N_C3, N_C4
    BASS N_G2, N_G3
    BASS N_A2, N_A3
    BASS N_F2, N_F3
    BASS N_G2, N_G3
    BASS N_E2, N_E3
    .byte SONG_LOOP
.popseg
