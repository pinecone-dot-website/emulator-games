#!/usr/bin/env python3
"""Oil slick test in Mesen (headless). Exit 1 on failure.

  python3 tools/oiltest.py ROM LABELS TABLES_INC OUTDIR

After GO, the player is put on the track three cells before the first slick, facing it,
holding the gas. Checks: the spin-out starts on the slick, the heading turns two whole turns
and ends where it started, the controls do nothing meanwhile (Left is held throughout), and
the kart drives again after. Screenshots: the slick ahead, mid-spin, after.
"""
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
SPIN_LEN = int(re.search(r"^SPIN_LEN\s*=\s*(\d+)", open(os.path.join(os.path.dirname(__file__), "..", "src", "main.s")).read(), re.M).group(1))


def table(name):
    body = src.split(f"\n{name}:\n", 1)[1]
    vals = []
    for line in body.splitlines():
        if not line.startswith("    .byte"):
            break
        vals += [int(v[1:], 16) for v in line.split()[1].split(",")]
    return vals


ox = table("oil0_xh")[0] * 256 + table("oil0_xl")[0]   # (track 1)
oy = table("oil0_yh")[0] * 256 + table("oil0_yl")[0]
sy = oy - 768                     # 3 cells before it, heading +y (the track runs south here)
NUM_OP = int(re.search(r"^NUM_OP = (\d+)", src, re.M).group(1))
sec = table("sec0")[(sy >> 8) * 32 + (ox >> 8)]   # (so the lap counter doesn't see a jump)

lua = f'''
local menu_t = 0
local f, log = 0, {{}}
local function rd(a) return emu.read(a, emu.memType.nesMemory) end
local function wr(a, v) emu.write(a, v, emu.memType.nesMemory) end
local function shot(tag)
  local png = emu.takeScreenshot()
  print("PNG " .. tag .. " " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
end
local function pa() return rd({L["pa_hi"]}) * 256 + rd({L["pa_lo"]}) end
emu.addEventCallback(function()
  if emu.read({L["menu"]}, emu.memType.nesMemory) ~= 0 then   -- title, driver select: tap START
    menu_t = menu_t + 1
    emu.setInput({{start = (menu_t % 20) < 4}}, 0)
    return
  end
  local inp = {{a = true}}
  -- Left is ignored while spinning (let go well before the end: a drawn frame runs several
  -- ticks off one read of the pad, and any after the spin would steer)
  if log.spin and not log.back and rd({L["spin_t"]}) > 24 then inp.left = true end
  emu.setInput(inp, 0)
end, emu.eventType.inputPolled)
local turned, last = 0, nil
emu.addEventCallback(function()
  if emu.read({L["menu"]}, emu.memType.nesMemory) ~= 0 then return end   -- (from the race)
  f = f + 1
  if f == 250 then
    wr({L["px_hi"]}, {ox >> 8}); wr({L["px_lo"]}, {ox & 255})
    wr({L["py_hi"]}, {sy >> 8}); wr({L["py_lo"]}, {sy & 255})
    wr({L["pa_hi"]}, 1); wr({L["pa_lo"]}, 0)            -- 256: south
    wr({L["k_sec"] + NUM_OP}, {sec})
  end
  if f == 259 then shot("1-ahead") end   -- (a drawn frame or two after the move)
  local spin = rd({L["spin_t"]})
  if spin > 0 and not log.spin then
    log.spin = f; log.pa0 = 256; last = 256   -- the heading it was put at (no steering since)
    print(string.format("SPIN %d at %d.%03d,%d.%03d speed %d", f, rd({L["px_hi"]}), rd({L["px_lo"]}), rd({L["py_hi"]}), rd({L["py_lo"]}), rd({L["speed"]})))
  end
  if log.spin and not log.back then
    -- signed: the heading's two bytes can be read between the game's stores of them (a
    -- frame sees it 256 back, the next 256 on), so a change is taken the short way round
    local d = (pa() - last) % 1024; if d > 512 then d = d - 1024 end
    turned = turned + d; last = pa()
    if f == log.spin + 40 then shot("2-spinning") end
    if spin == 0 then
      log.back = f
      print(string.format("BACK %d after %d frames: turned %d, heading %d -> %d", f, f - log.spin, turned, log.pa0, pa()))
    end
  end
  if log.back and f == log.back + 60 then
    print(string.format("AFTER speed %d", rd({L["speed"]})))
    shot("3-after")
    emu.stop(0)
  end
  if f > 900 then print("TIMEOUT"); emu.stop(1) end
end, emu.eventType.endFrame)
'''
with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
    fh.write(lua)
out = subprocess.run([MESEN, "--testRunner", fh.name, os.path.abspath(rom)], capture_output=True, text=True).stdout
seen = {}
for line in out.splitlines():
    if line.startswith("PNG "):
        _, tag, hx = line.split(" ", 2)
        open(os.path.join(outdir, tag + ".png"), "wb").write(bytes.fromhex(hx))
        print(f"  shot {tag}.png")
        continue
    print(line)
    seen[line.split()[0] if line else ""] = line
ok = "SPIN" in seen and "BACK" in seen and "AFTER" in seen
if ok:
    b = seen["BACK"].split()
    frames, turned, h0, h1 = int(b[3]), int(b[6].rstrip(",")), int(b[8]), int(b[10])
    ok = turned == 2048 and h0 == h1 and frames >= SPIN_LEN - 2 and int(seen["AFTER"].split()[2]) > 0
    # (frames: drawn-frame pacing runs a few ticks at once, so the count is in 60 Hz frames)
print("PASS" if ok else "FAIL")
sys.exit(0 if ok else 1)
