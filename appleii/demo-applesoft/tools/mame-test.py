#!/usr/bin/env python3
"""Boot build/moofo.dsk on an emulated enhanced IIe (MAME, real ROMs) and check every act.

The program POKEs a scene number into 768. At each change Lua takes a screenshot and dumps
both hi-res pages. Two machines run at once: "auto" touches nothing and lets the show loop
back to the title; "keys" skips each wait with the space bar. Both then press ESC.
Screenshots and logs: build/mame-auto, build/mame-keys.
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
local screen; for _, s in pairs(manager.machine.screens) do screen = s break end
local kb = manager.machine.natkeyboard
local frame, last, titles, quit, done = 0, -1, 0, nil, nil
local function dump(a, b)
  local t = {} for i = a, b do t[#t + 1] = string.format('%02x', mem:read_u8(i)) end
  return table.concat(t) end
emu.register_frame_done(function() local ok, e = pcall(function()
  frame = frame + 1
  if frame < 300 then return end
  local s = mem:read_u8(768)
  if s ~= last and (s <= 14 or s == 99) then
    last = s
    if s == 2 then titles = titles + 1 end
    print(string.format('SCENE %d %d %s %s', s, frame, dump(0x2000, 0x3fff), dump(0x4000, 0x5fff)))
    -- Wait a little so the act has drawn something.
    done = {at = frame + 45, name = string.format('%02d-%d.png', s, titles)}
  end
  if done and frame >= done.at then screen:snapshot(done.name); done = nil
    if last == 99 then
      print('PROGRAM ends at ' .. (mem:read_u8(0xAF) + 256 * mem:read_u8(0xB0)))
      print('DONE'); manager.machine:exit() end end
  if KEYS and last >= 2 and last < 99 and frame % 40 == 0 and titles < 2 then kb:post(' ') end
  if titles == 2 and last == 2 and not quit and not done then quit = frame; kb:post('\27') end
end) if not ok then print('LUAERROR ' .. tostring(e)) end end)
"""


def run(name):
    out = BUILD / f"mame-{name}"
    out.mkdir(parents=True, exist_ok=True)
    for f in out.rglob("*.png"):
        f.unlink()
    (out / "test.lua").write_text(f"KEYS = {'true' if name == 'keys' else 'false'}\n" + LUA)
    r = subprocess.run(
        ["mame", "apple2ee", "-rompath", str(ROMS), "-sl4", "", "-flop1", str(BUILD / "moofo.dsk"),
         "-video", "none", "-sound", "none", "-nothrottle", "-skip_gameinfo", "-nomouse",
         "-cfg_directory", str(out), "-nvram_directory", str(out), "-seconds_to_run", "400",
         "-snapshot_directory", str(out), "-autoboot_script", str(out / "test.lua")],
        cwd=out, capture_output=True, text=True, timeout=110)
    (out / "test.log").write_text(r.stdout + r.stderr)
    for f in (out / "apple2ee").glob("*.png"):
        f.replace(out / f.name)
    scenes = [(int(s), int(f), bytes.fromhex(a), bytes.fromhex(b)) for s, f, a, b in
              re.findall(r"SCENE (\d+) (\d+) (\w+) (\w+)", r.stdout)]
    rest = [l for l in (r.stdout + r.stderr).splitlines() if re.match("DONE|LUAERR|PROGRAM", l)]
    return scenes, rest


def row(y):
    return y % 8 * 0x400 + y // 8 % 8 * 0x80 + y // 64 * 0x28


def pixels(page):
    return {(c * 7 + b, y) for y in range(192) for c in range(40) for b in range(7) if page[row(y) + c] >> b & 1}


def main():
    bad = 0

    def check(what, ok, note=""):
        nonlocal bad
        bad += not ok
        print(("ok   " if ok else "FAIL ") + what, note)

    with ThreadPoolExecutor(2) as ex:
        results = dict(zip(("auto", "keys"), ex.map(run, ("auto", "keys"))))
    title, ending = ((BUILD / f"{n}.bin").read_bytes() for n in ("title", "ending"))
    for name, (scenes, rest) in results.items():
        print(f"-- {name}: " + ", ".join(f"{s}@{f / 60:.0f}s" for s, f, *_ in scenes), "|", "; ".join(rest))
        # On the second lap ENDING is already in memory, so scene 1 can last less than a frame.
        first = next((i for i, sc in enumerate(scenes) if sc[0] == 1), 0)
        scenes = scenes[:first + 1] + [sc for sc in scenes[first + 1:] if sc[0] != 1]
        order = [s for s, *_ in scenes]
        want = [0, *range(1, 15), 2, 99]
        check("scenes in order, loops, ESC quits", order[-len(want):] == want and "DONE" in rest)
        if order[-len(want):] != want:
            continue
        s = {n: (a, b) for n, _, a, b in scenes[-len(want):-2]}
        check("title on page 1", s[1][0][:0x1FF8] == title)
        check("title was loaded while page 2 was still blank", not any(s[1][1][:0x1FF8]))
        check("title loaded again on the second lap", scenes[-2][2][:0x1FF8] == title)
        check("ending on page 2, intact to the finale", s[2][1][:0x1FF8] == ending == s[14][1][:0x1FF8])
        check("act 2: background identical after the abduction", s[4][0] == s[6][0] and s[4][0] != s[5][0])
        lost = pixels(s[7][0]) - pixels(s[8][0])
        check("act 3: hole only under the DRAWn cow", bool(lost) and min(lost)[0] > 140,
              f"{len(lost)} pixels, x {min(lost)[0]}-{max(lost)[0]}" if lost else "no hole")
        lines = [sum((x, 80) in pixels(s[9][0]) for x in (2 * ((14 + 35 * c) // 2), 2 * ((14 + 35 * c) // 2) + 9))
                 for c in range(8)]
        check("act 4: lines visible per HCOLOR", lines == [0, 1, 1, 2, 0, 1, 1, 2], lines)
        fills = [s[n][0][row(5):row(5) + 2].hex() for n in range(10, 14)]
        check("act 4: fills", fills == ["2a55", "552a", "aad5", "d5aa"], fills)
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
