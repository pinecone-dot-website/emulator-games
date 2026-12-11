#!/usr/bin/env python3
"""Generates the racer's tables and CHR ROM.

  python3 tools/gfx.py OUTDIR      -> OUTDIR/tables.inc, OUTDIR/chr.bin

Angles are 1024 to a circle (256 per quadrant). Distances are 8.8 fixed point in map cells.
Wall heights are in 2-pixel units, half above and half below the horizon (0..32 = 0..64 px).
"""
import math
import os
import sys

out = sys.argv[1]
os.makedirs(out, exist_ok=True)

FOV = 60.0                     # degrees across the 64 rays
WALL = 44                      # half-height (2 px units) of a wall one cell away
RAYS = 64
FOCAL = 128 / math.tan(math.radians(FOV / 2))

lines = ['.segment "RODATA"']


def emit(name, data, per=16):
    lines.append(f"{name}:")
    for i in range(0, len(data), per):
        lines.append("    .byte " + ",".join(f"${b & 0xFF:02X}" for b in data[i:i + per]))


def const(name, v):
    lines.append(f"{name} = {v}")


# ---------------------------------------------------------------------------- the track
# The track's centre line, a closed loop of cell corners, in driving order (clockwise on the
# minimap). Legs run along an axis or at 45 degrees: the opponents steer one axis at a time.
# Every cell whose centre is within CARVE of the line is road, the rest is barrier: two cells
# wide on the straights. Corners are cut at 45 degrees over two cells, which takes the inside
# corner's barrier block away. The first point is the start line.
TRACK = [(2, 9), (2, 4), (4, 2), (5, 2), (7, 4), (7, 9), (8, 10), (9, 10), (10, 9), (10, 4),
         (12, 2), (14, 4), (14, 12), (12, 14), (4, 14), (2, 12)]
CARVE = 0.85
SEGS = [(TRACK[i], TRACK[(i + 1) % len(TRACK)]) for i in range(len(TRACK))]
for (ax, ay), (bx, by) in SEGS:
    assert ax == bx or ay == by or abs(ax - bx) == abs(ay - by), "legs must be straight or 45"


def seg_near(px, py):
    """-> (distance, arc length along the loop) of the nearest point on the centre line."""
    best, s0 = None, 0.0
    for (ax, ay), (bx, by) in SEGS:
        dx, dy = bx - ax, by - ay
        ln = math.hypot(dx, dy)
        t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (ln * ln)))
        d = math.hypot(px - ax - t * dx, py - ay - t * dy)
        if best is None or d < best[0] - 1e-9:
            best = (d, s0 + t * ln)
        s0 += ln
    return best


LOOP = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in SEGS)
NSEC = round(LOOP)                         # sectors: about a cell of track each
grid = [[1] * 16 for _ in range(16)]
sector = [0xFF] * 256                      # $FF: a barrier (no sector)
for y in range(1, 15):
    for x in range(1, 15):
        d, s = seg_near(x + 0.5, y + 0.5)
        if d <= CARVE:
            grid[y][x] = 0
            sector[y * 16 + x] = min(NSEC - 1, int(s * NSEC / LOOP))
# Diagonal cells: a barrier cell on a convex step of the staircase (road on two sides that
# meet, and on the cell between them; barrier on the other two) is cut corner to corner, its
# solid half away from the road. Kinds: 0 solid NW (u + v < 1), 1 solid SE, 2 solid NE
# (u > v), 3 solid SW. Corners and the 45-degree legs become straight slanted walls.
DIAG = {}
for y in range(1, 15):
    for x in range(1, 15):
        if not grid[y][x]:
            continue
        rd = lambda dx, dy: grid[y + dy][x + dx] == 0
        for (ex, ey), kind in (((-1, -1), 1), ((1, -1), 3), ((-1, 1), 2), ((1, 1), 0)):
            # (ex, ey): the open corner's direction; road both ways and diagonally there,
            # barrier the other two ways
            if rd(ex, 0) and rd(0, ey) and rd(ex, ey) and not rd(-ex, 0) and not rd(0, -ey):
                DIAG[(x, y)] = kind
# Barrier cells are 1 or 2 by the parity of x + y: the renderer alternates red and white
# blocks with it (and swaps them on y faces, so a block's two faces differ at its corner).
# Diagonal cells are 3 + 2 kind + parity.
def cellval(x, y):
    p = (x + y) & 1
    if (x, y) in DIAG:                      # (x parity: neighbours along a slant alternate)
        return 3 + 2 * DIAG[(x, y)] + (x & 1)
    return (1 + p) if grid[y][x] else 0


def diag_solid(kind, u, v):
    return (u + v < 1, u + v > 1, u > v, u < v)[kind]


print("\n".join("".join("//\\\\"[DIAG[(x, y)]] if (x, y) in DIAG else "#" if c else "." for x, c in enumerate(r))
                for y, r in enumerate(grid)))
emit("track", [cellval(x, y) for y in range(16) for x in range(16)])
emit("sector_tbl", sector)
const("NSEC", NSEC)
const("NSEC_Q", NSEC // 4)                 # a jump of more than this isn't driving: ignored


# Opponents follow the corners, each in its own lane (an offset added to both x and y, which
# is across the road on every straight leg). Start grid: everyone behind the line, the player
# at the back. Positions in 8.8 cells.
LANES = [0.5, -0.5, 0.25]
GRID = [(2.5, 9.9), (1.5, 10.7), (2.25, 11.5)]
PLAYER_START = (1.5, 12.3)
SPEEDS = [21, 20, 19]                       # 1/256 cell per tick, before moods, corners and the
                                            #   rubber band (src/main.s); the player's top: 27
emit("wp_x", [x for x, y in TRACK])        # whole cells (for the test bot)
emit("wp_y", [y for x, y in TRACK])
const("NWP", len(TRACK))
# each opponent's targets, its lane added: index op_base[i] + corner
tg = [((x + o) * 256, (y + o) * 256) for o in LANES for x, y in TRACK]
for nm, vals in (("tg_xl", [round(x) & 255 for x, y in tg]), ("tg_xh", [round(x) >> 8 for x, y in tg]),
                 ("tg_yl", [round(y) & 255 for x, y in tg]), ("tg_yh", [round(y) >> 8 for x, y in tg])):
    emit(nm, vals)
emit("op_base", [i * len(TRACK) for i in range(len(LANES))])
lines.append("op_xl:\n    .byte " + ",".join(f"${round(x * 256) & 255:02X}" for x, y in GRID))
lines.append("op_xh:\n    .byte " + ",".join(f"${round(x * 256) >> 8:02X}" for x, y in GRID))
lines.append("op_yl:\n    .byte " + ",".join(f"${round(y * 256) & 255:02X}" for x, y in GRID))
lines.append("op_yh:\n    .byte " + ",".join(f"${round(y * 256) >> 8:02X}" for x, y in GRID))
emit("op_speed", SPEEDS)
MAX_SPEED = 27
const("MAX_SPEED", MAX_SPEED)
# engine (pulse 2): about 55 Hz idling to 165 Hz flat out
eng = [round(1789773 / (16 * (55 + 110 * v / MAX_SPEED))) - 1 for v in range(MAX_SPEED + 2)]
emit("eng_lo", [e & 255 for e in eng])
emit("eng_hi", [(e >> 8) | 8 for e in eng])
const("NUM_OP", len(GRID))
# Oil slicks: where (8.8 cells), on the road. Drive onto one and you spin out.
OIL = [(13.7, 7.5), (8.0, 13.6)]
for x, y in OIL:
    assert grid[int(y)][int(x)] == 0, "an oil slick off the road"
for nm, vals in (("oil_xl", [round(x * 256) & 255 for x, y in OIL]), ("oil_xh", [round(x * 256) >> 8 for x, y in OIL]),
                 ("oil_yl", [round(y * 256) & 255 for x, y in OIL]), ("oil_yh", [round(y * 256) >> 8 for x, y in OIL])):
    emit(nm, vals)
const("NOIL", len(OIL))
for (x, y) in GRID + [PLAYER_START]:
    assert sector[int(y) * 16 + int(x)] > NSEC // 2, "the start grid must be behind the line"
const("START_X", round(PLAYER_START[0] * 256)); const("START_Y", round(PLAYER_START[1] * 256))
const("START_A", 768)                       # facing north (angles grow toward +y)
# direction of travel from the signs of a step: index (sx+1)*3 + (sy+1) -> heading (256 units)
emit("dir_tbl", [160, 128, 96, 192, 0, 64, 224, 0, 32])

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


# Perpendicular distance -> wall half-height * 2 (the low bit is left for the side).
def h2(p):
    return 64 if p <= 0 else 2 * min(32, round(WALL / p))


emit("ht_a", [h2(i / 64) for i in range(256)])     # p < 4:   index p*64
emit("ht_b", [h2(i / 16) for i in range(256)])     # p < 16:  index p*16
emit("ht_c", [h2(i) for i in range(256)])          # p >= 16: index p

# Per heading (angle >> 2, 256 to a circle): |cos|, |sin|
# |sin| and |cos| inside a quadrant, 0..255 (where a ray enters a diagonal cell)
emit("sin8", [min(255, round(math.sin(q * math.pi / 512) * 256)) for q in range(256)])
emit("cos8", [min(255, round(math.cos(q * math.pi / 512) * 256)) for q in range(256)])
# Distance across a diagonal cell per unit of u + v (or u - v) left: 1 / (|cos| + |sin|) and
# 1 / ||cos| - |sin|| at quadrant angle q (the same in every quadrant), 8.8, capped
def dinv(r):
    return CAP if r < 1e-6 else min(CAP, round(256 / r))


dsum = [dinv(math.cos(q * math.pi / 512) + math.sin(q * math.pi / 512)) for q in range(256)]
ddif = [dinv(abs(math.cos(q * math.pi / 512) - math.sin(q * math.pi / 512))) for q in range(256)]
emit("dsum_lo", [v & 255 for v in dsum])
emit("dsum_hi", [v >> 8 for v in dsum])
emit("ddif_lo", [v & 255 for v in ddif])
emit("ddif_hi", [v >> 8 for v in ddif])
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
# wall half-height h (2 px units) and its colour (the barrier's red or white block), and that
# state alone decides how its column looks, top to bottom:
#   near (h >= MID_H): white or red, solid
#   mid  (FOG_H <= h < MID_H): white blocks become a white/red checker, red stays red
#   far  (h < FOG_H): fog, a checkerboard of red and the sky (or road)
# Only near walls reach rows 0-3, only near and mid walls rows 4-5, so each group needs few states:
#   rows 0-3 (A, tiles 129+9a+b, row 3 1+9a+b)  E, then n = 1..4 units x white/red  (9 states)
#   rows 4-5 (B, tiles 1+10a+b)   E, red n=1..4, checker n=1..4, white full  (10 states)
#   rows 6-7 (B, tiles 128+8a+b)  fog n=0..4, red, checker, white (all full) (8 states)
# For each ray code (h*2 + colour) and row, ls = base + mult*state and rs = state: the tile is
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


# The walls are short: below the horizon they reach as far as ever (h units), above it only
# TOPK of that, so their tops are view rows 6-7 at most and rows 0-5 are all sky. The rows
# above aren't mirrors of the rows below any more: the bottom half keeps the tables above
# (entries 0-7, for view rows 15 down to 8), and view rows 6 and 7 get their own states and
# tiles (entries 8, 9): banks W1 (row 6, tiles 128+) and W0 (row 7, tiles 1+).
TOPK = 0.25


def top_states(h, side):
    """-> (row 6 state, row 7 state): walls rising from the bottom of each row."""
    e = int(h * TOPK + 0.5)                       # 2-px units above the horizon
    fog, look = h < FOG_H, ("L" if side == 0 else "S") if h >= MID_H else ("C" if side == 0 else "S")
    out = []
    for n in (max(0, min(4, e - 4)), min(4, e)):
        out.append(("E",) if n == 0 else ("F", n) if fog else ("W", n, look))
    return out


W6_ST, W7_ST = [("E",)], [("E",)]
for code in range(66):
    s6, s7 = top_states(code >> 1, code & 1)
    for st, lst in ((s6, W6_ST), (s7, W7_ST)):
        if st not in lst:
            lst.append(st)
W6_BASE, W7_BASE = 128, 1
assert W6_BASE + len(W6_ST) ** 2 <= 256 and W7_BASE + len(W7_ST) ** 2 <= 128, (len(W6_ST), len(W7_ST))

ROW_BASE = [(129, 9)] * 3 + [(1, 9)] + [(1, 10)] * 2 + [(128, 8)] * 2
NROWS = 10
ls, rs = [], []
for code in range(66):
    h, side = code >> 1, code & 1
    for r in range(8):
        s = ray_state(h, side, r)
        base, mult = ROW_BASE[r]
        ls.append(base + mult * s)
        rs.append(s)
    s6, s7 = top_states(h, side)
    ls += [W6_BASE + len(W6_ST) * W6_ST.index(s6), W7_BASE + len(W7_ST) * W7_ST.index(s7)]
    rs += [W6_ST.index(s6), W7_ST.index(s7)]
emit("ls_tbl", ls)
emit("rs_tbl", rs)
lines.append("ls_lo:\n    .lobytes " + ",".join(f"ls_tbl+{c * NROWS}" for c in range(66)))
lines.append("ls_hi:\n    .hibytes " + ",".join(f"ls_tbl+{c * NROWS}" for c in range(66)))
lines.append("rs_lo:\n    .lobytes " + ",".join(f"rs_tbl+{c * NROWS}" for c in range(66)))
lines.append("rs_hi:\n    .hibytes " + ",".join(f"rs_tbl+{c * NROWS}" for c in range(66)))

emit("mul3", [3 * i for i in range(16)])
const("RAYS", RAYS)
const("FOCAL", round(FOCAL))


# --------------------------------------------------------------------------- CHR ROM
def tile(px):                       # px[y][x] in 0..3 -> 16 bytes
    p0 = [sum(((px[y][x] & 1) << (7 - x)) for x in range(8)) for y in range(8)]
    p1 = [sum(((px[y][x] >> 1) << (7 - x)) for x in range(8)) for y in range(8)]
    return bytes(p0 + p1)


BLACK = tile([[1] * 8 for _ in range(8)])   # colour 1: black in the HUD, sky or road in the view

# Half-column states: ("E",) empty, ("W", n, look) n units of wall, look L white, S red,
# C checker; ("F", n) fog. Everything that isn't wall is colour 1: the palette of the row
# makes it sky above the horizon and road below.
A_ST = [("E",)] + [("W", n, lk) for n in range(1, 5) for lk in "LS"]
B0_ST = [("E",)] + [("W", n, "S") for n in range(1, 5)] + [("W", n, "C") for n in range(1, 5)] + [("W", 4, "L")]
B1_ST = [("F", n) for n in range(5)] + [("W", 4, "S"), ("W", 4, "C"), ("W", 4, "L")]


def wall_tile(sl, sr, bottom):
    px = []
    for y in range(8):
        row = []
        for x in range(8):
            st = sl if x < 4 else sr
            on = (x + y) % 2 == 0
            n = st[1] if len(st) > 1 else 0
            wall = y < 2 * n if bottom else y >= 8 - 2 * n
            if not wall:
                row.append(1)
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


def group(states, mult, base, bottom):
    return {base + mult * a + b: wall_tile(states[a], states[b], bottom)
            for a in range(len(states)) for b in range(len(states))}


def minimap():
    """3 px per cell, 48x48 px = 6x6 tiles: barriers (the infield) in colour 3, road black."""
    mm = [[1] * 48 for _ in range(48)]
    for cy in range(16):
        for cx in range(16):
            if grid[cy][cx]:
                for y in range(3):
                    for x in range(3):
                        if (cx, cy) in DIAG and not diag_solid(DIAG[(cx, cy)], (x + 0.5) / 3, (y + 0.5) / 3):
                            continue
                        mm[cy * 3 + y][cx * 3 + x] = 3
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
    "W": ["10001", "10001", "10001", "10101", "10101", "10101", "01010"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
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
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "?": ["01110", "10001", "00001", "00010", "00100", "00000", "00100"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    ".": ["00000", "00000", "00000", "00000", "00000", "00100", "00100"],
    "J": ["00111", "00010", "00010", "00010", "00010", "10010", "01100"],
}
glyph = {" ": 0}
font_A1 = {}
FONT_LOCAL = 82                    # in A's upper half (after the 81 wall tiles): 210+
for i, (ch, rows) in enumerate(FONT.items()):
    px = [[1] * 8 for _ in range(8)]
    for y, r in enumerate(rows):
        for x, b in enumerate(r):
            px[y][x + 1] = 2 if b == "1" else 1
    font_A1[FONT_LOCAL + i] = tile(px)
    glyph[ch] = 128 + FONT_LOCAL + i
assert FONT_LOCAL + len(FONT) <= 128
const("DIGIT0", glyph["0"])
mm_tiles, mm_idx = minimap()
MM_BASE = 82                       # in bank A0, after the 81 wall tiles
assert MM_BASE + len(mm_tiles) <= 128

MSG_LEN = 14
MESSAGES = {
    "msg_blank": "",
    "msg_ready": "GET READY",
    "msg_3": "3",
    "msg_2": "2",
    "msg_1": "1",
    "msg_go": "GO!",
    "msg_lap2": "LAP 2",
    "msg_final": "FINAL LAP",
    "msg_wrong": "WRONG WAY!",
    "msg_fin1": "FINISH 1ST!",
    "msg_fin2": "FINISH 2ND",
    "msg_fin3": "FINISH 3RD",
    "msg_fin4": "FINISH 4TH",
    "msg_again": "START: AGAIN",
    "msg_spin": "SPIN OUT!",
}
for name, s in MESSAGES.items():
    emit(name, [glyph[c] for c in s.center(MSG_LEN)])
const("MSG_LEN", MSG_LEN)
lines.append("msg_fin_lo:\n    .lobytes msg_fin1, msg_fin2, msg_fin3, msg_fin4")
lines.append("msg_fin_hi:\n    .hibytes msg_fin1, msg_fin2, msg_fin3, msg_fin4")

# ---- sprites: minimap dots, the opponents' karts (three views, five sizes) and the steering
# wheel. Pattern table 1 ($1000), their own CHR banks. Sprites are 8x16 in the view: an OAM
# tile number 2k+1 draws tiles 2k (top) and 2k+1 (bottom) from $1000 (bit 0 picks the table,
# and every sprite fetch has to stay at $1000 for the MMC3's line counter).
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
const("T_PLAYER", pair(BLANK8, dot(2, 3)))      # white (sprite palette 0)
const("T_OPDOT", pair(BLANK8, dot(2, 2)))       # an opponent's body colour (its palette)
# the select screen's cursor: a corner bracket (8x16, flipped for the other corners)
# Leaderboard faces: 8x8, one per driver, in roster order. 1 black, 2 the driver's colour,
# 3 white: drawn in whichever sprite palette that driver has in the race.
ICONS = [
    ["..2222..", ".222222.", "22222222", ".333333.", ".313313.", ".111111.", "..3113..", "...33..."],  # Dusty
    ["..2222..", ".222222.", ".333333.", ".113311.", ".113311.", ".331133.", "..1313..", "..3333.."],  # Jeff
    ["2......2", "22....22", "22222222", ".312213.", ".222222.", "..2332..", "..3113..", "...33..."],  # Kip
    ["..2222..", ".223222.", ".111111.", "23333332", "23133132", "23333332", "2.3113.2", "..3333.."],  # Bonnie
]
icon_t = [pair(BLANK8, tile([[int(ch) if ch != "." else 0 for ch in row] for row in ic])) for ic in ICONS]
emit("icon_tile", icon_t)
const("T_CORNER", pair(tile([[1 if (y < 2 and x < 6) or (x < 2 and y < 6) else 0 for x in range(8)] for y in range(8)])))


# The karts, cartoony: fat tyres, a big round helmet. Drawn per pixel from shapes in a design
# box 1 wide and 0.65 tall (x right, y down, the ground at y = 0.65), supersampled 4x4, then
# outlined in black from 24 px wide up. 1 black, 2 body, 3 white (sprite palettes 1-3).
KART_H = 0.65


def rr(x, y, x0, y0, x1, y1, r):
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def circ(x, y, cx, cy, r):
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def kart_rear(x, y, big):
    c = 0
    if rr(x, y, 0.14, 0.38, 0.86, 0.57, 0.04):            # the back of the body
        c = 2
    if big and (circ(x, y, 0.39, 0.5, 0.045) or circ(x, y, 0.61, 0.5, 0.045)):
        c = 3                                              # exhausts
    if rr(x, y, 0.31, 0.24, 0.69, 0.42, 0.06):            # driver's back
        c = 2
    if circ(x, y, 0.5, 0.16, 0.16):                       # helmet, a white stripe down it
        c = 3 if big and abs(x - 0.5) < 0.035 else 2
        if big and y > 0.2 and not circ(x, y, 0.5, 0.16, 0.125):
            c = 1                                          # its rim, over the shoulders
    if rr(x, y, 0.0, 0.34, 0.24, 0.65, 0.05) or rr(x, y, 0.76, 0.34, 1.0, 0.65, 0.05):
        c = 1                                              # fat rear tyres
    return c


def kart_front(x, y, big):
    c = 0
    if rr(x, y, 0.15, 0.4, 0.85, 0.58, 0.05):             # the nose
        c = 2
        if big and circ(x, y, 0.5, 0.49, 0.065):           # a number plate
            c = 3
    if rr(x, y, 0.31, 0.25, 0.69, 0.42, 0.06):
        c = 2
    if circ(x, y, 0.5, 0.16, 0.16):
        c = 2
        if big and y > 0.22 and not circ(x, y, 0.5, 0.16, 0.125):
            c = 1
        if abs(y - 0.165) < 0.055 and abs(x - 0.5) < 0.12:
            c = 3                                          # visor (a face, really)
            if big and abs(y - 0.165) < 0.03 and (abs(x - 0.45) < 0.02 or abs(x - 0.55) < 0.02):
                c = 1                                      # eyes
    if rr(x, y, 0.0, 0.38, 0.2, 0.65, 0.05) or rr(x, y, 0.8, 0.38, 1.0, 0.65, 0.05):
        c = 1
    return c


def kart_side(x, y, big):                                  # facing right
    c = 0
    if rr(x, y, 0.04, 0.36, 0.97, 0.53, 0.05):            # chassis
        c = 2
    if rr(x, y, 0.27, 0.2, 0.5, 0.42, 0.06):              # driver
        c = 2
    if big and abs(y - 0.31) < 0.025 and 0.45 < x < 0.62:  # arm
        c = 2
    if big and abs(x - 0.63) < 0.025 and 0.24 < y < 0.38:  # steering wheel
        c = 1
    if circ(x, y, 0.4, 0.15, 0.15):                       # helmet, visor to the front
        c = 2
        if big and x > 0.44 and abs(y - 0.14) < 0.04:
            c = 3
    for cx, cy, r in ((0.19, 0.5, 0.15), (0.83, 0.53, 0.12)):
        if circ(x, y, cx, cy, r):
            c = 3 if big and circ(x, y, cx, cy, r * 0.35) else 1
    return c


def kart_rear34(x, y, big):                                # going away, to the right
    c = 0
    if rr(x, y, 0.5, 0.37, 0.68, 0.6, 0.04):              # the far rear tyre, behind
        c = 1
    if rr(x, y, 0.1, 0.38, 0.95, 0.55, 0.05):             # the back and left side
        c = 2
    if big and circ(x, y, 0.3, 0.49, 0.04):               # an exhaust
        c = 3
    if rr(x, y, 0.3, 0.22, 0.62, 0.42, 0.06):             # driver
        c = 2
    if circ(x, y, 0.45, 0.15, 0.15):                      # helmet, the stripe off to the left
        c = 3 if big and abs(x - 0.4) < 0.03 else 2
        if big and y > 0.2 and not circ(x, y, 0.45, 0.15, 0.115):
            c = 1
    if circ(x, y, 0.84, 0.52, 0.11):                      # the near front tyre, side on
        c = 3 if big and circ(x, y, 0.84, 0.52, 0.04) else 1
    if rr(x, y, 0.0, 0.34, 0.22, 0.65, 0.05):             # the near rear tyre, fat
        c = 1
    return c


def kart_front34(x, y, big):                               # coming toward us, to the right
    c = 0
    if rr(x, y, 0.42, 0.38, 0.56, 0.6, 0.04):             # the far front tyre, behind
        c = 1
    if rr(x, y, 0.05, 0.38, 0.9, 0.57, 0.05):             # side and nose
        c = 2
    if big and circ(x, y, 0.7, 0.48, 0.06):               # number plate
        c = 3
    if rr(x, y, 0.36, 0.23, 0.64, 0.42, 0.06):            # driver
        c = 2
    if circ(x, y, 0.52, 0.15, 0.15):                      # helmet, visor and face to the right
        c = 2
        if big and y > 0.21 and not circ(x, y, 0.52, 0.15, 0.115):
            c = 1
        if abs(y - 0.16) < 0.05 and 0.47 < x < 0.64:
            c = 3
            if big and abs(y - 0.16) < 0.025 and (abs(x - 0.52) < 0.018 or abs(x - 0.59) < 0.018):
                c = 1
    if circ(x, y, 0.15, 0.51, 0.13):                      # the near rear tyre, side on
        c = 3 if big and circ(x, y, 0.15, 0.51, 0.045) else 1
    if rr(x, y, 0.78, 0.36, 1.0, 0.65, 0.05):             # the near front tyre
        c = 1
    return c


KART_W = [1, 2, 3, 4, 5]                    # sizes, in 8-px columns
# views by the angle between the kart's travel and ours, in eighths: 0 rear, 1 rear 3/4,
# 2 side, 3 front 3/4, 4 front; 5-7 are 3-1 flipped
VIEWS = [kart_rear, kart_rear34, kart_side, kart_front34, kart_front]


def kart_img(view, n):
    W = 8 * n
    H = round(KART_H * W)
    rows = (H + 15) // 16
    big = n >= 3
    img = [[0] * W for _ in range(rows * 16)]
    off = rows * 16 - H
    for py in range(H):
        for px in range(W):
            votes = [0, 0, 0, 0]
            for sy in range(4):
                for sx in range(4):
                    votes[view((px + (sx + 0.5) / 4) / W, (py + (sy + 0.5) / 4) / W, big)] += 1
            c = max(range(1, 4), key=lambda k: votes[k])
            img[off + py][px] = c if votes[c] >= 5 else 0
    if n >= 3:                              # outline: every pixel next to the outside
        o = [row[:] for row in img]
        for y in range(len(img)):
            for x in range(W):
                if img[y][x] and any(not (0 <= x + dx < W and 0 <= y + dy < len(img)) or not img[y + dy][x + dx]
                                     for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    o[y][x] = 1
        img = o
    return img, rows


# Each (view, size) is a list of tile numbers, column by column, a pair of rows per sprite: 0 for
# a blank one (not drawn). Identical sprites are shared, so the five views fit. Tiles 192-255
# (sprite register R5) are the wheel's below line 151 (see WHEEL_TOP), so anything a kart can
# draw down there, its biggest size's pieces, goes in tiles 0-191: numbered first.
# Oil slicks: flat on the road, so one 8x16 row whatever the size, the slick at its bottom
# with the road's line for its depth through its middle. Black with a white glint (sprite
# palette 0's colours 1 and 3). About 0.6 of a cell across: sizes 8 to 48 px. They can be drawn
# below line 151 at any size, so all their tiles go in 0-191, first.
OIL_W = [1, 2, 3, 4, 5, 6]


def oil_img(n):
    W = 8 * n
    H = max(2, round(W * 0.3))
    img = [[0] * W for _ in range(16)]
    for py in range(H):
        for px in range(W):
            u, v = (px + 0.5) / W * 2 - 1, (py + 0.5) / H * 2 - 1
            a = math.atan2(v, u)
            r = math.hypot(u, v)
            edge = 0.86 + 0.1 * math.sin(3 * a + 1) + 0.05 * math.sin(7 * a)
            if r > edge:
                continue
            c = 1                                           # black (sprite palette 0)
            if n >= 3 and -0.55 < u < -0.1 and -0.55 < v < -0.15 and abs(v + 0.35 - (u + 0.3) * 0.4) < 0.14:
                c = 3                                       # a white glint
            img[16 - H + py][px] = c
    return img, H


oil_lists, oil_dy, oil_pairs = [], [], {}
for n in OIL_W:
    img, H = oil_img(n)
    lst = []
    for tx in range(n):
        key = (tile([[img[y][tx * 8 + x] for x in range(8)] for y in range(8)]),
               tile([[img[8 + y][tx * 8 + x] for x in range(8)] for y in range(8)]))
        if key == (BLANK8, BLANK8):
            lst.append(0)
            continue
        if key not in oil_pairs:
            oil_pairs[key] = pair(*key)
        lst.append(oil_pairs[key])
    oil_lists.append(lst)
    oil_dy.append((H + 1) // 2 - 16)                  # top: the road's line + H/2 - 16
for i, lst in enumerate(oil_lists):
    emit(f"oil_l{i}", lst)
lines.append("oil_lo:\n    .lobytes " + ",".join(f"oil_l{i}" for i in range(len(oil_lists))))
lines.append("oil_hi:\n    .hibytes " + ",".join(f"oil_l{i}" for i in range(len(oil_lists))))
emit("oil_dy", oil_dy)
# size by wall half-height at its depth: 0.6 of a cell is about 3 kh px
emit("oil_size", [min(len(OIL_W), max(1, int(3.03 * k / 8 + 0.5))) for k in range(33)])
assert all(t < 192 for t in oil_pairs.values())

kart_rows, previews, kart_lists, kart_pairs, low_keys = [], [], [], {}, set()
for v, view in enumerate(VIEWS):
    for n in KART_W:
        img, rows = kart_img(view, n)
        previews.append(img)
        t8 = lambda tx, ty: tile([[img[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)])
        lst = []
        for tx in range(n):
            for p in range(rows):
                key = (t8(tx, 2 * p), t8(tx, 2 * p + 1))
                if key == (BLANK8, BLANK8):
                    lst.append(0)
                    continue
                kart_pairs[key] = None
                if n == KART_W[-1]:
                    low_keys.add(key)
                lst.append(key)
        kart_lists.append(lst)
        if v == 0:
            kart_rows.append(rows)
for key in sorted(kart_pairs, key=lambda k: k not in low_keys):
    kart_pairs[key] = pair(*key)
kart_lists = [[0 if k == 0 else kart_pairs[k] for k in lst] for lst in kart_lists]
assert all(kart_pairs[k] < 192 for k in low_keys), "a big kart's piece is in the wheel's tiles"
for i, lst in enumerate(kart_lists):
    emit(f"kart_l{i}", lst)
lines.append("kart_lo:\n    .lobytes " + ",".join(f"kart_l{i}" for i in range(len(kart_lists))))
lines.append("kart_hi:\n    .hibytes " + ",".join(f"kart_l{i}" for i in range(len(kart_lists))))
const("NSIZES", len(KART_W))
emit("kart_rows", kart_rows)
# size by wall half-height at the kart's depth (kh, 0..32): a kart is about 0.45 of a cell wide
KSIZE = [1 if k < 5 else 2 if k < 9 else 3 if k < 12 else 4 if k < 16 else 5 for k in range(33)]
emit("kart_size", KSIZE)
WHEEL_TOP = 152                              # the first line the wheel's tiles replace R5 on
# a kart's last line is 119 + 2 kh: below the biggest size, all of it is above the switch
assert all(119 + 2 * k < WHEEL_TOP for k in range(33) if KSIZE[k] < KART_W[-1])

# The steering wheel, at the bottom of the view: three poses (straight, turning left, right),
# drawn in screen space and clipped to the view (rendering is off from line 184), then cut
# into 8x16 sprites. 1 white (gloves, the top mark), 2 grey (rim), 3 black (outline): sprite
# palette 0.
VIEW_TOP, VIEW_BOT = 56, 183


def wheel_pose(turn):
    W, H = 256, 240
    cx, cy, rx, ry, th = 128, 192, 27, 22, 6
    img = [[0] * W for _ in range(H)]
    for y in range(160, H):
        for x in range(90, 170):
            e_out = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2
            e_in = ((x + 0.5 - cx) / (rx - th)) ** 2 + ((y + 0.5 - cy) / (ry - th)) ** 2
            if e_out <= 1 and e_in > 1:
                ang = math.atan2(x + 0.5 - cx, -(y + 0.5 - cy) * rx / ry) - turn
                img[y][x] = 1 if abs(ang) < 0.12 else 2
    for side in (-1, 1):                    # gloves on the rim, at 10 and 2 o'clock
        a = side * 0.85 + turn
        hx, hy = cx + (rx - th / 2) * math.sin(a), cy - (ry - th / 2) * math.cos(a)
        for y in range(int(hy) - 8, int(hy) + 9):
            for x in range(int(hx) - 8, int(hx) + 9):
                if ((x + 0.5 - hx) / 5.5) ** 2 + ((y + 0.5 - hy) / 5) ** 2 <= 1:
                    img[y][x] = 1
    o = [row[:] for row in img]
    for y in range(1, H - 1):
        for x in range(1, W - 1):
            if img[y][x] and any(not img[y + dy][x + dx] for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                o[y][x] = 3
            elif img[y][x] == 1 and any(img[y + dy][x + dx] == 2 for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                o[y][x] = 3                 # a line between glove and rim
    # drawn as 1 white, 2 rim, 3 black; sprite palette 0 is laid out like the karts' (1 black,
    # 2 the driver's colour, 3 white), so: gloves white, the rim in your driver's colour
    img = [[(0, 3, 2, 1)[c] for c in row] for row in o]
    ys = [y for y in range(VIEW_TOP, VIEW_BOT + 1) if any(img[y])]
    res = []
    for by in range(ys[0], VIEW_BOT + 1, 16):
        rows = [img[y] if y <= VIEW_BOT else [0] * W for y in range(by, by + 16)]
        xs = [x for r in rows for x in range(W) if r[x]]
        if not xs:
            continue
        for tx in range(min(xs), max(xs) + 1, 8):
            px = [[r[tx + i] for i in range(8)] for r in rows]
            if any(any(r) for r in px):
                key = (tile(px[:8]), tile(px[8:]))
                if key not in wheel_tiles:
                    wspr.extend(key)
                    wheel_tiles[key] = 192 + len(wspr) - 2 | 1
                res.append((by - 1, wheel_tiles[key], tx))     # OAM y is the line before
    return res, img


wheel_tiles, wspr = {}, []
wposes = [wheel_pose(t) for t in (0.0, -0.3, 0.3)]
lines.append("wheel_lo:\n    .lobytes " + ",".join(f"wheel_p{i}" for i in range(3)))
lines.append("wheel_hi:\n    .hibytes " + ",".join(f"wheel_p{i}" for i in range(3)))
for i, (ps, _) in enumerate(wposes):
    emit(f"wheel_p{i}", [len(ps)] + [b for sp in ps for b in sp])
WHEEL_MAX = max(len(ps) for ps, _ in wposes)
const("WHEEL_MAX", WHEEL_MAX)
assert len(spr) <= 256, len(spr)
assert len(wspr) <= 64, len(wspr)
# the wheel is drawn below the switch, all of it
assert all(y + 1 >= WHEEL_TOP for ps, _ in wposes for y, t, x in ps), "the wheel starts above the switch"

if os.environ.get("PREVIEW"):              # a sheet of the sprite art, for looking at
    from PIL import Image
    pal = [(0, 0, 0, 0), (0, 0, 0, 255), (60, 90, 230, 255), (255, 255, 255, 255)]
    wpal = [(0, 0, 0, 0), (0, 0, 0, 255), (240, 80, 170, 255), (255, 255, 255, 255)]
    sheet = Image.new("RGBA", (260, 222), (117, 117, 117, 255))
    for i, img in enumerate(previews):
        ox, oy = 4 + (i % 5) * 50, 4 + (i // 5) * 36
        for y, r in enumerate(img):
            for x, c in enumerate(r):
                if c:
                    sheet.putpixel((ox + x, oy + y), pal[c])
    for i, (_, img) in enumerate(wposes):
        for y in range(164, 184):
            for x in range(95, 162):
                if img[y][x]:
                    sheet.putpixel((x - 95 + i * 80 + 4, y - 164 + 186), wpal[img[y][x]])
    sheet.resize((1040, 888), Image.NEAREST).save(os.environ["PREVIEW"])


# CHR ROM, in 2 KB banks (128 tiles; the MMC3 numbers them in 1 KB units, so bank k is 2k).
# The background always reads pattern table 0: tiles 0-127 from register R0, 128-255 from R1.
def a0(bottom):
    d = {0: BLACK, **group(A_ST, 9, 1, bottom)}
    if not bottom:
        d.update({MM_BASE + i: tl for i, tl in enumerate(mm_tiles)})
    return bank(d)


def a1(bottom):
    d = {0: BLACK, **group(A_ST, 9, 1, bottom)}
    if not bottom:
        d.update(font_A1)
    return bank(d)


# The sky: view rows 0-4 hold clouds, drawn on a strip 512 px wide (both nametables: the sky
# scrolls sideways as you turn) and cut into tiles, 0 where it's only sky. 1 sky, 2 white,
# 3 shade (background palette 3). Their tiles go in the top banks' free slots, around the
# minimap (A0 82+) and the font (A1 210+).
CLOUDS = [(48, 15, 70, 22), (176, 27, 46, 14), (300, 13, 84, 24), (432, 25, 56, 16)]
SKY_W, SKY_H = 512, 40


def cloud_px():
    img = [[1] * SKY_W for _ in range(SKY_H)]
    for cx, cy, w, h in CLOUDS:
        blobs = [(cx, cy, w * 0.5, h * 0.42)]                  # a body and bumps on top
        for i, (dx, dy, r) in enumerate(((-0.28, -0.2, 0.3), (0.02, -0.38, 0.36), (0.3, -0.18, 0.28))):
            blobs.append((cx + dx * w, cy + dy * h, r * h * 1.2, r * h * 1.2))
        flat = cy + h * 0.32                                    # a flat bottom
        for y in range(SKY_H):
            for x in range(cx - w, cx + w):
                fx, fy = x + 0.5, y + 0.5
                if fy > flat:
                    continue
                if any(((fx - bx) / rx) ** 2 + ((fy - by) / ry) ** 2 <= 1 for bx, by, rx, ry in blobs):
                    shade = fy > cy + h * 0.08 or fx > cx + w * 0.38
                    img[y][x % SKY_W] = 3 if shade else 2
    return img


sky = cloud_px()
sky_slots = list(range(1, 82)) + list(range(129, 210))
sky_tiles, sky_nt = {}, []
for ty in range(5):
    for tx in range(64):
        t = tile([[sky[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)])
        if t == BLACK:
            sky_nt.append(0)
            continue
        if t not in sky_tiles:
            sky_tiles[t] = sky_slots[len(sky_tiles)]
        sky_nt.append(sky_tiles[t])
assert len(sky_tiles) <= len(sky_slots), len(sky_tiles)


def top_bank(lo):
    """The top banks: R0 (lo) the HUD's black, the minimap and sky; R1 the font and sky."""
    d = {n & 127: t for t, n in sky_tiles.items() if (n < 128) == lo}
    if lo:
        d[0] = BLACK
        d.update({MM_BASE + i: tl for i, tl in enumerate(mm_tiles)})
    else:
        d.update(font_A1)
    return bank(d)


banks = [
    top_bank(True),                                        # 0  T0 (BK_A0): HUD, minimap, sky
    top_bank(False),                                       # 1  T1 (BK_A1): the font, sky
    bank(group(W7_ST, len(W7_ST), W7_BASE, False)),       # 2  W0 (BK_B0): view row 7's walls
    bank({i - 128: t for i, t in group(W6_ST, len(W6_ST), W6_BASE, False).items()}),  # 3  W1: row 6
    bank({0: BLACK, **group(B0_ST, 10, 1, True)}),         # 4  B'0: rows 10-11
    bank(group(B1_ST, 8, 0, True)),                        # 5  B'1: rows 8-9
    a0(True),                                              # 6  A'0: row 12, and black below
    a1(True),                                              # 7  A'1: rows 13-15
]
SPR_BANK = len(banks)                                      # 8, 9: sprites (pattern table 1)
spr_tbl = spr + [bytes(16)] * (256 - len(spr))
banks += [spr_tbl[:128], spr_tbl[128:]]
banks += [wspr + [bytes(16)] * (128 - len(wspr))]         # 10: the wheel (its first 1 KB)

# ------------------------------------------------------------------ title and driver select
# Two screens before the race, with banks of their own (no splits there): M0 (R0) the driver
# portraits, M1 (R1) the font (at the same numbers as in the race) and the big title letters.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portraits                                           # noqa: E402

m0 = {0: bytes(16)}                                        # 0: colour 0, black in any palette
m0_idx = {}


def m0_tile(t):
    if t not in m0_idx:
        m0_idx[t] = len(m0_idx) + 1
        m0[m0_idx[t]] = t
    return m0_idx[t]


def portrait_tiles(img, remap=(0, 1, 2)):
    """48x48 -> 36 tile numbers in M0, row by row (an all-black tile is 0: the backdrop).
    remap: which palette colour each of black, white, kart colour becomes."""
    out = []
    for ty in range(6):
        for tx in range(6):
            px = [[remap[img[ty * 8 + y][tx * 8 + x]] for x in range(8)] for y in range(8)]
            out.append(0 if not any(any(r) for r in px) else m0_tile(tile(px)))
    return out


DRIVERS = [  # portrait, short name, long name, tagline, kart colour (0: not ready yet)
    (portraits.cowboy(), "DUSTY", "DUSTY RHINESTONE", "THE RHINESTONE COWBOY", 0x25),
    (portraits.jeff(), "JEFF", "JEFF", "JUST A REGULAR SKELETON", 0x2A),
    (portraits.kip(), "KIP", "KIP", "TINY. FAST. ANGRY.", 0x27),
    (portraits.bonnie(), "BONNIE", "BONNIE BRUISER", "NO BRAKES. NO PROBLEM.", 0x12),
]
# Four cards and four background palettes, one of them the text's: 1 Dusty, 3 Jeff, 2 Bonnie,
# and Kip shares 0 with the text (its colours 2, 3: white, orange; the text is 2)
CARD_PAL = [1, 3, 0, 2]
CARD_REMAP = [(0, 1, 2), (0, 1, 2), (0, 2, 3), (0, 1, 2)]
drv_tiles = [portrait_tiles(d[0], CARD_REMAP[i]) for i, d in enumerate(DRIVERS)]
assert len(m0) <= 128, len(m0)

# the title, 2x the font: white with a pink drop shadow (background palette 3)
TITLE = "KART RACER"
tw = len(TITLE) * 12
strip = [[0] * 128 for _ in range(16)]
x0 = (128 - tw) // 2 + 1
for i, ch in enumerate(TITLE):
    for gy, row in enumerate(FONT.get(ch, ["00000"] * 7)):
        for gx, b in enumerate(row):
            if b == "1":
                for dy in range(2):
                    for dx in range(2):
                        X, Y = x0 + i * 12 + gx * 2 + dx, 1 + gy * 2 + dy
                        strip[Y][X] = 1
                        if strip[Y + 1][X + 1] == 0:
                            strip[Y + 1][X + 1] = 2
m1 = dict(font_A1)
title_nt, t_idx = [], {}
for ty in range(2):
    for tx in range(16):
        px = [[strip[ty * 8 + y][tx * 8 + x] for x in range(8)] for y in range(8)]
        if not any(any(r) for r in px):
            title_nt.append(0)
            continue
        t = tile(px)
        if t not in t_idx:
            t_idx[t] = len(t_idx) + 1
            m1[t_idx[t]] = t
        title_nt.append(128 + t_idx[t])
assert len(t_idx) < FONT_LOCAL
banks += [bank(m0), bank(m1)]                              # 11 M0, 12 M1


def screen(texts, blocks):
    """A menu nametable: texts [(row, col, string)], blocks [(row, col, w, tiles)], and
    attributes from palette areas below"""
    t = [0] * 960
    for row, col, st in texts:
        for i, ch in enumerate(st):
            t[row * 32 + col + i] = glyph[ch]
    for row, col, w, tl in blocks:
        for i, n in enumerate(tl):
            t[(row + i // w) * 32 + col + i % w] = n
    return t


def attrs(areas):
    """areas [(row0, row1, col0, col1, palette)] in tiles (2x2-tile aligned) -> 64 bytes"""
    pal = [[0] * 16 for _ in range(15)]
    for r0, r1, c0, c1, p in areas:
        for r in range(r0 // 2, (r1 + 1) // 2):
            for c in range(c0 // 2, (c1 + 1) // 2):
                pal[r][c] = p
    out = []
    for ar in range(8):
        for ac in range(8):
            v = 0
            for q, (dr, dc) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
                r, c = ar * 2 + dr, ac * 2 + dc
                v |= (pal[r][c] if r < 15 else 0) << (2 * q)
            out.append(v)
    return out


# Title: the big name, a line, PRESS START (palette 1, which blinks), a kart (sprites)
t_screen = screen([(10, 9, "TITLE TO COME"), (22, 10, "PRESS START")],
                  [(6, 8, 16, title_nt)])
emit("title_nt", t_screen + attrs([(6, 7, 8, 23, 3), (22, 23, 8, 23, 1)]))
# its kart: the front view at the biggest size, in blue, in the middle
front = kart_lists[4 * len(KART_W) + len(KART_W) - 1]
rows5 = kart_rows[-1]
toam = []
for i, t in enumerate(front):
    if t:
        tx, p = divmod(i, rows5)
        toam += [118 + 16 * p - 1, t, 1, 108 + 8 * tx]
emit("title_oam", toam)
const("TITLE_SPRS", len(toam) // 4)

# Select: the four cards (portraits) in a row, short names under them, the highlighted
# one's name and tagline (rows 18, 20: written by NMI), how to pick
CARD_COLS = [1, 9, 17, 25]
CARD_ROW = 8
s_screen = screen([(3, 7, "CHOOSE YOUR DRIVER")] +
                  [(CARD_ROW + 7, c + (6 - len(d[1])) // 2, d[1]) for c, d in zip(CARD_COLS, DRIVERS)] +
                  [(24, 6, "LEFT RIGHT: PICK"), (25, 6, "A OR START: RACE")],
                  [(CARD_ROW, c, 6, tl) for c, tl in zip(CARD_COLS, drv_tiles)])
emit("select_nt", s_screen + attrs([(CARD_ROW, CARD_ROW + 5, c, c + 5, CARD_PAL[i])
                                    for i, c in enumerate(CARD_COLS)]))
emit("drv_ready", [1 if d[4] else 0 for d in DRIVERS])
emit("card_x", [c * 8 for c in CARD_COLS])
const("CARD_Y", CARD_ROW * 8)
const("NUM_DRIVERS", len(DRIVERS))
MT_LEN = 24
for i, d in enumerate(DRIVERS):
    emit(f"drv_text{i}", [glyph[c] for c in d[2].center(MT_LEN) + d[3].center(MT_LEN)])
lines.append("drv_text_lo:\n    .lobytes " + ",".join(f"drv_text{i}" for i in range(len(DRIVERS))))
lines.append("drv_text_hi:\n    .hibytes " + ",".join(f"drv_text{i}" for i in range(len(DRIVERS))))
emit("locked_text", [glyph[c] for c in "NOT IN THE GARAGE YET!".center(MT_LEN)])
emit("drv_colour", [d[4] for d in DRIVERS])
const("MT_LEN", MT_LEN)
const("MT_ADDR1", "$2000 + 18*32 + 4")
const("MT_ADDR2", "$2000 + 20*32 + 4")
for name, k in (("BK_A0", 0), ("BK_A1", 1), ("BK_B0", 2), ("BK_B1", 3), ("BK_B0D", 4),
                ("BK_B1D", 5), ("BK_A0D", 6), ("BK_A1D", 7), ("BK_SPR", SPR_BANK),
                ("BK_WHEEL", SPR_BANK + 2), ("BK_M0", 11), ("BK_M1", 12)):
    const(name, 2 * k)                                     # in 1 KB units
chr_rom = b"".join(b"".join(bk) for bk in banks)
chr_rom = chr_rom.ljust(32768, b"\0")
assert len(chr_rom) == 32768
open(os.path.join(out, "chr.bin"), "wb").write(chr_rom)

# ------------------------------------------------------------------------- nametable
nt = [0] * 960
for i, t in enumerate(mm_idx):
    nt[(2 + i // 6) * 32 + 2 + i % 6] = 0 if t is None else MM_BASE + t


def text(row, col, s):
    for i, ch in enumerate(s):
        nt[row * 32 + col + i] = glyph[ch]


LAPS = 3
text(2, 10, f"LAP 1/{LAPS}")
text(3, 10, "POS 4/4")
for i in range(4):                                        # the leaderboard's places (faces: sprites)
    text(2 + i, 25, str(i + 1))
const("LAPS", LAPS)
const("LAP_ADDR", "$2000 + 2*32 + 14")
const("POS_ADDR", "$2000 + 3*32 + 14")
const("LB_X", 27 * 8)                                     # the leaderboard faces' x, and row 2's y
const("LB_Y", 2 * 8 - 8 - 1)                               #   (the HUD scrolls 8 down; OAM y - 1)
const("MSG_ADDR", "$2000 + 7*32 + 10")
for r in range(14, 24):
    for c in range(32):
        nt[r * 32 + c] = 1
for r in range(5):                                         # the clouds (the left half of the strip)
    for c in range(32):
        nt[(8 + r) * 32 + c] = sky_nt[r * 64 + c]
emit("sky1", [sky_nt[r * 64 + 32 + c] for r in range(5) for c in range(32)])   # the right half
# Palettes per 2-row band: 0 the HUD, 3 the sky and clouds (view rows 0-5), 1 the walls' tops
# (rows 6-7: sky, white, red), 2 road (the bottom half).
band = [0] * 15
for i in range(4, 7):
    band[i] = 3
band[7] = 1
for i in range(8, 12):
    band[i] = 2
attr = []
for ar in range(8):
    top = band[2 * ar] if 2 * ar < 15 else 0
    bot = band[2 * ar + 1] if 2 * ar + 1 < 15 else 0
    attr += [top | top << 2 | bot << 4 | bot << 6] * 8
emit("nt_data", nt + attr)
emit("attr1", attr[16:32])                                 # nametable 1's, for the sky rows
const("NROWS", NROWS)

open(os.path.join(out, "tables.inc"), "w").write("\n".join(lines) + "\n")
print(f"top walls: {len(W6_ST)} and {len(W7_ST)} states; {len(sky_tiles)} cloud tiles")
print(f"CHR: {len(banks)} banks of 2 KB; minimap {len(mm_tiles)} tiles; font at {glyph['A']}; "
      f"{len(spr)} sprite tiles (+ {len(wspr)} for the wheel); {NSEC} sectors; wheel {WHEEL_MAX} sprites")
