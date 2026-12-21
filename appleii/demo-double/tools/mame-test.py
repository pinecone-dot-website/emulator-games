#!/usr/bin/env python3
"""Boot build/moofo2.dsk in MAME (real ROMs) and check both double-resolution scenes.

Three machines run at once: "auto" watches two laps, then presses ESC; "keys" skips with the
space bar, once in mid-beam; "small" has a plain 80-column card (no 64K) and must get a polite
refusal. Lua reads aux RAM straight from the card, whatever the soft switches say.
Screenshots and logs: build/mame-*.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
BUILD = HERE / "build"
ROMS = Path(sys.argv[1] if len(sys.argv) > 1 else HERE.parent / "roms").resolve()

LUA = r"""
local mem = manager.machine.devices[':maincpu'].spaces.program
local ram = {}
for t, d in pairs(manager.machine.devices) do
  if t == ':aux:ext80' then for n, i in pairs(d.items) do if n:find('m_ram') then ram.aux = emu.item(i) end end end
  if t == ':ram' then for n, i in pairs(d.items) do if n:find('m_pointer') or n:find('m_ram') then ram.main = emu.item(i) end end end
end
local screen; for _, s in pairs(manager.machine.screens) do screen = s break end
local kb = manager.machine.natkeyboard
local frame, last, laps, sent, over = 0, 0, 0, {}, nil
local function dump(r, a, n) return (r:read_block(a, n):gsub('.', function(c) return string.format('%02x', c:byte()) end)) end
local function pages(tag)
  print(string.format('PAGES %s %s %s %s %s', tag, dump(ram.aux, 0x2000, 0x2000), dump(ram.main, 0x2000, 0x2000),
    dump(ram.aux, 0x4000, 0x2000), dump(ram.main, 0x4000, 0x2000))) end
local function once(k, f) if not sent[k] then sent[k] = true f() end end
local rate = {}
emu.register_frame_done(function() local ok, e = pcall(function()
  frame = frame + 1
  if frame == 300 and not ram.main then print('NOMAIN') end
  if frame < 300 then return end
  local s, i = mem:read_u8(6), mem:read_u8(7)
  if SMALL then if frame == 3000 then screen:snapshot('refused.png') print('DONE') manager.machine:exit() end return end
  if s ~= last and (s == 1 or s == 2 or s == 99) then
    if s == 1 then laps = laps + 1 end
    print(string.format('SCENE %d lap %d at %.1f s', s, laps, frame / 60))
    if s == 1 and laps > 1 and ram.main then pages('end' .. (laps - 1)) end
    last = s; over = frame
  end
  local k = laps .. '-' .. s .. '-'
  if laps > 0 and s == 1 then
    for _, n in ipairs{2, 50, 100} do if i == n then once(k .. n, function() screen:snapshot(string.format('%splasma-%03d.png', k, n)) end) end end
  elseif laps > 0 and s == 2 then
    for _, n in ipairs{1, 40, 80, 100, 125, 150, 170, 200, 254} do
      if i == n then once(k .. n, function() screen:snapshot(string.format('%scow-%03d.png', k, n)) end) end end
  end
  for _, r in ipairs{{1, 10, 100, 'plasma'}, {2, 5, 85, 'saucer in'}, {2, BEAM_ON + 2, BEAM_OFF - 4, 'lift'}} do
    if laps == 1 and s == r[1] then
      if i == r[2] and not rate[r[4]] then rate[r[4]] = frame end
      if i == r[3] and rate[r[4]] then once('r' .. r[4], function()
        print(string.format('RATE %s %.1f per second', r[4], (r[3] - r[2]) * 60 / (frame - rate[r[4]]))) end) end
    end
  end
  if KEYS and laps == 1 and s == 1 and i == 20 then once('a', function() kb:post(' ') end) end
  if KEYS and laps == 1 and s == 2 and i == BEAM_ON + 20 then once('b', function() kb:post(' ') end) end
  if laps == 3 and i == 5 then once('q', function() kb:post('\27') end) end
  if KEYS and laps == 2 and s == 2 and i == BEAM_ON + 20 then once('q', function() kb:post('\27') end) end
  if s == 99 and frame == over + 60 then screen:snapshot('end.png') print('DONE') manager.machine:exit() end
end) if not ok then print('LUAERROR ' .. tostring(e)) manager.machine:exit() end end)
"""


def run(name):
    out = BUILD / f"mame-{name}"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.rglob("*.png"):
        f.unlink()
    consts = "\n".join(re.findall(r"BEAM_O\w+ = \d+", (BUILD / "data.inc").read_text()))
    (out / "test.lua").write_text(
        f"KEYS = {'true' if name == 'keys' else 'false'}\nSMALL = {'true' if name == 'small' else 'false'}\n{consts}\n" + LUA)
    r = subprocess.run(
        ["mame", "apple2ee", "-rompath", str(ROMS), "-sl4", "", *(["-aux", "std80"] if name == "small" else []),
         "-flop1", str(BUILD / "moofo2.dsk"),
         "-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo", "-nomouse",
         "-cfg_directory", str(out), "-nvram_directory", str(out), "-seconds_to_run", "300",
         "-snapshot_directory", str(out), "-autoboot_script", str(out / "test.lua")],
        cwd=out, capture_output=True, text=True, timeout=110)
    log = r.stdout + r.stderr
    (out / "test.log").write_text(log)
    for l in log.splitlines():
        if not l.startswith(("PAGES", "Average")):
            print(f"{name}: {l[:200]}")
    return log


def visible(page):
    """The 7,680 bytes on screen, without the holes."""
    return b"".join(page[(o := y % 8 * 0x400 + y // 8 % 8 * 0x80 + y // 64 * 0x28):o + 40] for y in range(192))


def main():
    bad = 0

    def check(what, ok):
        nonlocal bad
        bad += not ok
        print(("ok   " if ok else "FAIL ") + what)

    names = ("auto", "keys", "small")
    with ThreadPoolExecutor(3) as ex:
        logs = dict(zip(names, ex.map(run, names)))
    scene = (BUILD / "scene.bin").read_bytes().ljust(0x4000, b"\0")
    want = visible(scene[:0x2000]), visible(scene[0x2000:])
    for name in ("auto", "keys"):
        check(f"{name}: ESC returns to BASIC", "SCENE 99" in logs[name] and "DONE" in logs[name])
        laps = re.findall(r"PAGES (\w+) (\w+) (\w+) (\w+) (\w+)", logs[name])
        check(f"{name}: got page dumps", len(laps) >= 1)
        for tag, *p in laps:
            p = [visible(bytes.fromhex(x)) for x in p]
            check(f"{name} {tag}: clean picture intact, aux and main", (p[2], p[3]) == want)
            if name == "auto":      # here the show ran to its end: nothing may be left behind
                check(f"{name} {tag}: screen identical to it, nothing left behind", (p[0], p[1]) == want)
    check("small: refused without starting", "SCENE" not in logs["small"] and "DONE" in logs["small"])
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
