"""Emit ROM data for Far Beacon. No rendered views live in the cartridge."""
from math import atan, cos, log2, pi, sin, tan

# Same floor plan and two materials as appleii/demo-raycasting.
MAP = [
    "################",
    "#..............#",
    "#..%%....%%....#",
    "#..%%....%%....#",
    "#..P...........#",
    "#.....####.....#",
    "#.....#..#.....#",
    "#.....#..#.....#",
    "#..............#",
    "#.%.%.%.....##.#",
    "#...........##.#",
    "#..####........#",
    "#..#...........#",
    "#..#....%%%%...#",
    "#..............#",
    "################",
]
FOV = 72
RAD = pi / 128


def table(name, values):
    print(name + ":")
    data = list(values)
    for i in range(0, len(data), 16):
        print('    .byte ' + ','.join(f'${int(v) & 255:02x}' for v in data[i:i+16]))


def ray_budget(world, slopes, cell):
    """Worst DDA cost for every heading and *all* initial error bytes.

    The error is monotone until a carry. Split a whole interval at that
    threshold instead of simulating 256 separate walks. The two branches
    pay for the slower possible page-crossing path in the ca65 listing.
    """
    def visit(i, low, high):
        if world[i]:
            return 0
        low += slope
        high += slope
        x = 17 + visit(i+dx, max(0, low-256), high-256) if high >= 256 else 0
        y = 28 + visit(i+dy, low, min(255, high)) if low < 256 else 0
        return max(x, y)

    worst = 0
    for a in range(256):
        slope = slopes[a % 128]
        dx = -1 if 64 <= a < 192 else 1
        dy = 16 if a < 128 else -16
        worst = max(worst, visit(cell, 0, 255))
    # Include setup, projection, worst shading, scheduling and return.
    return (worst + 416 + 63) // 64


def generate():
    assert len(MAP) == 16 and all(len(r) == 16 and r[0] == r[-1] == '#' for r in MAP)
    assert MAP[0] == MAP[-1] == '#' * 16
    world = [2 if c == '%' else int(c == '#') for r in MAP for c in r]
    assert ''.join(MAP).count('P') == 1
    start = ''.join(MAP).index('P')
    print(f'STARTX = {(start % 16)*16+7}\nSTARTY = {(start // 16)*16+7}')
    print('.segment "CAST"')
    # A ray crosses |cos| vertical and |sin| horizontal boundaries per
    # unit distance. Normalize the sum to 256 so ADC does the wrap.
    c = [max(1, min(255, round(256*abs(cos(a*RAD))/(abs(cos(a*RAD))+sin(a*RAD)))))
         for a in range(128)]
    assert all(c[i] + c[i ^ 64] == 256 for i in range(128))
    table('products', ((2*f+1)*v // 32 for f in range(16) for v in c))
    table('world', world)
    # 27 units per octave. Include a half-bin in the distance, matching
    # the products. Use the same quantized angle that actually hit.
    table('logDelta', (round(27*log2(2*d+1)) for d in range(256)))
    table('advance', c)
    secants = [round(27*log2((v*v + (256-v)**2)**.5 / v)) for v in c]
    table('logSec', secants)
    print('.segment "GAME"')
    table('collision', world)
    table('project', (max(1, min(20, round(15*2**((135-d)/27)))) for d in range(256)))
    # PAL's larger blanking budget finishes more views per second.
    print('.ifdef PAL\nTURN = 3')
    table('walk', (round(2*cos(i*RAD)) for i in range(256)))
    print('.else\nTURN = 5')
    table('walk', (round(3*cos(i*RAD)) for i in range(256)))
    print('.endif')
    angles = [round(atan((i-19.5)/20*tan(FOV*pi/360))/RAD) for i in range(40)]
    table('rayTicks', (ray_budget(world, c, cell) for cell in range(256)))
    table('angles', angles)
    table('fish', (secants[a % 128] for a in angles))
    planes = [0]*4+[1]*8+[2]*8+[3]*4+[4]*8+[5]*8
    table('planes', planes)
    table('planeBase', (20*p for p in planes))
    table('bits', [16,32,64,128,128,64,32,16,8,4,2,1,1,2,4,8,16,32,64,128]*2)
    table('ptrLo', (128*f for f in range(16)))
    table('ptrHi', (0xf2+f//2 for f in range(16)))

    print('.segment "VIDEO"')
    # Adjacent double-width players make a 32-clock map.
    for half in range(2):
        table(f'mapHalf{half}', (sum(128 >> i for i in range(8)
                                    if world[16*r+8*half+i]) for r in range(16)))
    arrows = []
    for a in range(16):
        u, v = cos(a*pi/8), sin(a*pi/8)
        for j in range(8):
            bits = 0
            for i in range(8):
                x, y = i-3.5, j-3.5
                along, across = x*u+y*v, abs(y*u-x*v)
                if (-3.1 <= along and across <= .68 and along <= 3.6 or
                        -.4 <= along <= 3.6 and abs(along + across-3.2) < 1.1):
                    bits |= 128 >> i
            arrows.append(bits)
    table('arrows', arrows)


if __name__ == '__main__':
    generate()
