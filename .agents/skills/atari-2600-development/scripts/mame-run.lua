-- Invoked by mame-run.py in a fresh working directory.
local machine = manager.machine
local space = machine.devices[":maincpu"].spaces["program"]
local screen = machine.screens[":screen"]
local joy = machine.ioport.ports[":joyport1:joy:JOY"].fields
local switches = machine.ioport.ports[":SWB"].fields
local fields = {
    U=joy["P1 Up"], D=joy["P1 Down"], L=joy["P1 Left"], R=joy["P1 Right"],
    F=joy["P1 Button 1"], S=switches["Select Game"], X=switches["Reset Game"]
}
local plan = {}
for step in io.lines("plan.txt") do
    local buttons, frames = step:match("^(%u*):?(%d+)$")
    table.insert(plan, {buttons=buttons, frames=tonumber(frames)})
end

-- Count scanlines from elapsed emulated time between rising edges of VSYNC.
local clock = machine.system.name == "a2600p" and 1182298 or 1193191
local periods = assert(io.open("lines.txt", "w"))
local high, last = false, nil
vsync_tap = space:install_write_tap(0, 0, "vsync", function(_, data)
    local active = (data & 2) ~= 0
    if active and not high then
        local now = machine.time:as_double()
        if last then periods:write(math.floor((now - last) * clock / 76 + 0.5), "\n") end
        last = now
    end
    high = active
end)

local index, left = 1, 0
local function press()
    for _, field in pairs(fields) do field:clear_value() end
    for key in plan[index].buttons:gmatch(".") do
        assert(fields[key], "Missing field for " .. key):set_value(1)
    end
    left = plan[index].frames
end
press()
emu.register_frame_done(function()
    left = left - 1
    if left ~= 0 then return end
    local stem = string.format("%02d", index - 1)
    screen:snapshot(stem .. ".png")
    local ram = assert(io.open(stem .. ".ram", "wb"))
    for addr = 0x80, 0xff do ram:write(string.char(space:read_u8(addr))) end
    ram:close()
    index = index + 1
    if plan[index] then
        press()
    else
        periods:close()
        vsync_tap:remove()
        print("PLAN COMPLETE")
        machine:exit()
    end
end)
