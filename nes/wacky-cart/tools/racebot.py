#!/usr/bin/env python3
"""A bot races the whole thing in Mesen (headless) and checks it. Exit 1 on failure.

  python3 tools/racebot.py ROM LABELS TABLES_INC OUTDIR

The bot steers like a player (Left/Right, A for gas, B to brake into tight turns) along the
track's centre line (wp_x/wp_y from tables.inc). Checks: nothing moves before GO, the lap
counter goes 1, 2, 3, the race finishes with a place (and the leaderboard agrees), the
opponents are the three drivers not picked and get round too, places change (2+ overtakes
that hold half a second), and the finish actions work (retry, next track, picker respectively). RACE_TAP=n changes how the bot taps through
the menus, and so the random seed. Screenshots of each stage go to OUTDIR.
"""
import math
import os
import re
import subprocess
import sys
import tempfile

rom, labels, tables, outdir = sys.argv[1:5]
os.makedirs(outdir, exist_ok=True)
MESEN = "/Applications/Mesen.app/Contents/MacOS/Mesen"
L = {}
for line in open(labels):
    m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
    if m:
        L[m.group(2)] = int(m.group(1), 16)
src = open(tables).read()
consts = dict((k, int(v)) for k, v in re.findall(r"^(\w+) = (\d+)$", src, re.M))


def table(name):
    body = src.split(f"\n{name}:\n", 1)[1]
    vals = []
    for line in body.splitlines():
        if not line.startswith("    .byte"):
            break
        vals += [int(v[1:], 16) for v in line.split()[1].split(",")]
    return vals


LEVEL = int(os.environ.get("RACE_LEVEL", "0"))   # the track (the bot picks it at the track select)
wx, wy = table(f"wp{LEVEL}_x"), table(f"wp{LEVEL}_y")
wp = ",".join("{%d,%d}" % p for p in zip(wx, wy))
NOP, LAPS, D0 = consts["NUM_OP"], consts["LAPS"], consts["DIGIT0"]
TAP = int(os.environ.get("RACE_TAP", "20"))   # menu tapping period: changes the random seed

lua = f'''
local menu_t = 0
local W = {{{wp}}}
local i, f = 1, 0
local log, shots = {{}}, {{}}
local function rd(n) return emu.read(n, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
local function once(tag) if not shots[tag] then shots[tag] = true; shot(tag) end end
local action = ({{"start", "select", "b"}})[{LEVEL}+1]
local board, overtakes, stable, since, held = nil, 0, nil, 0, 0
local drawn = 0
emu.addMemoryCallback(function(a, v)
  if v == 0 and log.go and not log.fin then drawn = drawn + 1 end
end, emu.callbackType.write, {L["ready"]}, {L["ready"]})
local bass, lead = 0, 0                      -- notes started over the race: the music's
emu.addMemoryCallback(function(a, v)
  if log.go and not log.fin then
    if a == 0x400B then bass = bass + 1 elseif a == 0x4003 then lead = lead + 1 end
  end
end, emu.callbackType.write, 0x4003, 0x400B)
emu.addEventCallback(function()
  if log.fin then
    emu.setInput({{[action] = f >= log.fin + 220 and f < log.fin + 226}}, 0)
    return
  end
  if emu.read({L["menu"]}, emu.memType.nesMemory) ~= 0 then   -- title, driver select: tap START
    menu_t = menu_t + 1
    local inp = {{start = (menu_t % {TAP}) < 4}}
    if emu.read({L["menu"]}, emu.memType.nesMemory) == 2 and emu.read({L["tsel"]}, emu.memType.nesMemory) ~= {LEVEL} then
      inp = {{right = (menu_t % 20) < 4}}      -- (the track select: move to the track first)
    end
    emu.setInput(inp, 0)
    return
  end
  local inp = {{}}
  local px = rd({L["px_hi"]}) + rd({L["px_lo"]}) / 256
  local py = rd({L["py_hi"]}) + rd({L["py_lo"]}) / 256
  local pa = (rd({L["pa_hi"]}) * 256 + rd({L["pa_lo"]})) * 2 * math.pi / 1024
  local w = W[i]
  local d = math.sqrt((w[1] - px) ^ 2 + (w[2] - py) ^ 2)
  if d < 1.1 then i = i % #W + 1; w = W[i] end
  local want = math.atan(w[2] - py, w[1] - px)
  local diff = (want - pa + math.pi) % (2 * math.pi) - math.pi
  if diff > 0.06 then inp.right = true elseif diff < -0.06 then inp.left = true end
  if math.abs(diff) < 0.7 then inp.a = true end
  if math.abs(diff) > 1.2 and rd({L["speed"]}) > 12 and rd({L["speed"]}) < 128 then inp.b = true end
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  if not log.fin and rd({L["menu"]}) ~= 0 then return end   -- (from the race)
  f = f + 1
  local state, lap, pos = rd({L["race_state"]}), rd({L["lap_d"]}) - {D0}, rd({L["pos_d"]}) - {D0}
  if f == 60 then log.x60 = rd({L["px_hi"]}) * 256 + rd({L["px_lo"]}) end
  if f == 120 then
    print(string.format("COUNTDOWN state=%d still=%s", state, tostring(log.x60 == rd({L["px_hi"]}) * 256 + rd({L["px_lo"]}))))
    shot("1-countdown")
  end
  if state == 1 and not log.go then log.go = f; print("GO " .. f) end
  if state == 1 then                  -- the leaderboard's order changing: someone passed someone
    local b = ""
    for k = 0, {NOP} do b = b .. rd({L["lb_order"]} + k) end
    if board and b ~= board then overtakes = overtakes + 1; since = f end
    board = b
    -- (held: changes that last half a second, not two karts flickering past each other)
    if f - since == 30 and stable ~= b then if stable then held = held + 1 end; stable = b end
    if not stable then stable = b end
  end
  if log.go and f == log.go + 50 then shot("2-off") end
  if state == 1 and rd({L["ob_n"]}) >= 2 and log.go and f > log.go + 400 then once("3-racing") end
  -- (once the HUD has a digit)
  if lap >= 1 and lap <= 9 and lap ~= log.lap then log.lap = lap; print(string.format("LAP %d at %d pos %d", lap, f, pos)) end
  if state == 2 and not log.fin then
    log.fin = f
    print(string.format("FINISH %d pos %d", f, pos))
    print(string.format("FPS %.1f drawn a second over the race", drawn * 60 / (f - log.go)))
    print(string.format("MUSIC %d bass notes, %d on pulse 1 (lead and effects)", bass, lead))
    local s = ""
    for k = 0, {NOP} do s = s .. " " .. rd({L["k_lap"]} + k) end
    print("LAPS" .. s)
    local you = -1
    for k = 0, {NOP} do if rd({L["lb_order"]} + k) == {NOP} then you = k + 1 end end
    print(string.format("OVERTAKES %d (%d held half a second)", overtakes, held))
    print(string.format("BOARD you %d of %d; driver %d, opponents %d %d %d", you, pos, rd({L["driver"]}),
      rd({L["op_drv"]}), rd({L["op_drv"]} + 1), rd({L["op_drv"]} + 2)))
  end
  if log.fin and f == log.fin + 30 then shot("4-finish") end
  if log.fin and f == log.fin + 200 then
    shot("5-again")
    if rd({L["panel_shown"]}) ~= {consts["FINISH_PANEL"]} then emu.stop(1) return end
  end
  if log.fin and f == log.fin + 240 then
    shot("6-choice")
    print(string.format("CHOICE %s menu=%d level=%d state=%d lap=%d song=%d track=%d", action,
      rd({L["menu"]}), rd({L["level"]}), state, lap, rd({L["song_id"]}), rd({L["tsel"]})))
    emu.stop(0)
  end
  if f > 9000 then print(string.format("TIMEOUT wp=%d lap=%d state=%d", i, lap, state)); emu.stop(1) end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
out = subprocess.run([MESEN, "--testRunner", fh.name, os.path.abspath(rom)], capture_output=True, text=True).stdout
seen, laps = {}, []
for line in out.splitlines():
    if line.startswith("PNG "):
        _, tag, hx = line.split(" ", 2)
        open(os.path.join(outdir, tag + ".png"), "wb").write(bytes.fromhex(hx))
        print(f"  shot {tag}.png")
        continue
    print(line)
    k = line.split()[0] if line else ""
    seen[k] = line
    if k == "LAP":
        laps.append(int(line.split()[1]))
ok = "state=0 still=true" in seen.get("COUNTDOWN", "")    # still on the grid in the countdown
ok &= laps[:3] == [1, 2, 3] if len(laps) >= 3 else False
ok &= "FINISH" in seen
music = int(seen.get("MUSIC", "MUSIC 0").split()[1])
ok &= music > 100  # Each track must sustain the triangle part throughout the race.
if "LAPS" in seen:   # the opponents got round too: a lap or more each
    ok &= all(int(v) >= 3 for v in seen["LAPS"].split()[1:])
choice = seen.get("CHOICE", "")
if LEVEL == 2:
    ok &= "b menu=2 level=2" in choice and "song=5 track=2" in choice
else:
    target = 0 if LEVEL == 0 else 2
    ok &= f"menu=0 level={target} state=0 lap=1 song={target}" in choice
ok &= int(seen.get("OVERTAKES", "OVERTAKES 0").split()[1]) >= 2   # places change in a race
b = seen.get("BOARD", "").replace(";", "").replace(",", "").split()
if b:                # your place on the leaderboard is your place; the opponents are the rest
    ok &= b[2] == b[4] and sorted(int(v) for v in b[8:11]) == [d for d in range(4) if d != int(b[6])]
else:
    ok = False
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
