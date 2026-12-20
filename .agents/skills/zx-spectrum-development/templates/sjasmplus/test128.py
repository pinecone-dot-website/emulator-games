"""Check the 128K shadow display and an AY tone gated by Space."""
import array
from pathlib import Path
import subprocess
import sys
import wave

from PIL import Image

shots = Path("build/ay-shots")
subprocess.run([sys.executable, sys.argv[1], "build/ay.sna", shots,
                "12", "SPACE:15", "12", "--wav"], check=True)
with wave.open(str(shots / "audio.wav")) as audio:
    if audio.getsampwidth() != 2:
        raise SystemExit("Expected 16-bit MAME audio")
    rate = audio.getframerate()
    for i, frame in enumerate((5, 16, 32)):
        ram = (shots / f"{i:02}.ram").read_bytes()
        if ram[0x6000] != (15 if i == 1 else 0) or ram[0x9800] != 0x28:
            raise SystemExit(f"Unexpected volume or bank 7 attribute at step {i}")
        with Image.open(shots / f"{i:02}.png") as png:
            colours = png.convert("RGB").crop((48, 48, 304, 240)).getcolors()
        if not colours or len(colours) != 1:
            raise SystemExit(f"Expected a solid screen at step {i}")
        red, green, blue = colours[0][1]
        if red != 0 or green != blue or not blue:
            raise SystemExit(f"Expected cyan shadow screen at step {i}")
        audio.setpos(frame * rate // 50)
        samples = array.array("h", audio.readframes(rate // 10))[::audio.getnchannels()]
        if (max(samples) - min(samples) > 100) != (i == 1):
            raise SystemExit(f"Unexpected AY output at step {i}")
        if i == 1:
            mean = sum(samples) / len(samples)
            cycles = sum(a < mean <= b for a, b in zip(samples, samples[1:]))
            if not 43 <= cycles <= 45:
                raise SystemExit(f"Expected about 440 Hz, got {cycles * 10} Hz")
print("128K paging, shadow screen, Space and AY tone passed")
