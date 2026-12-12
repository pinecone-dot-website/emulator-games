#!/usr/bin/env python3
"""Convert the NES source tracks and model sprites into native Genesis assets."""
import ast, json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parents[3]
NES = ROOT / 'nes/wacky-cart'
OUT = Path(__file__).resolve().parents[1] / 'build'
OUT.mkdir(exist_ok=True)
tree = ast.parse((NES/'tools/gfx.py').read_text())
ns = dict(math=math, MW=32, MH=16)
for node in tree.body:
    if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in ('MW','CARVE','LEVELS','ICONS') for t in node.targets):
        exec(compile(ast.Module(body=[node], type_ignores=[]), 'tracks', 'exec'), ns)
    if isinstance(node, ast.FunctionDef) and node.name == 'build_track':
        exec(compile(ast.Module(body=[node], type_ignores=[]), 'tracks', 'exec'), ns)
levels = ns['LEVELS']
for level in levels:
    level.update(ns['build_track'](level))
lines = ['/* Generated from nes/wacky-cart; do not edit. */']
def arr(typ, name, data):
    lines.append(f'static const {typ} {name} = {{'+','.join(map(str,data))+'};')
tiles=[]
def tile(p):
    idx=len(tiles)
    tiles.append([sum(p[y][x] << ((7-x)*4) for x in range(8)) for y in range(8)])
    return idx
for c in range(16): tile([[c]*8 for _ in range(8)])
# ASCII tile index = 16 + code - 32.
font=ImageFont.truetype(str(NES/'art/fonts/nintendo-nes-font/nintendo-nes-font.ttf'),64)
for code in range(32,96):
    im=Image.new('L',(64,72)); ImageDraw.Draw(im).text((0,56),chr(code),font=font,fill=255,anchor='ls')
    p=[[15 if im.getpixel((x*8+4,y*8+4))>127 else 0 for x in range(8)] for y in range(8)]
    if code==47: p=[[15 if x==6-y else 0 for x in range(8)] for y in range(8)]
    tile(p)
lines.append(f'#define EDGE_BASE {len(tiles)}')
for color in (3,4,5,6):
    for kind in range(2):
        for cut in range(8):
            tile([[(0 if kind==0 else color) if y<cut else (color if kind==0 else 2) for x in range(8)] for y in range(8)])
lines.append(f'#define CHECK_TILE {tile([[15 if (x//4+y//4)%2 else 7 for x in range(8)] for y in range(8)])}')
lines.append(f'#define ROAD_TILE {tile([[2 if (x+y)%4 else 8 for x in range(8)] for y in range(8)])}')
# Moonlight Mile's sky: a panorama on plane B (rows 5-11), scrolled with the heading.
# Bands: black (transparent, the backdrop) with stars, a dither to navy (1), navy with a few
# stars, a dither to the horizon glow (9), glow. Twinkling stars use index 4 of palette
# lines 1-3, which the kart sprites leave unused; the game cycles those entries.
import random
rng=random.Random(1985)
BAYER=[[0,8,2,10],[12,4,14,6],[3,11,1,9],[15,7,13,5]]
def dither(lo,hi):
    return tile([[hi if BAYER[y%4][x%4]<2+y*2 else lo for x in range(8)] for y in range(8)])
def star(bg,pts,count):
    out=[]
    for _ in range(count):
        x,y=rng.randrange(1,7),rng.randrange(1,7)
        out.append(tile([[pts.get((px-x,py-y),bg) for px in range(8)] for py in range(8)]))
    return out
sparkle={(0,0):15,(1,0):6,(-1,0):6,(0,1):6,(0,-1):6}
dark=star(0,{(0,0):6},3)+star(0,{(0,0):15},2)+star(0,sparkle,2)
twinkle=star(0,{(0,0):4},1)+star(0,{(0,0):4,(1,0):4,(-1,0):4,(0,1):4,(0,-1):4},1)
navy=star(1,{(0,0):6},1)+star(1,{(0,0):15},1)
fade_in,fade_out=dither(0,1),dither(1,9)
sky=[]
for row in range(7):
    for col in range(64):
        e={2:fade_in,5:fade_out,6:9}.get(row,1 if row in (3,4) else 0)
        if row<2 and rng.random()<0.4:
            e=rng.choice(dark) if rng.random()<0.7 else rng.choice(twinkle)|(rng.randrange(1,4)<<13)
        elif row in (3,4) and rng.random()<0.25:
            e=rng.choice(navy)
        sky.append(e)
arr('u16','sky_moon[7*64]',sky)
# A 16x16 crescent moon sprite (column-major tiles), lit white with a grey inner edge.
moon=[[0]*16 for _ in range(16)]
for y in range(16):
    for x in range(16):
        d=((x-7.5)**2+(y-7.5)**2)**.5
        cut=((x-11)**2+(y-5.5)**2)**.5
        if d<6.6 and cut>=5.6: moon[y][x]=6 if cut<6.8 else 15
lines.append(f'#define MOON_TILE {len(tiles)}')
for tx in range(2):
    for ty in range(2): tile([row[tx*8:tx*8+8] for row in moon[ty*8:ty*8+8]])
lines.append(f'#define CLOUD_TILE {tile([[9 if 2<=y<=5 else 1 for x in range(8)] for y in range(8)])}')
# Leaderboard faces from the NES ICONS table, in palette 0: '1' is the HUD's dark (7), '2'
# the driver's minimap colour, '3' white.
DOT_COLOURS=(12,10,11,13)
lines.append(f'#define ICON_BASE {len(tiles)}')
for icon,colour in zip(ns['ICONS'],DOT_COLOURS):
    tile([[{'.':7,'1':7,'2':colour,'3':15}[ch] for ch in row] for row in icon])
sprite_data=json.loads((OUT.parent/'art/kart-sprites.json').read_text())
assert sprite_data['elevation']==10 and sprite_data['format']=='genesis-4bpp'
raw=sprite_data['drivers']
arr('u16','driver_palettes[4][16]', ['{'+','.join(map(str,sprite_data['palettes'][n]))+'}' for n in ('dusty','jeff','kip','bonnie')])
meta=[]
for driver in ('dusty','jeff','kip','bonnie'):
    views=[]
    for view in raw[driver]:
        sizes=[]
        for rows in view[:5]:
            w=len(rows[0]); h=len(rows); th=(h+7)//8
            base=len(tiles)
            for tx in range(w//8):
                for ty in range(th):
                    tile([[int(rows[ty*8+y][tx*8+x],16) if ty*8+y<h else 0 for x in range(8)] for y in range(8)])
            sizes.append('{%d,%d,%d}'%(base,w,th))
        views.append('{'+','.join(sizes)+'}')
    meta.append('{'+','.join(views)+'}')
lines.append('static const struct Art { u16 tile, width, rows; } kart_art[4][5][5] = {'+','.join(meta)+'};')
# The closest size (48 px) is not resident: each driver/view is one 24-tile block in ROM,
# column-major like the others, which the game DMAs into a per-rival slot at $F000 (the
# unused window name table) when that rival needs it.
big=[]
for driver in ('dusty','jeff','kip','bonnie'):
    for view in raw[driver]:
        rows=view[5]; w=len(rows[0]); h=len(rows)
        assert (w,(h+7)//8)==(48,4),(w,h)
        for tx in range(6):
            for ty in range(4):
                big.extend(sum(int(rows[ty*8+y][tx*8+x],16)<<((7-x)*4) for x in range(8)) if ty*8+y<h else 0 for y in range(8))
blocks=['{'+','.join(f'0x{v:08x}UL' for v in big[i*192:(i+1)*192])+'}' for i in range(20)]
lines.append('static const u32 big_art[4][5][24*8] = {'+','.join('{'+','.join(blocks[d*5:d*5+5])+'}' for d in range(4))+'};')
# Larger menu illustrations, retaining each model's unique silhouette.
portraits=[]
for driver in ('dusty','jeff','kip','bonnie'):
    rows=sprite_data['portraits'][driver]
    base=len(tiles)
    for tx in range(8):
        for ty in range(6):
            tile([[int(rows[ty*8+y][tx*8+x],16) if ty*8+y<len(rows) else 0 for x in range(8)] for y in range(8)])
    portraits.append(base)
arr('u16','portraits[4]',portraits)
# Select-screen close-ups: name-table entries for 8x8-tile faces on palette lines 1-2.
# Identical tiles (plain card background) are shared.
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
import faces
seen={}
face_map=[]
for name,rows in faces.faces().items():
    entries=[]
    for ty in range(8):
        for tx in range(8):
            p=[rows[ty*8+y][tx*8:tx*8+8] for y in range(8)]
            key=tuple(map(tuple,p))
            if key not in seen: seen[key]=tile(p)
            entries.append(((faces.LINE[name]+1)<<13)|seen[key])
    face_map.append('{'+','.join(map(str,entries))+'}')
arr('u16','face_map[4][64]',face_map)
arr('u16','face_palettes[2][16]',['{'+','.join(map(str,p))+'}' for p in faces.FACE_PALETTES])
# Card frames in palette-0 colours 14 (selected) and 6 (others): a corner, a top edge and a
# left edge, flipped into place; the frame is three pixels on each tile's inner side, over
# the menu background (colour 7).
for c in (14,6):
    base=tile([[c if x>=5 and y>=5 else 7 for x in range(8)] for y in range(8)])
    tile([[c if y>=5 else 7 for x in range(8)] for y in range(8)])
    tile([[c if x>=5 else 7 for x in range(8)] for y in range(8)])
    lines.append(f'#define FRAME_{"ON" if c==14 else "OFF"} {base}')
assert len(tiles)<1536, len(tiles)
arr('u32',f'tile_data[{len(tiles)*8}]',[f'0x{v:08x}UL' for t in tiles for v in t])
lines.append(f'#define TILE_COUNT {len(tiles)}')
arr('s16','sine[256]',[round(math.sin(i*2*math.pi/256)*256) for i in range(256)])
arr('u16','reciprocal[257]',[min(32767,round(65536/max(1,i))) for i in range(257)])
arr('s16','ray_offsets[40]',[round(math.atan((x-19.5)/34.64)*256/(2*math.pi)) for x in range(40)])
arr('u16','ray_cos[40]',[round(math.cos(math.atan((x-19.5)/34.64))*256) for x in range(40)])
for i,L in enumerate(levels):
    arr('u8',f'map_{i}[512]',L['cells'])
    arr('u8',f'sectors_{i}[512]',L['sector'])
    arr('s16',f'waypoints_{i}[{len(L["track"])}][2]',['{%d,%d}'%(x*256,y*256) for x,y in L['track']])
lines.append('static const struct Track { const char *name,*desc; const u8 *map,*sectors; const s16 (*wp)[2]; u16 count,nsec; s16 px,py; s16 grid[3][2],oil[2][2]; } tracks[3] = {')
for i,L in enumerate(levels):
    points=lambda ps: '{'+','.join('{%d,%d}'%(round(x*256),round(y*256)) for x,y in ps)+'}'
    lines.append('{"%s","%s",map_%d,sectors_%d,waypoints_%d,%d,%d,%d,%d,%s,%s},'%(L['name'],L['desc'],i,i,i,len(L['track']),L['nsec'],round(L['player'][0]*256),round(L['player'][1]*256),points(L['start']),points(L['oil'])))
lines.append('};')
# Track preview tiles: two pixels per map cell, 64x32, all three always resident.
# Kept in a separate upload so the base remains independent of kart art.
preview=[]
for L in levels:
    p=[[10 if L['cells'][(y//2)*32+x//2]==0 else 7 for x in range(64)] for y in range(32)]
    preview.append(len(tiles))
    for ty in range(4):
        for tx in range(8): tile([[p[ty*8+y][tx*8+x] for x in range(8)] for y in range(8)])
assert len(tiles)<1536, 'Tile graphics overlap plane A'
arr('u16','preview_base[3]',preview)
arr('u32','preview_tiles[768]',[f'0x{v:08x}UL' for t in tiles[-96:] for v in t])
(OUT/'assets.h').write_text('\n'.join(lines)+'\n')
print(f'{len(tiles)} tiles; NES tracks and Genesis model sprites')
