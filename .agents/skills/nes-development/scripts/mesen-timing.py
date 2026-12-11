#!/usr/bin/env python3
"""Measure where in each scanline the raster loop's PPU writes land, using Mesen's test runner.

  python3 tools/mesen-timing.py ROM [FIRST_FRAME] [FRAMES] [BUTTONS] [FIRST_LINE] [LAST_LINE]

For every road line it reports the PPU dot of the $2000 write, the $2005 X write and the
second $2006 write, across several frames (min..max shows jitter), and checks the windows:
  $2000 >= 241,  $2005 X >= 256,  257 <= $2006 <= 320.
"""
import collections
import os
import subprocess
import sys
import tempfile

MESEN = os.environ.get("MESEN", "/Applications/Mesen.app/Contents/MacOS/Mesen")
KEYS = {"U": "up", "D": "down", "L": "left", "R": "right", "A": "a", "B": "b", "S": "select", "T": "start"}

rom = sys.argv[1]
first = int(sys.argv[2]) if len(sys.argv) > 2 else 120
count = int(sys.argv[3]) if len(sys.argv) > 3 else 8
lines = (int(sys.argv[5]), int(sys.argv[6])) if len(sys.argv) > 6 else (95, 175)
btns = ",".join(f"{KEYS[c]}=true" for c in (sys.argv[4] if len(sys.argv) > 4 and sys.argv[4] != "-" else ""))
lua = f'''
local frame, first, last = 0, {first}, {first + count - 1}
emu.addEventCallback(function() emu.setInput({{{btns}}}, 0) end, emu.eventType.inputPolled)
emu.addMemoryCallback(function(addr, value)
  if frame >= first and frame <= last then
    local s = emu.getState()
    print(string.format("W %d %04x %d %d %02x", frame, addr, s["ppu.scanline"], s["ppu.cycle"], value))
  end
end, emu.callbackType.write, 0x2000, 0x2007)
emu.addEventCallback(function()
  frame = frame + 1
  if frame > last then emu.stop(0) end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
    f.write(lua)
out = subprocess.run([MESEN, "--testRunner", f.name, os.path.abspath(rom)],
                     capture_output=True, text=True, timeout=300).stdout

# Per frame, per scanline: the order of writes is $2006 $2005 $2000 $2005 $2006.
dots = collections.defaultdict(lambda: collections.defaultdict(list))   # kind -> line -> [dots]
for line in out.splitlines():
    if not line.startswith("W "):
        continue
    _, fr, addr, sl, cyc, val = line.split()
    sl, cyc = int(sl), int(cyc)
    if not lines[0] <= sl <= lines[1]:
        continue
    dots[(int(fr), sl)][addr].append(cyc)
summary = collections.defaultdict(list)
for (fr, sl), w in dots.items():
    if "2000" in w and len(w.get("2005", [])) >= 2 and len(w.get("2006", [])) >= 2:
        summary["$2000"].append(w["2000"][0])
        summary["$2005 X"].append(w["2005"][1])
        summary["$2006 #2"].append(w["2006"][1])
windows = {"$2000": (241, 340), "$2005 X": (256, 340), "$2006 #2": (257, 320)}
ok = True
for kind, (lo, hi) in windows.items():
    v = summary[kind]
    if not v:
        print(f"{kind}: no writes found")
        ok = False
        continue
    bad = sum(1 for d in v if not lo <= d <= hi)
    ok &= bad == 0
    print(f"{kind:9} dots {min(v)}..{max(v)}  (window {lo}..{hi})  {len(v)} lines, {bad} outside")
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
