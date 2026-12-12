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
            tile([[(1 if kind==0 else color) if y<cut else (color if kind==0 else 2) for x in range(8)] for y in range(8)])
lines.append(f'#define CHECK_TILE {tile([[15 if (x//4+y//4)%2 else 7 for x in range(8)] for y in range(8)])}')
lines.append(f'#define ROAD_TILE {tile([[2 if (x+y)%4 else 8 for x in range(8)] for y in range(8)])}')
lines.append(f'#define STAR_TILE {tile([[15 if (x,y)==(3,3) else 1 for x in range(8)] for y in range(8)])}')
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
        for rows in view:
            w=len(rows[0]); h=len(rows); th=(h+7)//8
            base=len(tiles)
            for tx in range(w//8):
                for ty in range(th):
                    tile([[int(rows[ty*8+y][tx*8+x],16) if ty*8+y<h else 0 for x in range(8)] for y in range(8)])
            sizes.append('{%d,%d,%d}'%(base,w,th))
        views.append('{'+','.join(sizes)+'}')
    meta.append('{'+','.join(views)+'}')
lines.append('static const struct Art { u16 tile, width, rows; } kart_art[4][5][5] = {'+','.join(meta)+'};')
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
