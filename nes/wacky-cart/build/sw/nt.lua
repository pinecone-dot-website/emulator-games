local f=0
emu.addEventCallback(function()
  f=f+1
  if f==60 then
    local m=emu.memType.nesPpuMemory or emu.memType.ppuMemory
    for r=2,8 do
      local s="row "..r..":"
      for c=14,22 do s=s..string.format(" %02X", emu.read(0x2000+r*32+c, emu.memType.nesPpuMemory)) end
      print(s)
    end
    local s="attr:"
    for i=0,15 do s=s..string.format(" %02X", emu.read(0x23C0+i, emu.memType.nesPpuMemory)) end
    print(s)
    emu.stop(0)
  end
end, emu.eventType.endFrame)
