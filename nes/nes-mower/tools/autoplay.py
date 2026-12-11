#!/usr/bin/env python3
"""Regression test in Mesen (headless): a bot mows every lawn and must clear all of them.

  python3 tools/autoplay.py ROM LABELS [OUTDIR]

The bot reads the game's own mowbits and rock map from RAM and drives (breadth-first search
over the 16x14 tile grid) to the nearest tile that still has grass, like a tidy human. On each LAWN CLEAR it saves a screenshot and presses Start.
Fails if the timer runs out, or if the game stops making progress.
"""
import os
import re
import subprocess
import sys
import tempfile

rom, labels_file = sys.argv[1], sys.argv[2]
outdir = sys.argv[3] if len(sys.argv) > 3 else "build/autoplay"
L = {}
for line in open(labels_file):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m:
        L[m.group(2)] = int(m.group(1), 16)

lua = f'''
local A = {{state={L["state"]}, level={L["level"]}, mx={L["mx"]}, my={L["my"]}, pct={L["pct"]},
  time={L["time_left"]}, mowbits={L["mowbits"]}, rocks_ptr={L["rocks_ptr"]}, mowed_lo={L["mowed_lo"]}, mowed_hi={L["mowed_hi"]}, mask={L["mask_shadow"]}}}
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
local function rock(tx, ty)
  local p = rd(A.rocks_ptr) + rd(A.rocks_ptr + 1) * 256
  return emu.read(p + (ty >> 1) * 8 + (tx >> 1), emu.memType.nesMemory) == 1
end
local function unmowed(tx, ty)
  local t = ty * 16 + tx
  return rd(A.mowbits + t * 2) ~= 255 or rd(A.mowbits + t * 2 + 1) ~= 255
end
-- Breadth-first search over 8 px grid positions (one per lawn tile) to the nearest tile
-- that still has grass. Returns the first step of the path.
local function next_step(sx, sy)
  local prev, q, head = {{}}, {{{{sx, sy}}}}, 1
  prev[sy * 16 + sx] = -1
  while head <= #q do
    local x, y = q[head][1], q[head][2]; head = head + 1
    if unmowed(x, y) and not (x == sx and y == sy) then
      local k = y * 16 + x
      while prev[k] ~= sy * 16 + sx and prev[k] ~= -1 do k = prev[k] end
      return k % 16, k // 16
    end
    for _, d in ipairs({{{{1,0}},{{-1,0}},{{0,1}},{{0,-1}}}}) do
      local nx, ny = x + d[1], y + d[2]
      if nx >= 0 and nx < 16 and ny >= 0 and ny < 14 and not rock(nx, ny) and prev[ny * 16 + nx] == nil then
        prev[ny * 16 + nx] = y * 16 + x
        q[#q + 1] = {{nx, ny}}
      end
    end
  end
  return nil
end
local tx, ty, f, press, clears = nil, nil, 0, 0, 0\nDEBUG, SAME, LX, LY = false, 0, -1, -1
local function shot(name)
  local png = emu.takeScreenshot()
  print("PNG " .. name .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
emu.addEventCallback(function()
  local s, b = rd(A.state), {{}}
  if press > 0 then
    press = press - 1
    if press < 3 then b.start = true end
  elseif s == 0 then
    press = 6
  elseif s == 1 then
    local mx, my = rd(A.mx), rd(A.my)
    if tx == nil or (mx == tx * 8 and my == ty * 8) then
      if mx % 8 == 0 and my % 8 == 0 then
        tx, ty = next_step(mx // 8, my // 8)
      else
        tx, ty = (mx + 4) // 8, (my + 4) // 8        -- snap to the grid first
      end
    end
    if DEBUG and mx == LX and my == LY then SAME = SAME + 1 else SAME = 0 end
    if DEBUG and SAME == 20 then print(string.format("stuck at %d,%d target %s,%s", mx, my, tostring(tx), tostring(ty))) end
    LX, LY = mx, my
    if tx then
      if mx < tx * 8 then b.right = true elseif mx > tx * 8 then b.left = true
      elseif my < ty * 8 then b.down = true elseif my > ty * 8 then b.up = true end
    end
  end
  emu.setInput(b, 0)
end, emu.eventType.inputPolled)
local last_state = -1
local bad_writes, first_bad = 0, nil
emu.addMemoryCallback(function(a, v)
  local st = emu.getState()
  local sl = st["ppu.scanline"]
  if (sl < 240 or sl >= 261) and (rd(A.mask) & 0x18) ~= 0 then   -- visible lines and pre-render (-1)
    bad_writes = bad_writes + 1
    first_bad = first_bad or string.format("frame %d line %d dot %d", f, sl, st["ppu.cycle"])
  end
end, emu.callbackType.write, 0x2007, 0x2007)
emu.addEventCallback(function()
  f = f + 1
  local s = rd(A.state)
  if s ~= last_state then
    print(string.format("frame %d: state %d lawn %d pct %d time %d", f, s, rd(A.level) + 1, rd(A.pct), rd(A.time)))
    if s == 2 then clears = clears + 1; shot("clear" .. clears); press = 30; tx = nil end
    if s == 4 then
      shot("win")
      if bad_writes > 0 then print("FAIL: " .. bad_writes .. " $2007 writes during rendering, first at " .. first_bad); emu.stop(1) end
      print("PASS: all lawns mowed; every VRAM write landed in vblank or with rendering off")
      emu.stop(0)
    end
    if s == 3 then
      local bits = 0
      for i = 0, 447 do local v = rd(A.mowbits + i); while v > 0 do bits = bits + (v & 1); v = v >> 1 end end
      print(string.format("DEBUG mowed counter=%d  bits set in mowbits=%d", rd(A.mowed_lo) + 256 * rd(A.mowed_hi), bits))
      shot("timeup")
    end
    if s == 3 then; print("FAIL: time ran out"); emu.stop(1) end
    if s == 1 and last_state ~= 1 then shot("lawn" .. (rd(A.level) + 1)) end
    last_state = s
  end
  if f > 60 * 60 * 8 then print("FAIL: no finish after 8 minutes of game time"); emu.stop(1) end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
res = subprocess.run(["/Applications/Mesen.app/Contents/MacOS/Mesen", "--testRunner", fh.name,
                      os.path.abspath(rom)], capture_output=True, text=True, timeout=600)
os.makedirs(outdir, exist_ok=True)
for line in res.stdout.splitlines():
    if line.startswith("PNG "):
        _, name, data = line.split(" ", 2)
        open(os.path.join(outdir, name + ".png"), "wb").write(bytes.fromhex(data))
    elif line.strip():
        print(line)
sys.exit(res.returncode)
