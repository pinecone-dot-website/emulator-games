#!/usr/bin/env python3
"""Screenshots of a race in Mesen (headless), for looking at.

  python3 tools/raceshots.py ROM LABELS OUT.png [TRACK] [X,Y,ANGLE]

Taps through the menus (picking TRACK, 0 or 1, at the track select), then shoots the start
grid at GO, and a strip of frames from a spot on the track (X, Y in cells, ANGLE 0-1023;
default: track 1's first corner, looking back down the top straight) as the opponents come
through. Reads the addresses from the labels file, so it survives rebuilds.
"""
import io
import os
import re
import subprocess
import sys

from PIL import Image

rom, labels, out = sys.argv[1:4]
track = int(sys.argv[4]) if len(sys.argv) > 4 else 0
spot = [float(v) for v in sys.argv[5].split(",")] if len(sys.argv) > 5 else [6.78, 2.16, 528]
MESEN = "/Applications/Mesen.app/Contents/MacOS/Mesen"
L = {}
for line in open(labels):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m:
        L[m.group(2)] = int(m.group(1), 16)
x, y, a = int(spot[0] * 256), int(spot[1] * 256), int(spot[2])
lua = f'''
local f, rf, menu_t, seen, picked = 0, nil, 0, false, false
local function wr(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
emu.addEventCallback(function()
  if rd({L["menu"]}) ~= 0 then
    menu_t = menu_t + 1
    local inp = {{start = (menu_t % 40) >= 30 and (menu_t % 40) < 34}}
    -- (on the track select, move to the track first: menu 2 is that screen)
    if rd({L["menu"]}) == 2 and rd({L.get("tsel", 0)}) ~= {track} then
      inp = {{right = (menu_t % 20) < 4}}
    end
    emu.setInput(inp, 0)
  end
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f = f + 1
  if rd({L["menu"]}) ~= 0 then seen = true end
  if seen and rd({L["menu"]}) == 0 and not rf then rf = f end
  if not rf then return end
  local r = f - rf
  if r == 250 then shot("grid") end
  if r >= 251 and r <= 253 then
    wr({L["px_hi"]}, {x >> 8}); wr({L["px_lo"]}, {x & 255}); wr({L["py_hi"]}, {y >> 8}); wr({L["py_lo"]}, {y & 255})
    wr({L["pa_hi"]}, {a >> 8}); wr({L["pa_lo"]}, {a & 255})
  end
  if r >= 300 and r <= 420 and r % 12 == 0 then shot(string.format("c%03d", r)) end
  if r > 420 then emu.stop(0) end
end, emu.eventType.endFrame)
'''
lf = os.path.join(os.path.dirname(os.path.abspath(out)), "raceshots.lua")
open(lf, "w").write(lua)
res = subprocess.run([MESEN, "--testRunner", lf, os.path.abspath(rom)], capture_output=True, text=True).stdout
shots = {}
for line in res.splitlines():
    if line.startswith("PNG "):
        _, t, h = line.split(" ", 2)
        shots[t] = Image.open(io.BytesIO(bytes.fromhex(h.strip())))
tags = ["grid"] + sorted(t for t in shots if t.startswith("c"))[::2]
sheet = Image.new("RGB", (3 * 258, 2 * 242))
for i, t in enumerate(tags[:6]):
    sheet.paste(shots[t], ((i % 3) * 258, (i // 3) * 242))
sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(out)
print(out, len(shots), "shots")
