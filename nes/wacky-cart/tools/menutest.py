#!/usr/bin/env python3
"""Run the real title and both selectors long enough to hear each song loop."""
from pathlib import Path
import os
import re
import subprocess
import sys

rom, labels = map(Path, sys.argv[1:])
L = {name: int(addr, 16) for addr, name in re.findall(r"al (\w+) \.(\w+)", labels.read_text())}
lua = f"""
local f, screen, age = 0, 3, 0
local lead, bass, pulse2, drums = 0, 0, 0, 0
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
emu.addMemoryCallback(function(a,v)
  if a==0x4003 then lead=lead+1 elseif a==0x400B then bass=bass+1
  elseif a==0x4007 then pulse2=pulse2+1 elseif a==0x400F then drums=drums+1 end
end, emu.callbackType.write, 0x4003, 0x400F)
emu.addEventCallback(function()
  emu.setInput({{start=age>=1100, right=screen>3 and age==500}},0)
end,emu.eventType.inputPolled)
emu.addEventCallback(function()
  f=f+1
  if f>3500 then print('menu timeout') emu.stop(1) return end
  if age>=1100 and rd({L['song_id']})==screen+1 then
    screen=screen+1
    age,lead,bass,pulse2,drums=0,0,0,0,0
  end
  if rd({L['song_id']})~=screen or rd({L['menu']})==0 then return end
  age=age+1
  if age==1100 then
    print('song',screen,'lead',lead,'bass',bass,'doubling',pulse2,'drums',drums)
    if lead<30 or bass<30 or pulse2<30 or drums<65 then emu.stop(1) return end
    if screen==5 then print('PASS') emu.stop(0) return end
  end
end,emu.eventType.endFrame)
"""
script = rom.parent / "menutest.lua"
script.write_text(lua)
mesen = os.environ.get("MESEN", "/Applications/Mesen.app/Contents/MacOS/Mesen")
result = subprocess.run([mesen, "--testRunner", str(script.resolve()), str(rom.resolve())],
                        capture_output=True, text=True, timeout=180)
print(result.stdout, end="")
if result.returncode or "PASS" not in result.stdout:
    sys.exit(result.stderr or "Menu test failed")
