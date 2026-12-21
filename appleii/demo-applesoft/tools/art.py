#!/usr/bin/env python3
"""Make the demo's data: build/shapes.bin (Applesoft shape table), title.bin and ending.bin
(hi-res pages, $1FF8 bytes). Standard library only."""
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "build"

COW = """
..#...#.................
..#####.................
.##.#.##................
.#######...............#
.#######################
#############..#######.#
#..##########...######.#
#####.###..###.#######.#
.###..##....##########.#
......################..
......################..
......##.##......##.##..
......##.##..##..##.##..
......##.##......##.##..
""".split()
SAUCER = """
.............######.............
...........##......##...........
..........#...####...#..........
.........##...####...##.........
.....######################.....
..############################..
###..###..###..##..###..###..###
###..###..###..##..###..###..###
..############################..
......####################......
""".split()

# ---- shape tables ----------------------------------------------------------------
UP, RIGHT, DOWN, LEFT, PLOT = 0, 1, 2, 3, 4


def unpack(v):
    """The moves the ROM takes from one vector byte."""
    a, b, c = v & 7, v >> 3 & 7, v >> 6
    return [a, b, c] if c else [a, b] if b else [a]


def encode(moves):
    out, i = [], 0
    while i < len(moves):
        for n in (3, 2, 1):
            m = moves[i:i + n]
            if len(m) < n or (n == 3 and m[2] > 3):
                continue
            v = sum(k << 3 * j for j, k in enumerate(m))
            if v and unpack(v) == m:
                out.append(v)
                i += n
                break
        else:  # "up, no plot" with nothing after it to keep the byte alive: up, right, left
            out.append(UP | RIGHT << 3 | LEFT << 6)
            i += 1
    return bytes(out) + b"\0"


def raster(art):
    """Walk a bitmap in a zigzag from its centre."""
    x, y, moves = len(art[0]) // 2, len(art) // 2, []

    def go(tx, ty):
        nonlocal x, y
        while (x, y) != (tx, ty):
            on = PLOT if visiting and art[y][x] == "#" else 0
            if y != ty:
                d = DOWN if ty > y else UP
            else:
                d = RIGHT if tx > x else LEFT
            moves.append(d + on)
            x, y = x + (d == RIGHT) - (d == LEFT), y + (d == DOWN) - (d == UP)

    visiting = False
    for n, row in enumerate(art):
        lit = [i for i, c in enumerate(row) if c == "#"]
        a, b = lit[0], lit[-1]
        if n % 2:
            a, b = b, a
        # Step sideways on the row above only over pixels already plotted (visiting = False).
        if n:
            here = art[y][x] == "#"
            moves.append(DOWN + (PLOT if here else 0))
            y += 1
        visiting = False
        go(a, n)
        visiting = True
        go(b, n)
    moves.append(RIGHT + PLOT)
    return encode(moves)


def double(art):
    return ["".join(c * 2 for c in r) for r in art for _ in (0, 1)]


SHAPES = [
    raster(COW),                                   # 1 cow
    raster(SAUCER),                                # 2 saucer
    encode([RIGHT + PLOT]),                        # 3 a line from the centre outward
    # 4 square outline, starting from its centre
    encode([UP, LEFT] + [k + PLOT for k in (RIGHT, RIGHT, DOWN, DOWN, LEFT, LEFT, UP, UP)]),
    raster(double(COW)),                           # 5 big cow
]


def table():
    head = 2 + 2 * len(SHAPES)
    out, data = bytearray([len(SHAPES), 0]), b"".join(SHAPES)
    for s in SHAPES:
        out += head.to_bytes(2, "little")
        head += len(s)
    return bytes(out) + data


# ---- hi-res pictures ---------------------------------------------------------------
# A picture is 140x192 cells, each one hi-res pixel pair in an HCOLOR number.
BLACK, GREEN, VIOLET, WHITE, ORANGE, BLUE = 0, 1, 2, 3, 5, 6
FONT = {k: [int(c, 32) for c in v] for k, v in {
    "A": "4AHHVHH", "C": "EHGGGHE", "D": "UHHHHHU", "E": "VGGUGGV", "F": "VGGUGGG", "G": "EHGNHHE",
    "H": "HHHVHHH", "I": "E44444E", "L": "GGGGGGV", "M": "HRLLHHH", "N": "HPLJHHH", "O": "EHHHHHE",
    "P": "UHHUGGG", "R": "UHHULIH", "S": "FGGE11U", "T": "V444444", "V": "HHHHHA4", "W": "HHHLLRH",
    "X": "HHA4AHH", "Y": "HHA4444", ".": "00000CC", " ": "0000000"}.items()}


class Picture:
    def __init__(self):
        self.p = [[BLACK] * 140 for _ in range(192)]

    def dot(self, x, y, c):
        if 0 <= x < 140 and 0 <= y < 192:
            self.p[y][x] = c

    def box(self, x, y, w, h, c):
        for j in range(y, y + h):
            for i in range(x, x + w):
                self.dot(i, j, c)

    def text(self, s, x, y, c, w=1, h=2):
        for ch in s:
            for j, bits in enumerate(FONT[ch]):
                for i in range(5):
                    if bits >> 4 - i & 1:
                        self.box(x + i * w, y + j * h, w, h, c)
            x += 6 * w

    def centre(self, s, y, c, **k):
        self.text(s, (141 - 6 * len(s) * k.get("w", 1)) // 2, y, c, **k)

    def art(self, art, x, y, c, w=1, h=2):
        for j, r in enumerate(art):
            for i, ch in enumerate(r):
                if ch == "#":
                    self.box(x + i * w, y + j * h, w, h, c)

    def disc(self, cx, cy, r, c):
        for y in range(192):
            for x in range(140):
                if (2 * x - 2 * cx) ** 2 + (y - cy) ** 2 <= r * r:
                    self.p[y][x] = c

    def stars(self, n, bottom, seed):
        for _ in range(n):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            x, y = (seed >> 8) % 140, (seed >> 16) % bottom
            if self.p[y][x] == BLACK:
                self.p[y][x] = WHITE

    def page(self):
        """One hi-res page. A byte holds 7 pixels and one palette bit, so the majority wins."""
        out = bytearray(0x2000)
        for y, row in enumerate(self.p):
            base = y % 8 * 0x400 + y // 8 % 8 * 0x80 + y // 64 * 0x28
            for col in range(40):
                cells = [(row[x // 2], x & 1) for x in range(col * 7, col * 7 + 7)]
                v = sum((c == WHITE or (c in (GREEN, ORANGE) and odd)
                         or (c in (VIOLET, BLUE) and not odd)) << b for b, (c, odd) in enumerate(cells))
                hi = sum(c in (ORANGE, BLUE) for c, _ in cells) > sum(c in (GREEN, VIOLET) for c, _ in cells)
                out[base + col] = v | hi << 7
        return bytes(out[:0x1FF8])  # the last 8 bytes are a screen hole: saves a DOS sector


def title():
    p = Picture()
    p.stars(70, 150, 1977)
    for i, ch in enumerate("MOOFO"):
        p.box(11 + 24 * i, 8, 22, 60, BLACK)
        p.text(ch, 13 + 24 * i, 12, BLUE, w=4, h=7)
        p.text(ch, 11 + 24 * i, 8, ORANGE, w=4, h=7)
    for y in range(96, 150):                       # the beam, every other row
        if y % 2:
            half = 8 + (y - 96) // 4
            p.box(70 - half, y, 2 * half, 1, VIOLET)
    p.box(0, 150, 140, 14, GREEN)
    p.box(38, 74, 64, 26, BLACK)
    p.art(SAUCER, 38, 76, WHITE, w=2, h=2)
    p.art(COW, 58, 122, WHITE, w=1, h=2)
    p.centre("AN APPLESOFT TRAGEDY", 173, WHITE)
    return p.page()


def ending():
    p = Picture()
    p.stars(90, 130, 1986)
    p.disc(112, 34, 20, BLUE)
    p.box(106, 24, 9, 5, WHITE)
    p.box(110, 36, 10, 7, WHITE)
    p.disc(70, 382, 260, WHITE)
    for x, y, r in ((30, 147, 6), (116, 149, 6), (92, 138, 5)):
        p.disc(x, y, r, VIOLET)
    p.art(COW, 46, 95, WHITE, w=1, h=2)
    p.box(74, 80, 28, 18, BLACK)
    p.text("MOO.", 76, 82, ORANGE)
    p.art(SAUCER, 8, 30, WHITE, w=1, h=2)
    p.centre("NO COWS WERE HARMED.", 160, BLACK)
    p.centre("SEVERAL WERE XDRAWN.", 176, BLACK)
    return p.page()


if __name__ == "__main__":
    BUILD.mkdir(exist_ok=True)
    for name, data in (("shapes", table()), ("title", title()), ("ending", ending())):
        (BUILD / f"{name}.bin").write_bytes(data)
        print(f"{name}.bin {len(data)} bytes")
