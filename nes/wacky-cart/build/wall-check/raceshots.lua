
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
  if r == 250 then shot("grid") end
  if r >= 251 and r <= 253 then
    wr(53, 29); wr(52, 192); wr(55, 5); wr(54, 64)
    wr(57, 1); wr(56, 109)
  end
  if r >= 300 and r <= 420 and r % 12 == 0 then shot(string.format("c%03d", r)) end
  if r > 420 then emu.stop(0) end
end, emu.eventType.endFrame)
