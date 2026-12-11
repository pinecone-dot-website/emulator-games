
local f, rf, menu_t, seen = 0, nil, 0, false
local function rd(a) return emu.read(a,emu.memType.nesMemory) end
emu.addEventCallback(function()
  if rd(111) ~= 0 then menu_t = menu_t + 1; emu.setInput({start = (menu_t % 40) >= 30 and (menu_t % 40) < 34}, 0)
  else emu.setInput({a = true}, 0) end
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f=f+1
  if rd(111) ~= 0 then seen = true end
  if seen and rd(111) == 0 and not rf then rf = f end
  if rf and f - rf == 300 then
    for i = 8, 8 + 7*4 - 1, 4 do emu.write(0x200 + i, 0xFF, emu.memType.nesMemory) end
  end
  if rf and f - rf == 301 then
    local png=emu.takeScreenshot()
    print("PNG x "..(png:gsub(".",function(c) return string.format("%02x",c:byte()) end)))
    emu.stop(0)
  end
end, emu.eventType.endFrame)
