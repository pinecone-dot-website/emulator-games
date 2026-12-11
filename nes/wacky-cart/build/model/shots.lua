
local f, rf, menu_t, seen_menu = 0, nil, 0, false
local function wr(a,v) emu.write(a,v,emu.memType.nesMemory) end
local function rd(a) return emu.read(a,emu.memType.nesMemory) end
local function shot(tag)
  local png=emu.takeScreenshot()
  print("PNG "..tag.." "..(png:gsub(".",function(c) return string.format("%02x",c:byte()) end)))
end
emu.addEventCallback(function()
  if rd(111) ~= 0 then menu_t = menu_t + 1; emu.setInput({start = (menu_t % 40) >= 30 and (menu_t % 40) < 34}, 0) end
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f=f+1
  if f==25 then shot("0-title") end
  if rd(111) ~= 0 then seen_menu = true end
  if seen_menu and rd(111) == 0 and not rf then rf = f end
  if not rf then return end
  local r = f - rf
  if r == 40 then shot("1-grid") end
  if r>=250 and r<=252 then
    wr(41,6); wr(40,200); wr(43,2); wr(42,40)
    wr(45,2); wr(44,16)
  end
  if r>=300 and r<=420 and r%8==0 then shot(string.format("c-%03d", r)) end
  if r>420 then emu.stop(0) end
end, emu.eventType.endFrame)
