"""Draw the Wacky Cart marquee and starting grid in NES colour indices."""
from PIL import Image, ImageDraw, ImageFilter

# Ink, specular highlight, body colour, shadow. The logo shares Kip and Dusty's paint.
PALETTE = [15, 48, 39, 22, 15, 48, 37, 20, 15, 48, 42, 10, 15, 48, 34, 18]
AREAS = [(6, 25, 0, 31, 1), (12, 21, 0, 9, 2), (12, 25, 22, 31, 3),
         (18, 25, 6, 9, 0), (20, 25, 0, 5, 0)]

# Outline paths on a 36 x 30 grid, holes after the exterior.
LETTERS = {
    'W': [[(0,0),(9,0),(9,20),(12,20),(15,7),(21,7),(24,20),(27,20),
           (27,0),(36,0),(34,24),(28,30),(20,30),(18,25),(16,30),(7,30),(2,24)]],
    'A': [[(0,30),(4,6),(10,0),(29,0),(34,5),(36,30),(25,30),(24,24),(12,24),(11,30)],
          [(13,16),(14,8),(23,8),(24,16)]],
    'C': [[(36,12),(25,12),(25,8),(11,8),(11,22),(25,22),(25,18),(36,18),
           (36,25),(30,30),(6,30),(0,24),(0,6),(6,0),(30,0),(36,6)]],
    'K': [[(0,0),(11,0),(11,11),(16,11),(24,0),(36,0),(25,15),
           (36,30),(23,30),(16,19),(11,19),(11,30),(0,30)]],
    'Y': [[(0,0),(12,0),(18,11),(24,0),(36,0),(24,20),(24,30),(12,30),(12,20)]],
    'R': [[(0,0),(30,0),(36,6),(36,16),(30,20),(36,30),(23,30),(17,21),(11,21),(11,30),(0,30)],
          [(11,7),(24,7),(24,13),(11,13)]],
    'T': [[(0,0),(36,0),(36,9),(24,9),(24,30),(12,30),(12,9),(0,9)]],
}


def logo(im, word, top):
    mask = Image.new('L', im.size)
    pen = ImageDraw.Draw(mask)
    for i, letter in enumerate(word):
        x0 = 128 - len(word)*20 + 40*i
        for j, path in enumerate(LETTERS[letter]):
            pen.polygon([(x0+x+5-y//4, top+y) for x, y in path], 0 if j else 255)
    border = mask.filter(ImageFilter.MaxFilter(5))
    im.paste(0, (0, 3), border)
    im.paste(3, (-1, 4), mask)
    im.paste(0, (0, 0), mask.filter(ImageFilter.MaxFilter(3)))
    im.paste(2, (0, 0), mask)
    # A narrow bevel along the upper edges and a reflected stripe across the faces.
    for y in range(31):
        for x in range(256):
            if mask.getpixel((x, top+y)):
                if not mask.getpixel((x, top+y-1)) or y in (1, 2, 15):
                    im.putpixel((x, top+y), 1)
                elif y in (16, 17, 29, 30):
                    im.putpixel((x, top+y), 3)


def racer(im, head, x, y, size, width, bottom, cowboy=False):
    """Portrait with a cut-out silhouette, wheel, hands, slicks and a nose cone."""
    face = Image.new('L', (48, 48))
    face.putdata(sum(head, []))
    if cowboy:
        pen = ImageDraw.Draw(face)
        pen.line((13,20,34,20), 0)
        for u in (15, 25):
            pen.rounded_rectangle((u,19,u+7,23), 2, 0)
            pen.line((u+2,21,u+3,20), 1)
        for v in range(36, 48):
            for u in range(48):
                if face.getpixel((u,v)) == 2 and (u+v)%5:
                    face.putpixel((u,v), 1)
    face = face.resize((size, size), Image.Resampling.NEAREST)
    mask = Image.new('L', (size+12, size+12))
    mask.paste(face.point(lambda p: 255 if p else 0), (6,6))
    # Enclose thin black outlines and transparent details inside each face.
    mask = mask.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(5))
    ImageDraw.floodfill(mask, (0,0), 128)
    mask = mask.crop((6,6,size+6,size+6))
    cutout = Image.new('L', im.size)
    cutout.paste(mask.point(lambda p: 0 if p == 128 else 255), (x-size//2,y))
    im.paste(0, (0,0), cutout.filter(ImageFilter.MaxFilter(3)))
    im.paste(face, (x-size//2,y), face.point(lambda p: 255 if p else 0))
    pen = ImageDraw.Draw(im)
    def point(u, v):
        return x+round(u*width/96), bottom+round(v*width/96)
    def poly(c, *coords):
        pen.polygon([point(*p) for p in coords], c)
    def line(c, *coords):
        pen.line([point(*p) for p in coords], c)
    def oval(c, a, b, w, h):
        pen.ellipse([point(a-w,b-h), point(a+w,b+h)], c)
    oval(0,0,-36,20,9)
    oval(1,0,-36,16,6)
    oval(0,0,-36,14,5)
    for s in (-1,1):
        oval(0,s*18,-36,6,5)
        oval(2,s*18,-36,4,4)
        oval(1,s*18,-38,3,1)
        poly(0,(0,-5),(s*45,-5),(s*45,-24),(s*27,-35),(0,-32))
        poly(2,(0,-9),(s*38,-9),(s*34,-27),(s*24,-32),(0,-26))
        line(1,(s*16,-27),(s*24,-31),(s*32,-27))
        poly(0,(s*29,-4),(s*48,-4),(s*48,-23),(s*45,-27),(s*32,-27),(s*29,-23))
        line(3,(s*30,-8),(s*30,-22),(s*33,-26),(s*44,-26),(s*47,-23),(s*47,-8))
        line(1,(s*34,-25),(s*40,-25))
        line(3,(s*33,-23),(s*33,-14))
    poly(0,(-45,-6),(-31,-17),(31,-17),(45,-6),(39,0),(-39,0))
    poly(3,(-42,-7),(-28,-15),(28,-15),(42,-7),(38,-3),(-38,-3))
    poly(2,(-38,-7),(-26,-15),(26,-15),(38,-7))
    poly(0,(-10,-8),(-16,-32),(-10,-36),(10,-36),(16,-32),(10,-8))
    poly(3,(-9,-7),(-14,-31),(-9,-34),(9,-34),(14,-31),(9,-7))
    poly(2,(-7,-7),(-12,-31),(-8,-34),(8,-34),(12,-31),(7,-7))
    line(1,(-30,-7),(23,-7))
    line(1,(-11,-30),(-8,-33),(6,-33))
    poly(1,(0,-30),(2,-25),(7,-25),(3,-22),(4,-17),(0,-20),(-4,-17),(-3,-22),(-7,-25),(-2,-25))


def draw(drivers, font):
    im = Image.new('L', (256, 240))
    pen = ImageDraw.Draw(im)
    for a in (0, 208):
        for y in range(56, 88, 8):
            for x in range(a, a+48, 8):
                if (x+y)%16:
                    pen.rectangle((x,y,x+7,y+7), 1)
    for x,y in [(20,26),(228,52),(31,94),(173,100),(242,21),(50,53),(94,96),(12,46)]:
        pen.line((x-3,y,x+3,y), 1)
        pen.line((x,y-3,x,y+3), 1)
    logo(im, 'WACKY', 13)
    logo(im, 'CART', 52)
    for y,h in [(113,1),(120,2),(128,4),(136,8)]:
        pen.rectangle((0,y,255,y+h-1), 3)
    for x in (0, 192):
        for y in (152,160):
            for u in range(x,x+64,8):
                pen.rectangle((u,y,u+7,y+7), 1 if (u+y)%16 else 3)
    for x,y,length in [(0,178,29),(9,186,19),(211,180,35),(189,189,67),(172,196,38),(32,201,63)]:
        pen.line((x,y,x+length,y), 3)
    racer(im,drivers[1][0],40,98,48,74,170)
    racer(im,drivers[3][0],216,98,48,74,170)
    racer(im,drivers[2][0],56,151,32,48,201)
    racer(im,drivers[0][0],128,88,72,94,200,True)
    for x in (76, 179):
        for j in range(3):
            u = x + (1 if x < 128 else -1)*j*5
            pen.line((u,205-j,u+6,205-j), 3)
    for i,ch in enumerate('PRESS START'):
        for dy,row in enumerate(font.get(ch, [])):
            for dx,b in enumerate(row):
                if b == '1':
                    pen.point((74+i*10+dx,216+dy), 1)
    for x,d in [(66,-1),(189,1)]:
        for i in range(3):
            u = x + i*d*12
            pen.polygon([(u,219),(u+5*d,215),(u+9*d,215),(u+4*d,219),
                         (u+9*d,223),(u+5*d,223)], 2 if i < 2 else 3)
    return im


def pack(im, tile):
    """Alternate 2 KB CHR slots. Replace each bank while the other slot is visible."""
    data, groups, starts = [], [], []
    for y in range(0, 240, 8):
        row = [tile([[im.getpixel((x+i,y+j)) for i in range(8)] for j in range(8)])
               for x in range(0, 256, 8)]
        if not groups or len(set(groups[-1]) | set(row)) > 128:
            starts.append(y)
            groups.append({})
        group = groups[-1]
        for t in row:
            data.append(group.setdefault(t,len(group)) + ((len(groups)-1)%2)*128)
    print("Title CHR strips", list(zip(starts, map(len, groups))))
    return data, groups, [y+8 for y in starts[1:-1]]
