#!/usr/bin/env python3
"""Generate all graphics and lookup tables for the driving game.

  python3 tools/gfx.py OUTDIR    -> OUTDIR/chr.bin, OUTDIR/nametables.bin, OUTDIR/gfx.inc

Screen layout (scanlines):
    0-95   sky and mountains (nametable rows 0-11), one 512 px panorama across both nametables
   96-175  road (rows 12-21). The road picture is 512 px wide, centered at x = 256.
  176-239  dashboard (rows 22-29), nametable 0 only

The road is drawn twice with the same tile numbers: pattern table 0 holds the "light" version
(white rumble strips, lane markings, light grass) and pattern table 1 the "dark" version
(grey rumble, no markings, dark grass). The raster loop picks a table per scanline, which
makes the stripes. Sky, mountains and dashboard tiles are identical in both tables.
Sprites use pattern table 1, tiles $C0-$FF, which background tiles never use.
"""
import math
import os
import sys

ROAD_LINES = 80
HORIZON = 96
Z_SCALE = 4096          # z(i) = Z_SCALE / (i + 1): distance of road line i
ROAD_HALF = 100         # road half-width at the bottom line, in pixels
SPRITE_BASE = 0xC0

# ---------------------------------------------------------------- tiles


class TileSet:
    """Background tiles: (light, dark) pixel pairs deduplicated into shared tile numbers."""

    def __init__(self):
        self.index = {}
        self.pairs = []

    def add(self, light, dark=None):
        key = (tuple(light), tuple(dark if dark is not None else light))
        if key not in self.index:
            self.index[key] = len(self.pairs)
            self.pairs.append(key)
        return self.index[key]


def encode(pixels):
    """64 color indices (row-major) -> 16 bytes of NES 2bpp tile data."""
    out = bytearray(16)
    for r in range(8):
        for c in range(8):
            v = pixels[r * 8 + c]
            out[r] |= (v & 1) << (7 - c)
            out[8 + r] |= (v >> 1) << (7 - c)
    return out


def tiles_from_image(img, w, h):
    """Cut a w x h image (list of rows) into 8x8 tiles, row-major."""
    return [[img[ty * 8 + r][tx * 8 + c] for r in range(8) for c in range(8)]
            for ty in range(h // 8) for tx in range(w // 8)]


# ---------------------------------------------------------------- road

def road_pixel(x, i, light):
    s = (i + 1) / ROAD_LINES
    hw = 3 + (ROAD_HALF - 3) * s
    rumble = 1 + 11 * s
    lane_w = 0.4 + 2.2 * s
    d = abs(x + 0.5 - 256)
    if d < hw:
        if light and abs(d - hw / 3) < lane_w:
            return 2                      # lane marking: white
        return 1                          # asphalt: grey
    if d < hw + rumble:
        return 2 if light else 1          # rumble strip: white / grey
    return 0 if light else 3              # grass: light (backdrop) / dark


# ---------------------------------------------------------------- mountains

def mountain_profile(seed, lo, hi, period=64):
    """Heights (multiples of 8 px) at each tile boundary, changing by at most 8 per tile."""
    import random
    rng = random.Random(seed)
    h = [lo]
    for k in range(1, period + 1):
        left = period - k                 # boundaries left before we must be back at lo
        step = rng.choice((-8, 0, 8, 8))
        nxt = max(lo, min(hi, h[-1] + step))
        if nxt - lo > 8 * left:           # too high to get back down in time
            nxt = max(lo, h[-1] - 8)
        h.append(nxt)
    assert h[-1] == lo                    # boundary 64 == boundary 0: the panorama wraps
    return h


def sky_pixel(x, y, far, near):
    k, f = divmod(x, 8)
    up = 95 - y                           # pixels above the horizon line
    hn = near[k] + (near[k + 1] - near[k]) * f // 8
    if up < hn:
        return 2                          # near hills
    hf = far[k] + (far[k + 1] - far[k]) * f // 8
    if up < hf:
        return 3                          # far mountains
    return 1                              # sky


# ---------------------------------------------------------------- font (5x7 in 8x8, white on black)

FONT = {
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
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "D": ["11100", "10010", "10001", "10001", "10001", "10010", "11100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "/": ["00001", "00010", "00010", "00100", "01000", "01000", "10000"],
    " ": ["00000"] * 7,
}


def glyph(ch):
    px = [1] * 64                         # black background
    for r, row in enumerate(FONT[ch]):
        for c, bit in enumerate(row):
            if bit == "1":
                px[(r + 1) * 8 + c + 1] = 3
    return px


# ---------------------------------------------------------------- sprites

def car_image(w, h):
    """Rear view of a car, w x h pixels. 1 body, 2 black (window, tyres), 3 lights."""
    img = [[0] * w for _ in range(h)]
    body_top = max(1, h // 3)
    inset = max(1, w // 6)
    for y in range(h):
        for x in range(w):
            if y < body_top:              # roof and rear window
                if inset <= x < w - inset:
                    edge = x in (inset, w - inset - 1) or y == 0
                    img[y][x] = 1 if edge else 2
            elif y >= h - max(1, h // 6):  # tyres and bumper
                img[y][x] = 2 if (x < inset + 1 or x >= w - inset - 1) else (1 if y < h - 1 else 0)
            else:
                img[y][x] = 1
    ly = body_top + max(1, (h - body_top) // 3)
    lw = max(1, w // 6)
    for x in list(range(0, lw)) + list(range(w - lw, w)):
        img[ly][x] = 3
        if h >= 16:
            img[ly + 1][x] = 3
    return img


def wheel_image(angle):
    """48 x 24 steering wheel seen from the driver's seat, rotated by angle (radians)."""
    w, h, cx, cy, a, b = 48, 24, 23.5, 15.0, 23.0, 13.0
    img = [[0] * w for _ in range(h)]
    ca, sa = math.cos(angle), math.sin(angle)
    for y in range(h):
        for x in range(w):
            nx, ny = (x + 0.5 - cx) / a, (y + 0.5 - cy) / b
            r = math.hypot(nx, ny)
            ux, uy = nx * ca + ny * sa, -nx * sa + ny * ca
            if 0.80 <= r < 0.98:
                img[y][x] = 3 if r < 0.92 else 1          # rim, dark outer edge
            elif 0.74 <= r < 0.80:
                img[y][x] = 1
            elif r < 0.74:
                if r < 0.22:
                    img[y][x] = 1                       # hub
                elif abs(uy) < 0.11 or (uy > 0 and abs(ux) < 0.12):
                    img[y][x] = 2                       # spokes
    return img


def metasprite(img, w, h, anchor_x, anchor_y, first_tile, chr_tiles):
    """Cut img into sprite tiles (skipping empty ones). Returns [(dy, tile, attr, dx)]."""
    parts = []
    for ty in range(h // 8):
        for tx in range(w // 8):
            px = [img[ty * 8 + r][tx * 8 + c] for r in range(8) for c in range(8)]
            if any(px):
                chr_tiles.append(px)
                parts.append((ty * 8 - anchor_y, first_tile + len(chr_tiles) - 1, 0, tx * 8 - anchor_x))
    return parts


# ---------------------------------------------------------------- build

def main(outdir):
    ts = TileSet()
    blank = ts.add([0] * 64)
    assert blank == 0
    nt = [[[0] * 32 for _ in range(30)] for _ in range(2)]      # [table][row][col]

    # Sky and mountains, 512 px wide across both nametables.
    far = mountain_profile(7, 16, 56)
    near = mountain_profile(11, 8, 24)
    sky = [[sky_pixel(x, y, far, near) for x in range(512)] for y in range(96)]
    for row in range(12):
        for col in range(64):
            px = [sky[row * 8 + r][col * 8 + c] for r in range(8) for c in range(8)]
            nt[col // 32][row][col % 32] = ts.add(px)

    # Road, light and dark versions sharing tile numbers.
    for row in range(10):
        for col in range(64):
            light = [road_pixel(col * 8 + c, row * 8 + r, True) for r in range(8) for c in range(8)]
            dark = [road_pixel(col * 8 + c, row * 8 + r, False) for r in range(8) for c in range(8)]
            nt[col // 32][12 + row][col % 32] = ts.add(light, dark)

    # Dashboard (palette 2: 1 black, 2 grey, 3 white). Nametable 0 only.
    body = ts.add([2] * 64)
    black = ts.add([1] * 64)
    top_edge = ts.add([1] * 16 + [2] * 48)
    font = {ch: ts.add(glyph(ch)) for ch in "0123456789SPEDKMHA/ "}
    digit0 = font["0"]
    assert all(font[str(n)] == digit0 + n for n in range(10)), "digits must be consecutive"
    dash = nt[0]
    for row in range(22, 30):
        for col in range(32):
            dash[row][col] = top_edge if row == 22 else body
    for row in range(24, 28):
        for col in list(range(2, 12)) + list(range(20, 30)):
            dash[row][col] = black

    def text(row, col, s):
        for k, ch in enumerate(s):
            dash[row][col + k] = font[ch]
    text(24, 3, "SPEED")
    text(26, 3, "000 KM/H")
    text(24, 21, "PASSED")
    text(26, 24, "00")
    nt[1][22:30] = [r[:] for r in dash[22:30]]

    n_bg = len(ts.pairs)
    if n_bg > SPRITE_BASE:
        sys.exit(f"{n_bg} background tiles: more than the {SPRITE_BASE} available")

    # Sprites (pattern table 1 only).
    spr = []
    spr0 = [0] * 56 + [1] * 8             # only the bottom row is opaque: sprite-0 hit marker
    spr.append(spr0)
    cars = []
    for w, h in ((8, 8), (16, 8), (24, 16), (32, 16)):
        img = car_image(w, h) if w > 8 else [
            [0] * 8, [0] * 8, [0] * 8,
            [0, 0, 1, 1, 1, 1, 0, 0], [0, 1, 2, 2, 2, 2, 1, 0], [3, 1, 1, 1, 1, 1, 1, 3],
            [1, 1, 1, 1, 1, 1, 1, 1], [2, 2, 0, 0, 0, 0, 2, 2]]
        cars.append(metasprite(img, w, h, w // 2, h, SPRITE_BASE, spr))
    wheel_c = metasprite(wheel_image(0), 48, 24, 24, 0, SPRITE_BASE, spr)
    wheel_r = metasprite(wheel_image(0.45), 48, 24, 24, 0, SPRITE_BASE, spr)
    wheel_l = [(dy, t, 0x40, -dx - 8) for dy, t, _, dx in wheel_r]   # mirror of right
    if len(spr) > 256 - SPRITE_BASE:
        sys.exit(f"{len(spr)} sprite tiles: more than {256 - SPRITE_BASE}")

    # CHR: table 0 = light/shared, table 1 = dark/shared + sprites.
    chr_ = bytearray(8192)
    for t, (light, dark) in enumerate(ts.pairs):
        chr_[t * 16:t * 16 + 16] = encode(light)
        chr_[4096 + t * 16:4096 + t * 16 + 16] = encode(dark)
    for k, px in enumerate(spr):
        t = SPRITE_BASE + k
        chr_[4096 + t * 16:4096 + t * 16 + 16] = encode(px)
    open(os.path.join(outdir, "chr.bin"), "wb").write(chr_)

    # Nametables + attributes. Palettes: rows 0-11 -> 1, rows 12-21 -> 0, rows 22-29 -> 2.
    def attr_row(top_pal, bottom_pal):
        return [(top_pal * 5) | ((bottom_pal * 5) << 4)] * 8
    attrs = attr_row(1, 1) * 3 + attr_row(0, 0) * 2 + attr_row(0, 2) + attr_row(2, 2) * 2
    ntbin = bytearray()
    for t in range(2):
        for row in nt[t]:
            ntbin += bytes(row)
        ntbin += bytes(attrs)
    open(os.path.join(outdir, "nametables.bin"), "wb").write(ntbin)

    # Lookup tables.
    z = [round(Z_SCALE / (i + 1)) for i in range(ROAD_LINES)]
    zline = []
    for zz in range(256):
        i = round(Z_SCALE / (zz * 16)) - 1 if zz else 999
        zline.append(i if 0 <= i < ROAD_LINES else 0xFF)
    scale = [round((i + 1) * 128 / ROAD_LINES) for i in range(ROAD_LINES)]
    car_size = []
    for i in range(ROAD_LINES):
        w = 40 * (i + 1) / ROAD_LINES      # a car is 40 px wide at the bottom line
        car_size.append(0xFF if w < 4 else 0 if w < 12 else 1 if w < 20 else 2 if w < 28 else 3)

    def table(name, data):
        lines = [f"{name}:"]
        for k in range(0, len(data), 16):
            lines.append("    .byte " + ",".join(f"${v & 0xFF:02X}" for v in data[k:k + 16]))
        return "\n".join(lines)

    def meta(name, parts):
        rows = [f"{name}:", f"    .byte {len(parts)}"]
        rows += [f"    .byte {dy & 0xFF}, ${t:02X}, ${a:02X}, {dx & 0xFF}" for dy, t, a, dx in parts]
        return "\n".join(rows)

    inc = [
        "; Generated by tools/gfx.py. Do not edit.",
        f"ROAD_LINES   = {ROAD_LINES}",
        f"HORIZON      = {HORIZON}",
        f"ROAD_HALF    = {ROAD_HALF}",
        f"DIGIT0       = ${digit0:02X}",
        f"SPR0_TILE    = ${SPRITE_BASE:02X}",
        "DASH_SPEED_ADDR  = $2000 + 26 * 32 + 3",
        "DASH_PASSED_ADDR = $2000 + 26 * 32 + 24",
        f"; {n_bg} background tiles, {len(spr)} sprite tiles",
        '.pushseg\n.segment "RODATA"',
        "; low byte of each road line's distance; stripes come from (z + position)",
        table("road_z_lo", z),
        "; perspective scale of each road line, 128 = bottom line",
        table("road_scale", scale),
        "; road line for a distance: index with z / 16; $FF = not on screen",
        table("zline", zline),
        "; curve shape: road line i is shifted by curve * T / 256 px, T = k(k+1)/2, k = lines from the bottom",
        table("curve_t_lo", [((79 - i) * (80 - i) // 2) & 0xFF for i in range(ROAD_LINES)]),
        table("curve_t_hi", [((79 - i) * (80 - i) // 2) >> 8 for i in range(ROAD_LINES)]),
        "; raster loop: the scanline each road line's writes set up (Y for $2005), and its",
        "; coarse-Y bits for the second $2006 write",
        table("line_y", [HORIZON + i for i in range(ROAD_LINES)]),
        table("line_ylo", [(((HORIZON + i) & 0xF8) << 2) & 0xFF for i in range(ROAD_LINES)]),
        "; car metasprite (0-3) for each road line; $FF = too far to draw",
        table("car_size", car_size),
        "; metasprites: count, then (dy, tile, attr, dx) per sprite",
        "car_meta_lo: .lobytes car_meta0, car_meta1, car_meta2, car_meta3",
        "car_meta_hi: .hibytes car_meta0, car_meta1, car_meta2, car_meta3",
    ]
    for k, parts in enumerate(cars):
        inc.append(meta(f"car_meta{k}", parts))
    inc += [meta("wheel_center", wheel_c), meta("wheel_right", wheel_r), meta("wheel_left", wheel_l)]
    inc.append(".popseg")
    open(os.path.join(outdir, "gfx.inc"), "w").write("\n".join(inc) + "\n")
    print(f"gfx: {n_bg} background tiles, {len(spr)} sprite tiles")


if __name__ == "__main__":
    main(sys.argv[1])
