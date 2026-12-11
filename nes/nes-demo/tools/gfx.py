#!/usr/bin/env python3
"""Generate the demo's tiles, nametables and lookup tables: build/assets.inc.

CHR RAM board: both pattern tables are RLE-packed here and unpacked at boot.
  table 0 ($0000): blank, rules, the big OPENEMU / SILICON logo, and 49 tiles ($C0-$F0)
                   that the 3D renderer draws into (left blank here)
  table 1 ($1000): blank, rule, the 16x16 scroller font (4 tiles per glyph), star sprites,
                   the sprite-0 marker
"""
import math
import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])

# ------------------------------------------------------------------ helpers (shared format)


def encode(px):
    out = bytearray(16)
    for r in range(8):
        for c in range(8):
            v = px[r * 8 + c]
            out[r] |= (v & 1) << (7 - c)
            out[8 + r] |= (v >> 1) << (7 - c)
    return bytes(out)


def rle(data):
    out, i, lit = bytearray(), 0, bytearray()

    def flush():
        nonlocal lit
        while lit:
            chunk, lit = lit[:127], lit[127:]
            out.append(len(chunk))
            out.extend(chunk)
    while i < len(data):
        run = 1
        while i + run < len(data) and data[i + run] == data[i] and run < 129:
            run += 1
        if run >= 3:
            flush()
            out += bytes([run + 0x7E, data[i]])
            i += run
        else:
            lit.append(data[i])
            i += 1
    flush()
    out.append(0)
    return bytes(out)


def table(name, data, per_line=16):
    lines = [f"{name}:"]
    for k in range(0, len(data), per_line):
        lines.append("    .byte " + ",".join(f"${v & 0xFF:02X}" for v in data[k:k + per_line]))
    return "\n".join(lines)


class Tiles:
    def __init__(self, first=0):
        self.tiles, self.index, self.first = [], {}, first

    def add(self, px):
        key = tuple(px)
        if key not in self.index:
            self.index[key] = self.first + len(self.tiles)
            self.tiles.append(px)
        return self.index[key]


# 5x7 font (same family as the mower's), used scaled up for the scroller and logo.
GLYPHS = {
    "A": [".##.", "#..#", "#..#", "####", "#..#", "#..#", "#..#"],
    "B": ["###.", "#..#", "#..#", "###.", "#..#", "#..#", "###."],
    "C": [".###", "#...", "#...", "#...", "#...", "#...", ".###"],
    "D": ["###.", "#..#", "#..#", "#..#", "#..#", "#..#", "###."],
    "E": ["####", "#...", "#...", "###.", "#...", "#...", "####"],
    "F": ["####", "#...", "#...", "###.", "#...", "#...", "#..."],
    "G": [".###", "#...", "#...", "#.##", "#..#", "#..#", ".###"],
    "H": ["#..#", "#..#", "#..#", "####", "#..#", "#..#", "#..#"],
    "I": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "J": ["..#", "..#", "..#", "..#", "..#", "#.#", ".#."],
    "K": ["#..#", "#.#.", "##..", "##..", "#.#.", "#..#", "#..#"],
    "L": ["#..", "#..", "#..", "#..", "#..", "#..", "###"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#..#", "##.#", "##.#", "#.##", "#.##", "#..#", "#..#"],
    "O": [".##.", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."],
    "P": ["###.", "#..#", "#..#", "###.", "#...", "#...", "#..."],
    "Q": [".##.", "#..#", "#..#", "#..#", "#..#", ".##.", "...#"],
    "R": ["###.", "#..#", "#..#", "###.", "#.#.", "#..#", "#..#"],
    "S": [".###", "#...", "#...", ".##.", "...#", "...#", "###."],
    "T": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", ".#."],
    "U": ["#..#", "#..#", "#..#", "#..#", "#..#", "#..#", ".##."],
    "V": ["#...#", "#...#", "#...#", ".#.#.", ".#.#.", "..#..", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "X": ["#...#", ".#.#.", ".#.#.", "..#..", ".#.#.", ".#.#.", "#...#"],
    "Y": ["#...#", ".#.#.", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["####", "...#", "..#.", ".#..", "#...", "#...", "####"],
    "0": [".##.", "#..#", "#.##", "##.#", "#..#", "#..#", ".##."],
    "1": [".#.", "##.", ".#.", ".#.", ".#.", ".#.", "###"],
    "2": [".##.", "#..#", "...#", "..#.", ".#..", "#...", "####"],
    "3": ["###.", "...#", "...#", ".##.", "...#", "...#", "###."],
    "4": ["..#.", ".##.", "#.#.", "#.#.", "####", "..#.", "..#."],
    "5": ["####", "#...", "###.", "...#", "...#", "#..#", ".##."],
    "6": [".##.", "#...", "#...", "###.", "#..#", "#..#", ".##."],
    "7": ["####", "...#", "..#.", "..#.", ".#..", ".#..", ".#.."],
    "8": [".##.", "#..#", "#..#", ".##.", "#..#", "#..#", ".##."],
    "9": [".##.", "#..#", "#..#", ".###", "...#", "...#", ".##."],
    " ": ["...", "...", "...", "...", "...", "...", "..."],
    "!": ["#", "#", "#", "#", "#", ".", "#"],
    ".": [".", ".", ".", ".", ".", ".", "#"],
    ",": [".", ".", ".", ".", ".", "#", "#"],
    ":": [".", "#", ".", ".", ".", "#", "."],
    "'": ["#", "#", ".", ".", ".", ".", "."],
    "-": ["...", "...", "...", "###", "...", "...", "..."],
    "?": [".##.", "#..#", "...#", "..#.", ".#..", "....", ".#.."],
    "/": ["...#", "...#", "..#.", ".#..", "#...", "#...", "#..."],
}

# ------------------------------------------------------------------ table 1: scroller font


def scroller_glyph(ch):
    """16x16 cell: the 5x7 glyph at 2x (up to 10x14), centred, with a vertical gradient
    (3 white at the top, 2 yellow, 1 orange at the bottom) and a 1 px dark outline below-right."""
    g = GLYPHS[ch]
    w = len(g[0]) * 2
    ox = (16 - w) // 2
    img = [[0] * 16 for _ in range(16)]
    for r in range(7):
        for c, b in enumerate(g[r]):
            if b == "#":
                for dy in range(2):
                    for dx in range(2):
                        y, x = 1 + r * 2 + dy, ox + c * 2 + dx
                        img[y][x] = 3 if y < 6 else (2 if y < 11 else 1)
    return img


def build_table1():
    t = Tiles()
    t.add([0] * 64)                                     # 0: blank
    rule = t.add([0] * 56 + [1] * 8)                    # bottom row: the sprite-0 line
    font_chars = list(GLYPHS.keys())
    font_base = len(t.tiles)
    for ch in font_chars:                               # 4 consecutive tiles per glyph
        img = scroller_glyph(ch)
        for oy, ox in ((0, 0), (0, 8), (8, 0), (8, 8)):
            t.tiles.append([img[oy + r][ox + c] for r in range(8) for c in range(8)])
    stars = len(t.tiles)
    t.tiles.append([0] * 27 + [3] + [0] * 36)          # far: 1 px dim
    t.tiles.append([0] * 19 + [2] + [0] * 7 + [2, 1, 0] + [0] * 34)   # mid
    near = [[0] * 8 for _ in range(8)]
    for (y, x) in ((2, 3), (3, 2), (3, 3), (3, 4), (4, 3)):
        near[y][x] = 1
    t.tiles.append(sum(near, []))                       # near: small plus
    spr0 = len(t.tiles)
    t.tiles.append([1] * 8 + [0] * 56)                  # sprite-0 marker: top row opaque
    assert len(t.tiles) <= 256
    data = bytearray(4096)
    for k, px in enumerate(t.tiles):
        data[k * 16:k * 16 + 16] = encode(px)
    font_map = [0xFF] * 64
    for k, ch in enumerate(font_chars):
        font_map[ord(ch) - 32] = font_base + k * 4
    return bytes(data), rule, font_map, stars, spr0

# ------------------------------------------------------------------ table 0: logo, rules, cube


CUBE_BASE = 0xC0
CUBE_W = 7                                              # 7x7 tiles = 56x56 px


def build_logo(t):
    """OPENEMU / SILICON at 3x: 21 px tall lines, colours 1-3 in horizontal bands."""
    words = ["OPENEMU", "SILICON"]
    img = [[0] * 256 for _ in range(48)]
    for line, word in enumerate(words):
        width = sum(len(GLYPHS[c][0]) * 3 + 3 for c in word) - 3
        x = (256 - width) // 2
        for ch in word:
            g = GLYPHS[ch]
            for r in range(7):
                for c, b in enumerate(g[r]):
                    if b == "#":
                        for dy in range(3):
                            for dx in range(3):
                                y = line * 24 + 1 + r * 3 + dy
                                band = (r * 3 + dy) * 3 // 21        # 0,1,2 top to bottom
                                img[y][x + c * 3 + dx] = 3 - band
            x += len(g[0]) * 3 + 3
    rows = []
    for ty in range(6):
        rows.append([t.add([img[ty * 8 + r][tx * 8 + c] for r in range(8) for c in range(8)])
                     for tx in range(32)])
    return rows


def build_table0_and_nametables(rule1):
    t = Tiles()
    t.add([0] * 64)
    rule0 = t.add([2] * 8 + [0] * 56)                   # top row line under the scroller
    logo_rows = build_logo(t)
    assert len(t.tiles) <= CUBE_BASE, f"{len(t.tiles)} tiles collide with the cube tiles"
    data = bytearray(4096)
    for k, px in enumerate(t.tiles):
        data[k * 16:k * 16 + 16] = encode(px)

    nt0 = [[0] * 32 for _ in range(30)]
    nt0[1] = [rule1] * 32                               # row 1: table 1 (above the raster)
    nt0[6] = [rule0] * 32                               # row 6: table 0
    for r in range(7):                                  # cube window: rows 10-16, cols 12-18
        for c in range(CUBE_W):
            nt0[10 + r][12 + c] = CUBE_BASE + r * CUBE_W + c
    for r in range(6):
        nt0[18 + r] = logo_rows[r]           # lines 144-191
    nt1 = [[0] * 32 for _ in range(30)]
    nt1[1] = [rule1] * 32

    def attrs(pal_of_row):
        out = []
        for ay in range(8):
            for ax in range(8):
                def p(qy, qx):
                    return pal_of_row(ay * 4 + qy * 2, ax * 4 + qx * 2)
                out.append(p(0, 0) | p(0, 1) << 2 | p(1, 0) << 4 | p(1, 1) << 6)
        return out

    def pal(row, col):
        if 10 <= row <= 16 and 12 <= col <= 18:
            return 1
        if 18 <= row <= 23:
            return 2
        if row in (6, 7):
            return 3
        return 0
    nt = bytes(sum(nt0, [])) + bytes(attrs(pal)) + bytes(sum(nt1, [])) + bytes(attrs(lambda r, c: 0))
    return bytes(data), nt, len(t.tiles)

# ------------------------------------------------------------------ 3D shapes


def shapes():
    phi = (1 + 5 ** 0.5) / 2
    R = 22.0

    def scaled(vs):
        m = max(math.sqrt(x * x + y * y + z * z) for x, y, z in vs)
        return [tuple(round(c * R / m) for c in v) for v in vs]

    def edges_by_length(vs):
        d = sorted({round(math.dist(a, b), 3) for i, a in enumerate(vs) for b in vs[i + 1:]})
        shortest = d[0]
        return [(i, j) for i in range(len(vs)) for j in range(i + 1, len(vs))
                if abs(math.dist(vs[i], vs[j]) - shortest) < 0.01]
    cube = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    octa = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    ico = [(0, s1, s2 * phi) for s1 in (-1, 1) for s2 in (-1, 1)] + \
          [(s1, s2 * phi, 0) for s1 in (-1, 1) for s2 in (-1, 1)] + \
          [(s2 * phi, 0, s1) for s1 in (-1, 1) for s2 in (-1, 1)]
    out = []
    for name, vs in (("cube", cube), ("octa", octa), ("ico", ico)):
        e = edges_by_length(vs)
        out.append((name, scaled(vs), e))
    return out

# ------------------------------------------------------------------ main


MESSAGE = ("    HELLO FROM OPENEMU SILICON!  EVERYTHING YOU SEE IS DRAWN BY A 1.79 MHZ 6502 ...  "
           "THE SHAPE IN THE MIDDLE IS ROTATED, PROJECTED AND DRAWN LINE BY LINE INTO CHR RAM, "
           "TWO BITPLANES AT A TIME: ONE ON SCREEN, ONE BEING DRAWN.  "
           "THIS TEXT WOBBLES BECAUSE THE SCROLL IS REWRITTEN ON EVERY SCANLINE.  "
           "THE STARS ARE SPRITES BEHIND THE BACKGROUND.  "
           "PRESS A FOR A NEW SHAPE, D-PAD TO SPIN IT.  GREETINGS TO NESDEV!      ")

RAINBOW = [0x16, 0x26, 0x27, 0x28, 0x38, 0x2A, 0x1A, 0x2B, 0x2C, 0x21, 0x11, 0x12,
           0x23, 0x24, 0x14, 0x15]


def main(out):
    chr1, rule1, font_map, stars_tile, spr0 = build_table1()
    chr0, nt, n0 = build_table0_and_nametables(rule1)
    for ch in MESSAGE:
        assert font_map[ord(ch) - 32] != 0xFF, f"no glyph for {ch!r}"
    inc = ["; Generated by tools/gfx.py. Do not edit.",
           f"CUBE_BASE = ${CUBE_BASE:02X}", f"STAR_TILE = ${stars_tile:02X}", f"SPR0_TILE = ${spr0:02X}",
           f"MESSAGE_LEN = {len(MESSAGE)}", '.pushseg', '.segment "RODATA"']
    for name, data in (("chr0_rle", chr0), ("chr1_rle", chr1), ("nt_rle", nt)):
        packed = rle(data)
        inc.append(table(name, packed))
        print(f"{name}: {len(data)} -> {len(packed)} bytes")
    inc.append(table("font_map", font_map))
    inc.append("message:\n    .byte " + ",".join(str(ord(c)) for c in MESSAGE) + ",0")
    inc.append(table("sin_tbl", [round(127 * math.sin(2 * math.pi * i / 256)) for i in range(256)]))
    inc.append(table("wob_tbl", [round(4 * math.sin(2 * math.pi * i / 256)) for i in range(256)]))
    inc.append(table("bounce_tbl", [8 + round(7.5 * math.sin(2 * math.pi * i / 256)) for i in range(256)]))
    sq = [n * n // 4 for n in range(256)]                 # quarter squares: ab = f(a+b) - f(a-b)
    inc.append(table("sq_lo", [v & 0xFF for v in sq]))
    inc.append(table("sq_hi", [v >> 8 for v in sq]))
    D = 160                                               # perspective: scale = 64 * D / (D + z)
    inc.append(table("persp", [round(64 * D / (D + z)) for z in range(-64, 64)]))
    # Plot helpers for the 56x56 1bpp buffer, layout: byte (y&7)*64 + (y>>3)*7 + (x>>3)
    inc.append(table("plot_yoff_lo", [((y & 7) * 64 + (y >> 3) * 7) & 0xFF for y in range(56)]))
    inc.append(table("plot_yoff_hi", [((y & 7) * 64 + (y >> 3) * 7) >> 8 for y in range(56)]))
    inc.append(table("plot_xtile", [x >> 3 for x in range(56)]))
    inc.append(table("plot_xbit", [0x80 >> (x & 7) for x in range(56)]))
    addrs = [(CUBE_BASE + t) * 16 for t in range(49)]
    inc.append(table("cube_addr_lo", [a & 0xFF for a in addrs]))
    inc.append(table("cube_addr_hi", [a >> 8 for a in addrs]))
    inc.append(table("rainbow", RAINBOW))
    sh = shapes()
    for name, vs, es in sh:
        inc.append(f"{name}_nv = {len(vs)}\n{name}_ne = {len(es)}")
        inc.append(table(f"{name}_vx", [v[0] for v in vs]))
        inc.append(table(f"{name}_vy", [v[1] for v in vs]))
        inc.append(table(f"{name}_vz", [v[2] for v in vs]))
        inc.append(table(f"{name}_ea", [a for a, b in es]))
        inc.append(table(f"{name}_eb", [b for a, b in es]))
        print(f"{name}: {len(vs)} vertices, {len(es)} edges")
    names = [s[0] for s in sh]
    inc.append("NUM_SHAPES = %d" % len(sh))
    inc.append("shape_nv: .byte " + ", ".join(f"{n}_nv" for n in names))
    inc.append("shape_ne: .byte " + ", ".join(f"{n}_ne" for n in names))
    for f in ("vx", "vy", "vz", "ea", "eb"):
        inc.append(f"shape_{f}_lo: .lobytes " + ", ".join(f"{n}_{f}" for n in names))
        inc.append(f"shape_{f}_hi: .hibytes " + ", ".join(f"{n}_{f}" for n in names))
    # Stars: y spread so no 8-line band holds more than 6 (the 8-per-line limit, with margin).
    import random
    rng = random.Random(3)
    stars = []
    while len(stars) < 36:
        y = rng.randrange(56, 196)      # below ~205 the screen is blanked for extra upload time
        if sum(1 for s in stars if abs(s[1] - y) < 8) < 5:
            stars.append((rng.randrange(256), y, len(stars) // 12))   # 12 per layer, grouped
    inc.append(table("star_x0", [s[0] for s in stars]))
    inc.append(table("star_y", [s[1] for s in stars]))
    inc.append(table("star_layer", [s[2] for s in stars]))
    inc.append(f"NUM_STARS = {len(stars)}")
    inc.append(".popseg")
    open(out, "w").write("\n".join(inc) + "\n")
    print(f"table 0: {n0} tiles + 49 cube tiles at ${CUBE_BASE:02X}")


if __name__ == "__main__":
    main(sys.argv[1])
