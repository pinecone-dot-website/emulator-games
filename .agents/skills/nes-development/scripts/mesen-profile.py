#!/usr/bin/env python3
"""Cycle-exact CPU profiler using Mesen's test runner.

  python3 tools/mesen-profile.py ROM LABELS [FIRST_FRAME] [FRAMES] [BUTTONS]

On every instruction, the cycles since the previous one are charged to the routine that
contains the previous program counter (the nearest code label at or below it, from the
ld65 -Ln file). Prints each routine's share of CPU time. Slow (Lua runs per instruction),
so keep FRAMES to a few hundred.
"""
import os
import re
import subprocess
import sys
import tempfile

rom, labels = sys.argv[1], sys.argv[2]
first = int(sys.argv[3]) if len(sys.argv) > 3 else 120
count = int(sys.argv[4]) if len(sys.argv) > 4 else 120
btn = sys.argv[5] if len(sys.argv) > 5 else ""
KEYS = {"U": "up", "D": "down", "L": "left", "R": "right", "A": "a", "B": "b", "S": "select", "T": "start"}
syms = []
for line in open(labels):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m and int(m.group(1), 16) >= 0x8000 and not m.group(2).startswith("@"):
        syms.append((int(m.group(1), 16), m.group(2)))
syms.sort()
lua = f'''
local f, first, last, prev_pc, prev_cyc = 0, {first}, {first + count}, nil, nil
local hist = {{}}
emu.addEventCallback(function() emu.setInput({{{",".join(f"{KEYS[c]}=true" for c in btn)}}}, 0) end, emu.eventType.inputPolled)
emu.addMemoryCallback(function(addr)
  if f < first then return end
  local c = emu.getState()["cpu.cycleCount"]
  if prev_pc then hist[prev_pc] = (hist[prev_pc] or 0) + (c - prev_cyc) end
  prev_pc, prev_cyc = addr, c
end, emu.callbackType.exec, 0x8000, 0xFFFF)
emu.addEventCallback(function()
  f = f + 1
  if f == last then
    for pc, n in pairs(hist) do print(string.format("H %d %d", pc, n)) end
    emu.stop(0)
  end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
out = subprocess.run(["/Applications/Mesen.app/Contents/MacOS/Mesen", "--testRunner", fh.name,
                      os.path.abspath(rom)], capture_output=True, text=True, timeout=900).stdout
import bisect
addrs = [a for a, _ in syms]
tot = {}
for line in out.splitlines():
    if line.startswith("H "):
        _, pc, n = line.split()
        i = bisect.bisect_right(addrs, int(pc)) - 1
        name = syms[i][1] if i >= 0 else "?"
        tot[name] = tot.get(name, 0) + int(n)
all_c = sum(tot.values()) or 1
print(f"{all_c / count:,.0f} cycles per frame measured over {count} frames")
for name, n in sorted(tot.items(), key=lambda kv: -kv[1])[:18]:
    print(f"{100 * n / all_c:5.1f}%  {n / count:8,.0f} cyc/frame  {name}")
