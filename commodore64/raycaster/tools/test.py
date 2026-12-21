"""Boot real CRT/PRG images and compare VIC output and game state."""
import math
from pathlib import Path
import subprocess
import sys

from PIL import Image
from data import FOV, MAP, RAD

BUILD = Path('build')
RUNNER = BUILD/'runner/vc64-run'
PLAN = ['220', 'F:42', '16', 'FL:58', '12', 'FR:43', '14', 'U:70', '15',
        'D:37', '15', 'R:42', '14', 'L:83', '15', 'UR:240', '16', 'DL:140',
        '16', 'R:320', '16']
LABEL = {line.split()[2][1:]: int(line.split()[1], 16)
         for line in (BUILD/'beacon.lbl').read_text().splitlines() if line.startswith('al ')}


def screen(path, region):
    top = 51 if region == 'pal' else 26
    with Image.open(path) as image:
        return image.crop((136, top, 456, top+200))


def reference(px, py, heading, col):
    """Intersect all grid boundaries in floating point, independent of the DDA."""
    offset = round(math.atan((col-39.5)/40*math.tan(FOV*math.pi/360))/RAD)
    a = (heading + offset)*RAD
    x, y = (px+.5)/16, (py+.5)/16
    dx, dy = math.cos(a), math.sin(a)
    hits = []
    for i in range(1, 16):
        if abs(dx) > 1e-8:
            t = (i-x)/dx
            j = math.floor(y + dy*t)
            if t > 0 and 0 <= j < 16 and MAP[j][i-(dx < 0)] in '#%':
                hits.append(t)
        if abs(dy) > 1e-8:
            t = (i-y)/dy
            j = math.floor(x + dx*t)
            if t > 0 and 0 <= j < 16 and MAP[i-(dy < 0)][j] in '#%':
                hits.append(t)
    return min(40, max(2, round(33/(min(hits)*math.cos(offset*RAD)))))


def verify_view(ram, image, palette):
    x, y = ram[LABEL['px']], ram[LABEL['py']]
    heading = int.from_bytes(ram[LABEL['heading']:LABEL['heading']+2], 'little')
    assert heading < 512
    assert ram[LABEL['ready']] == 0
    page = 0x4000 + ram[LABEL['front']]*64
    assert page in (0x4000, 0x4400)
    assert ram[page+1016:page+1019] == b'\x80\x81\x82'
    assert image.getpixel((144+2*(x//16), 164+2*(y//16)))[0] > 220
    errors = []
    pixels = image.load()
    for col in range(80):
        height = ram[LABEL['depth']+col]
        errors.append(abs(height - reference(x, y, heading, col)))
        ink = ram[LABEL['inks']+col//2] & 7
        for line in range(160):
            code = ram[page+line//8*40+col//2]
            font = 0x4800 if line < 80 else 0x5000
            bits = ram[font+code*8+line%8]
            wall = 80-height*2 <= line < 80+height*2
            for dot in range(2):
                sample = (bits >> (6-4*(col%2)-2*dot)) & 3
                assert (sample >= 2) == wall, (col, line, height, code, bits)
                # Both foreground codes must occlude even the hardware sun.
                # Check color RAM, the floor split and actual doubled dots.
                if wall or line >= 80:
                    color = (0, 14, 0, ink)[sample]
                    p = 4*col+2*dot
                    rgb = pixels[p,line]
                    assert pixels[p+1,line] == rgb == palette.setdefault(color,rgb), (
                        col, line, color, palette, rgb)
    # At a corner a quantized ray can land on the next wall instead.
    assert sum(e > 2 for e in errors) <= 5, (x, y, heading, errors)


def check(roms, region, media):
    out = BUILD/region/media
    subprocess.run([RUNNER, roms, region, BUILD/f'beacon.{media}', out, *PLAN],
                   check=True, timeout=45, stdout=subprocess.DEVNULL)
    palette = {0: (0,0,0)}
    poses = []
    prev = None
    for i, step in enumerate(PLAN):
        ram = (out/f'{i}.ram').read_bytes()
        keys, _, count = step.rpartition(':')
        held = sum(1 << 'UDLRF'.index(key) for key in keys)
        assert ram[LABEL['buttons']] == held, (step, ram[LABEL['buttons']])
        if prev:
            delta = (ram[LABEL['ticks']]-prev[LABEL['ticks']]) % 256
            assert delta == int(count) % 256, (step, delta)
        if i in (15,17,19):
            frames = (ram[LABEL['renders']]-prev[LABEL['renders']]) % 256
            fps = frames*(50.12 if region == 'pal' else 59.83)/int(count)
            print(f'{region} {media} {step}: {fps:.1f} completed views/s')
            assert fps > 10
        pose = tuple(ram[LABEL[k]] for k in ('px','py','heading'))
        poses.append(pose)
        for u in (pose[0]-3,pose[0]+3):
            for v in (pose[1]-3,pose[1]+3):
                assert MAP[v//16][u//16] in '.P'
        image = screen(out/f'{i}.ppm', region)
        image.save(out/f'{i}.png')
        if not keys:
            verify_view(ram,image,palette)
            assert not ram[LABEL['sonar']] and not ram[LABEL['tone']]
        if i == 1:
            assert ram[LABEL['sonar']] and ram[LABEL['renders']] == 1
        prev = ram
    assert poses[0] == poses[2] == (55,71,0)
    assert poses[4] == (55,67,0) and poses[6][1] > 71
    assert poses[8][0] > poses[6][0] and poses[10][0] < poses[8][0]
    assert 0 < poses[12][2] < 128 < poses[14][2]
    assert len(set(palette.values())) >= 6
    print(f'{region} {media}: boot, input, timing, collision, 880 rays and VIC pixels passed')


if __name__ == '__main__':
    cart = (BUILD/'beacon.crt').read_bytes()
    prg = (BUILD/'beacon.prg').read_bytes()
    assert len(cart) == 0x4050 and cart[0x54:0x59] == bytes.fromhex('c3 c2 cd 38 30')
    assert prg[:2] == b'\x01\x08' and prg[2:] in cart and b'\x9e2061' in prg[:14]
    for media in ('crt','prg'):
        check(sys.argv[1],sys.argv[2],media)
