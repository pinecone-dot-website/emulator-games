# Emulator tests and failure isolation

## Capture a sequence

From a copied game in `zxspectrum/<name>/`, activate the [toolchain](toolchain-macos.md)
and run these commands.

```sh
make test
make test128
runner=../../.agents/skills/zx-spectrum-development/scripts/mame-run.py
python3 "$runner" build/game.z80 build/manual 15 P+SPACE:8 6 LEFT:30 6 --wav
python3 "$runner" build/ay.sna build/tone 12 SPACE:15 12 --wav
python3 "$runner" build/game.z80 --play
```

The [Python runner](../scripts/mame-run.py) reads the snapshot model
through SkoolKit. It uses MAME `spectrum` for 48K and `spec128` for 128K
with `-exp kempjoy`. Supply a standard .z80 or .sna for one of those two
models. For a TAP build the snapshot from the tape first. A 48K snapshot
runs in the 48K driver even if the source was written on a 128K.

The [Lua script](../scripts/mame-run.lua) drives input fields by port
and mask. A number alone releases all keys for that many emulated frames.
Join held keys with `+` and append `:frames`. Each step replaces the last.
Use A–Z, 0–9, CAPS, SYMBOL, SPACE, ENTER and Kempston LEFT, RIGHT, UP,
DOWN, FIRE. For example, `CAPS+5:4` presses the keyboard cursor-left
combination. `LEFT:4` drives the joystick. Allow startup time for clears.

Each completed step produces `00.png` and `00.ram`, then `01.png` and
`01.ram`, etc. Use a fresh capture directory for each plan. `--wav` records
the whole run. MAME 0.289 gave a 352×296 PNG with the active 256×192
area at (48,48). Check the crop on other builds. A frame captured during
a redraw can show earlier pixels than the current RAM. Include a few
idle frames to distinguish scanout latency from persistent trails.

## Read the state

Dumps contain the CPU-visible $4000–$FFFF. For 128K, the last 16 KiB
comes from the bank currently mapped at $C000. A visible shadow screen
can be absent from that mapping. These commands inspect the 48K test.

```sh
python3 - <<'PY'
from pathlib import Path
build = Path("build")
symbols = dict(line.split(": EQU ") for line in (build / "game.sym").read_text().splitlines())
ram = (build / "shots/01.ram").read_bytes()
for key in ("column", "fire", "ticks"):
    print(key, ram[int(symbols[key], 16) - 0x4000])
(build / "frame.scr").write_bytes(ram[:6912])
PY
```

The [48K test](../templates/sjasmplus/test.py) expects column 31 and
fire 16 at step 1. It compares the tick delta to the step duration,
including while the beeper runs. The [128K test](../templates/sjasmplus/test128.py)
expects a cyan display, $28 at $D800 and a volume byte at $A000 that
goes 0 → 15 → 0 with Space. It counts rising crossings over 100 ms.

## Narrow a failure

| Symptom | Check first |
| --- | --- |
| Tape finishes in BASIC | Inspect `tapinfo.py build/game.tap`, the end of `build/load.log` and `snapinfo.py build/game.z80`. Verify auto-start, RAMTOP and PC against `game.sym` |
| Frozen at first HALT | Inspect interrupt mode, IY, SP and whether EI executed. Use the listing to find the instruction after HALT |
| Stripes or missing sprite | Inspect bitmap and attribute addresses independently. Test y=7, 8, 63, 64. Confirm the visible bank |
| Movement only when released | Check the row mask and active-low conversion. Compare keyboard and Kempston steps separately |
| Missing ROM or input field | Check the activated Python and `mame spectrum -listslots`. The runner uses a private ROM path and ignores user INI files |
| Music changes speed with action | Compare ticks, border timing and WAV. Check for work running past the next interrupt or two writers updating one port |

For instruction tracing, inspect `trace.py --help` in the active SkoolKit
environment. For a MAME debugger session, use `-debug` on a build with
debugger support and a configured ROM path. Set a breakpoint at the
entry symbol or a write watchpoint on the first corrupt address.
