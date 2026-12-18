
local menu_t = 0
local f, log = 0, {}
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
local function wr(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
local function pa() return rd(57) * 256 + rd(56) end
emu.addEventCallback(function()
  if emu.read(130, emu.memType.nesMemory) ~= 0 then   -- title, driver select: tap START
    menu_t = menu_t + 1
    emu.setInput({start = (menu_t % 20) < 4}, 0)
    return
  end
  local inp = {b = true}
  if log.spin then
    if rd(154) > 64 then
      inp = {left = true, b = true}
    elseif not log.back or f < log.back + 12 then
      inp = {right = true, a = true}
    else
      inp = {b = true}
    end
  end
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)

-- Sample between physics ticks. A video frame can span several ticks or split a 16-bit store.
emu.addMemoryCallback(function()
  local spin = rd(154)
  if spin > 0 and not log.spin then log.spin = f end
  if log.spin and not log.back then
    local x = rd(53) * 256 + rd(52)
    local y = rd(55) * 256 + rd(54)
    print("TICK", f, spin, x, y, pa(), rd(140))
    if spin == 0 then log.back = f end
  end
end, emu.callbackType.exec, 43446, 43446)
emu.addEventCallback(function()
  if emu.read(130, emu.memType.nesMemory) ~= 0 then return end   -- (from the race)
  f = f + 1
  if f == 250 then
    wr(53, 13); wr(52, 179)
    wr(55, 7); wr(54, 48)
    wr(57, 3); wr(56, 0); wr(140, 247)            -- 256: south
    wr(1531, 31)
  end
  if f == 259 then shot("1-ahead") end   -- (a drawn frame or two after the move)
  if log.spin and f == log.spin + 40 then shot("2-spinning") end
  if log.back and f == log.back + 12 then
    print("GAS", pa(), rd(140))
    shot("3-after")
  end
  if log.back and f == log.back + 18 then
    local speed = rd(140)
    print("BRAKE", speed < 128 and speed or speed - 256)
    emu.stop(0)
  end
  if f > 900 then print("TIMEOUT"); emu.stop(1) end
end, emu.eventType.endFrame)
