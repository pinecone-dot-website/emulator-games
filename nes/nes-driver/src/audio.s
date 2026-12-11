; Sound: engine on pulse 1 (pitch follows speed), crash and off-road rumble on noise.
; Called once per frame from NMI.

.proc audio_init
    lda #%00001001         ; pulse 1 + noise
    sta $4015
    lda #$30               ; silent, constant volume, length counter halted
    sta $4000
    sta $400C
    lda #$08               ; sweep off (negate set so low notes aren't muted)
    sta $4001
    lda #$08               ; load the length counters once; they stay halted
    sta $4003
    sta $400F
    sta engine_hi
    rts
.endproc

.proc audio_update
    ; Engine: period $480 at a standstill (about 97 Hz) down to $180 at full speed.
    sec
    lda #<$0480
    sbc speed_lo
    sta $4002
    lda #>$0480
    sbc speed_hi
    ora #$08
    cmp engine_hi          ; rewriting $4003 restarts the waveform: only when it changes
    beq :+
    sta engine_hi
    sta $4003
:   lda speed_hi           ; louder as you go faster
    clc
    adc #$34               ; duty 12.5%, halted, constant volume 4-7
    sta $4000

    ; Noise: crash beats off-road rumble beats silence.
    lda crash_timer
    beq no_crash
    lsr a
    lsr a                  ; volume 10 .. 0 as the timer runs down
    ora #$30
    sta $400C
    lda crash_timer
    lsr a
    lsr a
    lsr a
    eor #$0F               ; noise pitch drops as it fades
    and #$0F
    sta $400E
    rts
no_crash:
    lda offroad
    beq quiet
    lda speed_hi
    ora speed_lo
    beq quiet
    lda #$34
    sta $400C
    lda #$0E
    sta $400E
    rts
quiet:
    lda #$30
    sta $400C
    rts
.endproc
