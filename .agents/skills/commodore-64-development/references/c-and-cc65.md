# C with cc65

Use the stock `c64` target for a BASIC-startable PRG. This example checks
the standard joystick driver and changes the background while fire is held.

```c
#include <conio.h>
#include <joystick.h>

int main(void) {
    if (joy_install(joy_static_stddrv) != JOY_ERR_OK) return 1;
    clrscr();
    cputs("PORT 2");
    while (1) {
        unsigned char pad = joy_read(1);
        bgcolor(JOY_BTN_1(pad) ? COLOR_GREEN : COLOR_BLACK);
    }
}
```

Save as `main.c`. These separate steps keep assembly and objects in `build/`.

```sh
mkdir -p build
cc65 -t c64 -Oirs -o build/demo.s main.c
ca65 -t c64 -o build/demo.o build/demo.s
cl65 -t c64 -m build/demo.map -Ln build/demo.lbl -o build/demo.prg build/demo.o
```

With the starter's `make runner`, follow [debugging.md](debugging.md) using
`build/demo.prg` and steps `160 F:12 8`. Expect black, green, black.
The static driver is linked into the program. `joy_read(1)` means physical
port 2. Its masks are active high. The example polls freely for a level
test. Pace game updates with a raster edge or frame counter.

## Integrating hardware

- The stock runtime supplies the PRG header, BASIC line, C initialization,
  zero page and software stack. Don't add the assembly starter's BASIC
  stub or link the runtime with its minimal configs.
- Inspect the installed configuration with
  `cat "$(cl65 --print-target-path)/../cfg/c64.cfg"`. The local config
  defaults to $0801, `__HIMEM__ = $D000` and `__STACKSIZE__ = $0800`.
  A buffer at $C000 or a bitmap at $A000 can overlap code, BSS or stack.
  To reserve $8000 upward, for example, link with `-Wl -D,__HIMEM__=32768`
  and inspect the map and stack placement. Check CPU and VIC visibility too.
- Use `<c64.h>` for register layouts. Use volatile access for polling and
  side effects, e.g. `#define RASTER (*(volatile unsigned char*)0xD012)`.
  Keep a screen-code renderer separate from conio's cursor and scrolling.
- Use byte counters, fixed-point coordinates and row tables in hot loops.
  Check the emitted assembly for library calls. Put cycle-sensitive splits in
  ca65. Preserve the compiler's zero-page temporaries and software stack
  across interrupts. A simple handler can publish a byte counter for C to poll.
- Check the installed headers for the exact compiler ABI. A C declaration
  `extern void tick(void);` corresponds to `.export _tick` in ca65.
