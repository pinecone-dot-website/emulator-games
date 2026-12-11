#!/usr/bin/env python3
"""The raycaster's Mesen (headless) checks. Exit 1 on any failure.

  python3 tools/checks.py ROM LABELS

1. The upload IRQ turns rendering off every frame, at the end of line 183 (the view's last)
   or later, and its 512-byte upload finishes before NMI (line 241).
1b. The CHR bank splits: each frame, the bank a row group needs first is written on the line
   before it (87, 119, 151) in hblank, after that line's last tile fetch and before the next
   line's first (dots 249-324); the other bank of the pair lands while neither group uses it.
2. No $2007 write while the PPU is rendering (visible lines or pre-render, rendering on).
3. Frame rate while walking and turning, and the player really moves.
A bot walks forward, turning whenever it stops moving, for 30 seconds.
"""
import os
import re
import subprocess
import sys
import tempfile

rom, labels = sys.argv[1], sys.argv[2]
MESEN = "/Applications/Mesen.app/Contents/MacOS/Mesen"
L = {}
for line in open(labels):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m:
        L[m.group(2)] = int(m.group(1), 16)

C = {}
for line in open(os.path.join(os.path.dirname(os.path.abspath(labels)), "tables.inc")):
    m = re.match(r"(BK_\w+) = (\d+)", line)
    if m:
        C[m.group(1)] = int(m.group(2))
BK_B0, BK_B1, BK_B0D, BK_B1D, BK_A0D, BK_A1D = (C[k] for k in ("BK_B0", "BK_B1", "BK_B0D", "BK_B1D", "BK_A0D", "BK_A1D"))

lua = f'''
local f, rendering, bad, nblank, min_b, max_b, last_up, uploads = 0, false, 0, 0, 999, -1, -1, 0
local nsplit, split_bad, min_dot, max_dot = 0, 0, 999, -1
local min_a, max_a = 999, -1
local off_bad, min_off, max_off = 0, 999, -1
local bd_bad, min_bd, max_bd, bd_n, armed = 0, 999, -1, 0, false
emu.addMemoryCallback(function(a, v)
  local s = emu.getState()
  if armed then armed = false else return end
  if f > 60 then
    local dot = s["ppu.cycle"]
    bd_n = bd_n + 1; min_bd = math.min(min_bd, dot); max_bd = math.max(max_bd, dot)
    if dot < 280 then bd_bad = bd_bad + 1 end   -- v = $3F00 (haze on screen) ~8 cycles before
  end
end, emu.callbackType.write, 0x2007, 0x2007)
-- precise writes: value -> line; loose writes: value -> first and last allowed line
local precise = {{[{BK_B0}] = 87, [{BK_B1D}] = 119, [{BK_A0D}] = 151}}
local loose = {{[{BK_B1}] = {{80, 103}}, [{BK_B0D}] = {{104, 135}}, [{BK_A1D}] = {{136, 159}}}}
emu.addMemoryCallback(function(a, v)
  if f <= 60 then return end
  local s = emu.getState(); local sl, dot = s["ppu.scanline"], s["ppu.cycle"]
  if precise[v] then
    nsplit = nsplit + 1
    min_dot = math.min(min_dot, dot); max_dot = math.max(max_dot, dot)
    if sl ~= precise[v] or dot < 249 or dot > 324 then split_bad = split_bad + 1 end
  elseif loose[v] then
    min_a = math.min(min_a, sl); max_a = math.max(max_a, sl)
    if sl < loose[v][1] or sl > loose[v][2] then split_bad = split_bad + 1 end
  end
end, emu.callbackType.write, 0x8001, 0x8001)
local turn, lastx, lasty, still, cells = 0, -1, -1, 0, {{}}
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
emu.addEventCallback(function()
  local x, y = rd({L["px_hi"]}) * 256 + rd({L["px_lo"]}), rd({L["py_hi"]}) * 256 + rd({L["py_lo"]})
  if x == lastx and y == lasty then still = still + 1 else still = 0 end
  lastx, lasty = x, y
  if turn > 0 then
    turn = turn - 1; still = 0; emu.setInput({{right=true}}, 0)
  else
    if still > 3 then turn = 20 end
    emu.setInput({{up=true}}, 0)
  end
  cells[rd({L["py_hi"]}) * 16 + rd({L["px_hi"]})] = true
end, emu.eventType.inputPolled)
emu.addMemoryCallback(function(a, v)
  local sl = emu.getState()["ppu.scanline"]
  rendering = (v & 0x18) ~= 0
  if not rendering then armed = true end
  if not rendering and f > 60 and sl >= 0 and sl < 241 then
    local dot = emu.getState()["ppu.cycle"]
    min_off = math.min(min_off, dot); max_off = math.max(max_off, dot)
    if dot < 296 or dot > 340 then off_bad = off_bad + 1 end
    nblank = nblank + 1; min_b = math.min(min_b, sl); max_b = math.max(max_b, sl)
  end
end, emu.callbackType.write, 0x2001, 0x2001)
emu.addMemoryCallback(function(a, v)
  local sl = emu.getState()["ppu.scanline"]
  if f > 60 then
    if rendering and (sl < 240 or sl >= 261) then bad = bad + 1 end
    if not rendering and sl >= 0 and sl < 241 then last_up = math.max(last_up, sl) end
  end
end, emu.callbackType.write, 0x2007, 0x2007)
emu.addMemoryCallback(function(a, v)
  if f > 60 and v == 0 then uploads = uploads + 1 end
end, emu.callbackType.write, {L["ready"]}, {L["ready"]})
emu.addEventCallback(function()
  f = f + 1
  if f == 1860 then
    local n = 0
    for _ in pairs(cells) do n = n + 1 end
    print(string.format("R %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d %d", nblank, min_b, max_b, last_up, bad, uploads, n,
      nsplit, split_bad, min_dot, max_dot, min_a, max_a, off_bad, min_off, max_off, bd_bad, min_bd, max_bd))
    emu.stop(0)
  end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
out = subprocess.run([MESEN, "--testRunner", fh.name, os.path.abspath(rom)], capture_output=True, text=True).stdout
nblank, min_b, max_b, last_up, bad, uploads, cells, nsplit, split_bad, min_dot, max_dot, min_a, max_a, off_bad, min_off, max_off, bd_bad, min_bd, max_bd = next(
    list(map(int, l.split()[1:])) for l in out.splitlines() if l.startswith("R "))
frames = 1860 - 61
print(f"upload irq: blanked {nblank} of {frames} frames, on lines {min_b}..{max_b}; last upload write on line {last_up}")
print(f"rendering off at dots {min_off}..{max_off}; {off_bad} outside dots 296-340 (a visible pixel, or OAM corruption of a used row)")
print(f"backdrop to black at dots {min_bd}..{max_bd}; {bd_bad} before dot 280 (haze shows from the address write, ~24 dots earlier)")
print(f"bank splits: {nsplit} of {3 * frames} hblank writes at dots {min_dot}..{max_dot}; second banks on lines {min_a}..{max_a}; {split_bad} out of place")
print(f"vram: {bad} $2007 writes while rendering")
print(f"speed: {uploads} frames drawn in {frames / 60:.0f} s = {uploads * 60 / frames:.1f} fps; bot visited {cells} cells")
ok = off_bad == 0 and bd_bad == 0 and nsplit == 3 * frames and split_bad == 0 and nblank == frames and min_b >= 183 and last_up < 240 and bad == 0 and cells >= 6
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
