; Song: 8 bars in C major (C - Am - F - G, twice), about 128 BPM. Original tune.
; Each entry is note, frames. At 60 fps: eighth = 14, quarter = 28.

E8 = 14
Q4 = 28
DQ = 42
H2 = 56
REST = 0

.segment "RODATA"
song_starts:
    .addr song_pulse, song_triangle

song_pulse:
    .byte N_E4,Q4, N_G4,E8, N_C5,E8, N_B4,Q4, N_G4,Q4          ; C
    .byte N_A4,Q4, N_C5,E8, N_E5,E8, N_D5,DQ, REST,E8          ; Am
    .byte N_C5,E8, N_A4,E8, N_F4,Q4, N_A4,E8, N_C5,E8, N_F5,Q4 ; F
    .byte N_E5,E8, N_D5,E8, N_B4,Q4, N_G4,H2                   ; G
    .byte N_E4,E8, N_G4,E8, N_C5,E8, N_E5,E8, N_D5,Q4, N_C5,Q4 ; C
    .byte N_A4,Q4, N_E5,Q4, N_C5,E8, N_B4,E8, N_A4,Q4          ; Am
    .byte N_F4,E8, N_A4,E8, N_C5,E8, N_F5,E8, N_E5,Q4, N_D5,Q4 ; F
    .byte N_D5,Q4, N_B4,Q4, N_G4,H2                            ; G
    .byte SONG_LOOP

; Root and octave in eighth notes. Written an octave up: the triangle sounds it lower.
.macro BASS_BAR root, octave
    .repeat 4
        .byte root, E8, octave, E8
    .endrepeat
.endmacro

song_triangle:
    BASS_BAR N_C3, N_C4
    BASS_BAR N_A2, N_A3
    BASS_BAR N_F2, N_F3
    BASS_BAR N_G2, N_G3
    BASS_BAR N_C3, N_C4
    BASS_BAR N_A2, N_A3
    BASS_BAR N_F2, N_F3
    BASS_BAR N_G2, N_G3
    .byte SONG_LOOP

.segment "CODE"
