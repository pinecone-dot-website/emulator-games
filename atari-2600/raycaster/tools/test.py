"""Check the assembled FA cartridge in MAME with real joystick inputs."""
from array import array
import math
from pathlib import Path
import subprocess
import sys
import wave

from PIL import Image
from tables import FOV, MAP, RAD


def reference(px, py, heading, col):
    """Independent floating point intersections, including half-bin centering."""
    offset = round(math.atan((col-19.5)/20*math.tan(FOV*math.pi/360))/RAD)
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
    return min(20, max(1, round(15/(min(hits)*math.cos(offset*RAD)))))


def main(runner, region):
    out = Path('build') / region
    test = out / 'test'
    rom = out / 'raycaster.bin'
    data = rom.read_bytes()
    assert len(data) == 3*4096
    for end in range(4096, len(data)+1, 4096):
        assert data[end-4:end] == bytes.fromhex('e4 ff e4 ff')
        assert data[end-28:end-25] == bytes.fromhex('2c fa ff')
    labels = {name[1:]: int(addr, 16)-128 for _, addr, name in
              (line.split() for line in (out/'raycaster.lbl').read_text().splitlines())}
    pal = region == 'pal'
    hz = 50 if pal else 60
    lines = 312 if pal else 262
    steps = ['28', 'F:60', '20', 'U:90', '18', 'D:52', '18', 'R:40', '18',
             'L:78', '18', 'X:12', '20', 'FL:70', '20', 'FR:45', '18',
             'X:12', '20', 'D:180', '20', 'D:30', '20', 'X:12', '20',
             'S:26', '16', 'S:8', '14', 'S:8', '14', 'UR:450', '20',
             'DL:330', '20', 'R:360', '20', 'X:12', '20']
    subprocess.run([sys.executable, runner, rom, test, *steps, '--region', region,
                    '--lines', str(lines), '--wav'], check=True)

    def ram(i):
        return (test / f'{i:02}.ram').read_bytes()

    def pose(i):
        return tuple(ram(i)[:3])

    def picture(i):
        im = Image.open(test / f'{i:02}.png').convert('RGB')
        top = 32 if pal else 15
        return im.crop((8, top, 168, top+196))

    start = pose(0)
    assert start == (55, 71, 0)
    assert pose(2) == start and ram(2)[3] == ram(0)[3] == 1
    assert pose(4)[0] > start[0] and pose(6)[0] < pose(4)[0]
    assert 0 < pose(8)[2] < 128 < pose(10)[2]
    assert pose(12) == pose(18) == pose(24) == pose(38) == start
    assert pose(14) == (55, 68 if not pal else 67, 0)
    assert pose(16)[0] == 55 and pose(16)[1] > 71 and pose(16)[2] == 0
    assert 19 <= pose(20)[0] <= 21 and pose(22) == pose(20)
    assert [ram(i)[labels['palette']] for i in (26,28,30)] == [1,2,0]
    assert picture(0).tobytes() != picture(26).tobytes()
    assert picture(0).tobytes() == picture(38).tobytes()
    assert not ram(2)[labels['sonar']] and not ram(2)[labels['sound']]

    # Check the actual TIA picture, including all playfield bit orders,
    # the seam at x=80, lower reflection, and the independent map pip.
    stone = picture(0).getpixel((0, 76))
    checked = 0
    for i in range(0, len(steps), 2):
        state = ram(i)
        assert state[7] == 0 and state[5] == 40, (i, state[:8])
        x, y, a = pose(i)
        for u in (x-3, x+3):
            for v in (y-3, y+3):
                assert MAP[v//16][u//16] in '.P'
        view = picture(i)
        pip = view.getpixel((64 + (x//16)*2, 162 + (y//16)*2))
        assert pip != (0, 0, 0) and pip != view.getpixel((64, 162))
        errors = []
        # The last projected row at the horizon contains every column.
        # Decode it using the live masks, independently of the height test.
        for line, plane in enumerate(('lit', 'shade', 'shine'), start=1):
            colors = {False: set(), True: set()}
            for col in range(40):
                half, j = divmod(col, 20)
                register = 0 if j < 4 else 1 if j < 12 else 2
                bit = j+4 if j < 4 else 11-j if j < 12 else j-12
                on = state[labels[plane]+3*half+register] & (1 << bit)
                for k in range(4):
                    colors[bool(on)].add(view.getpixel((4*col+k, 76+line)))
            assert all(len(c) <= 1 for c in colors.values()), (i, plane, colors)
            assert colors[True].isdisjoint(colors[False]), (i, plane)

        for col in range(40):
            actual = 0
            for r in range(20):
                p = col*4
                upper = view.getpixel((p, r*4))
                assert all(view.getpixel((p+k, r*4)) == upper for k in (1,2,3))
                below = view.getpixel((p, (39-r)*4))
                assert (upper == stone) == (below == stone), (i, col, r)
                if upper == stone:
                    actual += 1
                else:
                    assert not actual, (i, col, r)
            assert actual
            errors.append(abs(actual - reference(x, y, a, col)))
            checked += 1
        # At a corner a quantized ray can just miss the first wall.
        assert sum(e > 1 for e in errors) <= 3, (i, pose(i), errors)

    with wave.open(str(test/'audio.wav')) as wav:
        assert wav.getsampwidth() == 2
        rate = wav.getframerate()
        wav.setpos(int(35*rate/hz))
        audio = array('h', wav.readframes(int(40*rate/hz)))
        assert max(audio)-min(audio) > 200
        wav.setpos(int(98*rate/hz))
        silent = array('h', wav.readframes(int(6*rate/hz)))
        assert max(silent)-min(silent) < 50
    for i in (31, 33, 35):
        views = (ram(i)[3] - ram(i-1)[3]) % 256
        elapsed = int(steps[i].split(':')[1])/hz
        print(f'{steps[i]}: {views/elapsed:.1f} complete views/s')
    print(f'{region}: {checked} projected columns, controls, collision, map and audio passed')


if __name__ == '__main__':
    main(*sys.argv[1:])
