"""Genesis-native race and menu art: palettes, raster gradients, walls, scenery and HUD.

Colour layout while racing (CRAM, four lines of 16):
  line 0  HUD, sprites' shared colours, sky backdrop (index 0, raster) and HUD panel
          (index 2, raster). Fixed colours are listed in LINE0.
  line 1  Dusty + Jeff kart sprites, merged (see merge_driver_palettes).
  line 2  Kip + Bonnie kart sprites, merged.
  line 3  The course: floor (index 1, raster), two wall materials in four shades,
          posts, wall caps and three scenery colours. One palette per track.

The H-interrupt fires every second line and rewrites one CRAM entry, so the sky, the
floor and both HUD panels are gradients of up to 112 colours with no tile cost. The
floor table also carries a per-line depth, so speed stripes move at the display rate.
"""
import math
import random
from PIL import Image, ImageDraw


def c(r, g, b):
    """Genesis CRAM word from 0-7 channel levels."""
    r, g, b = (max(0, min(7, round(v))) for v in (r, g, b))
    return (b << 9) | (g << 5) | (r << 1)


def rgb(word):
    return ((word >> 1) & 7, (word >> 5) & 7, (word >> 9) & 7)


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


# Line 0, shared by menus and races. 0 and 2 are rewritten by the raster table.
SKY, BLACK, PANEL, GREY_DK, INK, GREY, GREY_LT, SILVER = 0, 1, 2, 3, 4, 5, 6, 7
YELLOW, ORANGE, GREEN, PINK, BLUE, RED, WHITE = 8, 9, 10, 11, 12, 13, 15
LINE0 = [c(0, 0, 0), c(0, 0, 0), c(1, 1, 2), c(2, 2, 2), c(1, 1, 1), c(3, 3, 3), c(5, 5, 5),
         c(6, 6, 6), c(7, 7, 0), c(7, 3, 0), c(3, 7, 3), c(7, 2, 5), c(2, 4, 7), c(7, 1, 1),
         c(0, 0, 0), c(7, 7, 7)]
LINE0[14] = c(7, 5, 1)          # amber, the gauge's middle segments
AMBER = 14
DOTS = (PINK, GREEN, ORANGE, BLUE)   # minimap dot per driver; the player is YELLOW

# Line 3 roles.
FLOOR, MAT_A, MAT_B, POST_Y, DARK, CAP, SCN = 1, 2, 6, 10, 11, 12, 13

# Raster layout: event k fires at the end of line 2k+1 and colours lines 2k+2 and 2k+3.
EVENTS = 112
HUD_END, SKY_END, FLOOR_END = 40, 96, 192
HORIZON = 96


def event_line(k):
    return (2 * k + 2) % 224


def cram_cmd(line, index):
    a = line * 32 + index * 2
    return 0xC0000000 | ((a & 0x3FFF) << 16) | (a >> 14)


def dither_ramp(points, count, phase=0):
    """Colour at each of count events, through (t, (r,g,b)) stops, line-dithered."""
    out = []
    for i in range(count):
        t = i / max(1, count - 1)
        for (t0, c0), (t1, c1) in zip(points, points[1:]):
            if t0 <= t <= t1:
                col = lerp(c0, c1, (t - t0) / max(1e-9, t1 - t0))
                break
        thresh = 0.25 if (i + phase) % 2 else 0.75
        out.append(c(*(math.floor(v) + (v - math.floor(v) > thresh) for v in col)))
    return out


TRACKS = [
    dict(  # Sunday Loop: bright midday, red and white barriers, green hills.
        sky=[(0, (1.2, 3.2, 7)), (0.6, (3.5, 5.2, 7)), (1, (6.2, 7, 7))],
        floor_far=(4.6, 4.8, 5.2), floor_near=(3.4, 3.4, 3.6), stripe=0.55,
        mat_a=(6.6, 1, 1), mat_b=(6.2, 6.2, 6.6), post=(7, 6, 0), dark=(1, 1, 1), cap=(7, 7, 7),
        scenery=[(3.2, 4.4, 6.4), (1.8, 4.6, 1.6), (0.6, 2.6, 0.8)], scene='hills'),
    dict(  # Moonlight Mile: navy to violet, maroon and grey walls, a lit skyline.
        sky=[(0, (0, 0, 0.4)), (0.55, (0.6, 0.4, 2.6)), (1, (3.6, 1.2, 4.4))],
        floor_far=(1.6, 1.2, 2.8), floor_near=(1.6, 1.4, 2.4), stripe=0.5,
        mat_a=(4.4, 0.6, 1.4), mat_b=(4.6, 4.6, 5.4), post=(7, 6, 1), dark=(0, 0, 0.5), cap=(6.5, 6.5, 7),
        scenery=[(1.4, 0.6, 2.8), (0.4, 0.2, 1.2), (7, 6, 2.4)], scene='city'),
    dict(  # Zigzag: desert sunset, terracotta and cream walls, mesas.
        sky=[(0, (2.2, 0.6, 3.6)), (0.45, (6, 2, 3)), (0.8, (7, 4.4, 1.6)), (1, (7, 6.4, 3))],
        floor_far=(5.6, 4, 2.8), floor_near=(4.6, 2.8, 1.6), stripe=0.6,
        mat_a=(6.4, 2.6, 1.4), mat_b=(7, 6.4, 4.8), post=(7, 6, 0), dark=(1.2, 0.4, 0.4), cap=(7, 7, 6.6),
        scenery=[(5, 2.2, 3), (3.4, 1, 1.2), (1.2, 2.4, 0.8)], scene='mesas'),
]
PANEL_TOP = [(0, (2, 2, 3.4)), (0.15, (4.6, 4.6, 6)), (0.3, (2.4, 2.4, 4)), (0.85, (0.8, 0.8, 2)), (1, (0, 0, 0))]
PANEL_DASH = [(0, (6, 6, 7)), (0.1, (3, 3, 4.6)), (0.6, (1.6, 1.6, 3)), (1, (0.4, 0.4, 1.2))]
MENU_SKY = [(0, (0.6, 0, 1.6)), (0.4, (3, 0.4, 3.6)), (0.75, (6, 1.6, 3)), (1, (7, 4.6, 1.4))]


def shades(base, fog):
    """Near, mid, far and fogged versions of a wall colour."""
    return [c(*lerp([v * k for v in base], fog, f))
            for k, f in ((1, 0), (0.78, 0.12), (0.62, 0.3), (0.5, 0.55))]


def line3(track):
    fog = track['sky'][-1][1]
    pal = [0, c(*track['floor_near'])]
    pal += shades(track['mat_a'], fog) + shades(track['mat_b'], fog)
    pal += [c(*track['post']), c(*track['dark']), c(*track['cap'])]
    pal += [c(*s) for s in track['scenery']]
    assert len(pal) == 16
    return pal


def raster(track):
    """Static colours per event, floor stripe pair and floor depth per floor event."""
    order = sorted(range(EVENTS), key=event_line)
    hud = [k for k in order if event_line(k) < HUD_END]
    sky = [k for k in order if HUD_END <= event_line(k) < SKY_END]
    flo = [k for k in order if SKY_END <= event_line(k) < FLOOR_END]
    dash = [k for k in order if event_line(k) >= FLOOR_END]
    cmd, col = [0] * EVENTS, [0] * EVENTS
    for ks, ramp, (line, idx) in ((hud, PANEL_TOP, (0, PANEL)), (dash, PANEL_DASH, (0, PANEL))):
        cols = dither_ramp(ramp, len(ks))
        for k, v in zip(ks, cols):
            cmd[k], col[k] = cram_cmd(line, idx), v
    # Event 111 (line 224 = next frame's line 0) restores the top panel colour.
    sky_cols = dither_ramp(track['sky'] if track else MENU_SKY, len(sky))
    for k, v in zip(sky, sky_cols):
        cmd[k], col[k] = cram_cmd(0, SKY), v
    floor_a, floor_b, depth = [], [], []
    if track:
        for i, k in enumerate(flo):
            y = event_line(k) + 1 - HORIZON          # band centre below the horizon
            z = 22000 / y
            t = min(1, (y - 1) / 60)
            base = lerp(track['floor_far'], track['floor_near'], t)
            # Stripes fade in where a 2-line band spans less than a stripe.
            span = 44000 / (y * y)
            k_str = track['stripe'] * max(0, min(1, (128 - span) / 80))
            hi = lerp(base, [min(7, v + 0.9) for v in base], k_str)
            lo = lerp(base, [max(0, v - 0.5) for v in base], k_str)
            th = 0.25 if i % 2 else 0.75
            q = lambda col: c(*(math.floor(v) + (v - math.floor(v) > th) for v in col))
            floor_a.append(q(hi))
            floor_b.append(q(lo))
            depth.append(round(z))
            cmd[k], col[k] = cram_cmd(3, FLOOR), q(base)
    else:
        # Menus: one continuous backdrop gradient from line 0 to 223.
        allk = sorted(range(EVENTS), key=event_line)
        cols = dither_ramp(MENU_SKY, len(allk))
        for k, v in zip(allk, cols):
            cmd[k], col[k] = cram_cmd(0, SKY), v
    return cmd, col, floor_a, floor_b, depth, flo[0] if flo else 0


def merge_driver_palettes(palettes):
    """Two drivers per palette line. Each driver uses indices 0,1,3,7 (shared: clear,
    black, white, grey) and five of its own (2,a,b,c,f). Returns lines and remaps."""
    own = (2, 10, 11, 12, 15)
    lines, remap = [], {}
    for pair in (('dusty', 'jeff'), ('kip', 'bonnie')):
        first = palettes[pair[0]]
        line = [0, first[1], first[3], first[7]]
        for n in pair:
            p = palettes[n]
            assert (p[1], p[3], p[7]) == (first[1], first[3], first[7])
            m = {0: 0, 1: 1, 3: 2, 7: 3}
            for i in own:
                m[i] = len(line)
                line.append(p[i])
            remap[n] = m
        line += [0x222, 0x666]      # spare entries: Moonlight Mile's twinkling stars
        assert len(line) == 16
        lines.append(line)
    return lines, remap


# ---------------------------------------------------------------- tile art
def walls(tile, lines):
    """Two materials x four shades, 16 tiles each: top edges with a bright cap (cut 0-7),
    the full tile, bottom edges with a dark foot over the floor (cut 1-7)."""
    base = None
    for mat in (MAT_A, MAT_B):
        for shade in range(4):
            col = mat + shade
            for cut in range(8):
                n = tile([[0 if y < cut else CAP if y == cut else DARK if y == cut + 1 else col
                           for x in range(8)] for y in range(8)])
                base = n if base is None else base
            tile([[col] * 8 for _ in range(8)])
            for cut in range(1, 8):
                tile([[DARK if y == cut - 1 else col if y < cut else FLOOR for x in range(8)] for y in range(8)])
    lines.append(f'#define WALL_BASE {base}')

    def stripe(x, y):
        return DARK if x in (0, 7) else POST_Y if (x + y) % 8 < 4 else DARK
    first = None
    for cut in range(8):
        n = tile([[0 if y < cut else stripe(x, y) for x in range(8)] for y in range(8)])
        first = n if first is None else first
    tile([[stripe(x, y) for x in range(8)] for y in range(8)])
    for cut in range(1, 8):
        tile([[stripe(x, y) if y < cut else FLOOR for x in range(8)] for y in range(8)])
    lines.append(f'#define POST_BASE {first}')


def glyph_tiles(glyphs, tile, outline):
    """HUD font: white on the panel with a drop shadow. Outline font: clear background."""
    first = None
    for g in glyphs:
        on = lambda x, y: 0 <= x < 8 and 0 <= y < 8 and g[y][x]
        rows = []
        for y in range(8):
            row = []
            for x in range(8):
                if on(x, y):
                    row.append(WHITE)
                elif outline and any(on(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                    row.append(INK)
                elif not outline and on(x - 1, y - 1):
                    row.append(BLACK)
                else:
                    row.append(0 if outline else PANEL)
            rows.append(row)
        n = tile(rows)
        first = n if first is None else first
    return first


BIG_CHARS = '0123!ADEFGILNOPRSTUWY'


def big_font(glyphs, tile, lines):
    """16x16 sprite letters: the NES glyphs doubled, a yellow-to-red ramp, black outline.
    Column-major 2x2 tiles (top-left, bottom-left, top-right, bottom-right)."""
    ramp = [YELLOW] * 5 + [AMBER] * 4 + [ORANGE] * 3 + [RED] * 4
    first = None
    for ch in BIG_CHARS:
        g = glyphs[ord(ch) - 32]
        px = [[0] * 16 for _ in range(16)]
        on = lambda x, y: 0 <= x < 16 and 0 <= y < 16 and g[(y - 1) // 2][(x - 1) // 2] if 1 <= x < 15 and 1 <= y < 15 else False
        for y in range(16):
            for x in range(16):
                if on(x, y):
                    px[y][x] = WHITE if (y in (1, 2) and on(x, y)) else ramp[y]
                elif any(on(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1)):
                    px[y][x] = BLACK
        for tx in range(2):
            for ty in range(2):
                n = tile([row[tx * 8:tx * 8 + 8] for row in px[ty * 8:ty * 8 + 8]])
                first = n if first is None else first
    lines.append(f'#define BIG_FONT {first}')
    lines.append('static const char big_chars[] = "' + BIG_CHARS + '";')


def shadows(tile, lines):
    """Kart shadows, one tile tall, 1-6 tiles wide."""
    first = None
    for w in range(1, 7):
        px = w * 8
        im = Image.new('L', (px, 8))
        ImageDraw.Draw(im).ellipse((0, 8 - max(3, w + 2), px - 1, 7), INK)
        for x in range(0, px, 8):
            n = tile([[im.getpixel((x + u, v)) for u in range(8)] for v in range(8)])
            first = n if first is None else first
    lines.append(f'#define SHADOW_BASE {first}')


def gauge(tile, lines):
    """Speed bar segments on the dash panel: unlit, green, amber, red."""
    first = None
    for lit in (GREY_DK, GREEN, AMBER, RED):
        n = tile([[BLACK if y in (0, 7) or x in (0, 7) else lit if 1 <= x <= 5 else PANEL
                   for x in range(8)] for y in range(8)])
        first = n if first is None else first
    lines.append(f'#define GAUGE_BASE {first}')
    # Bevel tiles: a highlight above the dash and a frame for the minimap.
    lines.append(f'#define MAP_FRAME {tile([[GREY if y == 0 or x == 0 else BLACK for x in range(8)] for y in range(8)])}')


def sun(tile, lines):
    """32x32 setting sun for Zigzag (column-major), with retro cut lines."""
    im = Image.new('L', (32, 32))
    d = ImageDraw.Draw(im)
    d.ellipse((1, 1, 30, 30), YELLOW)
    d.ellipse((1, 9, 30, 30), AMBER)
    d.ellipse((1, 17, 30, 30), ORANGE)
    for y, h in ((20, 1), (24, 2), (28, 2)):
        d.rectangle((0, y, 31, y + h - 1), 0)
    first = None
    for tx in range(4):
        for ty in range(4):
            n = tile([[im.getpixel((tx * 8 + x, ty * 8 + y)) for x in range(8)] for y in range(8)])
            first = n if first is None else first
    lines.append(f'#define SUN_TILE {first}')


def wheel_art():
    """Dashboard wheel in three poses on the panel colour, 64x24 each."""
    remap = {1: BLUE, 4: RED, 6: GREY_LT, 7: PANEL, 8: GREY_DK, 14: YELLOW, 15: WHITE}
    out = []
    for turn in (0, -1, 1):
        im = Image.new('L', (64, 24), 7)
        d = ImageDraw.Draw(im)
        for r, col in [(29, 1), (28, 6), (26, 8), (23, 1), (22, 7)]:
            d.ellipse((32 - r, 31 - r, 32 + r, 31 + r), col)
        for s in (-1, 1):
            d.line((32, 22, 32 + 24 * s, 15 + turn * s * 7), 4, width=4)
            d.line((32, 21, 32 + 24 * s, 14 + turn * s * 7), 6)
            x = 32 + s * 21 - turn * 4
            y = 14 + s * turn * 6
            d.rounded_rectangle((x - 6, y - 5, x + 5, y + 6), 4, 8)
            d.rounded_rectangle((x - 5, y - 4, x + 4, y + 5), 3, 6)
            d.rounded_rectangle((x - 5, y - 4, x + 3, y + 2), 3, 15)
        d.ellipse((23, 15, 41, 33), 8, 6)
        d.ellipse((26, 18, 38, 30), 4)
        x = 32 + turn * 11
        d.rectangle((x - 2, 3 + turn * turn * 2, x + 2, 7 + turn * turn * 2), 14)
        out.append(im.point(lambda v: remap.get(v, v)))
    return out


# ---------------------------------------------------------------- scenery
W, H = 512, 56          # plane B rows 5-11, screen lines 40-95


def scenery(n, pal3):
    """Index image with (line, index) pairs packed as line*16+index, 0 = clear."""
    t = TRACKS[n]
    im = Image.new('L', (W, H))
    d = ImageDraw.Draw(im)
    rng = random.Random(1990 + n)
    L3 = lambda i: 48 + i
    s0, s1, s2 = L3(SCN), L3(SCN + 1), L3(SCN + 2)

    def ridge(colour, base, amp, waves, seed, jag=0.0):
        r = random.Random(seed)
        phases = [r.random() * 6.3 for _ in waves]
        for x in range(W):
            h = sum(a * math.sin(2 * math.pi * x * f / W + p) for (f, a), p in zip(waves, phases))
            if jag:
                h += jag * (r.random() - 0.5)
            top = round(base - amp - h)
            d.line((x, top, x, H - 1), colour)

    if t['scene'] == 'hills':
        # Clouds in line 0 (white, silver, grey), drifting on their own scroll rows.
        for x, y, s in [(10, 4, 1.0), (120, 12, 0.8), (210, 2, 1.2), (330, 10, 0.9), (420, 5, 1.1)]:
            for off, col in ((2, GREY_LT), (0, WHITE)):
                for cx, cy, rx, ry in ((0, 8, 14, 6), (14, 3, 16, 9), (32, 7, 13, 7), (20, 10, 22, 5)):
                    d.ellipse((x + cx * s - rx * s, y + cy * s - ry * s + off,
                               x + cx * s + rx * s, y + cy * s + ry * s + off), col)
            d.line((x - 12 * s, y + 14 * s + 2, x + 44 * s, y + 14 * s + 2), SILVER)
        ridge(s0, 32, 6, [(2, 5), (5, 3), (11, 2)], 7)                  # distant hazy hills
        for x in range(0, W, 23):                                       # snow-free blue peaks
            pass
        ridge(s1, 44, 2, [(3, 3), (7, 2), (13, 1)], 8)                  # green near hills
        for _ in range(70):                                             # tree line
            x = rng.randrange(W)
            h = rng.randrange(4, 9)
            y = 47 + rng.randrange(0, 4)
            d.ellipse((x - 3, y - h, x + 3, y), s2)
            d.line((x, y, x, H - 1), s2)
        d.rectangle((0, 52, W - 1, H - 1), s2)
    elif t['scene'] == 'city':
        stars = [(rng.randrange(W), rng.randrange(0, 34)) for _ in range(90)]
        for i, (x, y) in enumerate(stars):
            # Twinkles use the drivers' spare entries 14/15 on lines 1 and 2.
            twinkle = [16 + 14, 16 + 15, 32 + 14, 32 + 15]
            col = WHITE if i % 5 == 0 else GREY_LT if i % 3 else twinkle[i % 4]
            d.point((x, y), col)
            if i % 11 == 0:
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    d.point((x + dx, y + dy), GREY)
        x = 0
        while x < W:                                                    # far towers
            w, h = rng.randrange(10, 26), rng.randrange(12, 26)
            d.rectangle((x, H - h - 6, x + w, H - 1), s0)
            if rng.random() < 0.3:
                d.line((x + w // 2, H - h - 13, x + w // 2, H - h - 6), s0)
            x += w + rng.randrange(0, 4)
        x = 0
        while x < W:                                                    # near blocks, lit windows
            w, h = rng.randrange(14, 30), rng.randrange(6, 16)
            top = H - h
            d.rectangle((x, top, x + w, H - 1), s1)
            for wy in range(top + 2, H - 1, 3):
                for wx in range(x + 2, x + w - 1, 3):
                    if rng.random() < 0.35:
                        d.point((wx, wy), s2)
            x += w + rng.randrange(1, 6)
    else:
        ridge(s0, 30, 3, [(2, 3), (6, 2)], 21)                          # far plateau
        # Mesas: flat tops with steep sides.
        for x0 in (20, 150, 290, 400):
            w = rng.randrange(50, 90)
            top = rng.randrange(14, 22)
            d.polygon([(x0, H), (x0 + 10, top), (x0 + w - 10, top), (x0 + w, H)], s1)
            d.line((x0 + 10, top, x0 + w - 10, top), s0)
        for x0 in (95, 240, 360, 470):                                  # buttes
            d.polygon([(x0, H), (x0 + 5, 26), (x0 + 15, 26), (x0 + 20, H)], s1)
        for _ in range(16):                                             # cacti
            x = rng.randrange(W)
            h = rng.randrange(8, 14)
            d.rectangle((x, H - h, x + 1, H - 1), s2)
            d.rectangle((x - 3, H - h + 4, x - 2, H - h + 7), s2)
            d.line((x - 3, H - h + 7, x, H - h + 7), s2)
            d.rectangle((x + 3, H - h + 2, x + 4, H - h + 5), s2)
            d.line((x + 1, H - h + 5, x + 4, H - h + 5), s2)
        d.rectangle((0, 53, W - 1, H - 1), s2)
    return im


def scenery_tiles(n, palettes):
    """Cut the panorama into 8x8 name entries, one palette line per tile. Mixed tiles
    snap minority pixels to the nearest colour in the tile's majority line."""
    im = scenery(n, palettes[3])
    cache, entries, tiles = {}, [], []
    for ty in range(H // 8):
        for tx in range(W // 8):
            px = [[im.getpixel((tx * 8 + x, ty * 8 + y)) for x in range(8)] for y in range(8)]
            used = [v for row in px for v in row if v]
            if not used:
                entries.append(0)
                continue
            line = max(set(v >> 4 for v in used), key=lambda l: sum(1 for v in used if v >> 4 == l))
            pal = palettes[line]

            def snap(v):
                if not v or v >> 4 == line:
                    return v & 15
                target = rgb(palettes[v >> 4][v & 15])
                options = [i for i in range(3, 16)] if line != 3 else [i for i in range(2, 16)]
                return min(options, key=lambda i: sum((a - b) ** 2 for a, b in zip(rgb(pal[i]), target)))
            p = tuple(tuple(snap(v) for v in row) for row in px)
            if p not in cache:
                cache[p] = len(tiles)
                tiles.append(p)
            entries.append((line << 13) | cache[p])
    return entries, tiles


def menu_pattern():
    """Thin dark diagonal stripes over the menus' raster gradient (16x16, 2x2 tiles)."""
    return [[INK if (x + y) % 16 < 3 else 0 for x in range(16)] for y in range(16)]
