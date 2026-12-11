#!/usr/bin/env python3
"""Generates the raycaster's tables and CHR ROM.

  python3 tools/gfx.py OUTDIR      -> OUTDIR/tables.inc, OUTDIR/chr.bin

Angles are 1024 to a circle (256 per quadrant). Distances are 8.8 fixed point in map cells.
Wall heights are in 2-pixel units, half above and half below the horizon (0..32 = 0..64 px).
"""
import math
import os
import sys

out = sys.argv[1]
os.makedirs(out, exist_ok=True)

# ---------------------------------------------------------------------------- the maps
# '#' wall, 'D' the locked door, 'S' a sealed door (always shut), 'K' the key, 'P' the start,
# 'E' a puffball (at most MAX_EN an area).
# Doors must sit in a wall running north-south (they block movement along x) with walls above
# and below them: the door is drawn half a cell deep, in the middle of its cell.
AREA1 = """
################
#......#.....K.#
#.##...#..##...#
#.##......##E..#
#......#.......#
####.###...#####
#...P......#...#
#..#..##.......#
#..#..##.E.#...#
#..........#...#
###.#####..#.###
#.E.......##...#
#..##..........D
#..##...#..###.#
#.......#......#
################
""".split()
AREA2 = """
################
#..............#
#.#.#.#..#.#.#.#
#...E......E...#
#.#.#.#..#.#.#.#
#..............#
######....######
#..............#
#..##..E...##..#
#..##......##..#
#..............#
SP.............#
#...E......E...#
#.####....####.#
#..............#
################
""".split()
for M in (AREA1, AREA2):
    assert len(M) == 16 and all(len(r) == 16 for r in M)
    assert all(c in "#DS" for c in M[0] + M[15]) and all(r[0] in "#DS" and r[15] in "#DS" for r in M)


def find(M, ch):
    return next((x, y) for y, r in enumerate(M) for x, c in enumerate(r) if c == ch)


CELL = {"#": 1, "D": 2, "S": 3}
FOV = 60.0                     # degrees across the 64 rays
WALL = 44                      # half-height (2 px units) of a wall one cell away
SPEED = 14                     # 1/256 cell per frame
RAYS = 64
FOCAL = 128 / math.tan(math.radians(FOV / 2))

lines = []


def emit(name, data, per=16):
    lines.append(f"{name}:")
    for i in range(0, len(data), per):
        lines.append("    .byte " + ",".join(f"${b & 0xFF:02X}" for b in data[i:i + per]))


def const(name, v):
    lines.append(f"{name} = {v}")


# ---------------------------------------------------------------- page-aligned tables
# Squares for the quarter-square multiply: a*b = sq1[a+b] - sq2[(255-a)+b], sq1(x) = x^2/4,
# sq2(x) = (x-255)^2/4. The 6502 indexes them through zero-page pointers, so each starts a page.
lines.append('.segment "TABLES"')
sq1 = [x * x // 4 for x in range(512)]
sq2 = [(x - 255) ** 2 // 4 for x in range(512)]
emit("sq1_lo", [v & 255 for v in sq1])
emit("sq1_hi", [v >> 8 for v in sq1])
emit("sq2_lo", [v & 255 for v in sq2])
emit("sq2_hi", [v >> 8 for v in sq2])

# Ray step lengths: how far along the ray between x (or y) grid lines, 1/|cos| and 1/|sin|.
CAP = 64 * 256


def inv(v):
    return CAP if v < 1e-9 else min(CAP, round(256 / v))


invc = [inv(math.cos(q * math.pi / 512)) for q in range(256)]
invs = [inv(math.sin(q * math.pi / 512)) for q in range(256)]
emit("invc_lo", [v & 255 for v in invc])
emit("invc_hi", [v >> 8 for v in invc])
emit("invs_lo", [v & 255 for v in invs])
emit("invs_hi", [v >> 8 for v in invs])
# |sin| and |cos| inside a quadrant, 0..255 (for where along a door a ray lands)
emit("sin8", [min(255, round(math.sin(q * math.pi / 512) * 256)) for q in range(256)])
emit("cos8", [min(255, round(math.cos(q * math.pi / 512) * 256)) for q in range(256)])


# Perpendicular distance -> wall half-height * 2 (the low bit is left for the side).
def h2(p):
    return 64 if p <= 0 else 2 * min(32, round(WALL / p))


emit("ht_a", [h2(i / 64) for i in range(256)])     # p < 4:   index p*64
emit("ht_b", [h2(i / 16) for i in range(256)])     # p < 16:  index p*16
emit("ht_c", [h2(i) for i in range(256)])          # p >= 16: index p

# Per heading (angle >> 2, 256 to a circle): forward step (signed, 1/256 cell) and |cos|, |sin|.
emit("mv_x", [round(math.cos(k * math.pi / 128) * SPEED) for k in range(256)])
emit("mv_y", [round(math.sin(k * math.pi / 128) * SPEED) for k in range(256)])
emit("cmag", [min(255, round(abs(math.cos(k * math.pi / 128)) * 256)) for k in range(256)])
emit("smag", [min(255, round(abs(math.sin(k * math.pi / 128)) * 256)) for k in range(256)])

# ------------------------------------------------------------------------ ray columns
lines.append('.segment "RODATA"')
half = math.tan(math.radians(FOV / 2))
offs = []
for i in range(RAYS):
    x = (i + 0.5 - RAYS / 2) / (RAYS / 2)
    offs.append(round(math.atan(x * half) * 512 / math.pi))
emit("col_off_lo", [o & 255 for o in offs])
emit("col_off_hi", [(o >> 8) & 255 for o in offs])
emit("col_cos", [min(255, round(math.cos(o * math.pi / 512) * 256)) for o in offs])

# The view is drawn from four groups of tile rows, each with its own 256 tiles (MMC3 CHR banks
# switch between them mid-frame): A = rows 0-3, B = rows 4-7, then B' = rows 8-11 and A' =
# rows 12-15, which hold the same tiles drawn for the bottom half at the same numbers. So a top
# row and its mirror below the horizon always get the same byte.
#
# A tile is two 4-px half-columns, one per ray. Each ray's half is in a "state" picked from its
# wall half-height h (2 px units) and side, and that state alone decides how its column looks,
# top to bottom:
#   near (h >= MID_H): lit or shaded, solid
#   mid  (FOG_H <= h < MID_H): lit faces become a lit/shaded checker, shaded faces stay shaded
#   far  (h < FOG_H): fog, a black checkerboard in the shaded colour (only rows 6-7 reach it)
# Only near walls reach rows 0-3, only near and mid walls rows 4-5, so each group needs few states:
#   rows 0-2 (A, tiles 129+9a+b)  E, then n = 1..4 units x lit/shaded       (9 states)
#   row 3    (A, tiles 1+9a+b)    the same, ceiling dithered: a colour band's edge
#   rows 4-5 (B, tiles 1+10a+b)   E, shaded n=1..4, checker n=1..4, lit full  (10 states)
#   rows 6-7 (B, tiles 128+8a+b)  fog n=0..4, shaded, checker, lit (all full) (8 states)
# For each ray code (h*2 + side) and row, ls = base + mult*state and rs = state: the tile is
# ls[left ray] + rs[right ray].
FOG_H = 8
MID_H = 16


def ray_state(h, side, r):
    n = max(0, min(4, h - (7 - r) * 4))
    if r <= 3:
        assert n == 0 or h >= MID_H
        return 0 if n == 0 else 1 + (n - 1) * 2 + side
    if r <= 5:
        if n == 0:
            return 0
        if h >= MID_H:
            assert n == 4
            return 4 if side else 9
        return n if side else 4 + n
    if h < FOG_H:
        return n
    assert n == 4
    if side:
        return 5
    return 7 if h >= MID_H else 6


ROW_BASE = [(129, 9)] * 3 + [(1, 9)] + [(1, 10)] * 2 + [(128, 8)] * 2
ls, rs = [], []
for code in range(66):
    h, side = code >> 1, code & 1
    for r in range(8):
        s = ray_state(h, side, r)
        base, mult = ROW_BASE[r]
        ls.append(base + mult * s)
        rs.append(s)
emit("ls_tbl", ls)
emit("rs_tbl", rs)
lines.append("ls_lo:\n    .lobytes " + ",".join(f"ls_tbl+{c * 8}" for c in range(66)))
lines.append("ls_hi:\n    .hibytes " + ",".join(f"ls_tbl+{c * 8}" for c in range(66)))
lines.append("rs_lo:\n    .lobytes " + ",".join(f"rs_tbl+{c * 8}" for c in range(66)))
lines.append("rs_hi:\n    .hibytes " + ",".join(f"rs_tbl+{c * 8}" for c in range(66)))

emit("mul3", [3 * i for i in range(16)])
# The door's look across its width, in eighths: 1 = shaded, 0 = lit. Frame, two panels, seam.
emit("door_pat", [1, 0, 0, 1, 1, 0, 0, 1])
emit("bob", [round(2 * math.sin(i * math.pi / 16)) for i in range(32)])
const("RAYS", RAYS)
const("FOCAL", round(FOCAL))


def place(M, ch):
    x, y = find(M, ch)
    return int((x + 0.5) * 256), int((y + 0.5) * 256)


sx, sy = place(AREA1, "P")
const("START1_X", sx); const("START1_Y", sy); const("START1_A", 0)
sx, sy = place(AREA2, "P")
const("START2_X", sx); const("START2_Y", sy); const("START2_A", 0)
kx, ky = place(AREA1, "K")
const("KEY_X", kx); const("KEY_Y", ky)
const("KEY_DOT_X", 16 + kx * 3 // 256 - 1); const("KEY_DOT_Y", 8 + ky * 3 // 256 - 2)
dx, dy = find(AREA1, "D")
const("DOOR_X", dx); const("DOOR_IDX", dy * 16 + dx)
for name, M in (("map1", AREA1), ("map2", AREA2)):
    emit(name, [CELL.get(c, 0) for r in M for c in r])
MAX_EN = 6
for a, M in ((1, AREA1), (2, AREA2)):
    es = [(x, y) for y, r in enumerate(M) for x, c in enumerate(r) if c == "E"]
    assert len(es) <= MAX_EN
    const(f"EN{a}_N", len(es))
    emit(f"en{a}_cx", [x for x, y in es] or [0])
    emit(f"en{a}_cy", [y for x, y in es] or [0])
const("MAX_EN", MAX_EN)


# --------------------------------------------------------------------------- CHR ROM
def tile(px):                       # px[y][x] in 0..3 -> 16 bytes
    p0 = [sum(((px[y][x] & 1) << (7 - x)) for x in range(8)) for y in range(8)]
    p1 = [sum(((px[y][x] >> 1) << (7 - x)) for x in range(8)) for y in range(8)]
    return bytes(p0 + p1)


BLACK = tile([[1] * 8 for _ in range(8)])   # colour 1 of palette 0 (colour 0 is the haze)

# Half-column states: ("E",) empty, ("W", n, look) n units of wall, look L lit, S shaded,
# C checker; ("F", n) fog. Background kinds: "solid" (colour 1), "dith" (colour 1 on a
# checkerboard with the haze: a band's edge, and the fog rows' ceiling).
A_ST = [("E",)] + [("W", n, lk) for n in range(1, 5) for lk in "LS"]
B0_ST = [("E",)] + [("W", n, "S") for n in range(1, 5)] + [("W", n, "C") for n in range(1, 5)] + [("W", 4, "L")]
B1_ST = [("F", n) for n in range(5)] + [("W", 4, "S"), ("W", 4, "C"), ("W", 4, "L")]


def wall_tile(sl, sr, bgk, bottom):
    px = []
    for y in range(8):
        row = []
        for x in range(8):
            st = sl if x < 4 else sr
            on = (x + y) % 2 == 0
            n = st[1] if len(st) > 1 else 0
            wall = y < 2 * n if bottom else y >= 8 - 2 * n
            if not wall:
                row.append(1 if bgk == "solid" or on else 0)
            elif st[0] == "F":
                row.append(3 if on else 1)
            else:
                row.append({"L": 2, "S": 3, "C": 2 if on else 3}[st[2]])
        px.append(row)
    return tile(px)


def bank(entries):
    """128 tiles from {local index: tile}; unused slots blank."""
    b = [bytes(16)] * 128
    for i, tl in entries.items():
        assert 0 <= i < 128
        b[i] = tl
    return b


def group(states, mult, base, bgk, bottom):
    return {base + mult * a + b: wall_tile(states[a], states[b], bgk, bottom)
            for a in range(len(states)) for b in range(len(states))}


font_A1 = {}                       # filled below: the HUD font, in A's upper half
mm_tiles = {}                      # area -> minimap tiles, in A's lower half

def minimap(M):
    """3 px per cell, 48x48 px = 6x6 tiles: walls in colour 3, doors in colour 2, on black."""
    mm = [[1] * 48 for _ in range(48)]
    for cy in range(16):
        for cx in range(16):
            c = CELL.get(M[cy][cx], 0)
            if c:
                for y in range(3):
                    for x in range(3):
                        mm[cy * 3 + y][cx * 3 + x] = 3 if c == 1 else 2
    tiles, idx = [], []
    for ty in range(6):
        for tx in range(6):
            t = tile([[mm[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)])
            if t == BLACK:
                idx.append(None)
                continue
            if t not in tiles:
                tiles.append(t)
            idx.append(tiles.index(t))
    return tiles, idx

FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "0": ["01110", "10011", "10101", "10101", "10101", "11001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
}
glyph = {" ": 0}
FONT_LOCAL = 82                    # in A's upper half (after the 81 solid tiles): 210+
for i, (ch, rows) in enumerate(FONT.items()):
    colour = 3 if ch.isdigit() else 2
    px = [[1] * 8 for _ in range(8)]
    for y, r in enumerate(rows):
        for x, b in enumerate(r):
            px[y][x + 1] = colour if b == "1" else 1
    font_A1[FONT_LOCAL + i] = tile(px)
    glyph[ch] = 128 + FONT_LOCAL + i
assert FONT_LOCAL + len(FONT) <= 128
const("DIGIT0", glyph["0"])
# Each area's minimap is in its own copy of bank A0, after the 81 dithered tiles: switching
# area switches the bank (and rewrites the 36 minimap bytes of the nametable).
(mt1, mi1), (mt2, mi2) = minimap(AREA1), minimap(AREA2)
MM_BASE = 82
assert MM_BASE + max(len(mt1), len(mt2)) <= 128
mm1 = [0 if i is None else MM_BASE + i for i in mi1]
emit("mm2_nt", [0 if i is None else MM_BASE + i for i in mi2])
mm_tiles = {1: mt1, 2: mt2}

MSG_LEN = 14
MESSAGES = {
    "msg_blank": "",
    "msg_find": "FIND THE KEY",
    "msg_locked": "LOCKED",
    "msg_got": "GOT THE KEY",
    "msg_open": "DOOR OPEN",
    "msg_area2": "AREA 2",
    "msg_ko": "KNOCKOUT!",
    "msg_clear": "ALL CLEAR!",
}
for name, s in MESSAGES.items():
    emit(name, [glyph[c] for c in s.ljust(MSG_LEN)])
const("MSG_LEN", MSG_LEN)

# ---- sprites: player dot, ray-hit dot, key dot, the key at four sizes, and the fists.
# Pattern table 1 ($1000), their own CHR banks. Sprites are 8x16: an OAM tile number 2k+1
# draws tiles 2k (top) and 2k+1 (bottom) from $1000 (bit 0 picks the table, and every sprite
# fetch has to stay at $1000 for the MMC3's line counter).
spr = []
BLANK8 = bytes(16)


def pair(top, bottom=BLANK8):
    spr.extend([top, bottom])
    return len(spr) - 2 | 1


def dot(n, colour):
    p = [[0] * 8 for _ in range(8)]
    for y in range(n):
        for x in range(n):
            p[y][x] = colour
    return tile(p)


# The HUD's sprites are 8x8 (the view's 8x16): the tile number is used as is, so their
# picture is the odd tile of a pair.
const("T_PLAYER", pair(BLANK8, dot(2, 1))); const("T_DOT", pair(BLANK8, dot(1, 2)))
const("T_KEYDOT", pair(BLANK8, dot(2, 3)))

# Master key drawing, 32x32: ring on the left, shaft, two teeth. 1 highlight, 2 gold, 3 edge.
K = 32
body = [[False] * K for _ in range(K)]
for y in range(K):
    for x in range(K):
        d = math.hypot(x - 8.5, y - 15.5)
        if 3.6 < d <= 7.8:
            body[y][x] = True
        if 15 <= x <= 30 and 13 <= y <= 18:
            body[y][x] = True
        if (20 <= x <= 23 or 26 <= x <= 29) and 19 <= y <= 24 - (x >= 26) * 2:
            body[y][x] = True
master = [[0] * K for _ in range(K)]
for y in range(K):
    for x in range(K):
        if not body[y][x]:
            continue
        edge = any(not (0 <= x + dx < K and 0 <= y + dy < K and body[y + dy][x + dx])
                   for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        hi = (y <= 14 and x >= 15) or (math.hypot(x - 8.5, y - 15.5) > 5 and x + y < 22)
        master[y][x] = 3 if edge else (1 if hi else 2)


def scaled(n):
    """The key at n x n tiles (8n px): each pixel takes the master's most common colour in
    its block, if at least a third of the block is key."""
    S = 8 * n
    img = [[0] * S for _ in range(S)]
    for y in range(S):
        for x in range(S):
            x0, x1 = x * K // S, (x + 1) * K // S
            y0, y1 = y * K // S, (y + 1) * K // S
            cs = [master[yy][xx] for yy in range(y0, y1) for xx in range(x0, x1)]
            nz = [c for c in cs if c]
            if len(nz) * 3 >= len(cs):
                img[y][x] = max(set(nz), key=nz.count)
    return img


bases = []
for n in (1, 2, 3, 4):                      # column by column, a pair of rows per sprite
    img = scaled(n)
    t8 = lambda tx, ty: tile([[img[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)])
    first = None
    for tx in range(n):
        for p in range((n + 1) // 2):
            i = pair(t8(tx, 2 * p), t8(tx, 2 * p + 1) if 2 * p + 1 < n else BLANK8)
            first = i if first is None else first
    bases.append(first)
emit("key_base", bases)
emit("key_rows", [(n + 1) // 2 for n in (1, 2, 3, 4)])
key1 = scaled(1)
const("KEY_ICON", pair(BLANK8, tile(key1)))             # the HUD's, 8x8

# The fists. The right one is drawn per pose in screen space, clipped to the view (lines
# 56-183: rendering is off below, so a pose can run off the bottom), then cut into 16-line
# bands from its top and each band into sprites from its leftmost pixel. The left fist is
# the same sprites mirrored about the screen's centre (x -> 248 - x, flipped).
# 1 outline, 2 skin, 3 highlight (sprite palette 2).
VIEW_TOP, VIEW_BOT = 56, 183
KNUCKLES = (4.0, 9.5, 15.0, 20.5)


def rrect(u, v, x0, y0, x1, y1, r):
    cx = min(max(u, x0 + r), x1 - r)
    cy = min(max(v, y0 + r), y1 - r)
    return (u - cx) ** 2 + (v - cy) ** 2 <= r * r


def fist_px(u, v):
    """The back of a right fist, knuckles up, thumb on the inside, in a 24x18 design space."""
    in_body = rrect(u, v, 0.5, 3.5, 23.5, 16.5, 4)
    in_k = [k for k in KNUCKLES if (u - k) ** 2 + (v - 4.2) ** 2 <= 3.4 ** 2]
    thumb = ((u - 2.2) / 3.2) ** 2 + ((v - 12.5) / 4.6) ** 2
    if not (in_body or in_k or thumb <= 1):
        return 0
    if thumb <= 1 and u < 3.6 and v > 8.5:
        if thumb > 0.62 and u > 3.0:
            return 1
        return 3 if v < 11.5 else 2
    for c in (6.75, 12.25, 17.75):          # creases between the fingers
        if abs(u - c) < 0.6 and v < 7.5:
            return 1
    if in_k and v < 6:
        return 3 if (u - in_k[0]) + (v - 4.2) * 1.2 < 0.5 else 2
    if 7.3 < v < 8.6 and u > 4:             # the shadow under the knuckles
        return 1 if 8 < u < 21 and int(u) % 2 == 0 else 2
    return 3 if u + 2 * v < 26 else 2


def fist_pose(fx, fy, s, arm_to, arm_w0, arm_w1):
    """Fist top-left (fx, fy) at scale s; a forearm from the wrist widening to arm_to."""
    W, H = 256, 240
    c = [[0] * W for _ in range(H)]
    region = [[0] * W for _ in range(H)]
    wx, wy = fx + 13 * s, fy + 14 * s
    ax, ay = arm_to
    for y in range(int(wy), min(H, ay + 1)):
        t = (y - wy) / (ay - wy)
        cx = wx + (ax - wx) * t
        hw = (arm_w0 + (arm_w1 - arm_w0) * t) / 2
        for x in range(int(cx - hw - 1), int(cx + hw + 2)):
            if abs(x + 0.5 - cx) <= hw:
                region[y][x] = 2
                c[y][x] = 3 if (x + 0.5 - (cx - hw)) / (2 * hw) < 0.3 else 2
    for y in range(int(fy) - 1, int(fy + 20 * s) + 1):
        for x in range(int(fx) - 1, int(fx + 24 * s) + 1):
            p = fist_px((x + 0.5 - fx) / s, (y + 0.5 - fy) / s)
            if p:
                region[y][x] = 1
                c[y][x] = p
    img = [row[:] for row in c]             # outline: the outside, and the fist over the arm
    for y in range(H):
        for x in range(W):
            if region[y][x]:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    nx, ny = x + dx, y + dy
                    nr = region[ny][nx] if 0 <= nx < W and 0 <= ny < H else 0
                    if nr == 0 or (region[y][x] == 2 and nr == 1):
                        img[y][x] = 1
                        break
    ys = [y for y in range(VIEW_TOP, VIEW_BOT + 1) if any(img[y])]
    out, seen = [], {}
    for by in range(ys[0], VIEW_BOT + 1, 16):
        rows = [img[y] if y <= VIEW_BOT else [0] * W for y in range(by, by + 16)]
        xs = [x for r in rows for x in range(W) if r[x]]
        if not xs:
            continue
        for tx in range(min(xs), max(xs) + 1, 8):
            px = [[r[tx + i] if tx + i < W else 0 for i in range(8)] for r in rows]
            if any(any(r) for r in px):
                key = (tile(px[:8]), tile(px[8:]))
                if key not in fist_tiles:
                    fist_tiles[key] = pair(*key)
                out.append((by - 1, fist_tiles[key], tx))     # OAM y is the line before
    return out


fist_tiles = {}
FIST_POSES = [                              # FIST_IDLE, FIST_MID, FIST_EXT, FIST_DIP
    dict(fx=158, fy=158, s=1.3, arm_to=(176, 215), arm_w0=20, arm_w1=30),
    dict(fx=140, fy=140, s=1.15, arm_to=(160, 215), arm_w0=18, arm_w1=30),
    dict(fx=124, fy=124, s=0.95, arm_to=(146, 215), arm_w0=16, arm_w1=30),
    dict(fx=162, fy=172, s=1.3, arm_to=(180, 225), arm_w0=20, arm_w1=30),
]
poses = [fist_pose(**p) for p in FIST_POSES]
for i, name in enumerate(("FIST_IDLE", "FIST_MID", "FIST_EXT", "FIST_DIP")):
    const(name, i)
lines.append("fist_lo:\n    .lobytes " + ",".join(f"fist_p{i}" for i in range(len(poses))))
lines.append("fist_hi:\n    .hibytes " + ",".join(f"fist_p{i}" for i in range(len(poses))))
for i, ps in enumerate(poses):
    emit(f"fist_p{i}", [len(ps)] + [b for sp in ps for b in sp])

# A punch, one entry per 60 Hz tick: the punching fist's pose and offset (x outward), the
# other fist's pose and drop. Wind up, drive out, hold, come back.
PUNCH = [  # pose, ox, oy, other pose, other oy
    (0, 4, 5, 0, 2), (0, 5, 7, 0, 3),
    (1, 0, 0, 0, 6), (1, 0, 0, 0, 8),
    (2, 0, 0, 3, 0), (2, 0, 1, 3, 0), (2, 0, 1, 3, 0), (2, 0, 2, 3, 0), (2, 0, 2, 3, 0),
    (1, 0, 2, 0, 8), (1, 0, 0, 0, 6),
    (0, 0, 5, 0, 4), (0, 0, 3, 0, 2), (0, 0, 1, 0, 1),
]
for j, name in enumerate(("punch_pose", "punch_ox", "punch_oy", "other_pose", "other_oy")):
    emit(name, [f[j] for f in PUNCH])
const("PUNCH_LEN", len(PUNCH))
const("PUNCH_HIT", next(i for i, f in enumerate(PUNCH) if f[0] == 2) + 1)   # punch_t at impact
const("PUNCH_CHAIN", 10)                   # a new punch can start from here (the way back)
FIST_MAX = max([len(poses[a[0]]) + len(poses[a[3]]) for a in PUNCH] + [2 * len(poses[0])])
const("FIST_MAX", FIST_MAX)                # OAM slots for both fists
# The puffballs: 8n x 8n for n = 1..5, column by column in 8x16 pairs like the key.
# 1 dark, 2 body, 3 white (sprite palette 3).
def puff(n):
    S = 8 * n
    c = (S - 1) / 2
    r = S / 2 - 0.3
    img = [[0] * S for _ in range(S)]
    for y in range(S):
        for x in range(S):
            dx, dy = x - c, y - c
            d = math.hypot(dx, dy)
            re = r * (1 - (0.07 * (1 + math.sin(10 * math.atan2(dy, dx))) if n >= 3 else 0))
            if d > re:
                continue
            u, v = dx / r, dy / r
            col = 1 if d > re - (1.0 if n >= 2 else 0.6) else 2
            for ex in (-0.36, 0.36):                               # eyes
                if (u - ex) ** 2 + (v + 0.12) ** 2 <= (0.27 if n >= 3 else 0.32) ** 2:
                    col = 3
                    if (u - ex * 0.8) ** 2 + (v + 0.04) ** 2 <= (0.12 if n >= 3 else 0.14) ** 2:
                        col = 1
            if n >= 3:                                             # angry brows
                bx = abs(u)
                if 0.1 < bx < 0.68 and abs(v - (-0.66 + (0.68 - bx) * 0.38)) < (0.09 if n >= 4 else 0.12):
                    col = 1
            if n >= 2 and abs(u) < 0.5 and 0.32 < v < 0.38 + (0.22 if n >= 3 else 0.16) * (1 - (u / 0.5) ** 2):
                col = 1                                            # a grin, with teeth
                if n >= 3 and v < 0.42 and int((u + 0.5) * S / 4) % 2 == 0:
                    col = 3
            img[y][x] = col
    return img


en_pairs, en_bases = {}, []
for n in range(1, 6):
    img = puff(n)
    t8 = lambda tx, ty: tile([[img[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)])
    first = None
    for tx in range(n):
        for p in range((n + 1) // 2):
            key = (t8(tx, 2 * p), t8(tx, 2 * p + 1) if 2 * p + 1 < n else BLANK8)
            i = pair(*key)                 # (not shared: a size's sprites must be consecutive)
            first = i if first is None else first
    en_bases.append(first)
emit("en_base", en_bases)
emit("en_rows", [(n + 1) // 2 for n in range(1, 6)])
# size by wall half-height at the puffball's depth (kh, 0..32): about 0.45 of a wall tall
emit("en_size", [1 if k < 6 else 2 if k < 11 else 3 if k < 15 else 4 if k < 20 else 5 for k in range(33)])

# walking: sway side to side, dip at each step (down only: the bottom edge stays covered)
emit("sway_x", [round(5 * math.sin(i * math.pi / 16)) for i in range(32)])
emit("sway_y", [round(3 * abs(math.sin(i * math.pi / 16))) for i in range(32)])
assert len(spr) <= 256, len(spr)

# CHR ROM, in 2 KB banks (128 tiles; the MMC3 numbers them in 1 KB units, so bank k is 2k).
# The background always reads pattern table 0: tiles 0-127 from register R0, 128-255 from R1.
def a0(area, bottom):
    d = {0: BLACK, **group(A_ST, 9, 1, "dith", bottom)}
    if not bottom:
        d.update({MM_BASE + i: tl for i, tl in enumerate(mm_tiles[area])})
    return bank(d)


def a1(bottom):
    d = {0: BLACK, **group(A_ST, 9, 1, "solid", bottom)}
    if not bottom:
        d.update(font_A1)
    return bank(d)


banks = [
    a0(1, False),                                          # 0  A0: rows 0-3 low, area 1 (+ HUD)
    a1(False),                                             # 1  A1: rows 0-2, the font
    bank({0: BLACK, **group(B0_ST, 10, 1, "solid", False)}),  # 2  B0: rows 4-5
    bank(group(B1_ST, 8, 0, "dith", False)),               # 3  B1: rows 6-7
    bank({0: BLACK, **group(B0_ST, 10, 1, "solid", True)}),   # 4  B'0: rows 10-11
    bank(group(B1_ST, 8, 0, "dith", True)),                # 5  B'1: rows 8-9
    a0(1, True),                                           # 6  A'0: row 12, and black below
    a1(True),                                              # 7  A'1: rows 13-15
    a0(2, False),                                          # 8  A0 for area 2
]
SPR_BANK = len(banks)                                      # 9, 10: sprites (pattern table 1)
spr_tbl = spr + [bytes(16)] * (256 - len(spr))
banks += [spr_tbl[:128], spr_tbl[128:]]
for name, k in (("BK_A0", 0), ("BK_A1", 1), ("BK_B0", 2), ("BK_B1", 3), ("BK_B0D", 4),
                ("BK_B1D", 5), ("BK_A0D", 6), ("BK_A1D", 7), ("BK_A0_2", 8), ("BK_SPR", SPR_BANK)):
    const(name, 2 * k)                                     # in 1 KB units
chr_rom = b"".join(b"".join(bk) for bk in banks)
chr_rom = chr_rom.ljust(32768, b"\0")
assert len(chr_rom) == 32768
open(os.path.join(out, "chr.bin"), "wb").write(chr_rom)

# ------------------------------------------------------------------------- nametable
nt = [0] * 960
for i, t in enumerate(mm1):
    nt[(2 + i // 6) * 32 + 2 + i % 6] = t


def text(row, col, s):
    for i, ch in enumerate(s):
        nt[row * 32 + col + i] = glyph[ch]


text(3, 10, "RAYCASTER")
text(5, 10, "FPS")
const("FPS_ADDR", "$2000 + 5*32 + 14")
const("MSG_ADDR", "$2000 + 7*32 + 10")
for r in range(8, 16):
    for c in range(32):
        nt[r * 32 + c] = 1
for r in range(16, 24):
    for c in range(32):
        nt[r * 32 + c] = 1
# Palette per 2-row band: 0 ceiling, 1 ceiling haze (dithered on the two rows above the
# horizon), 2 floor haze (dithered on the two rows below), 3 floor.
# Palette 0: horizon rows and the HUD (colour 1 black); 1: ceiling; 2: solid haze; 3: floor.
# The backdrop (colour 0 of every palette) is the haze, so each band's dithered edge row mixes
# two neighbouring colours: ceiling/haze, haze/black at the horizon, haze/floor.
band = [0] * 15
band[4] = band[5] = 1
band[6] = 2
band[7] = band[8] = 0
band[9] = 2
band[10] = band[11] = 3
attr = []
for ar in range(8):
    top = band[2 * ar] if 2 * ar < 15 else 0
    bot = band[2 * ar + 1] if 2 * ar + 1 < 15 else 0
    attr += [top | top << 2 | bot << 4 | bot << 6] * 8
emit("nt_data", nt + attr)

open(os.path.join(out, "tables.inc"), "w").write("\n".join(lines) + "\n")
print(f"CHR: {len(banks)} banks of 2 KB; minimaps {len(mt1)}/{len(mt2)} tiles; font at {glyph['A']}; {len(spr)} sprite tiles")
