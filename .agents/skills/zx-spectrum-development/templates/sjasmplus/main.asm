; 48K Spectrum. CLEAR 32767 : LOAD "" CODE : RANDOMIZE USR 32768
        org $8000
start:
        di
        ld sp,$ff00             ; standalone, never returns to BASIC
        xor a
        out ($fe),a
        ld hl,$4000
        ld de,$4001
        ld bc,6143
        ld (hl),a
        ldir
        ld hl,$5800
        ld de,$5801
        ld bc,767
        ld (hl),$45             ; bright cyan on black
        ldir

        ; Sparse starfield in the upper two thirds.
        ld hl,$4000
        ld b,64
        ld de,61
.stars: ld (hl),$10
        add hl,de
        djnz .stars
        ld hl,$5aa0             ; paper stripes below the flight path
        ld b,32
.stripe:
        ld (hl),$48
        inc hl
        djnz .stripe
        im 1                    ; ROM keyboard scan needs intact system variables
        ei
frame:
        halt
        ld hl,ticks
        inc (hl)
        ld a,(column)
        ld c,a
        ld hl,blank
        call draw

        ; Combine active-high Kempston with active-low O, P and Space.
        in a,($1f)
        cp $20                  ; ignore open bus values with upper bits set
        jr c,.joy
        xor a
.joy:   and $13
        ld d,a
        ld a,$df
        in a,($fe)
        cpl
        and 3
        or d
        ld d,a
        ld a,$7f
        in a,($fe)
        rra
        jr c,.move
        set 4,d
.move:  ld a,d
        and 3
        cp 1
        jr nz,.left
        ld a,c
        cp 31
        jr z,.paint
        inc c
        jr .paint
.left:  cp 2
        jr nz,.paint
        ld a,c
        or a
        jr z,.paint
        dec c
.paint: ld a,c
        ld (column),a
        ld a,d
        and $10
        ld (fire),a
        ld hl,ship
        jr z,.draw
        ld hl,boost
.draw:  call draw
        ld hl,$5a60             ; attributes for character row 19
        ld b,0
        add hl,bc
        ld a,(fire)
        or a
        ld (hl),$47
        jp z,frame
        ld (hl),$46
        ld e,8                  ; eight edges, finish with speaker low
        xor a
.beep:  xor $10
        out ($fe),a
        ld b,70
.delay: djnz .delay
        dec e
        jr nz,.beep
        jp frame

; HL points to eight rows. Preserve C (column). Y=152 starts at $5060.
draw:
        ld d,$50
        ld a,$60
        add a,c
        ld e,a
        ld b,8
.row:   ld a,(hl)
        ld (de),a
        inc hl
        inc d
        djnz .row
        ret

ship:   db $18,$18,$3c,$24,$66,$ff,$81,$00
boost:  db $18,$18,$3c,$24,$66,$ff,$99,$18
blank:  ds 8,0
column: db 15
fire:   db 0
ticks:  db 0
        assert $ <= $f000       ; room for the stack
