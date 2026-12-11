#!/usr/bin/env python3
"""Generate everything the mower game keeps in PRG ROM: build/assets.inc.

This is a CHR RAM game: the cartridge has no tile ROM at all. What ships here is
  - the static tiles for both pattern tables, RLE-compressed (unpacked into CHR RAM at boot)
  - each level's nametable, RLE-compressed (unpacked into VRAM when the level loads)
  - the mower's animation cels, raw (copied one at a time into 4 fixed sprite tiles)
  - two flower frames (copied into one background tile to animate it)
  - a proportional font for the variable-width text renderer
  - per-level rock maps, start positions, time limits and percent thresholds
The 224 lawn tiles are not stored anywhere: the game draws them.

RLE format (decoder: rle_to_ppu in src/main.s):
  $00            end
  $01-$7F n      copy the next n bytes
  $80-$FF n      repeat the next byte n - $7E times (2..129)
"""
import sys

# ------------------------------------------------------------------ helpers


def encode(px):
    """64 color indices (row-major) -> 16 bytes of 2bpp NES tile."""
    out = bytearray(16)
    for r in range(8):
        for c in range(8):
            v = px[r * 8 + c]
            out[r] |= (v & 1) << (7 - c)
            out[8 + r] |= (v >> 1) << (7 - c)
    return bytes(out)


def art(rows, table):
    """ASCII art rows -> list of color indices using a char->color table."""
    return [table[ch] for row in rows for ch in row]


def rle(data):
    out = bytearray()
    i, lit = 0, bytearray()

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


def unrle(data):
    out, i = bytearray(), 0
    while data[i]:
        c = data[i]
        if c < 0x80:
            out += data[i + 1:i + 1 + c]
            i += 1 + c
        else:
            out += bytes([data[i + 1]]) * (c - 0x7E)
            i += 2
    return bytes(out)


def table(name, data, per_line=16):
    lines = [f"{name}:"]
    for k in range(0, len(data), per_line):
        lines.append("    .byte " + ",".join(f"${v:02X}" for v in data[k:k + per_line]))
    return "\n".join(lines)

# ------------------------------------------------------------------ tile ids (must match main.s)


T_ROCK = 224            # 224-227: boulder, 2x2
T_FENCE_H = 228
T_FENCE_V = 229
T_POST = 230
T_DIRT = 231
T_FLOWER = 232          # animated: its pattern is rewritten from flower_frames
T_DIVIDER = 255         # same pattern in both tables: the safe place for the table switch
T1_DIGIT0 = 1           # table 1: digits 1-10, '%' 11
T1_PCT = 11
T1_MSG = 16             # 24 tiles: message line (variable-width text)
T1_LABELS = 40          # 24 tiles: HUD labels (variable-width text)
T1_MOWER = 64           # 4 tiles: the mower sprite, overwritten with the current cel
T1_SPR0 = 68

# ------------------------------------------------------------------ static tiles

DIRT = {".": 1, "o": 2, "*": 3}           # palette 3: 1 brown, 2 dark brown, 3 yellow


def boulder():
    """16x16 boulder. Palette 2: 1 grey, 2 light grey, 3 grass (so no black corners)."""
    import math
    img = [[0] * 16 for _ in range(16)]
    for y in range(16):
        for x in range(16):
            dx, dy = (x + 0.5 - 8) / 7.2, (y + 0.5 - 8.6) / 6.6
            r = dx * dx + dy * dy
            if r < 1:                     # 1 grey, 2 highlight; 3 = grass around it
                shade = -dx * 0.6 - dy * 0.8
                img[y][x] = 2 if shade > 0.45 else 1
            else:
                img[y][x] = 3
    return img


def font5x7(ch):
    F = {
        "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
        "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
        "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
        "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
        "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
        "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
        "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
        "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
        "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
        "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
        "%": ["11001", "11010", "00010", "00100", "01000", "01011", "10011"],
    }[ch]
    px = [0] * 64
    for r, row in enumerate(F):
        for c, b in enumerate(row):
            if b == "1":
                px[(r + 1) * 8 + c + 1] = 3
    return px


def static_tables():
    t0 = bytearray(4096)
    t1 = bytearray(4096)

    def put(tbl, idx, px):
        tbl[idx * 16:idx * 16 + 16] = encode(px)

    b = boulder()
    for k, (ox, oy) in enumerate(((0, 0), (8, 0), (0, 8), (8, 8))):
        put(t0, T_ROCK + k, [b[oy + r][ox + c] for r in range(8) for c in range(8)])
    put(t0, T_FENCE_H, art(["........", "********", "oooooooo", "........",
                            "........", "********", "oooooooo", "........"], {".": 1, "*": 3, "o": 2}))
    put(t0, T_FENCE_V, art(["..*o....", "..*o....", "..*o....", "..*o....",
                            "..*o....", "..*o....", "..*o....", "..*o...."], {".": 1, "*": 3, "o": 2}))
    put(t0, T_POST, art(["........", ".****o..", ".*ooooo.", ".*ooooo.",
                         ".*ooooo.", ".*ooooo.", "..ooooo.", "........"], {".": 1, "*": 3, "o": 2}))
    put(t0, T_DIRT, art(["........", "...o....", "........", "......o.",
                         ".o......", "........", "....o...", "........"], DIRT))
    divider = art(["........", "........", "........", "33333333",
                   "11111111", "........", "........", "........"], {".": 0, "1": 1, "3": 3})
    put(t0, T_DIVIDER, divider)
    put(t1, T_DIVIDER, divider)
    for n in range(10):
        put(t1, T1_DIGIT0 + n, font5x7(str(n)))
    put(t1, T1_PCT, font5x7("%"))
    put(t1, T1_SPR0, [1] * 8 + [0] * 56)     # top row opaque: sprite-0 hit marker
    return bytes(t0), bytes(t1)


FLOWER_FRAMES = [
    ["...*....", "..*o*...", "...*....", "...|..*.", "..\\|.*o*", "...|/.*.", "...|..|.", "........"],
    ["....*...", "...*o*..", "....*...", "...|.*..", "..\\|*o*.", "...|/*..", "...|.|..", "........"],
]


def flower_frames():
    out = b""
    for fr in FLOWER_FRAMES:
        out += encode(art(fr, {".": 1, "*": 3, "o": 2, "|": 2, "\\": 2, "/": 2}))
    return out

# ------------------------------------------------------------------ mower cels


def mower_up(frame):
    """16x16 top-down mower facing up. 1 red body, 2 black wheels/handle, 3 white."""
    img = [[0] * 16 for _ in range(16)]
    for y in range(2, 12):
        for x in range(3, 13):
            img[y][x] = 1
    for y in range(3, 11):
        img[y][3] = img[y][12] = 1
    for (wy, wx) in ((2, 2), (2, 12), (9, 2), (9, 12)):          # wheels
        for y in range(wy, wy + 3):
            img[y][wx] = img[y][wx + 1] = 2
    tread = 1 if frame else 0                                     # wheel tread animates
    for (wy, wx) in ((2, 2), (2, 12), (9, 2), (9, 12)):
        img[wy + tread][wx] = img[wy + tread][wx + 1] = 3
    for y in range(4, 10):                                        # deck
        for x in range(5, 11):
            img[y][x] = 3 if (y in (4, 9) or x in (5, 10)) else 1
    spin = [(5, 7), (8, 8)] if frame else [(7, 5), (8, 10)]       # blade flash
    for y, x in spin:
        img[y][x] = 3
    for y in range(12, 16):                                       # handle
        img[y][4] = img[y][11] = 2
    for x in range(4, 12):
        img[15][x] = 2
    return img


def rot90(img):      # clockwise
    n = len(img)
    return [[img[n - 1 - x][y] for x in range(n)] for y in range(n)]


def mower_cels():
    """8 cels (up, down, left, right) x 2 frames, each 4 tiles = 64 bytes (TL, TR, BL, BR)."""
    out = b""
    for turns in (0, 2, 3, 1):            # up, down, left, right
        for frame in (0, 1):
            img = mower_up(frame)
            for _ in range(turns):
                img = rot90(img)
            for oy, ox in ((0, 0), (0, 8), (8, 0), (8, 8)):
                out += encode([img[oy + r][ox + c] for r in range(8) for c in range(8)])
    return out

# ------------------------------------------------------------------ variable-width font (7 rows)


VWF = {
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
    " ": ["..", "..", "..", "..", "..", "..", ".."],
    "!": ["#", "#", "#", "#", "#", ".", "#"],
    ".": [".", ".", ".", ".", ".", ".", "#"],
    ",": [".", ".", ".", ".", ".", "#", "#"],
    ":": [".", "#", ".", ".", ".", "#", "."],
    "'": ["#", "#", ".", ".", ".", ".", "."],
    "-": ["...", "...", "...", "###", "...", "...", "..."],
    "%": ["##..#", "##.#.", "...#.", "..#..", ".#...", ".#.##", "#..##"],
}


def vwf_tables():
    widths, rows = [], []
    for code in range(32, 96):
        g = VWF.get(chr(code))
        if g is None:
            widths.append(0)
            rows += [0] * 7
            continue
        w = len(g[0])
        assert all(len(r) == w for r in g) and len(g) == 7, chr(code)
        widths.append(w)
        for r in g:
            rows.append(int(r.replace("#", "1").replace(".", "0").ljust(8, "0"), 2))
    return widths, rows

# ------------------------------------------------------------------ levels

# 8 x 7 grid of 16x16 blocks: '.' lawn, 'R' boulder, 'S' mower start (lawn).
LEVELS = [
    (75, ["........",
          ".S......",
          "........",
          "...RR...",
          "........",
          "........",
          "........"]),
    (75, ["R......R",
           "..S.....",
           "....R...",
           ".R......",
           "......R.",
           "...R....",
           "R......R"]),
    (80, [".R...R..",
           ".R.S.R..",
           ".R...R..",
           ".RR.RR..",
           "........",
           "..R..R.R",
           "........"]),
]
PF_COL, PF_ROW = 8, 8                     # playfield top-left in the nametable
PCT_GOAL = 95


def level_nametable(blocks):
    nt = [[T_DIRT] * 32 for _ in range(30)]
    for r in range(6):                    # HUD rows use table 1: blank (0) except text slots
        nt[r] = [0] * 32
    for c in range(32):
        nt[5][c] = T_DIVIDER
    for k in range(24):
        nt[1][4 + k] = T1_LABELS + k      # labels line
        nt[3][4 + k] = T1_MSG + k         # message line
    # row 2: numbers, written by NMI; leave blank
    for ty in range(14):
        for tx in range(16):
            by, bx = ty // 2, tx // 2
            if blocks[by][bx] == "R":
                nt[PF_ROW + ty][PF_COL + tx] = T_ROCK + (ty & 1) * 2 + (tx & 1)
            else:
                nt[PF_ROW + ty][PF_COL + tx] = ty * 16 + tx   # its own lawn tile
    for c in range(PF_COL - 1, PF_COL + 17):
        nt[PF_ROW - 1][c] = nt[PF_ROW + 14][c] = T_FENCE_H
    for r in range(PF_ROW - 1, PF_ROW + 15):
        nt[r][PF_COL - 1] = nt[r][PF_COL + 16] = T_FENCE_V
    for r, c in ((PF_ROW - 1, PF_COL - 1), (PF_ROW - 1, PF_COL + 16),
                 (PF_ROW + 14, PF_COL - 1), (PF_ROW + 14, PF_COL + 16)):
        nt[r][c] = T_POST
    for c in range(PF_COL, PF_COL + 16, 2):
        nt[PF_ROW + 16][c] = T_FLOWER     # flower bed under the lawn
        nt[PF_ROW + 18][c + 1] = T_FLOWER
    # attributes: HUD 0, lawn 1, rocks 2, fence/dirt 3
    attr_pal = [[3] * 16 for _ in range(15)]
    for ar in range(3):
        attr_pal[ar] = [0] * 16
    for by in range(7):
        for bx in range(8):
            attr_pal[PF_ROW // 2 + by][PF_COL // 2 + bx] = 2 if blocks[by][bx] == "R" else 1
    attrs = []
    for ay in range(8):
        for ax in range(8):
            def p(qy, qx):
                y, x = ay * 2 + qy, ax * 2 + qx
                return attr_pal[y][x] if y < 15 else 3
            attrs.append(p(0, 0) | p(0, 1) << 2 | p(1, 0) << 4 | p(1, 1) << 6)
    return bytes(sum(nt, [])) + bytes(attrs)


def main(out):
    t0, t1 = static_tables()
    widths, vrows = vwf_tables()
    inc = ["; Generated by tools/assets.py. Do not edit.", '.pushseg', '.segment "RODATA"']
    report = []
    for name, data in (("chr_table0_rle", t0), ("chr_table1_rle", t1)):
        packed = rle(data)
        assert unrle(packed) == data
        inc.append(table(name, packed))
        report.append(f"{name}: {len(data)} -> {len(packed)} bytes")
    nt_lo, nt_hi = [], []
    for k, (secs, blocks) in enumerate(LEVELS):
        nt = level_nametable(blocks)
        packed = rle(nt)
        assert unrle(packed) == nt
        inc.append(table(f"level{k}_nt_rle", packed))
        report.append(f"level{k} nametable: {len(nt)} -> {len(packed)} bytes")
        rocks = [1 if blocks[y][x] == "R" else 0 for y in range(7) for x in range(8)]
        inc.append(table(f"level{k}_rocks", rocks, 8))
        cells = (224 - 4 * sum(rocks)) * 16           # 2x2 px cells of lawn
        thr = [-(-p * cells // 100) for p in range(101)]
        inc.append(table(f"level{k}_thr_lo", [v & 0xFF for v in thr]))
        inc.append(table(f"level{k}_thr_hi", [v >> 8 for v in thr]))
        sy, sx = next((y, x) for y in range(7) for x in range(8) if blocks[y][x] == "S")
        inc.append(f"level{k}_start: .byte {sx * 16 + 4}, {sy * 16 + 4}, {secs}")
    n = len(LEVELS)
    for field in ("nt_rle", "rocks", "thr_lo", "thr_hi", "start"):
        inc.append(f"level_{field}_lo: .lobytes " + ", ".join(f"level{k}_{field}" for k in range(n)))
        inc.append(f"level_{field}_hi: .hibytes " + ", ".join(f"level{k}_{field}" for k in range(n)))
    inc.append(table("mower_cels", mower_cels()))
    inc.append(table("flower_frames", flower_frames()))
    inc.append(table("vwf_width", widths))
    inc.append(table("vwf_rows", vrows, 14))
    inc.append(".popseg")
    consts = [
        f"NUM_LEVELS = {n}", f"PCT_GOAL = {PCT_GOAL}",
        f"T_ROCK = {T_ROCK}", f"T_FLOWER = {T_FLOWER}", f"T_DIVIDER = {T_DIVIDER}",
        f"T1_DIGIT0 = {T1_DIGIT0}", f"T1_PCT = {T1_PCT}", f"T1_MSG = {T1_MSG}",
        f"T1_LABELS = {T1_LABELS}", f"T1_MOWER = {T1_MOWER}", f"T1_SPR0 = {T1_SPR0}",
        f"PF_X = {PF_COL * 8}", f"PF_Y = {PF_ROW * 8}",
    ]
    open(out, "w").write("\n".join(inc[:1] + consts + inc[1:]) + "\n")
    for line in report:
        print(line)


if __name__ == "__main__":
    main(sys.argv[1])
