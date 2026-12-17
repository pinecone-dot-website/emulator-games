#!/usr/bin/env python3
"""Run the MMC5 test ROM in Mesen's headless test runner and check it.

  python3 tools/check.py ROM LABELS OUTDIR

Checks:
  - every register self-test in RAM passed (res, all_ok);
  - two scanline IRQs per frame, at the lines in main.s, and the PPU dot each one fires on;
  - $5204 status: pending + in-frame inside the IRQ, in-frame clear in NMI;
  - the IRQ handler's $2001 and $5105 writes land on the expected scanlines.
Saves a screenshot to OUTDIR/screen.png. Exits non-zero on any failure.
"""
import os
import re
import subprocess
import sys
import tempfile

MESEN = os.environ.get("MESEN", "/Applications/Mesen.app/Contents/MacOS/Mesen")
IRQ_LINE1, IRQ_LINE2 = 184, 208
NUM_TESTS = 11
TESTS = ["PRG mode 3 (8K)", "PRG mode 2 (16K+8K)", "PRG mode 1 (16K)", "PRG mode 0 (32K)",
         "PRG-RAM 4 pages", "PRG-RAM write protect", "PRG-RAM at $8000", "ExRAM %10 R/W",
         "ExRAM %11 read-only", "multiplier", "CHR bank units"]
FIRST, LAST = 60, 63          # frames to log IRQs and writes for
SHOT_FRAME = 90


def main(rom, labels_path, outdir):
    labels = {}
    for line in open(labels_path):
        m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
        if m:
            labels[m.group(2)] = int(m.group(1), 16)
    peek = {n: labels[n] for n in ("res", "all_ok", "obs_exram_vbl", "irq_count_last",
                                    "irq_stat1", "irq_stat2", "nmi_stat", "frame")}
    lua = f'''
local frame = 0
local peek = {{ {", ".join(f'{{"{n}",{a}}}' for n, a in peek.items())} }}
emu.addEventCallback(function()
  if frame >= {FIRST} and frame <= {LAST} then
    local s = emu.getState()
    print(string.format("IRQ %d %d %d", frame, s["ppu.scanline"], s["ppu.cycle"]))
  end
end, emu.eventType.irq)
local function onwrite(addr, value)
  if frame >= {FIRST} and frame <= {LAST} then
    local s = emu.getState()
    print(string.format("W %d %04x %02x %d %d", frame, addr, value, s["ppu.scanline"], s["ppu.cycle"]))
  end
end
emu.addMemoryCallback(onwrite, emu.callbackType.write, 0x2001, 0x2001)
emu.addMemoryCallback(onwrite, emu.callbackType.write, 0x5105, 0x5105)
emu.addEventCallback(function()
  frame = frame + 1
  if frame == {SHOT_FRAME} then
    for _, p in ipairs(peek) do
      print(string.format("PEEK %s %d", p[1], emu.read(p[2], emu.memType.nesMemory)))
    end
    for i = 0, {NUM_TESTS - 1} do
      print(string.format("RES %d %d", i, emu.read(peek[1][2] + i, emu.memType.nesMemory)))
    end
    local png = emu.takeScreenshot()
    print("PNG " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
    emu.stop(0)
  end
end, emu.eventType.endFrame)
'''
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
        f.write(lua)
    res = subprocess.run([MESEN, "--testRunner", f.name, os.path.abspath(rom)],
                         capture_output=True, text=True, timeout=120)
    os.unlink(f.name)

    peeks, results, irqs, writes = {}, {}, [], []
    os.makedirs(outdir, exist_ok=True)
    for line in res.stdout.splitlines():
        parts = line.split()
        if not parts:
            continue
        if parts[0] == "PEEK":
            peeks[parts[1]] = int(parts[2])
        elif parts[0] == "RES":
            results[int(parts[1])] = int(parts[2])
        elif parts[0] == "IRQ":
            irqs.append(tuple(map(int, parts[1:])))
        elif parts[0] == "W":
            writes.append((int(parts[1]), int(parts[2], 16), int(parts[3], 16), int(parts[4]), int(parts[5])))
        elif parts[0] == "PNG":
            open(os.path.join(outdir, "screen.png"), "wb").write(bytes.fromhex(parts[1]))
        else:
            print("mesen:", line)
    if res.returncode != 0 or not peeks:
        sys.exit(f"Mesen run failed (exit {res.returncode}): {res.stderr[-500:]}")

    fails = []

    def check(ok, what):
        print(("PASS " if ok else "FAIL ") + what)
        if not ok:
            fails.append(what)

    print("-- register self-tests (RAM)")
    for i, name in enumerate(TESTS):
        check(results.get(i) == 1, name)
    check(peeks["all_ok"] == 1, "all_ok flag")
    v = peeks["obs_exram_vbl"]
    kind = {0x33: "write landed", 0x07: "write ignored"}.get(v, "byte changed to something else")
    print(f"INFO ExRAM mode %00 write with rendering off: ${v:02X} ({kind})")

    print("-- scanline IRQ")
    check(peeks["irq_count_last"] == 2, f"2 IRQs per frame (got {peeks['irq_count_last']})")
    for name in ("irq_stat1", "irq_stat2"):
        check(peeks[name] & 0xC0 == 0xC0, f"{name}: $5204 = ${peeks[name]:02X}, pending + in-frame set")
    check(peeks["nmi_stat"] & 0x40 == 0, f"nmi_stat: $5204 = ${peeks['nmi_stat']:02X}, in-frame clear in NMI")
    for fr in range(FIRST, LAST + 1):
        lines = [(sl, dot) for f, sl, dot in irqs if f == fr]
        print(f"INFO frame {fr}: IRQ asserted at (scanline, dot) {lines}")
    firsts = sorted({sl for f, sl, dot in irqs})
    check(firsts == [IRQ_LINE1, IRQ_LINE2], f"IRQs on scanlines {IRQ_LINE1} and {IRQ_LINE2} (got {firsts})")
    dots = sorted({dot for f, sl, dot in irqs})
    print(f"INFO IRQ dots seen: {dots}")

    print("-- IRQ handler writes")
    red = [(sl, dot) for f, a, val, sl, dot in writes if a == 0x2001 and val == 0x3E]
    fill = [(sl, dot) for f, a, val, sl, dot in writes if a == 0x5105 and val == 0xFF]
    print(f"INFO $2001=$3E writes (scanline, dot): {sorted(set(red))}")
    print(f"INFO $5105=$FF writes (scanline, dot): {sorted(set(fill))}")
    check(bool(red) and all(sl == IRQ_LINE1 for sl, _ in red), f"red emphasis written on line {IRQ_LINE1}")
    check(bool(fill) and all(sl == IRQ_LINE2 for sl, _ in fill), f"fill mode written on line {IRQ_LINE2}")

    print(f"screenshot: {os.path.join(outdir, 'screen.png')}")
    if fails:
        sys.exit(f"{len(fails)} check(s) failed")
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main(*sys.argv[1:4])
