; Moonlight Mile's music: the song from ../nes-demo (src/audio.s), its lead and bass. Its third
; part, the arpeggio, was on pulse 2: here that's the engine, and the engine's pitch is the
; speedometer you hear, so it stays. The lead shares pulse 1 with the sound effects: an effect
; has the channel while it plays, and the lead comes back with its next note. The bass is the
; triangle (an octave below the same period). Called from the race's NMI, after sfx_update.
; Song format: (note, frames) pairs, note 0 = rest, $FF = back to the part's start.

SONG_LOOP = $FF

; Starts the track's music, if it has some (lv_music), or silences it.
.proc music_start
    lda #0
    sta mus_on
    sta vol_lead
    lda #$80               ; the triangle quiet
    sta $4008
    lda lv_music           ; (the track's: Moonlight Mile's)
    beq done
    ldx #3
:   lda song_starts,x
    sta mus_ptr,x
    dex
    bpl :-
    lda #1
    sta mus_timer+0
    sta mus_timer+2
    sta mus_on
done:
    rts
.endproc

; X = 0 (lead) or 2 (bass). Out: A = note (Z set for a rest), the timer reloaded. Y kept.
.proc fetch_note
    lda (mus_ptr,x)
    cmp #SONG_LOOP
    bne :+
    lda song_starts,x
    sta mus_ptr,x
    lda song_starts+1,x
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
    lda mus_on
    bne :+
    rts
    ; the lead: 25% duty, volume 9 decaying to 3
:   dec mus_timer+0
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
    ora #$70
    sta $4000

    ; the bass: cut 2 frames before each note so repeats are heard separately
bass:
    dec mus_timer+2
    beq bass_new
    lda mus_timer+2
    cmp #2
    bne done
    lda #$80
    sta $4008
done:
    rts
bass_new:
    ldx #2
    jsr fetch_note
    beq bass_rest
    tax
    lda #$FF
    sta $4008
    lda note_lo-1,x
    sta $400A
    lda note_hi-1,x
    ora #$08
    sta $400B
    rts
bass_rest:
    lda #$80
    sta $4008
    rts
.endproc

; ---- the song: 8 bars, Am F C G | Am F G E, 16th = 7 frames (about 128 BPM) ----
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
    .addr song_lead, song_bass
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
