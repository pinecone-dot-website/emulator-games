# C with cc65

Use the `atari2600` target. Its stock runtime initializes TIA and supplies
startup code and vectors. The following NTSC smoke test changes the solid
background from blue to orange while the left fire button is held.
Save as `main.c` in a separate project under `atari2600/`.

```c
#include <atari2600.h>
#define IO (*(volatile struct __tia*)0)
#define WAIT(n) do { i = (n); do { IO.wsync = 0; } while (--i); } while (0)

static unsigned char i;

int main(void) {
    IO.vblank = 2;
    for (;;) {
        IO.vsync = 2;
        WAIT(3);
        IO.vsync = 0;
        IO.colubk = (IO.inpt4 & 0x80) ? 0x82 : 0x3a;
        WAIT(37);
        IO.vblank = 0;
        WAIT(192);
        IO.vblank = 2;
        WAIT(30);
    }
    return 0;
}
```

Run from that project. The intermediate assembly is useful for reviewing
exactly where each TIA access occurs.

```sh
mkdir -p build
cc65 -t atari2600 -O -o build/demo.s main.c
ca65 -t atari2600 -o build/demo.o build/demo.s
cl65 -t atari2600 -m build/demo.map -Ln build/demo.lbl -o build/demo.bin build/demo.o
python3 ../../.agents/skills/atari-2600-development/scripts/mame-run.py \
  build/demo.bin build/shots 20 F:18 8 --lines 262
```

Check `00.png`, `01.png` and `02.png` in order. In the tested cc65 2.19
build the runtime claimed $80–$99 for zero-page temporaries, `i` was at
$9A and MAME measured 262 lines between sync pulses. Recheck the map
and emitted code when changing flags or compiler. The volatile lvalue
preserves repeated stores to hardware. Only use positive byte counts in WAIT.
The image needs a timed frame loop even for a static screen.

## Growing beyond a solid screen

- Inspect `cfg/atari2600.cfg`, `include/atari2600.h`, `include/_tia.h` and
  `include/_riot.h` under `$(cl65 --print-target-path)/..`. With the default
  16-byte hardware stack allowance, variables and the downward-growing
  C software stack share the space below $F0. Check worst-case calls and
  temporaries as well as static segment sizes.
- Keep counters byte-sized. Check `demo.s` for integer promotion, library
  calls and stack adjustments. Put variable work inside a measured blanking
  interval, followed by a timer or fixed deadline.
- For a timed picture, declare `extern void picture(void);` and
  `.export _picture` in a ca65 module. Define the entry and exit phase,
  include call and return overhead and preserve runtime state. Assemble it
  separately and pass both objects to cl65. Extract only the routines and
  tables you need from the assembly template. Linking its STARTUP and
  VECTORS alongside the C runtime creates competing boot paths.
