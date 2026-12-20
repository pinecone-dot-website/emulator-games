#!/usr/bin/env python3
"""Run a VCS cartridge headlessly. Save one PNG and 128-byte RAM dump per step."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("steps", nargs="+", help="frames or buttons:frames (UDLRF, S select, X reset)")
    parser.add_argument("--region", choices=("ntsc", "pal"), default="ntsc")
    parser.add_argument("--wav", action="store_true", help="record audio.wav in the output directory")
    parser.add_argument("--lines", type=int, help="require this many lines per VSYNC interval")
    args = parser.parse_args()
    if not args.rom.is_file():
        parser.error(f"missing cartridge {args.rom}")
    frames = 0
    for step in args.steps:
        match = re.fullmatch(r"(?:[UDLRFSX]+:)?([1-9][0-9]*)", step)
        if not match:
            parser.error(f"invalid step {step}")
        frames += int(match[1])

    system = "a2600p" if args.region == "pal" else "a2600"
    args.output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.resolve()) as work:
        base = Path(work)
        (base / "plan.txt").write_text("\n".join(args.steps))
        cmd = [os.environ.get("MAME", "mame"), system, "-cart", str(args.rom.resolve()),
               "-noreadconfig", "-skip_gameinfo", "-video", "none", "-sound", "none",
               "-nothrottle", "-seconds_to_run", str(5 + frames // 40),
               "-snapshot_directory", work, "-autoboot_script", str(Path(__file__).with_suffix(".lua").resolve())]
        if args.wav:
            cmd.extend(["-wavwrite", "audio.wav"])
        result = subprocess.run(cmd, cwd=work, env=dict(os.environ, SDL_VIDEODRIVER="dummy"),
                                capture_output=True, text=True, timeout=30 + frames // 20)
        log = result.stdout + result.stderr
        if result.returncode or "LUA ERROR" in log or "PLAN COMPLETE" not in log:
            raise SystemExit(f"MAME did not complete the plan (exit {result.returncode})\n{log}")

        for i, step in enumerate(args.steps):
            for ext in ("png", "ram"):
                path = base / f"{i:02}.{ext}"
                if not path.is_file() or not path.stat().st_size:
                    raise SystemExit(f"Missing capture {path.name}")
                shutil.move(path, args.output / path.name)
            ram = (args.output / f"{i:02}.ram").read_bytes()
            print(f"{i:02} {step:>8}  $80..87 {ram[:8].hex(' ')}  {args.output}/{i:02}.png")

        if args.wav:
            shutil.move(base / "audio.wav", args.output / "audio.wav")
        periods = (base / "lines.txt").read_text()
        (args.output / "lines.txt").write_text(periods)
        counts = [int(n) for n in periods.split()]
        print(f"{len(counts)} VSYNC intervals, line counts {sorted(set(counts))}")
        if args.lines is not None and (len(counts) < max(1, frames - 2) or set(counts) != {args.lines}):
            raise SystemExit(f"Expected regular {args.lines}-line frames, see {args.output}/lines.txt")


if __name__ == "__main__":
    main()
