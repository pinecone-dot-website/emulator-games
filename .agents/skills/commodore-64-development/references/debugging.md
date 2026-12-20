# Test the machine, the inputs and the pixels

## Reproduce a run

Run `make test` first. The [starter test](../templates/ca65/test.py) checks
both the CRT reset path and the PRG's BASIC line. It holds right + fire to
the far edge, releases, holds left past the opposite edge and releases again.
It compares RAM against the expected button masks, position and frame count
including wrap, then checks the sprite's rendered bounds and color. Inspect
the PNGs in `build/{pal,ntsc}/{crt,prg}/`. The art-specific thresholds in
`test.py` belong to this starter. Adapt them for a different scene.

For a custom sequence from the game directory, run `make runner` and then

```sh
roms="$HOME/Library/Application Support/VirtualC64/Roms"
build/runner/vc64-run "$roms" pal build/game.prg build/check 200 RF:58 6 L:150
```

Each step is an idle frame count or `BUTTONS:FRAMES`. Combine `U D L R F`
on joystick 2. Each step releases previous controls first. Use a generous
initial idle step for startup. For PRGs the runner first advances 180 frames,
loads through VirtualC64's PRG interface and types `RUN`. The first step
includes processing that command. CRT steps start at power-on.

Steps are numbered from zero. Each produces a PPM of the full VIC texture
and a 65536-byte dump of **physical RAM**. The checkerboard outside the
emulated raster is unused texture space. On this core the displayed texture
can trail RAM by a few frames. Hold the state stable when comparing the two.
Use a live debugger for exact raster placement, I/O, color RAM or ROM reads.
The runner doesn't record audio. Listen in the emulator when sound changes.

```sh
grep -E ' \.((px)|(buttons)|(ticks))$' build/prg.lbl
od -An -tu1 -j 49152 -N 3 build/check/1.ram   # starter $C000..$C002
python3 -c 'from PIL import Image; Image.open("build/check/1.ppm").save("build/check/1.png")'
```

For the unmodified starter, expect px 132 and buttons 24 after RF:58.
Compare tick **deltas** after boot. Absolute startup ticks can vary. Check
labels after each link before relying on fixed addresses.

## Triage

| Symptom | First check |
| --- | --- |
| BASIC READY after cartridge reset | Inspect file offset $50 for cold/warm vectors and $54 for C3 C2 CD 38 30. Check the CRT bank and line levels. |
| PRG lists correctly but SYS crashes | Strip the two-byte load address when computing file offsets. Compare the decimal SYS operand with `.start` in the PRG labels. |
| Clear screen, missing sprite | Check $D015, $D010, the pointer in the active screen page and the VIC view of the 64-byte slot. Check for a late screen clear. |
| Wrong font or garbled tiles | Decode $DD00 and $D018 together. Check for the VIC character ROM windows and for a cc65 stack crossing the charset. |
| Random cell colors | Initialize all 1000 color nibbles, mask reads with $0F and check that I/O is mapped. |
| Phantom steering | Verify joystick 2, CIA directions and keyboard scan ownership. Read one sample per update. |
| Split jumps by 256 lines | Check the write shadow for $D011 bit 7. Reading it samples the live raster. |
| Lockup after CLI | Verify IRQ entry convention, mapped vectors and acknowledgments on **each** enabled source. |
| Test never reaches the game | Check ROM paths, boot the same image interactively and inspect step 0. A custom BASIC or disk loader can require a different start sequence. |
