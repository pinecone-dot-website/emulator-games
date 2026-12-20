"""Check the cartridge, frame cadence, controls, sprite geometry and fire tone."""
import array
from pathlib import Path
import subprocess
import sys
import wave

from PIL import Image, ImageChops


def check(runner, region):
    build = Path("build") / region
    rom = build / "game.bin"
    shots = build / "shots"
    labels = {}
    for line in (build / "game.lbl").read_text().splitlines():
        kind, address, name = line.split()
        if kind == "al":
            labels[name.lstrip(".")] = int(address, 16)
    data = rom.read_bytes()
    if len(data) != 4096 or int.from_bytes(data[-4:-2], "little") != labels["reset"]:
        raise SystemExit("Bad 4 KiB image or reset vector")

    # Hold through both limits, release, then move an exact distance across
    # a coarse positioning boundary. Let MAME's frame blending settle.
    steps = ["20", "RF:80", "8", "L:140", "5", "R:21", "5"]
    expected = [(76, 0), (136, 128), (136, 0), (16, 0), (16, 0), (37, 0), (37, 0)]
    lines, height, fps = (312, 228, 50) if region == "pal" else (262, 192, 60)
    subprocess.run([sys.executable, runner, rom, shots, *steps, "--region", region,
                    "--lines", str(lines), "--wav"], check=True)

    last = None
    for i, (x, fire) in enumerate(expected):
        ram = (shots / f"{i:02}.ram").read_bytes()
        state = [ram[labels[k] - 0x80] for k in ("px", "fire", "ticks")]
        if state[:2] != [x, fire]:
            raise SystemExit(f"Step {i} expected x={x}, fire={fire}, got {state}")
        frames = int(steps[i].split(":")[-1])
        if last is not None and (state[2] - last) % 256 != frames:
            raise SystemExit(f"Wrong frame counter at step {i}")
        last = state[2]

        if i == 5:
            continue  # still moving
        with Image.open(shots / f"{i:02}.png") as image:
            picture = image.convert("RGB")
        left, top, right, bottom = picture.getbbox()
        if (right - left, bottom - top) != (160, height):
            raise SystemExit(f"Unexpected picture bounds at step {i}")
        y = top + height // 2 + 32
        band = picture.crop((left, y, right, y + 16))
        water = Image.new("RGB", band.size, band.getpixel((0, 0)))
        bounds = ImageChops.difference(band, water).getbbox()
        if bounds != (x, 0, x + 8, 16):
            raise SystemExit(f"Step {i} expected ship at {x}, got {bounds}")
        red, green, blue = band.getpixel((x + 3, 10))
        if (red > blue) != bool(fire):
            raise SystemExit(f"Wrong ship color at step {i}")

    with wave.open(str(shots / "audio.wav")) as audio:
        if audio.getsampwidth() != 2:
            raise SystemExit("Expected 16-bit MAME audio")
        for frame, audible in [(8, False), (45, True), (125, False)]:
            audio.setpos(frame * audio.getframerate() // fps)
            samples = array.array("h", audio.readframes(1024))
            if (max(samples) - min(samples) > 100) != audible:
                raise SystemExit(f"Unexpected audio near frame {frame}")
    print(f"{region} passed")


if __name__ == "__main__":
    check(*sys.argv[1:])
