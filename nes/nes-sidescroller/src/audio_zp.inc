; Audio variables (zero page). Included inside main.s's ZEROPAGE segment.
mus_ptr:     .res 4        ; read pointers: +0 pulse 1 melody, +2 triangle bass
mus_timer:   .res 4        ; frames left on the current note (same +0/+2 layout)
pulse_vol:   .res 1        ; melody volume, decays while a note holds
sfx_request: .res 1        ; main sets 1 to start the jump sound; NMI clears it
sfx_timer:   .res 1
sfx_period:  .res 1
