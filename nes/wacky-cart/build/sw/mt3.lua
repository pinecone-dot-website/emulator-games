local f=0
local n=0
emu.addMemoryCallback(function(a, v)
  if n < 12 then
    local s=emu.getState()
    print(string.format("f=%d nt[%03X]=%02X line=%d dot=%d pc=%04X", f, a, v, s["ppu.scanline"], s["ppu.cycle"], s["cpu.pc"]))
  end
  n=n+1
end, emu.callbackType.write, 0x051, 0x051, emu.cpuType.nes, emu.memType.nesNametableRam)
emu.addMemoryCallback(function(a, v)
  local s=emu.getState()
  print(string.format("f=%d nt[%03X]=%02X line=%d dot=%d pc=%04X", f, a, v, s["ppu.scanline"], s["ppu.cycle"], s["cpu.pc"]))
end, emu.callbackType.write, 0x3CC, 0x3CC, emu.cpuType.nes, emu.memType.nesNametableRam)
emu.addEventCallback(function() f=f+1 if f==60 then emu.stop(0) end end, emu.eventType.endFrame)
