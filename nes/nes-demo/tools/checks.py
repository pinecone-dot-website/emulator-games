#!/usr/bin/env python3
"""All the demo's Mesen (headless) checks in one go. Exit 1 on any failure.

  python3 tools/checks.py ROM LABELS

1. Raster: every scroller line's $2000 / $2005 / $2006 writes land in hblank (mesen-timing.py).
2. DMC IRQ: blanks the bottom of every frame below the logo (after line 191), and its uploads
   finish before NMI (line 241).
3. No $2007 write while the PPU is rendering (visible lines or pre-render, rendering on).
4. 3D frame rate for each shape (reported; fails only if a shape stops updating).
"""
import os
import re
import subprocess
import sys

rom, labels = sys.argv[1], sys.argv[2]
here = os.path.dirname(os.path.abspath(__file__))
MESEN = "/Applications/Mesen.app/Contents/MacOS/Mesen"
L = {}
for line in open(labels):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m:
        L[m.group(2)] = int(m.group(1), 16)
ok = True

r = subprocess.run([sys.executable, os.path.join(here, "mesen-timing.py"), rom, "200", "60", "-", "15", "46"],
                   capture_output=True, text=True)
print("raster:\n" + r.stdout.strip())
ok &= r.returncode == 0

lua = f'''
local f, rendering, bad, nblank, min_b, max_b, last_up = 0, false, 0, 0, 999, -1, -1
local fps = {L["fps_frames"]}
local marks, presses = {{}}, {{[300]=true, [600]=true}}
emu.addEventCallback(function() emu.setInput(presses[f] and {{a=true}} or {{}}, 0) end, emu.eventType.inputPolled)
emu.addMemoryCallback(function(a, v)
  local s = emu.getState(); local sl = s["ppu.scanline"]
  rendering = (v & 0x18) ~= 0
  if not rendering and f > 60 and sl >= 0 and sl < 241 then
    nblank = nblank + 1; min_b = math.min(min_b, sl); max_b = math.max(max_b, sl)
  end
end, emu.callbackType.write, 0x2001, 0x2001)
emu.addMemoryCallback(function(a, v)
  local s = emu.getState(); local sl = s["ppu.scanline"]
  if f > 60 then
    if rendering and (sl < 240 or sl >= 261) then bad = bad + 1 end
    if not rendering and sl >= 0 and sl < 241 then last_up = math.max(last_up, sl) end
  end
end, emu.callbackType.write, 0x2007, 0x2007)
emu.addEventCallback(function()
  f = f + 1
  if f == 60 or f == 300 or f == 600 or f == 900 then marks[#marks + 1] = emu.read(fps, emu.memType.nesMemory) end
  if f == 900 then
    print(string.format("R %d %d %d %d %d %d %d %d", nblank, min_b, max_b, last_up, bad,
      (marks[2] - marks[1]) % 256, (marks[3] - marks[2]) % 256, (marks[4] - marks[3]) % 256))
    emu.stop(0)
  end
end, emu.eventType.endFrame)
'''
import tempfile
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
    path = fh.name
out = subprocess.run([MESEN, "--testRunner", path, os.path.abspath(rom)], capture_output=True, text=True).stdout
vals = next(list(map(int, l.split()[1:])) for l in out.splitlines() if l.startswith("R "))
nblank, min_b, max_b, last_up, bad, n_cube, n_octa, n_ico = vals
print(f"dmc irq: blanked {nblank} of 839 frames, starting on lines {min_b}..{max_b}; last IRQ upload on line {last_up}")
irq_ok = nblank == 839 and min_b > 191 and last_up < 240
print(f"vram: {bad} $2007 writes while rendering")
print(f"3d: cube {n_cube * 60 / 240:.1f} fps, octahedron {n_octa * 60 / 300:.1f} fps, icosahedron {n_ico * 60 / 300:.1f} fps")
ok &= irq_ok and bad == 0 and min(n_cube, n_octa, n_ico) > 0
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
