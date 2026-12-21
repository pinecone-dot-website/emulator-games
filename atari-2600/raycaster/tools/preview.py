"""Record a short NTSC joystick tour directly from MAME."""
from pathlib import Path
import subprocess
import sys

from PIL import Image

out = Path('build/ntsc')
frames = out / 'tour'
# Three TV fields per snapshot. Leave time for both the boot and reset.
plan = ['24']
for buttons, n in [('U', 41), ('L', 14), ('U', 16), ('R', 18), ('U', 33),
                   ('S', 4), ('R', 24), ('D', 11), ('FL', 15), ('L', 31),
                   ('S', 4), ('R', 18), ('S', 4), ('X', 6)]:
    plan += [f'{buttons}:3']*n
subprocess.run([sys.executable, sys.argv[1], out/'raycaster.bin', frames,
                *plan, '--lines', '262'], check=True, stdout=subprocess.DEVNULL)

pictures = []
for i in range(len(plan)):
    with Image.open(frames / f'{i:02}.png') as im:
        view = im.crop((8, 15, 168, 211))
        pictures.append(view.convert('RGB').resize((524, 392), Image.Resampling.NEAREST))
pictures[0].save(out/'tour.gif', save_all=True, append_images=pictures[1:],
                 duration=[600] + [50]*(len(plan)-1), loop=0)
print(out/'tour.gif')
