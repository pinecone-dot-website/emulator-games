#!/usr/bin/env python3
"""Oil slick test in Mesen (headless). Exit 1 on failure.

  python3 tools/oiltest.py ROM LABELS TABLES_INC OUTDIR

After GO, the player is put on the track three cells before the first slick, facing it,
holding the gas. Brake and steer left during the first turn, then hold gas and steer right
through recovery. Check travel, speed and heading on every physics tick, then test braking.
"""
import os
import re
import subprocess
import sys
import tempfile

rom, labels, tables, outdir = sys.argv[1:5]
os.makedirs(outdir, exist_ok=True)
MESEN = "/Applications/Mesen.app/Contents/MacOS/Mesen"
L = {}
for line in open(labels):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m:
        L[m.group(2)] = int(m.group(1), 16)
src = open(tables).read()


def table(name):
    body = src.split(f"\n{name}:\n", 1)[1]
    vals = []
    for line in body.splitlines():
        if not line.startswith("    .byte"):
            break
        vals += [int(v[1:], 16) for v in line.split()[1].split(",")]
    return vals


ox = table("oil0_xh")[0] * 256 + table("oil0_xl")[0]   # (track 1)
oy = table("oil0_yh")[0] * 256 + table("oil0_yl")[0]
sy = oy - 768                     # 3 cells before it, heading +y (the track runs south here)
NUM_OP = int(re.search(r"^NUM_OP = (\d+)", src, re.M).group(1))
sec = table("sec0")[(sy >> 8) * 32 + (ox >> 8)]   # (so the lap counter doesn't see a jump)

lua = f'''
local menu_t = 0
local f, log = 0, {{}}
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
local function wr(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
local function pa() return rd({L["pa_hi"]}) * 256 + rd({L["pa_lo"]}) end
emu.addEventCallback(function()
  if emu.read({L["menu"]}, emu.memType.nesMemory) ~= 0 then   -- title, driver select: tap START
    menu_t = menu_t + 1
    emu.setInput({{start = (menu_t % 20) < 4}}, 0)
    return
  end
  local inp = {{a = true}}
  if log.spin then
    if rd({L["spin_t"]}) > 64 then
      inp = {{left = true, b = true}}
    elseif not log.back or f < log.back + 12 then
      inp = {{right = true, a = true}}
    else
      inp = {{b = true}}
    end
  end
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

-- Sample between physics ticks. A video frame can span several ticks or split a 16-bit store.
emu.addMemoryCallback(function()
  local spin = rd({L["spin_t"]})
  if spin > 0 and not log.spin then log.spin = f end
  if log.spin and not log.back then
    local x = rd({L["px_hi"]}) * 256 + rd({L["px_lo"]})
    local y = rd({L["py_hi"]}) * 256 + rd({L["py_lo"]})
    print("TICK", f, spin, x, y, pa(), rd({L["speed"]}))
    if spin == 0 then log.back = f end
  end
end, emu.callbackType.exec, {L["drive"]}, {L["drive"]})
emu.addEventCallback(function()
  if emu.read({L["menu"]}, emu.memType.nesMemory) ~= 0 then return end   -- (from the race)
  f = f + 1
  if f == 250 then
    wr({L["px_hi"]}, {ox >> 8}); wr({L["px_lo"]}, {ox & 255})
    wr({L["py_hi"]}, {sy >> 8}); wr({L["py_lo"]}, {sy & 255})
    wr({L["pa_hi"]}, 1); wr({L["pa_lo"]}, 0)            -- 256: south
    wr({L["k_sec"] + NUM_OP}, {sec})
  end
  if f == 259 then shot("1-ahead") end   -- (a drawn frame or two after the move)
  if log.spin and f == log.spin + 40 then shot("2-spinning") end
  if log.back and f == log.back + 12 then
    print("GAS", pa(), rd({L["speed"]}))
    shot("3-after")
  end
  if log.back and f == log.back + 18 then
    local speed = rd({L["speed"]})
    print("BRAKE", speed < 128 and speed or speed - 256)
    emu.stop(0)
  end
  if f > 900 then print("TIMEOUT"); emu.stop(1) end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
out = subprocess.run([MESEN, "--testRunner", fh.name, os.path.abspath(rom)], capture_output=True, text=True).stdout
ticks = []
gas = brake = None
for line in out.splitlines():
    if line.startswith("PNG "):
        _, tag, hx = line.split(" ", 2)
        open(os.path.join(outdir, tag + ".png"), "wb").write(bytes.fromhex(hx))
        print(f"  shot {tag}.png")
    elif line.startswith("TICK"):
        ticks.append(tuple(map(int, line.split()[1:])))
    elif line.startswith("GAS"):
        heading, gas = map(int, line.split()[1:])
    elif line.startswith("BRAKE"):
        brake = int(line.split()[1])
    else:
        print(line)

if not ticks or gas is None or brake is None:
    sys.exit("FAIL: spin or recovery missing")
start, duration, x0, y0, h0, v0 = ticks[0]
end, remaining, x1, y1, h1, v1 = ticks[-1]
print(f"Spin: {duration} ticks in {end - start} frames, slid {(y1 - y0) / 256:.2f} cells, speed {v0} -> {v1}")
print(f"Recovery: heading {h1} -> {heading}, gas to {gas}, brake to {brake}")
if abs(y0 - oy) >= 80 or x0 != ox or h0 != 256:
    sys.exit("FAIL: spin did not start on the slick")
if duration != 128 or len(ticks) != duration + 1 or remaining or abs(end - start - duration) > 4:
    sys.exit("FAIL: expected about two seconds without control")
for prev, cur in zip(ticks, ticks[1:]):
    _, timer, x, y, h, speed = cur
    if timer != prev[1] - 1 or (h - prev[4]) % 1024 != 16:
        sys.exit(f"FAIL: interrupted spin at {cur}")
    if x != x0 or y <= prev[3] or not 0 <= prev[5] - speed <= 1:
        sys.exit(f"FAIL: interrupted slide from {prev} to {cur}")
if h1 != h0 or heading <= h1 or gas <= v1 or brake >= gas:
    sys.exit("FAIL: steering, gas or brake did not recover")
print("PASS")
