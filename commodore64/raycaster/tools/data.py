"""Far Beacon's immutable 6510 tables and VIC artwork."""
from math import atan, cos, log2, pi, sin, tan

# Keep the Atari course, including its starting tile. # masonry, % pylons.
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
FOV, RAD = 72, pi/256


def table(name, values):
    values = list(values)
    print(name + ':')
    for i in range(0, len(values), 16):
        print('    .byte ' + ','.join(f'${v & 255:02x}' for v in values[i:i+16]))


def geometry():
    assert len(MAP) == 16 and all(len(r) == 16 and r[0] == r[-1] == '#' for r in MAP)
    assert MAP[0] == MAP[-1] == '#' * 16 and ''.join(MAP).count('P') == 1
    y, x = divmod(''.join(MAP).index('P'), 16)
    print(f'STARTX = {16*x+7}\nSTARTY = {16*y+7}')
    print('.segment "TABLES"')
    table('world', (2 if c == '%' else int(c == '#') for r in MAP for c in r))
    c = [max(1, min(255, round(256*abs(cos(a*RAD))/(abs(cos(a*RAD))+sin(a*RAD)))))
         for a in range(256)]
    assert all(c[i] + c[i ^ 128] == 256 for i in range(256))
    table('advance', c)
    table('logDelta', (round(27*log2(2*d+1)) for d in range(256)))
    secants = [round(27*log2((v*v + (256-v)**2)**.5 / v)) for v in c]
    table('logSec', secants)
    # Project onto an 80-scanline half-screen, 2 scanlines per step.
    table('project', (max(2, min(40, round(33*2**((135-d)/27)))) for d in range(256)))
    table('walk', (round(22*cos(i*2*RAD)) for i in range(256)))
    table('seamWidth', (max(1, v//14) for v in c))
    angles = [round(atan((i-39.5)/40*tan(FOV*pi/360))/RAD) for i in range(80)]
    assert len(set(angles)) == 80
    table('angles', (a+64 for a in angles))
    table('fish', (secants[a % 256] for a in angles))
    # Screen-space sun position. Hide it outside the field of view.
    sun = [round(160-220*tan(a*2*RAD)) if abs(a) < 30 else 0 for a in range(-128,128)]
    sun = sun[128:]+sun[:128]
    table('sunLo', sun)
    table('sunHi', (v >> 8 for v in sun))
    table('compassTiles', (round(((a+64)%256)*360/256)//100 for a in range(256)))
    table('tens', (round(((a+64)%256)*360/256)//10%10 for a in range(256)))
    table('units', (round(((a+64)%256)*360/256)%10 for a in range(256)))


def half_tile(state, line, lower):
    # 0/1 are behind the sun. 2/3 occlude it, even on a dark seam.
    y = 7-line if lower else line
    if not state or (1 <= state <= 6 and y < 6-2*((state-1) % 3)):
        return ([0]*8 if lower else [0,0,0,1,4,5,5,5])[line]
    if state <= 6:
        if y == 6-2*((state-1) % 3):
            return 10 if lower else 15
        return 15 if state <= 3 else 14
    # Lit, shaded, seam, two pylon finishes, distance stipple.
    pattern = {
        7: [15,15,15,15,15,15,15,14],
        8: [15,15,14,15,15,15,14,15],
        9: [10,10,10,10,10,10,10,10],
        10: [15,15,14,14,14,14,15,15],
        11: [10,15,11,11,11,11,15,10],
        12: [11,14,11,14,11,14,11,14],
    }
    return pattern.get(state, pattern[9])[y]


def grid():
    # Only 13x13 of the half-tile pairs can contain walls. Reclaim
    # unused codes for the perspective grid on the lower screen.
    slots = [i for i in range(256) if i//16 >= 13 or i%16 >= 13]
    tiles, codes = {}, []
    for row in reversed(range(10)):
        for col in range(40):
            tile = []
            for y in range(row*8, row*8+8):
                dots = {int(80 + sign*slope*(y+1)) for sign in (-1,1) for slope in (.5,1,2)}
                tile.append(sum(64 >> (2*j) for j in range(4)
                                if y in (5,9,14,20,29,42,62) or col*4+j in dots))
            tile = bytes(tile)
            if tile not in tiles:
                tiles[tile] = slots[len(tiles)]
            codes.append(tiles[tile])
    table('gridCode', codes)
    table('gridTiles', b''.join(tiles))
    table('gridLo', (8*i for i in tiles.values()))
    table('gridHi', (0x50+i//32 for i in tiles.values()))
    print(f'GRID_COUNT = {len(tiles)}')


def graphics():
    for name, lower in [('skyHalf', False), ('floorHalf', True)]:
        table(name, (half_tile(s, y, lower) for s in range(16) for y in range(8)))
    # Two overlaid expanded sprites make the striped sun.
    for part in range(2):
        pixels = []
        for y in range(21):
            bits = sum(1 << (23-x) for x in range(24)
                       if (x-11.5)**2+(y-10)**2 <= 10.7**2 and
                       y not in (11, 14, 17, 19) and (y >= 12) == bool(part))
            pixels.extend(bits.to_bytes(3, 'big'))
        table('disc'+str(part), pixels+[0])
    table('dot', [0xe0,0,0,0xe0,0,0,0xe0]+[0]*57)

FONT = {
    '0':'0e11131519110e','1':'040c040404040e','2':'0e11010204081f','3':'1e01010e01011e',
    '4':'02060a121f0202','5':'1f10101e01011e','6':'0e10101e11110e','7':'1f010204080808',
    '8':'0e11110e11110e','9':'0e11110f01010e','A':'0e11111f111111','B':'1e11111e11111e',
    'C':'0f10101010100f','D':'1e11111111111e','E':'1f10101e10101f','F':'1f10101e101010',
    'G':'0f10101711110f','H':'1111111f111111','N':'11111915131111','O':'0e11111111110e',
    'R':'1e11111e141211','S':'0f10100e01011e',
}


def hud():
    # Hires glyphs share multicolor mode with the viewport. One ink per cell.
    pixels = [[0]*320 for _ in range(40)]
    inks = [1]*200

    def put(x, y, ink):
        pixels[y][x] = 1
        inks[(y//8)*40+x//8] = ink

    def lettering(x, y, text, size, ink):
        for index, char in enumerate(text):
            for j, bits in enumerate(bytes.fromhex(FONT[char])):
                for i in range(5):
                    if bits & (16 >> i):
                        for dx in range(size):
                            for dy in range(size):
                                slant = (6-j)//3 if size == 2 else 0
                                put(x+(6*index+i)*size+dx+slant, y+j*size+dy, ink)

    lettering(8, 3, 'FAR', 2, 7)
    lettering(8, 21, 'BEACON', 2, 1)
    for y in (5, 9, 13):
        for x in range(50, 80):
            put(x, y, 3)
            put(x, y+1, 3)
    lettering(98, 9, 'HDG', 1, 3)
    lettering(198, 9, 'RNG', 1, 3)
    for x in (87,135,184,232):
        for y in range(5,36,2):
            put(x,y,6)
    for y, row in enumerate(MAP):
        for x, cell in enumerate(row):
            if cell in '#%':
                for j in range(2):
                    for i in range(2):
                        put(144+2*x+i,4+2*y+j,3)
    for i in range(9):
        for j in range(6):
            put(240+i*8+j, 35, 3)
    tiles = [bytes(v << 2 for v in bytes.fromhex(FONT[str(d)]))+bytes(1) for d in range(10)]
    tiles.extend([bytes([0,0,0,0,0,0x18,0x18,0]), bytes([0x38,0x28,0x38,0,0,0,0,0])])
    for level in range(5):
        tiles.append(bytes([0 if j%2 or j < 8-2*level else 0xfc for j in range(8)]))
    screen = []
    for cell in range(200):
        y, x = divmod(cell, 40)
        tile = bytes(sum(pixels[y*8+j][x*8+i] << (7-i) for i in range(8)) for j in range(8))
        if tile not in tiles:
            tiles.append(tile)
        screen.append(tiles.index(tile))
    assert len(tiles) <= 256
    screen[3*40+15] = 11
    screen[3*40+26] = 10
    for j in range(3):
        for i in range(9):
            inks[(j+1)*40+30+i] = [2,7,3][j]
    table('hudTiles', b''.join(tiles))
    print(f'HUD_BYTES = {8*len(tiles)}')
    table('hudScreen', screen)
    table('hudInk', inks)
    for i in range(3):
        table('level'+str(i), (12+min(4,max(0,(v+1)//2-8+4*i)) for v in range(41)))
    for name, divisor, modulus in [('rangeHi',100,10), ('rangeLo',10,10), ('rangeFrac',1,10)]:
        table(name, (round(330/max(v,2))//divisor % modulus for v in range(41)))


if __name__ == '__main__':
    geometry()
    graphics()
    grid()
    table('paint', (8+ink for ink in (7,2,0,1,3,4) for i in range(40)))
    hud()
