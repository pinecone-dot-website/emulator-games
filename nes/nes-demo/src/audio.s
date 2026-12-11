; Three-channel music driver, called from NMI. Song format: (note, frames) pairs,
; note 0 = rest, $FF = loop to the channel's start. The triangle sounds an octave lower.

SONG_LOOP = $FF

.proc audio_init
    lda #%00000111
    sta $4015
    lda #$30
    sta $4000
    sta $4004
    lda #$08
    sta $4001
    sta $4005
    lda #$80
    sta $4008
    ldx #5
:   lda song_starts,x
    sta mus_ptr,x
    dex
    bpl :-
    lda #1
    sta mus_timer+0
    sta mus_timer+2
    sta mus_timer+4
    rts
.endproc

; X = 0, 2 or 4. Out: A = note (Z set for a rest), timer reloaded.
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

.proc audio_update
    ; lead: 25% duty, volume 9 decaying to 3
    dec mus_timer+0
    bne lead_hold
    ldx #0
    jsr fetch_note
    beq lead_rest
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
    lda frame_counter
    and #3
    bne lead_out
    lda vol_lead
    cmp #4
    bcc lead_out
    dec vol_lead
lead_out:
    lda vol_lead
    ora #$70
    sta $4000

    ; arpeggio: 12.5% duty, short plucks
    dec mus_timer+2
    bne arp_hold
    ldx #2
    jsr fetch_note
    beq arp_rest
    tax
    lda note_lo-1,x
    sta $4006
    lda note_hi-1,x
    ora #$08
    sta $4007
    lda #5
    sta vol_arp
    bne arp_out
arp_rest:
    lda #0
    sta vol_arp
    beq arp_out
arp_hold:
    lda vol_arp
    beq arp_out
    dec vol_arp
arp_out:
    lda vol_arp
    ora #$30
    sta $4004

    ; bass: cut 2 frames before each note so repeats are heard separately
    dec mus_timer+4
    beq bass_new
    lda mus_timer+4
    cmp #2
    bne done
    lda #$80
    sta $4008
done:
    rts
bass_new:
    ldx #4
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

; ---- song: 8 bars, Am F C G | Am F G E, 16th = 7 frames (about 128 BPM). Original. ----
S16 = 7
E8  = 14
Q4  = 28
DQ  = 42
H2  = 56

.macro ARP n1, n2, n3, n4   ; one bar of sixteenths cycling through four notes
    .repeat 4
        .byte n1, S16, n2, S16, n3, S16, n4, S16
    .endrepeat
.endmacro
.macro BASS root, octave    ; one bar of eighths
    .repeat 4
        .byte root, E8, octave, E8
    .endrepeat
.endmacro

.segment "RODATA"
song_starts:
    .addr song_lead, song_arp, song_bass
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
song_arp:
    ARP N_A4, N_C5, N_E5, N_A5
    ARP N_F4, N_A4, N_C5, N_F5
    ARP N_C4, N_E4, N_G4, N_C5
    ARP N_G4, N_B4, N_D5, N_G5
    ARP N_A4, N_C5, N_E5, N_A5
    ARP N_F4, N_A4, N_C5, N_F5
    ARP N_G4, N_B4, N_D5, N_G5
    ARP N_E4, N_GS4, N_B4, N_E5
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
.segment "CODE"
