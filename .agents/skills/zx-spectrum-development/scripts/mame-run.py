#!/usr/bin/env python3
"""Play a 48K or 128K Spectrum snapshot or capture MAME frames and 48 KiB RAM dumps."""
import argparse
import os
from pathlib import Path
import re
import subprocess
import tempfile

from skoolkit import ROM48, ROM128
from skoolkit.snapshot import Snapshot


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("steps", nargs="*", help="frames or keys:frames, e.g. 15 P+SPACE:6 LEFT:8")
    parser.add_argument("--play", action="store_true", help="open MAME interactively")
    parser.add_argument("--wav", action="store_true", help="save audio.wav during tests")
    args = parser.parse_args()
    snapshot = args.snapshot.resolve()
    if not snapshot.is_file() or snapshot.suffix.lower() not in (".sna", ".z80"):
        parser.error("expected a .sna or .z80 file")
    if args.play:
        if args.output or args.steps or args.wav:
            parser.error("--play takes only a snapshot")
        output = snapshot.parent
    else:
        if not args.output or not args.steps:
            parser.error("provide an output directory and steps, or --play")
        output = args.output.resolve()
    frames = 0
    key = r"(?:[A-Z0-9]|SPACE|ENTER|CAPS|SYMBOL|LEFT|RIGHT|UP|DOWN|FIRE)"
    for step in args.steps:
        match = re.fullmatch(rf"(?:{key}(?:\+{key})*:)?([1-9][0-9]*)", step)
        if not match:
            parser.error(f"invalid step {step}")
        frames += int(match[1])

    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output) as work:
        base = Path(work)
        # Use installed firmware without copying it into a game.
        model = Snapshot.get(str(snapshot)).machine
        if model == "48K":
            system, firmware = "spectrum", {"spectrum.rom": ROM48}
        elif model == "128K":
            system = "spec128"
            firmware = {"zx128_0.rom": ROM128[0], "zx128_1.rom": ROM128[1]}
        else:
            parser.error(f"unsupported snapshot machine {model}")
        roms = base / "roms" / system
        roms.mkdir(parents=True)
        for name, source in firmware.items():
            (roms / name).symlink_to(Path(source).resolve())
        cmd = [os.environ.get("MAME", "mame"), system, "-dump", str(snapshot),
               "-exp", "kempjoy", "-noreadconfig", "-skip_gameinfo"]
        if args.play:
            subprocess.run(cmd, cwd=work, check=True)
            return
        (base / "plan.txt").write_text("\n".join(args.steps))
        cmd.extend(["-video", "none", "-sound", "none", "-nothrottle",
                    "-seconds_to_run", str(5 + frames // 40), "-snapshot_directory", work,
                    "-autoboot_script", str(Path(__file__).resolve().with_suffix(".lua"))])
        if args.wav:
            cmd.extend(["-wavwrite", "audio.wav"])
        result = subprocess.run(cmd, cwd=work, env=dict(os.environ, SDL_VIDEODRIVER="dummy"),
                                capture_output=True, text=True, timeout=30 + frames // 20)
        log = result.stdout + result.stderr
        if result.returncode or "LUA ERROR" in log or "PLAN COMPLETE" not in log:
            raise SystemExit(f"MAME did not finish (exit {result.returncode})\n{log}")
        for i, step in enumerate(args.steps):
            ram = base / f"{i:02}.ram"
            png = base / f"{i:02}.png"
            if ram.stat().st_size != 49152 or not png.stat().st_size:
                raise SystemExit(f"Incomplete capture at step {i}")
            ram.replace(output / ram.name)
            png.replace(output / png.name)
            print(f"{i:02} {step:>15}  {output / png.name}")
        if args.wav:
            (base / "audio.wav").replace(output / "audio.wav")


if __name__ == "__main__":
    main()
