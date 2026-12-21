#!/usr/bin/env python3
"""Make build/scene.bin (the double hi-res picture) and build/data.inc (sprites, tables, the
animation path). Standard library only. Colours here are lo-res numbers, 0-15.

Double hi-res shows a colour pixel as 4 dots, first dot in bit 0, seven dots a byte, bytes
alternating aux, main. The 4 dots are the lo-res number rotated right one bit. Double lo-res
needs the same rotation, but only in its aux columns.
"""
import math
from pathlib import Path

BUILD = Path(__file__).resolve().parents[1] / "build"
(BLACK, MAGENTA, DKBLUE, PURPLE, DKGREEN, GREY, BLUE, LTBLUE,
 BROWN, ORANGE, GREY2, PINK, GREEN, YELLOW, AQUA, WHITE) = range(16)


def ror(c):
    return c >> 1 | (c & 1) << 3


def pack(pixels):
    """A row of colours (a multiple of 7) -> (aux bytes, main bytes)."""
    dots = [ror(c) >> i & 1 for c in pixels for i in range(4)]
    b = [sum(d << i for i, d in enumerate(dots[n:n + 7])) for n in range(0, len(dots), 7)]
    return b[0::2], b[1::2]


# ---- art -------------------------------------------------------------------------------
KEY = {"W": WHITE, "B": BROWN, "K": BLACK, "P": PINK, "G": GREY, "A": AQUA, "L": LTBLUE,
       "Y": YELLOW, "O": ORANGE, "M": MAGENTA, "D": DKBLUE, "N": GREEN, ".": None}
COW = """
..G...G.................
..WWWWW.................
.WWKWKWW................
.WWWWWWW...............B
.WWWWWWWWWWWWWWWWWWWWWWW
PPPPPWWWWWWWBBBWWWWWWW.B
PKPPKPWWWWBBBBBBWWWWWW.B
PPPPPWWWBBWWBBBBWWWWWW.B
.PPP..WWBBWWWWWWWWBBWW..
......WWWWWWWWWWWBBBBW..
......WWWWWWWWWWWWBBWW..
......WW.WW.PPP.WW.WW...
......WW.WW..P..WW.WW...
......KK.KK.....KK.KK...
""".split()
SAUCER = """
..........LLLLLL..........
........LLAAAAAALL........
.......LAAWWAAAAAAL.......
.......LAWAAAAAAAAL.......
....GGGGGGGGGGGGGGGGGG....
..WWWWWWWWWWWWWWWWWWWWWW..
WWYYWWMMWWNNWWOOWWMMWWYYWW
GGYYGGMMGGNNGGOOGGMMGGYYGG
...GGGGGGGGGGGGGGGGGGGG...
.......DDDDDDDDDDDD.......
""".split()


def tall(art):
    """Colour pixels are twice as wide as a row is high."""
    return [[KEY[c] for c in r] for r in art for _ in (0, 1)]


def pad(art, left, width, above, below):
    blank = [None] * width
    rows = [[None] * left + r + [None] * (width - left - len(r)) for r in art]
    return [blank] * above + rows + [blank] * below


# ---- the picture -------------------------------------------------------------------------
GROUND, HORIZON = 142, 118
FONT = {k: [int(c, 32) for c in v] for k, v in {
    "C": "EHGGGHE", "F": "VGGUGGG", "I": "E44444E", "L": "GGGGGGV", "M": "HRLLHHH",
    "N": "HPLJHHH", "O": "EHHHHHE", "R": "UHHULIH", "W": "HHHLLRH", "-": "000V000",
    " ": "0000000"}.items()}
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


def text(p, s, x, y, c, w=1, h=2):
    for ch in s:
        for j, bits in enumerate(FONT[ch]):
            for i in range(5):
                if bits >> 4 - i & 1:
                    for yy in range(y + j * h, y + j * h + h):
                        for xx in range(x + i * w, x + i * w + w):
                            p[yy][xx] = c
        x += 6 * w


def picture():
    sky = [DKBLUE, DKBLUE, PURPLE, PINK, ORANGE, YELLOW]
    p = []
    for y in range(192):
        v = min(y / HORIZON, 0.999) * (len(sky) - 1)
        p.append([sky[int(v) + (v % 1 > (BAYER[y // 2 % 4][x % 4] + .5) / 16)] for x in range(140)])
    seed = 1986
    for _ in range(45):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        p[(seed >> 16) % 44][(seed >> 8) % 140] = WHITE
    for y in range(192):
        for x in range(140):
            if (2 * x - 220) ** 2 + (y - 104) ** 2 < 24 ** 2:   # the sun
                p[y][x] = ORANGE if y > 96 and y % 6 < 2 else YELLOW
            if (2 * x - 40) ** 2 + (y - 24) ** 2 < 14 ** 2 and (2 * x - 48) ** 2 + (y - 21) ** 2 > 13 ** 2:
                p[y][x] = WHITE                                 # the moon
            far = 104 + 9 * math.sin(x / 11) + 5 * math.sin(x / 4.7 + 1)
            near = 126 + 6 * math.sin(x / 17 + 2) + 2 * math.sin(x / 5)
            if y >= far:
                p[y][x] = LTBLUE if y < far + 4 else BLUE if (x + y // 2) % 2 else PURPLE
            if y >= near:
                p[y][x] = DKGREEN
            if y >= GROUND:
                p[y][x] = GREEN if (y - GROUND) / 30 < (BAYER[y // 2 % 4][x % 4] + .5) / 16 else DKGREEN
    for y in range(112, 150):                                   # the barn
        for x in range(8, 36):
            if y >= 126 or abs(x - 21.5) <= (y - 110) * 1.0:
                p[y][x] = MAGENTA
            if y < 128 and 0 <= (y - 110) - abs(x - 21.5) < 2:
                p[y][x] = WHITE
    for y in range(132, 150):
        for x in range(16, 28):
            edge = x in (16, 27) or y < 134 or abs((x - 16) * 18 / 11 - (y - 132)) < 1.5
            p[y][x] = WHITE if edge else BROWN
    text(p, "MOO-F-O II", 11, 160, DKBLUE, w=2, h=2)
    text(p, "MOO-F-O II", 10, 158, YELLOW, w=2, h=2)
    text(p, "NOW IN COLOR", 34, 176, WHITE)
    return p


def pages(p):
    aux, main = bytearray(0x2000), bytearray(0x2000)
    for y, r in enumerate(p):
        base = y % 8 * 0x400 + y // 8 % 8 * 0x80 + y // 64 * 0x28
        aux[base:base + 40], main[base:base + 40] = pack(r)
    return bytes(aux), bytes(main)


# ---- the animation: one entry per frame ------------------------------------------------------
COW_X, COW_TOP, SAUCER_X, SAUCER_Y = 56, 122, 56, 18
SAUCER_W, SAUCER_H, COW_H = 35, 24, 30


def ease(t):
    return (1 - math.cos(math.pi * t)) / 2


def path():
    s, c = [], []
    for i in range(82):                         # down from the top left
        t = (ease(i / 81) + i / 81) / 2
        s.append((round(SAUCER_X * t), round(-24 + (SAUCER_Y + 24) * t)))
        c.append(COW_TOP)
    n = 0

    def hover(k):
        nonlocal n
        for _ in range(k):
            n += 1
            s.append((SAUCER_X, SAUCER_Y + round(3 * math.sin(n / 7))))
            c.append(max(c[-1] - rise, 0))
    rise = 0
    hover(8)
    on = len(s)
    hover(8)
    rise = 1
    hover(14)
    rise = 2
    while c[-1] + COW_H > SAUCER_Y - 3 + SAUCER_H - 2:
        hover(1)
    rise = 0
    hover(8)
    off = len(s)
    y0 = s[-1][1]
    for i in range(1, 256 - len(s)):            # and off to the top right
        t = 1 - math.cos(math.pi / 2 * min(i / 74, 1))
        s.append((SAUCER_X + round(44 * t), round(y0 - (y0 + 24) * t)))
        c.append(192)                           # aboard: below the screen, so never drawn
    while len(s) > 1 and s[-2] == s[-1]:
        s.pop(), c.pop()
    assert s[-1][1] == -24 and len(s) <= 255, (s[-1], len(s))
    # The sprites' transparent borders repair 1 colour pixel sideways and 2 rows up or down.
    for (x0, y0), (x1, y1) in zip(s, s[1:]):
        assert abs(x1 - x0) <= 1 and abs(y1 - y0) <= 2, ((x0, y0), (x1, y1))
    return s, c, on, off


# ---- output ------------------------------------------------------------------------------------
def rows(name, data):
    data = list(data)
    out = [f"{name}:"]
    for i in range(0, len(data), 20):
        out.append("        .byte " + ",".join(f"${b & 255:02X}" for b in data[i:i + 20]))
    return out


def lohi(name, labels):
    return [f"{name}_lo: .lobytes " + ",".join(labels), f"{name}_hi: .hibytes " + ",".join(labels)]


def sprite_data(n, art):
    """Four blocks: mask and data, for the aux and the main bytes. Mask bits are 1 = see through."""
    blocks = [[], [], [], []]
    for r in art:
        # An all-ones nibble is all ones however it is rotated, so WHITE does for the mask.
        a, m = pack([WHITE if c is None else BLACK for c in r])
        blocks[0] += a
        blocks[2] += m
        a, m = pack([c or BLACK for c in r])
        blocks[1] += a
        blocks[3] += m
    return [l for k, b in zip(("ma", "da", "mm", "dm"), blocks) for l in rows(f"{k}{n}", b)]


def main():
    BUILD.mkdir(exist_ok=True)
    aux, main_half = pages(picture())
    (BUILD / "scene.bin").write_bytes(aux + main_half[:0x1FF8])   # Dazzle Draw's order and length

    cow = pad(tall(COW), 2, 28, 0, COW_H - 28)
    saucers = [pad(tall(SAUCER), 1 + s, SAUCER_W, 2, 2) for s in range(7)]
    sprites = [cow] + saucers
    s, c, on, off = path()
    last = COW_TOP + 28
    out = ["; Generated by tools/data.py", '.segment "RODATA"',
           f"FRAMES = {len(s)}", f"BEAM_ON = {on}", f"BEAM_OFF = {off}",
           f"BEAM_TOP = {SAUCER_Y + SAUCER_H}", f"BEAM_END = {last}",
           f"BEAM_COL = {COW_X // 7 * 2}", "BEAM_W = 8", "BEAM_GROUND = 126",
           f"COW_COL = {COW_X // 7 * 2}", "COW_BYTES = 8",
           f"SAUCER_ROWS = {SAUCER_H}", f"SAUCER_BYTES = {SAUCER_W // 7 * 2}"]
    for n, a in enumerate(sprites):
        out += sprite_data(n, a)
    for k in ("ma", "da", "mm", "dm"):
        out += lohi(k, [f"{k}{n}" for n in range(len(sprites))])
    out += rows("sprite_rows", [len(a) for a in sprites])
    out += rows("saucer_y", [y for _, y in s]) + rows("saucer_c", [x // 7 * 2 for x, _ in s])
    out += rows("saucer_s", [x % 7 for x, _ in s]) + rows("cow_y", c)
    # Adding bit 2 brightens every sky colour: blue to light blue, orange to yellow, pink to white.
    # That would turn dark green black, so the ground flips bits 0 and 1: light blue and white.
    (a, m), (a2, m2) = pack([DKGREEN] * 7), pack([PURPLE] * 7)
    out += rows("beam_aux", a + a2) + rows("beam_main", m + m2)
    hgr = [0x2000 + y % 8 * 0x400 + y // 8 % 8 * 0x80 + y // 64 * 0x28 for y in range(192)]
    out += rows("hgr_lo", [v & 255 for v in hgr]) + rows("hgr_hi", [v >> 8 for v in hgr])

    # Double lo-res
    txt = [0x400 + r % 8 * 0x80 + r // 8 * 0x28 for r in range(24)]
    out += rows("text_lo", [v & 255 for v in txt]) + rows("text_hi", [v >> 8 for v in txt])
    ring = [BLACK, DKBLUE, BLUE, LTBLUE, AQUA, GREEN, DKGREEN, BROWN,
            ORANGE, YELLOW, YELLOW, ORANGE, PINK, PURPLE, MAGENTA, DKBLUE]
    pal = [ring[v >> 4] for v in range(256)]
    out += rows("ring_main_lo", pal) + rows("ring_main_hi", [c << 4 for c in pal])
    out += rows("ring_aux_lo", [ror(c) for c in pal]) + rows("ring_aux_hi", [ror(c) << 4 for c in pal])
    out += rows("sine", [round(48 + 47.5 * math.sin(v * math.pi / 128)) for v in range(256)])
    out += rows("no_cow", [0] * 40)
    big = [[c == "." for c in r for _ in (0, 1)] for r in COW for _ in (0, 1)]   # 48x28 blocks
    solid = [[0 if hole or KEY[COW[y // 2][x // 2]] in (BROWN, BLACK) else 15
              for x, hole in enumerate(r)] for y, r in enumerate(big)]
    for i in range(14):
        both = [solid[2 * i][x] | solid[2 * i + 1][x] << 4 for x in range(48)]
        line = [0] * 16 + both + [0] * 16
        out += rows(f"cow_a{i}", line[0::2]) + rows(f"cow_m{i}", line[1::2])
    for k, t in (("cow_aux", "cow_a"), ("cow_main", "cow_m")):
        out += lohi(k, [f"{t}{r - 5}" if 5 <= r < 19 else "no_cow" for r in range(24)])
    (BUILD / "data.inc").write_text("\n".join(out) + '\n')
    print(f"scene.bin, data.inc: {len(s)} frames, beam {on}-{off}")


if __name__ == "__main__":
    main()
