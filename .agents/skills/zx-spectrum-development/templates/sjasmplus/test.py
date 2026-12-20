"""Exercise a tape-loaded 48K program with keyboard and Kempston input."""
import array
from pathlib import Path
import subprocess
import sys
import wave

from PIL import Image
from skoolkit.snapshot import Snapshot


def check(runner):
    build = Path("build")
    shots = build / "shots"
    labels = {}
    for line in (build / "game.sym").read_text().splitlines():
        name, value = line.split(": EQU ")
        labels[name] = int(value, 16)
    image = build / "game.z80"
    snap = Snapshot.get(str(image))
    code = (build / "game.bin").read_bytes()
    if snap.pc != labels["start"] or bytes(snap.ram()[0x4000:0x4000+len(code)]) != code:
        raise SystemExit("Tape load failed. Inspect build/load.log and the entry address.")

    # Step, expected column, fire mask. Include both edges and opposing keys.
    plan = [("15", 15, 0), ("P+SPACE:24", 31, 16), ("10", 31, 0),
            ("LEFT:40", 0, 0), ("8", 0, 0), ("RIGHT+FIRE:12", 12, 16),
            ("8", 12, 0), ("O:3", 9, 0), ("O+P:6", 9, 0), ("8", 9, 0)]
    subprocess.run([sys.executable, runner, image, shots, *(p[0] for p in plan), "--wav"],
                   check=True)
    last = None
    for i, (step, column, fire) in enumerate(plan):
        ram = (shots / f"{i:02}.ram").read_bytes()
        state = [ram[labels[k] - 0x4000] for k in ("column", "fire", "ticks")]
        if state[:2] != [column, fire]:
            raise SystemExit(f"Step {i} expected column={column}, fire={fire}, got {state}")
        if last is not None and (state[2] - last) % 256 != int(step.split(":")[-1]):
            raise SystemExit(f"Lost a frame at step {i}")
        last = state[2]

        # MAME 0.289 shows a 48-pixel border above and to the left.
        with Image.open(shots / f"{i:02}.png") as png:
            band = png.convert("RGB").crop((48, 200, 304, 208))
        x = column * 8
        if band.getbbox() != (x, 0, x + 8, 8 if fire else 7):
            raise SystemExit(f"Ship misplaced or left a trail at step {i}: {band.getbbox()}")
        if band.getpixel((x + 3, 0)) != (255, 255, 0 if fire else 255):
            raise SystemExit(f"Wrong ship colour at step {i}")

    with wave.open(str(shots / "audio.wav")) as audio:
        if audio.getsampwidth() != 2:
            raise SystemExit("Expected 16-bit MAME audio")
        for frame, audible in [(8, False), (22, True), (44, False), (101, True), (115, False)]:
            audio.setpos(frame * audio.getframerate() // 50)
            samples = array.array("h", audio.readframes(audio.getframerate() // 25))
            if (max(samples) - min(samples) > 100) != audible:
                raise SystemExit(f"Unexpected beeper output near frame {frame}")
    print("48K tape, controls, frame counter, pixels and beeper passed")


if __name__ == "__main__":
    check(sys.argv[1])
