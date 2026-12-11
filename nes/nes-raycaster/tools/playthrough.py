#!/usr/bin/env python3
"""A bot plays the whole thing in Mesen (headless) and checks each step. Exit 1 on failure.

  python3 tools/playthrough.py ROM LABELS TABLES_INC OUTDIR

The bot walks (breadth-first path, steering with Left/Right/Up like a player) to the locked
door first and pushes on it: the door must stay shut and say LOCKED. Then it fetches the key,
goes back, opens the door and walks through: area 2 must load. Screenshots of each stage go
to OUTDIR.
"""
import os
import re
import subprocess
import sys
import tempfile
from collections import deque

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


grid = table("map1")
start = (consts["START1_X"] // 256, consts["START1_Y"] // 256)
key = (consts["KEY_X"] // 256, consts["KEY_Y"] // 256)
door = (consts["DOOR_X"], consts["DOOR_IDX"] // 16)
front = (door[0] - 1, door[1])


def path(a, b):
    prev, q = {a: None}, deque([a])
    while q:
        c = q.popleft()
        if c == b:
            break
        for d in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            n = (c[0] + d[0], c[1] + d[1])
            if 0 <= n[0] < 16 and 0 <= n[1] < 16 and grid[n[1] * 16 + n[0]] == 0 and n not in prev:
                prev[n] = c
                q.append(n)
    out, c = [], b
    while c != a:
        out.append(c)
        c = prev[c]
    return out[::-1]


# waypoints: (x, y, action) ; action "push" = face east and hold Up against the door
view = (door[0] - 3, door[1])
legs = path(start, front) + [front + ("push",)] + path(front, key) + path(key, view) \
    + [view + ("look",)] + path(view, front) + [front + ("push",)] + path(front, view) \
    + [view + ("look",)] + path(view, front) + [(door[0], door[1], "go")]
wp = ",".join("{%d,%d,%s}" % (p[0], p[1], '"%s"' % p[2] if len(p) > 2 else "nil") for p in legs)

lua = f'''
local W = {{{wp}}}
local i, f, push, done_at = 1, 0, 0, nil
local log = {{}}
local function rd(n) return emu.read(n, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
local shots = {{}}
local function once(tag) if not shots[tag] then shots[tag] = true; shot(tag) end end
emu.addEventCallback(function()
  local px = rd({L["px_hi"]}) + rd({L["px_lo"]}) / 256
  local py = rd({L["py_hi"]}) + rd({L["py_lo"]}) / 256
  local pa = (rd({L["pa_hi"]}) * 256 + rd({L["pa_lo"]})) * 2 * math.pi / 1024
  local w = W[i]
  if not w then emu.setInput({{}}, 0) return end
  local tx, ty = w[1] + 0.5, w[2] + 0.5
  local action = w[3]
  local want
  if action == "push" or action == "look" then want = 0 else want = math.atan(ty - py, tx - px) end
  local diff = (want - pa + math.pi) % (2 * math.pi) - math.pi
  local inp = {{}}
  local dead = (action == "look" or action == "push") and 0.12 or 0.08
  if diff > dead then inp.right = true elseif diff < -dead then inp.left = true end
  if math.abs(diff) < 0.5 then inp.up = true end
  if action == "push" then
    if math.abs(diff) < 0.15 then push = push + 1 end
    if push > 40 then push = 0; i = i + 1 end
  elseif action == "look" then
    inp.up = nil
    if math.abs(diff) < 0.15 then push = push + 1 end
    if push == 70 then
      shot(rd({L["door_state"]}) == 0 and "0-door-shut" or "6-door-open")
      push = 0; i = i + 1
    end
  elseif action == "go" then
    if rd({L["area"]}) == 2 then i = i + 1 end
  elseif math.abs(tx - px) < 0.35 and math.abs(ty - py) < 0.35 then
    i = i + 1
  end
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  f = f + 1
  local key, ds, area, dopen = rd({L["have_key"]}), rd({L["door_state"]}), rd({L["area"]}), rd({L["door_open"]})
  local w = W[i]
  local px, py = rd({L["px_hi"]}), rd({L["py_hi"]})
  if w and w[3] == "push" and key == 0 and push == 30 then
    print(string.format("LOCKED_TRY door_state=%d msg0=%d", ds, rd({L["msg_buf"]})))
    shot("1-locked")
  end
  if key == 0 and rd(0x200 + 48) ~= 0xFF and math.abs(px - {key[0]}) + math.abs(py - {key[1]}) <= 4 then
    once("2-key-ahead")
  end
  if key == 1 and not log.key then log.key = f; print("KEY " .. f); shot("3-got-key") end
  if ds == 1 and dopen > 120 then once("4-door-sliding") end
  if ds == 2 and not log.open then log.open = f; print("OPEN " .. f) end
  if area == 2 and not log.area then log.area = f; print("AREA2 " .. f) end
  if log.area and f == log.area + 40 then shot("5-area2") end
  if log.area and f == log.area + 40 then
    print(string.format("END x=%d y=%d", px, py))
    emu.stop(0)
  end
  if f > 7200 then print(string.format("TIMEOUT wp=%d of %d (%s) at %d,%d door=%d,%d area=%d", i, #W, tostring(W[i] and W[i][3]), px, py, ds, dopen, area)); emu.stop(1) end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
out = subprocess.run([MESEN, "--testRunner", fh.name, os.path.abspath(rom)], capture_output=True, text=True).stdout
ok = True
seen = {}
for line in out.splitlines():
    if line.startswith("PNG "):
        _, tag, hx = line.split(" ", 2)
        open(os.path.join(outdir, tag + ".png"), "wb").write(bytes.fromhex(hx))
        print(f"  shot {tag}.png")
    else:
        print(line)
        k = line.split()[0] if line else ""
        seen[k] = line
locked = seen.get("LOCKED_TRY", "")
ok &= "door_state=0" in locked and "msg0=0" not in locked
ok &= all(k in seen for k in ("KEY", "OPEN", "AREA2", "END"))
if ok:
    k, o, a = (int(seen[t].split()[1]) for t in ("KEY", "OPEN", "AREA2"))
    ok &= k < o < a
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
