#!/usr/bin/env python3
"""Exercise pause, resume and multiple course changes on one power cycle in Mesen."""
import os
from pathlib import Path
import re
import subprocess
import sys

rom, labels = map(Path, sys.argv[1:])
symbols = {name: int(addr, 16) for addr, name in re.findall(r"al (\w+) \.(\w+)", labels.read_text())}
state = "menu driver sel tsel level song_id race_state panel panel_shown count_t msg_timer speed spin_t " \
        "px_lo px_hi py_lo py_hi pa_lo pa_hi lap_d pos_d k_xl k_xh k_yl k_yh mus_timer mus_ptr sfx_wait"
addresses = ", ".join(f"{key}={symbols[key]}" for key in state.split())
lua = "local addr = {" + addresses + "}\n" + """
local frame, frozen, rendering, bad, sound = 0, nil, false, 0, 0
local function read(key, index)
  return emu.read(addr[key] + (index or 0), emu.memType.nesMemory)
end
local function expect(ok, message)
  if not ok then print('FAIL', frame, message) emu.stop(1) end
end
local function snapshot()
  local bytes = {}
  for key, _ in pairs(addr) do
    local count = key == "mus_timer" or key == "mus_ptr"
    local n = count and 4 or (key:sub(1,2) == "k_" and 3 or 1)
    for i=0,n-1 do bytes[key..i] = read(key,i) end
  end
  return bytes
end
local function grid(level, driver)
  expect(read("level")==level and read("song_id")==level and read("driver")==driver, "course or driver")
  expect(read("menu")==0 and read("race_state")==0 and read("panel")==0 and read("speed")==0, "new grid")
  print("grid",level,driver)
end
emu.addMemoryCallback(function(a,v) rendering = (v & 0x18) ~= 0 end, emu.callbackType.write, 0x2001,0x2001)
emu.addMemoryCallback(function()
  local sl = emu.getState()["ppu.scanline"]
  if rendering and (sl < 240 or sl >= 261) then bad = bad + 1 end
end, emu.callbackType.write, 0x2007,0x2007)
emu.addMemoryCallback(function() sound=sound+1 end, emu.callbackType.write, 0x4000,0x400F)
local taps = {
  [20]="start", [44]="right", [65]="start", [90]="start",
  [170]="start", [470]="start", [700]="start", [790]="start",
  [830]="start", [855]="select", [910]="start", [935]="b", [965]="b",
  [995]="right", [1020]="start", [1050]="right", [1080]="a",
  [1140]="start", [1170]="select"
}
emu.addEventCallback(function()
  local pad = {a=frame>=665 and frame<820, left=frame>=720 and frame<770}
  for t, key in pairs(taps) do
    if frame>=t and frame<t+4 then pad[key]=true end
  end
  emu.setInput(pad,0)
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  frame=frame+1
  if frame==155 then grid(0,1) end
  if frame==185 or frame==715 then
    expect(read("panel")>0 and read("panel_shown")==read("panel"), "missing pause panel")
    expect(frame==185 or read("speed")>0, "must pause at speed")
    frozen=snapshot()
    sound=0
  end
  if frozen then
    local now=snapshot()
    for k,v in pairs(frozen) do expect(now[k]==v, "changed while paused "..k) end
    expect(sound==0,"APU updated while paused")
    if frame==468 or frame==788 then frozen=nil end
  end
  if frame==495 then expect(read("count_t")>85 and read("count_t")<115, "countdown resume") end
  if frame==820 then expect(read("panel_shown")==0 and sound>0 and read("race_state")==1, "resume race") end
  if frame==900 then grid(1,1) end
  if frame==960 then expect(read("menu")==2 and read("tsel")==1 and read("song_id")==5,"track picker") end
  if frame==990 then expect(read("menu")==1 and read("sel")==1 and read("song_id")==4,"driver picker") end
  if frame==1130 then grid(2,2) end
  if frame==1230 then
    grid(0,2)
    expect(bad==0,"visible VRAM writes")
    print("PASS pause, audio, resume, next, pickers, wrap, VRAM")
    emu.stop(0)
  end
end, emu.eventType.endFrame)
"""
script = rom.parent / "navigation.lua"
script.write_text(lua)
mesen = os.environ.get("MESEN", "/Applications/Mesen.app/Contents/MacOS/Mesen")
result = subprocess.run([mesen, "--testRunner", str(script.resolve()), str(rom.resolve())],
                        capture_output=True, text=True, timeout=180)
print(result.stdout, end="")
if result.returncode or "PASS" not in result.stdout or "FAIL" in result.stdout:
    sys.exit(result.stderr or "Navigation test failed")
