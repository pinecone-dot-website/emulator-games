"""Two-plane 320x224 title. The city scrolls independently behind the grid."""
import ast
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
import faces

# Read the NES logo outlines as data. The title's inks and scale are Genesis-specific.
source = Path(__file__).resolve().parents[3]/'nes/wacky-cart/tools/title.py'
letters = next(ast.literal_eval(node.value) for node in ast.parse(source.read_text()).body
               if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'LETTERS')
# Logo ramps, two pairs of drivers, and sunset. Each plane uses index 0 as clear.
PALETTES = [
    [0,0x202,0xeee,0xeca,0x646,0x406,0x00c,0x04e,0x08e,0x0ce,0x8ee,
     0x606,0x82c,0xa2e,0xc6e,0xeae],
    *faces.FACE_PALETTES,
    [0x000,0x200,0x402,0x604,0x826,0x82a,0x64c,0x46e,0x68e,0x8ce,
     0x202,0x424,0x846,0xe4e,0xea6,0xeee],
]
front = Image.new('L',(320,224))
back = Image.new('L',(512,224))
ink = ImageDraw.Draw(front)


def skyline():
    sky = ImageDraw.Draw(back)
    rng = random.Random(1989)
    for y in range(151):
        band = min(9,1+max(0,y-45)//12)
        sky.line((0,y,511,y),band)
        if y>50 and (y-45)%12<3:
            for x in range(y%2,512,2):
                sky.point((x,y),band-1)
    for _ in range(120):
        x,y=rng.randrange(512),rng.randrange(100)
        sky.point((x,y),rng.choice([3,4,14,15]))
    for _ in range(38):
        x,y=rng.randrange(512),rng.randrange(90,130)
        sky.line((x,y,x+rng.randrange(8,60),y),rng.choice([6,7,8]))
    for base,height,colour in [(143,31,11),(155,26,10)]:
        for x in range(0,512,8):
            y=base-rng.randrange(6,height)
            sky.rectangle((x,y,x+7,base),colour)
            if rng.randrange(3)==0:
                sky.line((x+4,y-7,x+4,y),colour)
                sky.point((x+4,y-7),13)
            for v in range(y+2,base,4):
                if rng.randrange(3):
                    sky.line((x+2,v,x+4,v),rng.choice([12,8,14]))
    sky.rectangle((0,152,511,223),1)
    sky.line((0,152,511,152),13)
    for y in (154,156,160,166,175,188,203):
        sky.line((0,y,511,y),11)
    for _ in range(80):
        x,y=rng.randrange(512),rng.randrange(154,202)
        sky.line((x,y,x+rng.randrange(6,44),y),rng.choice([2,3,12]))


def logo(word,y0,ramp):
    mask=Image.new('L',front.size)
    path=ImageDraw.Draw(mask)
    for i,ch in enumerate(word):
        x0=160+int((i-len(word)/2)*52)
        for n,points in enumerate(letters[ch]):
            path.polygon([(x0+int(x*1.25)+8-y//3,y0+round(y*1.08)) for x,y in points],0 if n else 255)
    border=mask.filter(ImageFilter.MaxFilter(7))
    front.paste(1,(-2,5),border)
    front.paste(4,(-1,4),mask.filter(ImageFilter.MaxFilter(5)))
    front.paste(1,(0,0),border)
    for y in range(33):
        for x in range(320):
            v=y+y0
            if not mask.getpixel((x,v)):
                continue
            c=ramp[min(y//4,8)]
            if not mask.getpixel((x,v-1)):
                c=2
            elif not mask.getpixel((x+1,v)) or not mask.getpixel((x,v+1)):
                c=ramp[-1]
            elif not mask.getpixel((x-1,v)):
                c=ramp[0]
            ink.point((x,v),c)


def kart(x,y,width,paint):
    """Banked fenders, slicks, steering wheel and star fairing in local coordinates."""
    light,mid,dark=paint,paint+1,paint+2
    def pt(a,b):
        return x+round(a*width/120),y+round(b*width/120)
    def poly(c,*coords):
        ink.polygon([pt(*p) for p in coords],c)
    def line(c,*coords):
        ink.line([pt(*p) for p in coords],c)
    def ellipse(c,a,b,w,h):
        ink.ellipse([pt(a-w,b-h),pt(a+w,b+h)],c)
    ellipse(1,0,-5,59,5)
    ellipse(1,0,-43,26,12)
    ellipse(4,0,-43,23,10)
    ellipse(1,0,-43,21,8)
    line(3,(-15,-51),(-9,-53),(9,-53),(14,-51))
    for s in (-1,1):
        def side(a,b):
            return s*a,b
        poly(1,(0,-5),side(44,-6),side(43,-32),side(32,-41),(0,-36))
        poly(dark,(0,-8),side(44,-8),side(40,-32),side(31,-39),(0,-31))
        poly(mid,(0,-16),side(34,-23),side(39,-32),side(29,-38),(0,-31))
        line(light,side(14,-33),side(30,-38),side(37,-33))
        ellipse(1,s*23,-44,7,6)
        ellipse(mid,s*23,-44,5,5)
        ellipse(light,s*23,-46,4,2)
        line(2,side(21,-47),side(24,-47))
        poly(1,side(36,-4),side(59,-4),side(59,-28),side(55,-33),side(40,-33),side(36,-29))
        line(4,side(37,-6),side(37,-28),side(41,-32),side(54,-32),side(58,-28),side(58,-7))
        line(3,side(41,-31),side(49,-31))
        for a in (40,49,54):
            line(4,side(a,-28),side(a,-20))
        line(3,side(34,-17),side(54,-17))
    poly(1,(-57,-8),(-36,-22),(36,-22),(57,-8),(51,0),(-51,0))
    poly(dark,(-54,-8),(-34,-20),(34,-20),(54,-8),(49,-4),(-49,-4))
    poly(mid,(-48,-9),(-32,-20),(32,-20),(48,-9))
    line(light,(-44,-10),(-32,-19),(32,-19),(44,-10))
    poly(1,(-12,-10),(-20,-39),(-12,-45),(12,-45),(20,-39),(12,-10))
    poly(dark,(-10,-9),(-18,-39),(-11,-43),(11,-43),(18,-39),(10,-9))
    poly(mid,(-7,-9),(-15,-38),(-10,-42),(10,-42),(15,-38),(7,-9))
    line(light,(-8,-12),(-14,-37),(-10,-41),(10,-41))
    line(2,(-13,-37),(-10,-40),(2,-40))
    line(2,(-37,-9),(18,-9))
    line(light,(-45,-4),(45,-4))
    poly(2,(0,-36),(3,-30),(10,-29),(5,-24),(6,-17),(0,-21),(-6,-17),(-5,-24),(-10,-29),(-3,-30))


def driver(name,x,y,size,width,base,paint):
    img=faces.ART[name]()
    if name=='dusty':
        d=ImageDraw.Draw(img)
        d.line((16,27,47,27),1,width=2)
        for u in (18,34):
            d.rounded_rectangle((u,26,u+11,32),3,1)
            d.line((u+2,30,u+5,27),3)
            d.point((u+4,28),2)
        for v in range(50,64):
            for u in range(64):
                if img.getpixel((u,v))==9:
                    img.putpixel((u,v),2)
    img=img.resize((size,size),Image.Resampling.NEAREST)
    mask=img.point([0 if i==faces.BG else 255 for i in range(256)],'L')
    img=Image.frombytes('L',img.size,img.tobytes())
    front.paste(img,(x-size//2,y),mask)
    kart(x,base,width,paint)


def compose(font):
    skyline()
    for x in list(range(63))+list(range(257,320)):
        offset=round(math.sin(x/15)*4)
        for y in range(48,80):
            ink.point((x,y+offset),2 if (x//9+y//8)%2 else 1)
    logo('WACKY',7,[10,10,9,9,7,8,8,7,6])
    logo('CART',47,[15,15,14,14,12,13,13,12,11])
    for x,y in ((13,28),(302,12),(265,45),(63,80),(102,44),(47,9)):
        ink.line((x-4,y,x+4,y),2)
        ink.line((x,y-4,x,y+4),2)
        ink.rectangle((x-1,y-1,x+1,y+1),2)
    driver('jeff',48,88,48,84,160,11)
    driver('bonnie',272,92,52,90,172,11)
    driver('dusty',160,84,74,122,200,8)
    driver('kip',68,158,29,48,201,8)
    for i,ch in enumerate('PRESS START'):
        for y,row in enumerate(font[ord(ch)-32]):
            for x,c in enumerate(row):
                if c==15:
                    ink.point((106+i*10+x,208+y),2)
    for x,s in ((96,-1),(223,1)):
        for j in range(4):
            u=x+s*j*11
            ink.polygon([(u,211),(u+5*s,207),(u+10*s,207),(u+5*s,211),
                         (u+10*s,215),(u+5*s,215)],9-j)


def emit(arr,lines,font):
    compose(font)
    tiles={}
    def entry(im,x,y,palette):
        key=tuple(sum(im.getpixel((x+i,y+j))<<((7-i)*4) for i in range(8)) for j in range(8))
        return tiles.setdefault(key,len(tiles)) | (palette<<13)
    top=[]
    for y in range(0,224,8):
        for x in range(0,320,8):
            line=0 if y<88 or y>=208 else 2 if x>=224 or (y>=160 and x<96) else 1
            top.append(entry(front,x,y,line))
    city=[entry(back,x%256,y,3) for y in range(0,224,8) for x in range(0,512,8)]
    assert len(tiles)<=1536
    arr('u16','title_map[40*28]',top)
    arr('u16','city_map[64*28]',city)
    arr('u16','title_palette[64]',sum(PALETTES,[]))
    arr('u32','title_tiles[]',[f'0x{v:08x}UL' for t in tiles for v in t])
    print(len(tiles),'title tiles')
