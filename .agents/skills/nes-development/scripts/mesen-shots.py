#!/usr/bin/env python3
"""Cycle-accurate screenshots from Mesen's headless test runner (no GUI, no settings changes).

  python3 mesen-shots.py ROM OUTDIR STEP [STEP ...] [--peek=ADDR,...] [--labels=FILE]

A step is FRAMES or BUTTONS:FRAMES (buttons U D L R A B S T, as in headless-run.mjs). A PNG is
saved after every step. Mesen's Lua sandbox blocks file access by default, so the script prints
each screenshot as hex on stdout and this wrapper decodes it. --peek reads CPU-bus bytes
(hex addresses, or names from an ld65 -Ln labels file).
"""
import os
import re
import subprocess
import sys
import tempfile

MESEN = os.environ.get("MESEN", "/Applications/Mesen.app/Contents/MacOS/Mesen")
KEYS = {"U": "up", "D": "down", "L": "left", "R": "right", "A": "a", "B": "b", "S": "select", "T": "start"}


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--"))
    rom, outdir, *steps = [a for a in argv if not a.startswith("--")]
    labels = {}
    if "labels" in opts:
        for line in open(opts["labels"]):
            m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
            if m:
                labels[m.group(2)] = int(m.group(1), 16)
    peeks = []
    for p in filter(None, opts.get("peek", "").split(",")):
        peeks.append((p, int(p.replace("$", "0x"), 16) if re.match(r"^(0x|\$)", p) else labels[p]))
    plan = []
    for s in steps or ["60"]:
        btns, n = s.split(":") if ":" in s else ("", s)
        plan.append((s, [KEYS[c] for c in btns.upper()], int(n)))

    lua = ["local plan = {"]
    for label, btns, n in plan:
        lua.append('  {label=%r, n=%d, btn={%s}},' % (label, n, ",".join(f"{b}=true" for b in btns)))
    lua.append("}")
    lua.append("local peeks = {%s}" % ",".join(f'{{"{n}",{a}}}' for n, a in peeks))
    lua.append(r'''
local step, left = 1, plan[1].n
emu.addEventCallback(function()
  local s = plan[step]
  if s then emu.setInput(s.btn, 0) end
end, emu.eventType.inputPolled)
emu.addEventCallback(function()
  left = left - 1
  if left > 0 then return end
  local out = {}
  for _, p in ipairs(peeks) do out[#out+1] = string.format("%s=%02x", p[1], emu.read(p[2], emu.memType.nesMemory)) end
  print("STEP " .. step .. " " .. plan[step].label .. " " .. table.concat(out, " "))
  local png = emu.takeScreenshot()
  print("PNG " .. (png:gsub(".", function(c) return string.format("%02x", c:byte()) end)))
  step = step + 1
  if not plan[step] then emu.stop(0) return end
  left = plan[step].n
end, emu.eventType.endFrame)
''')
    with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as f:
        f.write("\n".join(lua))
        script = f.name
    res = subprocess.run([MESEN, "--testRunner", script, os.path.abspath(rom)],
                         capture_output=True, text=True, timeout=600)
    os.makedirs(outdir, exist_ok=True)
    idx = 0
    for line in res.stdout.splitlines():
        if line.startswith("STEP "):
            _, n, label, *rest = line.split(" ")
            idx, name = int(n), re.sub(r"\W", "_", label)
            print(f"{label:10} {' '.join(rest)}", end="")
        elif line.startswith("PNG "):
            path = os.path.join(outdir, f"{idx:02d}-{name}.png")
            open(path, "wb").write(bytes.fromhex(line[4:]))
            print(f"  -> {path}")
        elif line.strip():
            print("mesen:", line)
    if res.returncode != 0:
        sys.exit(f"Mesen exited with {res.returncode}")


if __name__ == "__main__":
    main(sys.argv[1:])
