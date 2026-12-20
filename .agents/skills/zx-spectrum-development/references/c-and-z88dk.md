# C and z88dk

Use the project's existing z88dk compiler, C library and startup files.
For a new C experiment, the classic `+zx` target provides a Spectrum
runtime and a BASIC-loadable tape via `-create-app`. Check the active
installation with `zcc +zx -h`. The SjASMPlus starter is independent of z88dk.

A small display check can write a checkerboard directly to the 32×24
attribute plane. Both INK and PAPER carry the same colour, so the
existing bitmap cannot change the result.

```c
int main(void) {
    volatile unsigned char *attr = (volatile unsigned char *)0x5800;
    unsigned int i;
    for (i = 0; i < 768; ++i)
        attr[i] = ((i ^ (i >> 5)) & 1) ? 0x6d : 0x49;
    for (;;) {}
}
```

Save as `main.c` and build from a separate output directory.

```sh
mkdir -p build
(cd build && zcc +zx -m -create-app -o demo.bin ../main.c)
ls build
```

Inspect the emitted TAP with `tapinfo.py`. Check the CODE address and
entry in the map and BASIC loader. For a standard single-stage loader,
use `tap2sna.py -s ENTRY build/demo.tap build/demo.z80` with the numeric
entry substituted, then use the [runner](debugging.md). Expect alternating
bright blue and cyan cells. This optional recipe uses the
[z88dk classic target](https://github.com/z88dk/z88dk/wiki/Platform---Sinclair-ZX-Spectrum).
The automated starter tests cover assembly.

## Keep the runtime intact

- Let the C startup own the stack, BSS and return to BASIC. Check the
  map for static buffers and leave room for call depth, local arrays and
  interrupt pushes. Reserve fixed RAM before adding paging.
- Keep 16-bit loop counters for 768 cells and 6912-byte screens. Use
  byte coordinates only when clipped to their valid range. Watch for
  implicit 16-bit promotions and helper calls for division.
- Inspect generated assembly with `zcc +zx -S` before moving blits or
  input to assembly. Match the compiler's symbol spelling, argument
  order, return registers and preservation rules. Classic and new library
  examples may use different headers, compilers and calling conventions.
- Keep the ROM's IY valid during IM 1. Use volatile for state shared
  with an ISR. Protect multi-byte updates that can be interrupted.
  Count cycles in the emitted hot path before relying on raster timing.
