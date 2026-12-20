; 128K smoke test. No ROM services or interrupts. Keep code and SP in bank 2.
        device zxspectrum128
        org $8000
start:  di
        ld sp,$bff0
        ld bc,$7ffd
        ld a,$17        ; map bank 7 for writes, still display bank 5
        out (c),a
        ld hl,$d800
        ld de,$d801
        ld bc,767
        ld (hl),$28     ; cyan paper, black ink
        ldir
        ld bc,$7ffd
        ld a,$1f        ; show bank 7
        out (c),a
        ld a,0
        ld e,252        ; 12-bit period for A4
        call ay_write
        ld a,1
        ld e,0
        call ay_write
        ld a,7
        ld e,$3e        ; tone A only, I/O port A set to input
        call ay_write
; Poll Space and write volume only on changes. Start with an invalid value.
        ld a,$ff
        ld ($a000),a
        ld hl,$a000
loop:   ld a,$7f
        in a,($fe)
        cpl
        and 1
        neg
        and 15
        cp (hl)
        jr z,loop
        ld (hl),a
        ld e,a
        ld a,8
        call ay_write
        jr loop
ay_write:
        ld bc,$fffd
        out (c),a
        ld b,$bf
        out (c),e
        ret
        savesna "build/ay.sna",start
