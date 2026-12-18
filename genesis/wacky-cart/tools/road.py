"""Build the day panorama, warning stripes, oil glints and dashboard wheel."""
from PIL import Image, ImageDraw


def emit(tile, arr, lines):
    cache = {}
    def cells(im):
        out = []
        for y in range(0,im.height,8):
            for x in range(0,im.width,8):
                key = tuple(im.crop((x,y,x+8,y+8)).getdata())
                if key not in cache:
                    cache[key]=tile([key[i:i+8] for i in range(0,64,8)])
                out.append(cache[key])
        return out

    # Two cloud shapes repeat across a 512-pixel strip. The top edges of walls
    # are transparent, so the clouds continue smoothly behind them on plane B.
    day=Image.new('L',(512,56),1)
    pen=ImageDraw.Draw(day)
    for y in range(32,56):
        pen.line((0,y,511,y),9 if y>=40 else 1)
        if y<40:
            for x in range(y%2,512,2):
                if y>=36 or x%4==y%2:
                    pen.point((x,y),9)
    for x,y in [(0,8),(104,16),(192,0),(336,16),(408,8)]:
        for offset,c in [(3,9),(0,15)]:
            pen.ellipse((x+4,y+11+offset,x+34,y+21+offset),c)
            pen.ellipse((x+19,y+3+offset,x+50,y+21+offset),c)
            pen.ellipse((x+39,y+8+offset,x+65,y+21+offset),c)
            pen.rectangle((x+12,y+16+offset,x+58,y+21+offset),c)
            pen.line((x+2,y+20+offset,x+74,y+20+offset),c)
    arr('u16','sky_day[7*64]',cells(day))

    # Post full tile and all possible top and foot cuts. Never change depth.
    def stripe(x,y):
        return 7 if x in (0,7) else 14 if (x+y)%8<4 else 8
    base=tile([[stripe(x,y) for x in range(8)] for y in range(8)])
    lines.append(f'#define POST {base}')
    for bottom in (False,True):
        for cut in range(1,8):
            tile([[stripe(x,y) if (y<cut)==bottom else 2 if bottom else 0
                   for x in range(8)] for y in range(8)])

    for size in range(1,5):
        w=size*8
        im=Image.new('L',(w,8))
        d=ImageDraw.Draw(im)
        d.ellipse((0,1,w-1,6),7)
        d.ellipse((w//4,0,w-2,5),7)
        d.line((w//3,1,w//2,1),12)
        d.line((w//4,4,w//2,4),9)
        d.point((w//2,1),15)
        for x in range(0,w,8):
            n=tile([[im.getpixel((x+u,v)) for u in range(8)] for v in range(8)])
            if size==1:
                lines.append(f'#define OIL_TILE {n}')

    wheels=[]
    for turn in (0,-1,1):
        im=Image.new('L',(64,24),7)
        d=ImageDraw.Draw(im)
        for r,c in [(29,1),(28,6),(26,8),(23,1),(22,7)]:
            d.ellipse((32-r,31-r,32+r,31+r),c)
        for s in (-1,1):
            d.line((32,22,32+24*s,15+turn*s*7),4,width=4)
            d.line((32,21,32+24*s,14+turn*s*7),6)
            x=32+s*21-turn*4
            y=14+s*turn*6
            d.rounded_rectangle((x-6,y-5,x+5,y+6),4,8)
            d.rounded_rectangle((x-5,y-4,x+4,y+5),3,6)
            d.rounded_rectangle((x-5,y-4,x+3,y+2),3,15)
        d.ellipse((23,15,41,33),8,6)
        d.ellipse((26,18,38,30),4)
        x=32+turn*11
        d.rectangle((x-2,3+turn*turn*2,x+2,7+turn*turn*2),14)
        wheels.extend(cells(im))
    arr('u16','wheel[3*24]',wheels)
