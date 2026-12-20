-- MAME Spectrum with a Kempston interface. Bind by hardware bit,
-- since the human-readable keyboard labels include BASIC keywords.
local machine = manager.machine
local space = machine.devices[":maincpu"].spaces["program"]
local screen = machine.screens[":screen"]
local keys = {}
local function bind(tag, names)
    local port = assert(machine.ioport.ports[tag], tag)
    local mask = 1
    for name in names:gmatch("%S+") do
        for _, field in pairs(port.fields) do
            if field.mask == mask then keys[name] = field end
        end
        mask = mask * 2
    end
end
local rows = {"CAPS Z X C V", "A S D F G", "Q W E R T", "1 2 3 4 5",
              "0 9 8 7 6", "P O I U Y", "ENTER L K J H", "SPACE SYMBOL M N B"}
for i, row in ipairs(rows) do bind(":LINE" .. (i - 1), row) end
bind(":exp:kempjoy:JOY", "RIGHT LEFT DOWN UP FIRE")

local plan = {}
for step in io.lines("plan.txt") do
    local buttons, frames = step:match("^([^:]+):(%d+)$")
    table.insert(plan, {buttons=buttons or "", frames=tonumber(frames or step)})
end
local index, left = 1, 0
local function press()
    for _, field in pairs(keys) do field:clear_value() end
    for key in plan[index].buttons:gmatch("[^+]+") do
        assert(keys[key], "Missing input " .. key):set_value(1)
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
    ram:write(space:read_range(0x4000, 0xffff, 8))
    ram:close()
    index = index + 1
    if plan[index] then
        press()
    else
        print("PLAN COMPLETE")
        machine:exit()
    end
end)
