"""Exercise both boot paths with joystick 2 and check RAM and rendered pixels."""
from pathlib import Path
import subprocess
import sys

from PIL import Image


def check(roms, region, media):
    build = Path("build")
    out = build / region / media
    labels = {}
    for line in (build / f"{media}.lbl").read_text().splitlines():
        kind, addr, name = line.split()
        if kind == "al":
            labels[name.lstrip(".")] = int(addr, 16)

    # Hold past both edges. Settle before checking position because the VIC
    # texture returned by this core can be a couple of frames behind RAM.
    steps = ["200", "RF:88", "8", "L:160", "8"]
    subprocess.run([build / "runner/vc64-run", roms, region,
                    build / f"game.{media}", out, *steps], check=True, timeout=30)
    last_tick = None
    for i, (px, buttons) in enumerate([(74, 0), (148, 24), (148, 0), (0, 4), (0, 0)]):
        ram = (out / f"{i}.ram").read_bytes()
        state = tuple(ram[labels[k]] for k in ("px", "buttons", "ticks"))
        print(f"{region} {media} {steps[i]}: px, buttons, ticks = {state}")
        with Image.open(out / f"{i}.ppm") as frame:
            # VirtualC64 full texture, excluding the unused checkerboard.
            picture = frame.crop((104, 16, 488, 300 if region == "pal" else 251))
        picture.save(out / f"{i}.png")
        if state[:2] != (px, buttons):
            raise SystemExit(f"Expected px={px}, buttons={buttons} at step {i}")
        frames = int(steps[i].split(":")[-1])
        if last_tick is not None and (state[2] - last_tick) % 256 != frames:
            raise SystemExit(f"Game missed a tick at step {i}")
        last_tick = state[2]

        # Only the ship has a bright green channel on this background.
        bounds = picture.getchannel("G").point(lambda g: 255 if g > 180 else 0).getbbox()
        left = 32 + px * 2
        if not bounds or (bounds[0], bounds[2]) != (left, left + 24):
            raise SystemExit(f"Unexpected ship bounds {bounds} at step {i}")
        red, _, blue = picture.getpixel((left + 11, bounds[1]))
        if (red > blue) != bool(buttons & 16):
            raise SystemExit(f"Wrong ship color at step {i}")


if __name__ == "__main__":
    for media in ("crt", "prg"):
        check(sys.argv[1], sys.argv[2], media)
