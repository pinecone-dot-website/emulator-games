#!/usr/bin/env python3
"""Headless MAME runner: run a ROM, hold buttons, save screenshots, peek memory, record audio.

  python3 mame-run.py SYSTEM ROM OUTDIR STEP [STEP ...] [--peek=SPEC,...] [--sym=FILE]
                      [--wav=FILE] [--media=cart] [--rompath=DIR] [--limit=SECONDS]

  python3 mame-run.py genesis game.bin out 30 RD:60 L:200 --sym=game.sym --peek=px:w,py:w

SYSTEM is a MAME machine name: genesis (US, no TMSS ROM needed), megadriv (EU, PAL 50 Hz),
megadrij (JP). Genesis carts need no BIOS. Other machines need their ROM sets in --rompath.
A step is FRAMES or BUTTONS:FRAMES. Buttons: U D L R A B C T(Start) for pad 1. A PNG is saved
after every step (MAME's own renderer, real resolution: 320x224 in H40, 256x224 in H32).
--peek takes hex addresses (0xFF0004) or symbols from --sym (m68k-elf-nm output), each
optionally sized :b :w :l (default :b). Reads go through the 68000 bus, so $FF0000-$FFFFFF is
work RAM. --wav=FILE records the mixed audio (YM2612 + PSG).

MAME keeps emulating after a Lua error, so the run is always capped (--limit, default 120
emulated seconds), and any [LUA ERROR] line is printed.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

MAME = os.environ.get("MAME", "mame")
BUTTONS = {"U": "Up", "D": "Down", "L": "Left", "R": "Right", "A": "A", "B": "B", "C": "C",
           "T": "Start"}
SIZES = {"b": ("read_u8", 2), "w": ("read_u16", 4), "l": ("read_u32", 8)}


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--"))
    pos = [a for a in argv if not a.startswith("--")]
    if len(pos) < 3:
        sys.exit(__doc__)
    system, rom, outdir, *steps = pos
    syms = {}
    if "sym" in opts:
        for line in open(opts["sym"]):
            m = re.match(r"([0-9A-Fa-f]+) \w (\S+)$", line.strip())
            if m:
                syms[m.group(2)] = int(m.group(1), 16)
    peeks = []
    for spec in filter(None, opts.get("peek", "").split(",")):
        name, _, size = spec.partition(":")
        size = size or "b"
        if re.match(r"^(0x|\$)", name, re.I):
            addr = int(name.replace("$", "0x"), 16)
        elif name in syms:
            addr = syms[name]
        else:
            sys.exit(f"unknown symbol {name} (pass --sym=FILE from m68k-elf-nm)")
        peeks.append((name, addr & 0xFFFFFF, SIZES[size]))

    plan = []
    for s in steps or ["60"]:
        btns, n = s.split(":") if ":" in s else ("", s)
        unknown = [c for c in btns.upper() if c not in BUTTONS]
        if unknown:
            sys.exit(f"unknown button {unknown[0]} in {s}")
        plan.append((s, [BUTTONS[c] for c in btns.upper()], int(n)))

    lua = ["local plan = {"]
    for label, btns, n in plan:
        lua.append("  {label=%s, n=%d, btn={%s}}," % (
            lua_str(label), n, ",".join(lua_str(b) for b in btns)))
    lua.append("}")
    lua.append("local peeks = {%s}" % ",".join(
        "{%s,%d,%s,%d}" % (lua_str(n), a, lua_str(fn), w) for n, a, (fn, w) in peeks))
    lua.append(r'''
local fields = {}
for tag, port in pairs(manager.machine.ioport.ports) do
  if tag:find("ctrl1") or tag:find("PAD1") then
    for name, f in pairs(port.fields) do
      local b = name:match("^P1 (%w+)$")
      if b then fields[b] = f end
    end
  end
end
local space = manager.machine.devices[":maincpu"].spaces["program"]
local screen
for tag, s in pairs(manager.machine.screens) do screen = s break end
local step, left = 1, plan[1].n
local function press()
  for _, f in pairs(fields) do f:clear_value() end
  for _, b in ipairs(plan[step].btn) do
    if not fields[b] then print("NOBUTTON " .. b) else fields[b]:set_value(1) end
  end
end
press()
emu.register_frame_done(function()
  left = left - 1
  if left > 0 then return end
  local out = {}
  for _, p in ipairs(peeks) do
    out[#out+1] = string.format("%s=%0" .. p[4] .. "x", p[1], space[p[3]](space, p[2]))
  end
  local file = string.format("%02d-%s.png", step, plan[step].label:gsub("[^%w]", "_"))
  screen:snapshot(file)
  print("STEP " .. plan[step].label .. " " .. table.concat(out, " ") .. " -> " .. file)
  step = step + 1
  if not plan[step] then manager.machine:exit() return end
  left = plan[step].n
  press()
end)
''')
    os.makedirs(outdir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="mame-run-")
    script = os.path.join(work, "run.lua")
    open(script, "w").write("\n".join(lua))
    cmd = [MAME, system, "-" + opts.get("media", "cart"), os.path.abspath(rom),
           "-video", "none", "-nothrottle", "-skip_gameinfo", "-nomouse",
           "-seconds_to_run", opts.get("limit", "120"),
           "-snapshot_directory", os.path.abspath(outdir),
           "-cfg_directory", os.path.join(work, "cfg"),
           "-nvram_directory", os.path.join(work, "nvram"),
           "-autoboot_script", script]
    if "rompath" in opts:
        cmd += ["-rompath", opts["rompath"]]
    if "wav" in opts:
        cmd += ["-wavwrite", os.path.abspath(opts["wav"])]
    else:
        cmd += ["-sound", "none"]
    res = subprocess.run(cmd, capture_output=True, text=True, cwd=work)
    for line in (res.stdout + res.stderr).splitlines():
        if line.startswith("STEP "):
            label, _, rest = line[5:].partition(" ")
            print(f"{label:10} {rest.replace(' -> ', '  -> ' + outdir.rstrip('/') + '/')}")
        elif line.startswith("NOBUTTON") or "LUA ERROR" in line or "rror" in line:
            print("mame:", line)
    shutil.rmtree(work, ignore_errors=True)
    if res.returncode != 0:
        sys.exit(f"mame exited with {res.returncode}")


def lua_str(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


if __name__ == "__main__":
    main(sys.argv[1:])
