local f=0
emu.addEventCallback(function()
  f=f+1
  if f~=60 then return end
  for r=2,7 do
    local s="row "..r..":"
    for c=14,22 do s=s..string.format(" %02X", emu.read(r*32+c, emu.memType.nesNametableRam)) end
    print(s)
  end
  local s="attr:"
  for i=0,15 do s=s..string.format(" %02X", emu.read(0x3C0+i, emu.memType.nesNametableRam)) end
  print(s)
  emu.stop(0)
end, emu.eventType.endFrame)
