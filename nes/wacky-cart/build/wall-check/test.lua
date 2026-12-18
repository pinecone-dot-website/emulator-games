
local f, rf, menu_t, seen, picked = 0, nil, 0, false, false
local function wr(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
emu.addEventCallback(function()
  if rd(130) ~= 0 then
    menu_t = menu_t + 1
    local inp = {start = (menu_t % 40) >= 30 and (menu_t % 40) < 34}
    -- (on the track select, move to the track first: menu 2 is that screen)
    if rd(130) == 2 and rd(134) ~= 1 then
      inp = {right = (menu_t % 20) < 4}
    end
    emu.setInput(inp, 0)
  end
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f = f + 1
  if rd(130) ~= 0 then seen = true end
  if seen and rd(130) == 0 and not rf then rf = f end
  if not rf then return end
  local r = f - rf
  local spots={{135,58,338}}

  if r < 310 then return end
  local i = (r-310)//12+1
  local p = spots[i]
  if not p then emu.stop(0) return end
  wr(53,29); wr(52,p[1]); wr(55,5); wr(54,p[2])
  wr(57,1); wr(56,p[3]-256)
  if r%12==9 then
    local t={}
    for j=0,63 do t[#t+1]=rd(1262+j) end
    print('CODES '..i..' '..table.concat(t,' '))
    shot(i)
  end
end, emu.eventType.endFrame)

emu.addMemoryCallback(function()
 local ray=rd(59)
 if rf and f-rf>=341 and f-rf<346 and (ray==19 or ray==20) then print("RAY",ray,rd(78)+rd(77)/256,rd(122),rd(123)) end
end,emu.callbackType.exec,48218,48218)
