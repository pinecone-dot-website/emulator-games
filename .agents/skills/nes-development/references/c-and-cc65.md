# C on the NES (cc65 and neslib)

Sources:

- nes-starter-kit guide: `section_1/nes_miscellany.md`, `section_4/performance.md`, `section_5/writing_assembly_functions.md`.
- Shiru's "Programming NES games in C": https://shiru.untergrund.net/articles/programming_nes_games_in_c.htm
- cc65 coding hints: https://cc65.github.io/doc/coding.html
- nesdoug's C tutorial series: https://nesdoug.com/ (the best step-by-step neslib walkthrough, with NROM and MMC1 templates)

## Toolchain shape

`cc65` compiles `.c` to `.s`. `ca65` assembles to `.o`. `ld65` links with a `.cfg` memory map into `.nes`. `cl65` drives all three. Use the `nes` target only for the CPU type. Real projects ship their own `crt0` and linker config (neslib provides one), not cc65's stock NES runtime.

```sh
cc65 -Oirs --target nes -g src/main.c -o build/main.s
ca65 --target nes -g build/main.s -o build/main.o
ca65 --target nes -g src/crt0.s  -o build/crt0.o
ld65 -C nrom.cfg -o game.nes --dbgfile game.dbg build/crt0.o build/main.o nes.lib
```

`-Oirs` = optimize, inline, register variables, static locals. `--dbgfile` gives Mesen source-level debugging. Read the generated `.s`: each C line appears as a comment above its assembly, which is the fastest way to see what a construct costs.

## Performance and size rules

From the starter kit's performance chapter and Shiru. These are not style preferences: cc65 output for the "normal" C way is several times bigger and slower.

1. **`unsigned char` everywhere.** `int` doubles every operation. Signed math is slower.
2. **Globals over locals and parameters.** cc65 locals and arguments live on a software stack accessed through pointers. Parameters are slow, and every extra one is slower. `void f(void)` reading globals is fastest. Write `(void)`, not `()`.
3. **Zero page for hot variables.** In plain cc65 use `#pragma bss-name(push, "ZEROPAGE")` ... `#pragma bss-name(pop)` and declare them `extern` with `#pragma zpsym("name")` elsewhere. The starter kit wraps this as `ZEROPAGE_DEF(type, name)` and `ZEROPAGE_EXTERN`.
4. **Struct-of-arrays, not array-of-structs.** `enemy_x[i]` beats `enemies[i].x` (no multiply). Keep each array under 256 bytes so indexing stays 8-bit.
5. **Powers of two.** Index with `i << 3`, not `i * 5`. Shift instead of multiply or divide.
6. **`++i`, not `i++`,** when the value isn't used.
7. **`const` all tables.** Non-const initialized data is copied into the 2 KB of RAM at startup.
8. **Reuse temporaries with `#define` aliases** (`#define enemyIndex tempChar1`). Never use those temporaries in NMI code, and keep aliases local to functions called from the main loop.
9. **Spread work across frames.** For example, update even-numbered objects on even frames (the starter kit's `everyOtherCycle`).
10. **Split long expressions.** ca65 has choked on very long generated lines (`Error: ':' expected` in a `.s` file). Break the C call across lines.

## neslib API (Shiru's library, used by the starter kit and nesdoug)

Rendering and frame:

- `ppu_off()` / `ppu_on_all()` / `ppu_on_bg()` / `ppu_on_spr()` / `ppu_mask(m)`: switch rendering. Off is required for bulk `vram_*` writes. `ppu_off` waits for the next NMI.
- `ppu_wait_nmi()`: end of frame. Waits for NMI, which uploads OAM, palette and the update buffer.
- `ppu_system()`: 0 = PAL, nonzero = NTSC.

Palettes: `pal_all(p32)`, `pal_bg(p16)`, `pal_spr(p16)`, `pal_col(index, color)`, `pal_bright(0..8)` (4 = normal, for fades).

Sprites:

- `oam_clear()`.
- `sprid = oam_spr(x, y, tile, attr, sprid)`: returns the next OAM offset (+4).
- `sprid = oam_meta_spr(x, y, sprid, data)`: metasprite data is `dx, dy, tile, attr` per entry, terminated by `128`.
- `oam_hide_rest(sprid)` and `oam_size(0|1)` (8x8 or 8x16).
- Attribute flags: `OAM_FLIP_H`, `OAM_FLIP_V`, `OAM_BEHIND`.

Input: `pad_poll(0|1)` reads the pad and returns held buttons. `pad_trigger(pad)` returns newly pressed buttons. `pad_state(pad)` returns the last poll. Constants: `PAD_A`=`0x01`, `PAD_B`, `PAD_SELECT`, `PAD_START`, `PAD_UP`, `PAD_DOWN`, `PAD_LEFT`, `PAD_RIGHT`=`0x80`.

VRAM with rendering off:

- `vram_adr(NTADR_A(x, y))`, `vram_put(b)`, `vram_fill(b, len)`, `vram_write(src, len)`, `vram_read(dst, len)`.
- `vram_unrle(data)`: decompress RLE nametables exported by NES Screen Tool or NEXXT.
- `vram_inc(0|1)`: +1 or +32 per write.

VRAM with rendering on: `set_vram_update(buf)` registers a buffer that NMI uploads every frame (format in `frame-and-nmi.md`, flags `NT_UPD_HORZ`, `NT_UPD_VERT`, `NT_UPD_EOF`). Pass `NULL` to stop. `flush_vram_update(buf)` applies a buffer immediately, with rendering off.

Scrolling and splits:

- `scroll(x, y)`.
- `split(x, y)`: waits for sprite 0 hit, then scrolls. Needs sprite 0 placed over opaque background.
- `bank_bg(0|1)` and `bank_spr(0|1)` choose pattern tables.

Misc:

- `rand8()`, `rand16()`, `set_rand(seed)`.
- `delay(frames)`.
- `memcpy` and `memfill`: neslib's own, faster than libc.
- For cc65's own library (`rand`, `mul40`, `decompress_lz4`, `nes.h`, ...) and what each call costs in ROM and cycles, see `cc65-library.md`.
- `NTADR_A..D(x, y)`, `MSB(x)`, `LSB(x)`.

Audio (FamiTone2 build): `music_play(n)`, `music_stop()`, `music_pause(0|1)`, `sfx_play(sfx, channel)`. The starter kit's build swaps in a FamiTracker driver with the same names.

Typical frame:

```c
void main(void) {
    ppu_off();
    pal_bg(palette_bg);
    pal_spr(palette_spr);
    vram_adr(NAMETABLE_A);
    vram_unrle(level_rle);
    ppu_on_all();
    while (1) {
        ppu_wait_nmi();          // vblank: previous frame's OAM and updates go up here
        pad = pad_poll(0);
        update_player();
        sprid = 0;
        sprid = oam_meta_spr(player_x, player_y, sprid, player_meta);
        oam_hide_rest(sprid);
    }
}
```

## Calling assembly from C

Hot loops are where hand assembly pays. For tricks that make it faster or smaller, see `6502-optimisations.md`.

```c
// header
unsigned char __fastcall__ get_frame(void);
void __fastcall__ set_seed(unsigned int seed);
```

```asm
.export _get_frame, _set_seed      ; C names get a leading underscore
.importzp sp                       ; cc65 software stack pointer, if you pop args
_get_frame:
    lda FRAME_COUNTER              ; 8-bit return in A (16-bit: low in A, high in X)
    ldx #0
    rts
_set_seed:                         ; with __fastcall__, the LAST argument arrives in A/X
    sta RAND_SEED
    stx RAND_SEED+1
    rts                            ; earlier arguments: pull with popa / popax
```

- Only mark assembly functions `__fastcall__`, not C ones.
- The C-side symbol for an assembly label `_foo` is `foo`. To reach a C global from assembly, `.import _myGlobal`.
- In Mesen watch expressions, C variables also carry the underscore: `[_controllerState]`.

## Common link errors

- `Unresolved external _x referenced in temp/foo.s`: there is an `extern` (or `ZEROPAGE_EXTERN`) with no matching definition in any `.c` or `.s` file.
- `Call to undefined function 'f'`: a header is missing. If it's a banked function in the starter kit, call it through `banked_call`.
- `Memory area overflow in 'ROM_03'`: that bank is full. See `starter-kit-engine.md` for how to move code between banks.
