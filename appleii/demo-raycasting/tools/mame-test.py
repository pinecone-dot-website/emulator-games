#!/usr/bin/env python3
"""Run the demo on an emulated enhanced Apple IIe in MAME (real ROMs, real 1.02 MHz timing).

No disk is needed: the IIe boots from ROM to the Applesoft prompt (slots 4 and 6 are left
empty, so their cards' ROMs are not needed either). Lua then writes build/raycast.bin into
RAM at $6000 and types CALL 24576. It turns and walks with the demo's own keys, measures
renders per second from the demo's counter against MAME's frames, takes screenshots, and
checks that ESC returns to BASIC.

  python3 tools/mame-test.py [--rompath=DIR;DIR]            # screenshots, log: build/mame
  python3 tools/mame-test.py --disk=build/raycast.dsk        # boot DOS 3.3, BRUN RAYCAST: build/mame-boot
The ROM path (default ../roms) must hold apple2ee/, and for --disk a2diskiing/ and d2fdc/.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BUILD = HERE / "build"
DEFAULT_ROMS = str(HERE.parent / "roms")

LUA = r"""
local mem = manager.machine.devices[':maincpu'].spaces.program
local screen; for _, s in pairs(manager.machine.screens) do screen = s break end
local kb = manager.machine.natkeyboard
local frame, last_renders, last_frame = 0, 0, 0
local function renders() return mem:read_u8(RENDERS) + 256 * mem:read_u8(RENDERS + 1) end
local function rate(label)
  local r = renders()
  print(string.format('RATE %s: %d renders in %d frames = %.1f per second',
    label, r - last_renders, frame - last_frame, (r - last_renders) * 60 / (frame - last_frame)))
  last_renders, last_frame = r, frame
end
local function state(label)
  print(string.format('STATE %s frame=%d heading=%d x=%.2f y=%.2f renders=%d', label, frame,
    mem:read_u8(HEADING), mem:read_u8(POSX + 1) + mem:read_u8(POSX) / 256,
    mem:read_u8(POSY + 1) + mem:read_u8(POSY) / 256, renders()))
end
-- One key every 6 frames while a phase holds a key; the demo reads one key per render.
local held, base
local function loaded()
  for i, b in ipairs(BIN) do if mem:read_u8(0x6000 + i - 1) ~= b then return false end end
  return true
end
-- Start: at frame START, load the binary (or, booting a disk, type BRUN RAYCAST once DOS is
-- up). The test clock (base) starts when $6000 holds the whole binary; the phases below
-- are frames after that.
local function start()
  if DISK then
    screen:snapshot('00-dos.png')
    kb:post('BRUN RAYCAST\r')
    print('TYPED BRUN RAYCAST at frame ' .. frame)
    return
  end
  for i, b in ipairs(BIN) do mem:write_u8(0x6000 + i - 1, b) end
  print('LOADED ' .. #BIN .. ' bytes at $6000 by Lua')
  kb:post('CALL 24576\r')
end
local phases, p = {
  {at = 160, run = function() screen:snapshot('01-start.png'); state('start'); last_renders, last_frame = renders(), frame end},
  {at = 280, run = function() rate('standing'); held = 'L' end},
  {at = 400, run = function() rate('turning'); held = 'I'; screen:snapshot('02-turned.png'); state('turned') end},
  {at = 580, run = function() rate('walking'); held = nil; screen:snapshot('03-walked.png'); state('walked') end},
  {at = 590, run = function() held = 'J' end},
  {at = 650, run = function() held = 'I' end},
  {at = 830, run = function() held = nil; screen:snapshot('04-walked2.png'); state('walked2') end},
  {at = 840, run = function() kb:post('\27') end},
  {at = 1260, run = function()
     -- ESC is queued behind any keys still in MAME's buffer, so give it time.
     local pc = manager.machine.devices[':maincpu'].state['PC'].value
     screen:snapshot('05-esc.png')
     print(string.format('EXIT pc=$%04X (%s)', pc, pc >= 0x6000 and pc < 0x9600 and 'still in the demo' or 'back in ROM/BASIC'))
     print('DONE') end},
}, 1
emu.register_frame_done(function()
  local ok, err = pcall(function()
    frame = frame + 1
    if frame == START then start() end
    if frame > START and not base and frame % 5 == 0 and loaded() then
      base = frame
      print(string.format('IN RAM: $6000 matches raycast.bin at frame %d (%.1f s after starting)', frame, (frame - START) / 60))
    end
    if not base then return end
    if held and frame % 6 == 0 then kb:post(held) end
    while phases[p] and frame == base + phases[p].at do phases[p].run(); p = p + 1 end
  end)
  if not ok then print('LUAERROR ' .. tostring(err)) end
end)
"""


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--"))
    rompath = os.path.expanduser(opts.get("rompath", DEFAULT_ROMS))
    rompath = ";".join(os.path.abspath(os.path.expanduser(p)) for p in rompath.split(";"))  # MAME runs in build/mame
    labels = {m[1]: int(m[0], 16) for m in re.findall(r"al ([0-9A-F]+) \.(\w+)", (BUILD / "raycast.labels").read_text())}
    binary = (BUILD / "raycast.bin").read_bytes()
    out = BUILD / ("mame-boot" if opts.get("disk") else "mame")
    out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.png"):
        f.unlink()
    script = out / "test.lua"
    disk = opts.get("disk")
    start = 720 if disk else 240     # frames for the IIe (and DOS) to boot
    script.write_text(
        f"DISK = {'true' if disk else 'false'}\nSTART = {start}\n"
        f"RENDERS = {labels['renders']}\nHEADING = {labels['heading']}\nPOSX = {labels['posx']}\nPOSY = {labels['posy']}\n"
        + "BIN = {" + ",".join(map(str, binary)) + "}\n" + LUA)
    slots = ["-sl6", "", ] if not disk else ["-flop1", str(Path(disk).resolve())]
    cmd = ["mame", "apple2ee", "-rompath", rompath, "-sl4", "", *slots,
           "-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo", "-nomouse",
           "-seconds_to_run", "45", "-snapshot_directory", str(out), "-autoboot_script", str(script)]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=out)
    log = res.stdout + res.stderr
    (out / "test.log").write_text(log)
    lines = [l for l in log.splitlines() if re.match(r"(LOADED|TYPED|IN RAM|STATE|RATE|EXIT|DONE|LUAERROR|\[LUA ERROR)", l)]
    print("\n".join(lines))
    # MAME snapshots go into a per-system folder; bring them up a level.
    for f in (out / "apple2ee").glob("*.png") if (out / "apple2ee").exists() else []:
        f.replace(out / f.name)
    if res.returncode or "DONE" not in log or "LUAERROR" in log:
        sys.exit(f"mame failed (exit {res.returncode}); see {out / 'test.log'}")


if __name__ == "__main__":
    main(sys.argv[1:])
