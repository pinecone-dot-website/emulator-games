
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
  local spots={{7559,1338,338},{7500,1472,372},{7168,1664,85},{7680,2368,683},{3737,1638,700},{6400,512,1010}}

  if r < 530 then return end
  local i = (r-530)//18+1
  local p = spots[i]
  if not p then emu.stop(0) return end
  wr(53,p[1]//256); wr(52,p[1]%256); wr(55,p[2]//256); wr(54,p[2]%256)
  wr(57,p[3]//256); wr(56,p[3]%256)
  if (r-530)%18==16 then shot(i) end
end, emu.eventType.endFrame)

local count=0
emu.addMemoryCallback(function()
 for i=0,63 do
   local h=rd(1326+i)
   local code=rd(1262+i)
   local edge=(h>=16 and ((i>0 and h-rd(1326+i-1)>=6) or (i<63 and h-rd(1326+i+1)>=6)))
   if edge then count=count+1 end
   if (edge and code~=50+h) or (not edge and code//2~=h) then print("BAD",i,h,code) emu.stop(1) end
 end
 if count>0 and f%50==0 then print("Corners",count) end
end,emu.callbackType.exec,48372,48372)
