local t={}
for k,v in pairs(emu.memType) do t[#t+1]=k end
table.sort(t); print(table.concat(t," "))
emu.addEventCallback(function()
  local s="nametableRam:"
  for c=14,22 do s=s..string.format(" %02X", emu.read(2*32+c, emu.memType.nesNametableRam)) end
  print(s)
  s="attr:"
  for i=0,15 do s=s..string.format(" %02X", emu.read(0x3C0+i, emu.memType.nesNametableRam)) end
  print(s)
  emu.stop(0)
end, emu.eventType.endFrame)
