#!/usr/bin/env python3
"""Convert the NES source tracks and model sprites into native Genesis assets.

Three pattern banks share VRAM $0000-$BFFF; the game swaps them with the display off:
  title  tools/title.py
  menu   driver and track select: outline font, faces, frames, previews, chequer
  race   HUD font, walls, posts, karts, shadows, big sprite font, HUD; then the current
         track's scenery, uploaded at SCENERY_BASE when a race starts.
"""
import ast, json, math, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).resolve().parent))
import race_art as art
ROOT = Path(__file__).resolve().parents[3]
NES = ROOT / 'nes/wacky-cart'
OUT = Path(__file__).resolve().parents[1] / 'build'
OUT.mkdir(exist_ok=True)
tree = ast.parse((NES/'tools/gfx.py').read_text())
ns = dict(math=math, MW=32, MH=16)
for node in tree.body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ('MW','CARVE','LEVELS','ICONS') for t in node.targets):
        exec(compile(ast.Module(body=[node], type_ignores=[]), 'tracks', 'exec'), ns)
    if isinstance(node, ast.FunctionDef) and node.name in ('build_track','diag_solid'):
        exec(compile(ast.Module(body=[node], type_ignores=[]), 'tracks', 'exec'), ns)
levels = ns['LEVELS']
for level in levels:
    level.update(ns['build_track'](level))
lines = ['/* Generated from nes/wacky-cart and tools/race_art.py; do not edit. */']
def arr(typ, name, data):
    lines.append(f'static const {typ} {name} = {{'+','.join(map(str,data))+'};')
def words(p):
    return [sum(p[y][x] << ((7-x)*4) for x in range(8)) for y in range(8)]

class Bank:
    def __init__(self, name):
        self.name, self.tiles = name, []
    def tile(self, p):
        self.tiles.append(words(p))
        return len(self.tiles)-1
    def emit(self, limit):
        assert len(self.tiles) <= limit, (self.name, len(self.tiles), limit)
        arr('u32', f'{self.name}_tiles[{len(self.tiles)*8}]', [f'0x{v:08x}UL' for t in self.tiles for v in t])
        lines.append(f'#define {self.name.upper()}_TILE_COUNT {len(self.tiles)}')
        print(f'{self.name}: {len(self.tiles)} tiles')

race, menu = Bank('race'), Bank('menu')
for bank in (race, menu):
    for col in range(16): bank.tile([[col]*8 for _ in range(8)])

# Font: ASCII 32-95. Each bank keeps its text font at 16 + code - 32.
font = ImageFont.truetype(str(NES/'art/fonts/nintendo-nes-font/nintendo-nes-font.ttf'), 64)
glyphs = []
for code in range(32, 96):
    im = Image.new('L', (64, 72)); ImageDraw.Draw(im).text((0, 56), chr(code), font=font, fill=255, anchor='ls')
    p = [[15 if im.getpixel((x*8+4, y*8+4)) > 127 else 0 for x in range(8)] for y in range(8)]
    if code == 47: p = [[15 if x == 6-y else 0 for x in range(8)] for y in range(8)]
    glyphs.append(p)
assert art.glyph_tiles(glyphs, race.tile, outline=False) == 16
assert art.glyph_tiles(glyphs, menu.tile, outline=True) == 16

# ------------------------------------------------------------------ palettes
sprite_data = json.loads((OUT.parent/'art/kart-sprites.json').read_text())
assert sprite_data['elevation'] == 10 and sprite_data['format'] == 'genesis-4bpp'
DRIVERS = ('dusty', 'jeff', 'kip', 'bonnie')
driver_lines, remap = art.merge_driver_palettes(sprite_data['palettes'])
arr('u16', 'race_line0[16]', art.LINE0)
arr('u16', 'kart_lines[2][16]', ['{'+','.join(map(str, l))+'}' for l in driver_lines])
arr('u16', 'driver_palettes[4][16]', ['{'+','.join(map(str, sprite_data['palettes'][n]))+'}' for n in DRIVERS])
arr('u16', 'track_line3[3][16]', ['{'+','.join(map(str, art.line3(t)))+'}' for t in art.TRACKS])
arr('u8', 'dot_colour[4]', art.DOTS)

# ------------------------------------------------------------------ raster tables
floor_first = None
tables = []
for t in art.TRACKS + [None]:
    cmd, col, fa, fb, depth, first = art.raster(t)
    tables.append((cmd, col, fa, fb, depth))
    if t: floor_first = first
lines.append(f'#define RASTER_EVENTS {art.EVENTS}')
lines.append(f'#define FLOOR_EVENTS {len(tables[0][2])}')
lines.append(f'#define FLOOR_FIRST {floor_first}')
# Complete H-interrupt programs in ROM, one per track and road phase (0-255): the floor
# stripes are baked in, so VInt only points a4 at the right one. Each event is a CRAM
# write command (two words) and a colour; four guard events repeat the last.
# 3 x 256 x 116 x 6 bytes = 522 KB.
def program(cmd, col):
    ev = list(zip(cmd, col)) + [(cmd[-1], col[-1])] * 4
    return [w for c, v in ev for w in (c >> 16, c & 0xffff, v)]
rom = []
for t in range(3):
    cmd, col, fa, fb, depth = tables[t]
    for phase in range(256):
        cc = list(col)
        for i in range(len(fa)):
            cc[floor_first + i] = fa[i] if (depth[i] + phase) & 128 else fb[i]
        rom.append('{' + ','.join(map(str, program(cmd, cc))) + '}')
EV = (art.EVENTS + 4) * 3
arr('u16', f'raster_rom[3][256][{EV}]', ['{' + ','.join(rom[t*256:(t+1)*256]) + '}' for t in range(3)])
arr('u16', f'raster_menu[{EV}]', program(*tables[3][:2]))
lines.append(f'#define DASH_TOP_COLOUR {tables[0][1][art.EVENTS-1]}')

# ------------------------------------------------------------------ race bank
art.walls(race.tile, lines)
moon = [[0]*16 for _ in range(16)]
for y in range(16):
    for x in range(16):
        d = ((x-7.5)**2+(y-7.5)**2)**.5
        cut = ((x-11)**2+(y-5.5)**2)**.5
        if d < 6.6 and cut >= 5.6: moon[y][x] = art.GREY_LT if cut < 6.8 else art.WHITE
lines.append(f'#define MOON_TILE {len(race.tiles)}')
for tx in range(2):
    for ty in range(2): race.tile([row[tx*8:tx*8+8] for row in moon[ty*8:ty*8+8]])
art.sun(race.tile, lines)
# Oil, four sizes (sprites, line 0).
oil_map = {7: art.BLACK, 12: art.BLUE, 9: art.PINK, 15: art.WHITE}
for size in range(1, 5):
    w = size*8
    im = Image.new('L', (w, 8))
    d = ImageDraw.Draw(im)
    d.ellipse((0, 1, w-1, 6), 7); d.ellipse((w//4, 0, w-2, 5), 7)
    d.line((w//3, 1, w//2, 1), 12); d.line((w//4, 4, w//2, 4), 9); d.point((w//2, 1), 15)
    for x in range(0, w, 8):
        n = race.tile([[oil_map.get(im.getpixel((x+u, v)), 0) for u in range(8)] for v in range(8)])
        if size == 1: lines.append(f'#define OIL_TILE {n}')
# Leaderboard faces from the NES ICONS: '1' black, '2' the driver's dot colour, '3' white.
lines.append(f'#define ICON_BASE {len(race.tiles)}')
for icon, colour in zip(ns['ICONS'], art.DOTS):
    race.tile([[{'.': art.PANEL, '1': art.BLACK, '2': colour, '3': art.WHITE}[ch] for ch in row] for row in icon])
wheel = []
cache = {}
for im in art.wheel_art():
    for y in range(0, 24, 8):
        for x in range(0, 64, 8):
            key = tuple(tuple(im.getpixel((x+u, y+v)) for u in range(8)) for v in range(8))
            if key not in cache: cache[key] = race.tile(key)
            wheel.append(cache[key])
arr('u16', 'wheel[3*24]', wheel)
art.gauge(race.tile, lines)
art.shadows(race.tile, lines)
art.big_font(glyphs, race.tile, lines)

# Kart sprites: indices remapped into the merged lines (1: Dusty/Jeff, 2: Kip/Bonnie).
raw = sprite_data['drivers']
meta = []
for driver in DRIVERS:
    m = remap[driver]
    views = []
    for view in raw[driver]:
        sizes = []
        for rows in view[:5]:
            w = len(rows[0]); h = len(rows); th = (h+7)//8
            base = len(race.tiles)
            for tx in range(w//8):
                for ty in range(th):
                    race.tile([[m[int(rows[ty*8+y][tx*8+x], 16)] if ty*8+y < h else 0 for x in range(8)] for y in range(8)])
            sizes.append('{%d,%d,%d}' % (base, w, th))
        views.append('{'+','.join(sizes)+'}')
    meta.append('{'+','.join(views)+'}')
lines.append('static const struct Art { u16 tile, width, rows; } kart_art[4][5][5] = {'+','.join(meta)+'};')
# The closest size (48 px) streams from ROM into a per-rival slot at $F000.
big = []
for driver in DRIVERS:
    m = remap[driver]
    for view in raw[driver]:
        rows = view[5]; w = len(rows[0]); h = len(rows)
        assert (w, (h+7)//8) == (48, 4), (w, h)
        for tx in range(6):
            for ty in range(4):
                big.extend(sum(m[int(rows[ty*8+y][tx*8+x], 16)] << ((7-x)*4) for x in range(8)) if ty*8+y < h else 0 for y in range(8))
blocks = ['{'+','.join(f'0x{v:08x}UL' for v in big[i*192:(i+1)*192])+'}' for i in range(20)]
lines.append('static const u32 big_art[4][5][24*8] = {'+','.join('{'+','.join(blocks[d*5:d*5+5])+'}' for d in range(4))+'};')

# Track previews (minimap and track select): two pixels per map cell, 64x32.
def previews(bank, name):
    out = []
    for L in levels:
        p = [[art.GREEN if L['cells'][(y//2)*32+x//2] == 0 else art.INK for x in range(64)] for y in range(32)]
        for (x, y), kind in L['diag'].items():
            for u, v in ((0, 0), (1, 0), (0, 1), (1, 1)):
                if not ns['diag_solid'](kind, (u+.5)/2, (v+.5)/2):
                    p[y*2+v][x*2+u] = art.GREEN
        out.append(len(bank.tiles))
        for ty in range(4):
            for tx in range(8): bank.tile([[p[ty*8+y][tx*8+x] for x in range(8)] for y in range(8)])
    arr('u16', f'{name}[3]', out)
previews(race, 'preview_race')

# Per-track scenery for plane B rows 5-11, loaded when a race starts. Tiles fill the rest
# of the pattern area, then the gaps after the H-scroll table ($D380), the SAT ($DA80)
# and the big-kart slots ($F900). Name entries can point anywhere below tile 2048.
FREE = [(len(race.tiles), 1536), (0xD380//32, 0xD800//32), (0xDA80//32, 0xE000//32), (0xF900//32, 2048)]
slots = [i for a, b in FREE for i in range(a, b)]
palettes = lambda n: [art.LINE0, *driver_lines, art.line3(art.TRACKS[n])]
counts = []
chunks = []
for n in range(3):
    entries, tiles = art.scenery_tiles(n, palettes(n))
    assert len(tiles) <= len(slots), (n, len(tiles), len(slots))
    counts.append(len(tiles))
    arr('u16', f'scenery_map_{n}[7*64]', [(e & 0xe000) | slots[e & 0x7ff] if e else 0 for e in entries])
    arr('u32', f'scenery_tiles_{n}[{len(tiles)*8}]', [f'0x{v:08x}UL' for t in tiles for v in words(t)])
    # Upload runs: (VRAM tile, first scenery tile, count).
    runs, done = [], 0
    for a, b in FREE:
        k = min(b - a, len(tiles) - done)
        if k > 0: runs.append('{%d,%d,%d}' % (a, done, k)); done += k
    while len(runs) < 4: runs.append('{0,0,0}')
    chunks.append('{'+','.join(runs)+'}')
lines.append('static const u16 *const scenery_map[3] = {scenery_map_0,scenery_map_1,scenery_map_2};')
lines.append('static const u32 *const scenery_tiles[3] = {scenery_tiles_0,scenery_tiles_1,scenery_tiles_2};')
arr('u16', 'scenery_runs[3][4][3]', chunks)
print('scenery tiles', counts, 'room', len(slots))
race.emit(1536)

# ------------------------------------------------------------------ menu bank
lines.append(f'#define CHECK_TILE {menu.tile([[art.WHITE if (x//4+y//4)%2 else art.BLACK for x in range(8)] for y in range(8)])}')
pattern = art.menu_pattern()
lines.append(f'#define PATTERN_TILE {len(menu.tiles)}')
for ty in range(2):
    for tx in range(2): menu.tile([row[tx*8:tx*8+8] for row in pattern[ty*8:ty*8+8]])
import faces
seen = {}
face_map = []
for name, rows in faces.faces().items():
    entries = []
    for ty in range(8):
        for tx in range(8):
            p = [rows[ty*8+y][tx*8:tx*8+8] for y in range(8)]
            key = tuple(map(tuple, p))
            if key not in seen: seen[key] = menu.tile(p)
            entries.append(((faces.LINE[name]+1) << 13) | seen[key])
    face_map.append('{'+','.join(map(str, entries))+'}')
arr('u16', 'face_map[4][64]', face_map)
arr('u16', 'face_palettes[2][16]', ['{'+','.join(map(str, p))+'}' for p in faces.FACE_PALETTES])
# Card frames: corner, top edge, left edge; three pixels inside each tile, clear outside.
for colour, label in ((art.YELLOW, 'ON'), (art.GREY, 'OFF')):
    base = menu.tile([[colour if x >= 5 and y >= 5 else 0 for x in range(8)] for y in range(8)])
    menu.tile([[colour if y >= 5 else 0 for x in range(8)] for y in range(8)])
    menu.tile([[colour if x >= 5 else 0 for x in range(8)] for y in range(8)])
    lines.append(f'#define FRAME_{label} {base}')
previews(menu, 'preview_menu')
menu.emit(1536)

# Every world column as 19 name entries (rows 5-23), by horizon style (Zigzag's walls start
# at the horizon), wall variant (eight shaded walls, then the post) and height 0-90.
# column() becomes a straight copy: 62 KB of ROM for the renderer's hottest loop.
WALL_BASE = int(next(l for l in lines if l.startswith('#define WALL_BASE')).split()[2])
POST_BASE = int(next(l for l in lines if l.startswith('#define POST_BASE')).split()[2])
cols = []
for low in (0, 1):
    for variant in range(9):
        base = (WALL_BASE + variant*16 if variant < 8 else POST_BASE) | 0x6000
        for h in range(91):
            top, bottom = 96 - (0 if low else h//4), 96 + h
            out = []
            for y in range(40, 192, 8):
                if y + 8 <= top: out.append(0)
                elif y < bottom and y <= top:     # first wall row: top edge, or a short wall's foot
                    out.append(base + (top - y) if bottom >= y + 8 else base + 8 + (bottom - y))
                elif y + 8 <= bottom: out.append(base + 8)
                elif y < bottom: out.append(base + 8 + (bottom - y))
                else: out.append(1 | 0x6000)
            cols.append(out)
arr('u16', 'column_words[2][9][91][19]', [v for col in cols for v in col])

# ------------------------------------------------------------------ tables and tracks
arr('s16', 'sine[256]', [round(math.sin(i*2*math.pi/256)*256) for i in range(256)])
arr('u16', 'reciprocal[257]', [min(32767, round(65536/max(1, i))) for i in range(257)])
arr('s16', 'ray_offsets[40]', [round(math.atan((x-19.5)/34.64)*256/(2*math.pi)) for x in range(40)])
arr('u16', 'ray_cos[40]', [round(math.cos(math.atan((x-19.5)/34.64))*256) for x in range(40)])
for i, L in enumerate(levels):
    arr('u8', f'map_{i}[512]', L['cells'])
    arr('u8', f'sectors_{i}[512]', L['sector'])
    arr('s16', f'waypoints_{i}[{len(L["track"])}][2]', ['{%d,%d}' % (x*256, y*256) for x, y in L['track']])
lines.append('static const struct Track { const char *name,*desc; const u8 *map,*sectors; const s16 (*wp)[2]; u16 count,nsec; s16 px,py; s16 grid[3][2],oil[2][2]; } tracks[3] = {')
for i, L in enumerate(levels):
    points = lambda ps: '{'+','.join('{%d,%d}' % (round(x*256), round(y*256)) for x, y in ps)+'}'
    lines.append('{"%s","%s",map_%d,sectors_%d,waypoints_%d,%d,%d,%d,%d,%s,%s},' % (L['name'], L['desc'], i, i, i, len(L['track']), L['nsec'], round(L['player'][0]*256), round(L['player'][1]*256), points(L['start']), points(L['oil'])))
lines.append('};')
import title
title.emit(arr, lines, glyphs)
(OUT/'assets.h').write_text('\n'.join(lines)+'\n')
