local f=0
local n=0
emu.addMemoryCallback(function(a, v)
  local s=emu.getState()
  local addr=s["ppu.videoRamAddr"] or s["ppu.vramAddr"] or -1
  if (addr & 0x3FFF)==0x23CC or (addr & 0x3FFF)==0x2051 or (addr & 0x3FFF)==0x2071 then
    if n<10 then print(string.format("f=%d line=%d dot=%d pc=%04X v=%04X val=%02X", f, s["ppu.scanline"], s["ppu.cycle"], s["cpu.pc"], addr, v)) end
    n=n+1
  end
end, emu.callbackType.write, 0x2007, 0x2007)
emu.addEventCallback(function() f=f+1 if f==60 then emu.stop(0) end end, emu.eventType.endFrame)
