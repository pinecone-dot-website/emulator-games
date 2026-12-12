#!/usr/bin/env python3
"""Close-up driver faces for the Genesis select screen: 64x64, 16 colours per palette line.

The designs follow the NES portraits (nes/wacky-cart/tools/portraits.py), drawn closer in
and shaded with Genesis colours. Two drivers share each palette line: Dusty and Jeff use
FACE_PALETTES[0], Kip and Bonnie use FACE_PALETTES[1]. Light comes from the upper left.
Run directly to write a 4x review sheet to build/faces.png.
"""
from pathlib import Path
from PIL import Image, ImageDraw

S = 64
# Shared indices on both lines.
BG, INK, WHITE, LIGHT, GREY, SKIN, SKIN_DK = 14, 1, 2, 3, 4, 5, 6
# Line 0 (Dusty, Jeff).
BROWN, PINK, PINK_MID, PINK_DK, LIME, LIME_MID, LIME_DK = 7, 8, 9, 10, 11, 12, 13
# Line 1 (Kip, Bonnie).
TONGUE, FUR, FUR_MID, FUR_DK, BLUE, BLUE_MID, BLUE_DK = 7, 8, 9, 10, 11, 12, 13
SPARKLE = 15
# Genesis CRAM words, 0BGR with even channel values.
FACE_PALETTES = [
    [0x000, 0x202, 0xeee, 0xaaa, 0x666, 0x8ae, 0x48a, 0x026,
     0xece, 0xc6e, 0x828, 0x8ea, 0x2c4, 0x262, 0x202, 0xeec],
    [0x000, 0x202, 0xeee, 0xaaa, 0x666, 0x8ae, 0x48a, 0x86e,
     0x8ce, 0x28e, 0x04a, 0xea8, 0xe64, 0x842, 0x202, 0xeec],
]
LINE = {'dusty': 0, 'jeff': 0, 'kip': 1, 'bonnie': 1}
DRIVERS = ('dusty', 'jeff', 'kip', 'bonnie')
SHADES = {PINK_MID: (PINK, PINK_DK), LIME_MID: (LIME, LIME_DK), WHITE: (WHITE, LIGHT),
          LIGHT: (WHITE, GREY), SKIN: (SKIN, SKIN_DK), FUR_MID: (FUR, FUR_DK),
          BLUE_MID: (BLUE, BLUE_DK), BROWN: (BROWN, INK), GREY: (LIGHT, INK)}


class Filled:
    """ImageDraw on a mask, filling shapes unless told otherwise."""
    def __init__(self, draw):
        self.draw = draw

    def __getattr__(self, name):
        method = getattr(self.draw, name)
        return lambda *a, **k: method(*a, **{'fill': 1, **k})


class Face:
    def __init__(self):
        self.im = Image.new('P', (S, S), BG)
        self.px = self.im.load()

    def mask(self, draw):
        m = Image.new('1', (S, S), 0)
        draw(Filled(ImageDraw.Draw(m)))
        return m.load()

    def shape(self, draw, colour, outline=True, shade=2, highlight=True):
        """Paint a shape drawn into a mask; shade its lower-right rim, light its upper left,
        and ink its edge."""
        m = self.mask(draw)
        inside = lambda x, y: 0 <= x < S and 0 <= y < S and m[x, y]
        light, dark = SHADES.get(colour, (colour, colour))
        for y in range(S):
            for x in range(S):
                if not m[x, y]:
                    continue
                c = colour
                if shade and not inside(x + shade, y + shade):
                    c = dark
                elif highlight and shade and not inside(x - shade - 1, y - shade - 1):
                    c = light
                if outline and not all(inside(x + dx, y + dy) or not (0 <= x + dx < S and 0 <= y + dy < S)
                                       for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))):
                    c = INK
                self.px[x, y] = c

    def flat(self, draw, colour):
        self.shape(draw, colour, outline=False, shade=0)

    def dot(self, x, y, c):
        if 0 <= x < S and 0 <= y < S:
            self.px[x, y] = c

    def sparkle(self, x, y, r=2):
        for d in range(-r, r + 1):
            self.dot(x + d, y, SPARKLE if d else WHITE)
            self.dot(x, y + d, SPARKLE if d else WHITE)

    def mirror(self, pts):
        """A polygon's left-half points plus their reflection, for symmetric outlines."""
        return pts + [(S - 1 - x, y) for x, y in reversed(pts)]


def dusty():
    f = Face()
    for x, y in ((6, 8), (57, 6), (59, 34), (4, 38)):
        f.sparkle(x, y)
    # suit, shirt, lapels, bolo
    f.shape(lambda d: d.polygon(f.mirror([(0, 63), (2, 54), (14, 49), (26, 48)])), PINK_MID)
    f.shape(lambda d: d.polygon([(24, 48), (40, 48), (36, 63), (28, 63)]), WHITE)
    for side in (1, -1):
        cx = 31.5
        pts = [(cx - side * 8, 48), (cx - side * 3, 63), (cx - side * 9, 63), (cx - side * 14, 50)]
        f.shape(lambda d, pts=pts: d.polygon(pts), PINK_DK, shade=0)
    for x in range(1, 63):
        for y in range(52, 64):
            if f.px[x, y] == PINK_MID and (x * 3 + y * 5) % 11 == 0:
                f.dot(x, y, SPARKLE)
    for y in range(50, 64):
        f.dot(31, y, INK); f.dot(32, y, INK)
    f.shape(lambda d: d.ellipse((28, 51, 35, 56)), PINK_MID, shade=1)
    f.dot(30, 52, WHITE)
    # neck, ears, face
    f.shape(lambda d: d.rectangle((24, 40, 39, 50)), SKIN, shade=2)
    f.shape(lambda d: d.ellipse((9, 25, 17, 37)), SKIN)
    f.shape(lambda d: d.ellipse((46, 25, 54, 37)), SKIN)
    f.shape(lambda d: d.chord((13, 10, 50, 52), 0, 360), SKIN, shade=3)
    # sideburns
    f.flat(lambda d: d.polygon([(14, 21), (18, 21), (18, 37), (15, 34)]), BROWN)
    f.flat(lambda d: d.polygon([(49, 21), (45, 21), (45, 37), (48, 34)]), BROWN)
    # brows, eyes with whites and a glint
    for cx in (24, 39):
        f.flat(lambda d, cx=cx: d.polygon([(cx - 5, 25), (cx + 4, 23), (cx + 5, 25), (cx - 4, 26)]), BROWN)
        f.flat(lambda d, cx=cx: d.ellipse((cx - 4, 27, cx + 4, 32)), WHITE)
        f.flat(lambda d, cx=cx: d.ellipse((cx - 1, 27, cx + 3, 32)), INK)
        f.dot(cx, 28, WHITE)
    # nose
    f.shape(lambda d: d.ellipse((28, 29, 35, 37)), SKIN, shade=1)
    # the handlebar moustache, curling up at the ends
    f.shape(lambda d: d.polygon([(31, 36), (24, 36), (16, 39), (11, 36), (10, 32), (13, 31), (12, 35),
                                 (16, 37), (22, 40), (31, 41), (41, 40), (47, 37), (51, 35), (50, 31),
                                 (53, 32), (52, 36), (47, 39), (39, 36)]), BROWN, shade=1)
    # a big toothy grin
    f.shape(lambda d: d.chord((21, 37, 42, 49), 0, 180), INK, shade=0)
    f.flat(lambda d: d.rectangle((23, 43, 40, 45)), WHITE)
    for x in (26, 29, 34, 37):
        f.dot(x, 44, LIGHT); f.dot(x, 45, LIGHT)
    f.dot(31, 44, LIGHT); f.dot(32, 44, LIGHT)
    # the hat: a crown with a crease, a rhinestone band and a brim turned up at the ends
    f.shape(lambda d: d.polygon(f.mirror([(15, 21), (17, 6), (22, 2), (29, 4), (31, 7)])), PINK_MID, shade=3)
    f.flat(lambda d: d.line((31, 5, 31, 12), fill=1), PINK_DK)
    f.flat(lambda d: d.line((32, 5, 32, 12), fill=1), PINK_DK)
    f.flat(lambda d: d.rectangle((16, 14, 47, 17)), INK)
    for x in range(17, 47, 3):
        f.dot(x, 15, WHITE); f.dot(x + 1, 16, SPARKLE)
    f.shape(lambda d: d.polygon([(0, 10), (4, 14), (12, 19), (24, 21), (40, 21), (52, 19), (60, 14),
                                 (63, 10), (63, 15), (58, 21), (50, 25), (32, 26), (14, 25),
                                 (5, 21), (0, 15)]), PINK_MID)
    return f.im


def jeff():
    f = Face()
    # racing jacket, open on his ribs, with stripes on the shoulders
    f.shape(lambda d: d.polygon(f.mirror([(0, 63), (1, 55), (12, 49), (24, 47)])), LIME_MID)
    f.flat(lambda d: d.polygon([(22, 48), (41, 48), (38, 63), (25, 63)]), INK)
    for y in (51, 55, 59):
        f.shape(lambda d, y=y: d.chord((22, y, 41, y + 6), 180, 360), WHITE, shade=0)
    f.flat(lambda d: d.rectangle((30, 48, 33, 63)), WHITE)
    for x0 in (4, 56):
        f.flat(lambda d, x0=x0: d.rectangle((x0, 53, x0 + 3, 63)), WHITE)
    # neck vertebrae
    for y in (40, 44):
        f.shape(lambda d, y=y: d.rounded_rectangle((26, y, 37, y + 3), 1), WHITE, shade=1)
    # the skull: a big cranium and a narrower jaw
    f.shape(lambda d: d.rounded_rectangle((20, 31, 43, 46), 5), WHITE, shade=2)
    f.shape(lambda d: d.ellipse((10, 6, 53, 42)), WHITE, shade=3)
    # cheekbones
    f.flat(lambda d: d.line((14, 31, 18, 34), fill=1), GREY)
    f.flat(lambda d: d.line((49, 31, 45, 34), fill=1), GREY)
    # big eye sockets with a pinpoint glow
    for cx in (22, 41):
        f.shape(lambda d, cx=cx: d.ellipse((cx - 7, 19, cx + 6, 31)), INK, shade=0, outline=False)
        f.dot(cx + 1, 23, WHITE); f.dot(cx + 2, 23, WHITE); f.dot(cx + 1, 24, WHITE); f.dot(cx + 2, 24, LIGHT)
    # nose: an upside-down heart
    f.flat(lambda d: d.polygon([(28, 31), (31, 32), (32, 32), (35, 31), (35, 34), (31, 38), (28, 34)]), INK)
    # the grin: a row of teeth between the jaws
    f.flat(lambda d: d.rectangle((20, 38, 43, 43)), INK)
    for x in range(21, 43):
        if (x - 21) % 4 != 3:
            f.dot(x, 39, WHITE); f.dot(x, 40, WHITE if x % 4 else LIGHT)
            f.dot(x, 42, LIGHT); f.dot(x, 41, WHITE)
    f.flat(lambda d: d.line((20, 41, 43, 41), fill=1), INK)
    # cap: a dome in the kart colour, panel seams, a button, and a brim across the brow
    f.shape(lambda d: d.chord((9, -2, 54, 30), 180, 360), LIME_MID, shade=3)
    f.flat(lambda d: d.ellipse((29, 0, 34, 3)), LIME)
    for x in (20, 43):
        f.flat(lambda d, x=x: d.line((x, 3, 31 if x < 31 else 32, 14), fill=1), LIME_DK)
    f.shape(lambda d: d.polygon([(6, 15), (14, 12), (32, 11), (50, 12), (58, 15), (54, 19), (32, 18),
                                 (10, 19)]), LIME_MID, shade=1)
    f.flat(lambda d: d.polygon([(14, 20), (32, 19), (50, 20), (46, 22), (18, 22)]), GREY)
    # the badge: a white J
    for x, y in ((29, 4), (30, 4), (31, 4), (32, 4), (33, 4), (31, 5), (32, 5), (31, 6), (32, 6),
                 (31, 7), (32, 7), (31, 8), (32, 8), (30, 9), (31, 9), (28, 8), (29, 9)):
        f.dot(x + 1, y, WHITE)
    return f.im


def kip():
    f = Face()
    # a little striped sweater
    f.shape(lambda d: d.polygon(f.mirror([(2, 63), (5, 55), (16, 50), (26, 49)])), WHITE)
    for y in (54, 55, 60, 61):
        for x in range(64):
            if f.px[x, y] in (WHITE, LIGHT):
                f.dot(x, y, INK)
    # a collar with studs
    f.shape(lambda d: d.rounded_rectangle((18, 45, 45, 50), 2), BLUE_MID if False else WHITE, shade=1)
    for x in (21, 26, 31, 32, 37, 42):
        f.dot(x, 47, INK); f.dot(x, 48, INK)
    # ears: enormous triangles flaring out sideways, light inside
    for side in (0, 1):
        sx = lambda x: x if side == 0 else S - 1 - x
        outer = [(sx(0), 0), (sx(22), 11), (sx(16), 30)]
        inner = [(sx(4), 4), (sx(18), 12), (sx(14), 25)]
        f.shape(lambda d, p=outer: d.polygon(p), FUR_MID)
        f.flat(lambda d, p=inner: d.polygon(p), FUR)
        f.flat(lambda d, p=[(sx(7), 7), (sx(15), 12), (sx(13), 21)]: d.polygon(p), TONGUE)
    # the head, apple-domed
    f.shape(lambda d: d.ellipse((12, 8, 51, 48)), FUR_MID, shade=3)
    # a pale blaze down the forehead
    f.flat(lambda d: d.polygon([(29, 10), (34, 10), (33, 24), (30, 24)]), FUR)
    # huge bulging eyes, set wide, looking a little inward
    for cx, look in ((21, 2), (42, -2)):
        f.shape(lambda d, cx=cx: d.ellipse((cx - 8, 20, cx + 7, 35)), WHITE, shade=2)
        f.flat(lambda d, cx=cx, look=look: d.ellipse((cx - 4 + look, 23, cx + 4 + look, 33)), INK)
        f.dot(cx + look + 1, 25, WHITE); f.dot(cx + look + 2, 25, WHITE); f.dot(cx + look + 1, 26, WHITE)
        f.dot(cx + look - 2, 31, GREY)
    # worried brows
    f.flat(lambda d: d.line((14, 18, 25, 16), fill=1), FUR_DK)
    f.flat(lambda d: d.line((49, 18, 38, 16), fill=1), FUR_DK)
    # a tiny pointed muzzle: white, a button nose, a little w mouth and a tongue
    f.shape(lambda d: d.ellipse((23, 32, 40, 47)), WHITE, shade=2)
    f.shape(lambda d: d.rounded_rectangle((28, 33, 35, 37), 2), INK, shade=0, outline=False)
    f.dot(29, 34, GREY)
    f.flat(lambda d: d.line((31, 38, 32, 40), fill=1), INK)
    f.flat(lambda d: d.line((26, 40, 29, 42, 31, 40, 32, 40, 34, 42, 37, 40), fill=1), INK)
    f.shape(lambda d: d.chord((29, 40, 34, 46), 0, 180), TONGUE, shade=0)
    return f.im


def bonnie():
    f = Face()
    # the ponytail swinging out behind, to her left (our right)
    f.shape(lambda d: d.polygon([(42, 14), (52, 12), (60, 15), (63, 22), (62, 31), (58, 26), (56, 33),
                                 (53, 25), (46, 22)]), BLUE_MID)
    for a, b in (((50, 15), (59, 24)), ((48, 18), (55, 28))):
        f.flat(lambda d, a=a, b=b: d.line(a + b, fill=1), BLUE_DK)
    # her jersey, a white collar, a 7 on her chest
    f.shape(lambda d: d.polygon(f.mirror([(1, 63), (3, 55), (14, 50), (25, 48)])), BLUE_MID)
    f.shape(lambda d: d.polygon([(23, 48), (40, 48), (36, 54), (27, 54)]), WHITE, shade=1)
    f.flat(lambda d: d.polygon([(27, 49), (36, 49), (33, 52), (30, 52)]), SKIN_DK)
    for x0, y0, x1, y1 in ((41, 54, 50, 56), (47, 56, 50, 58), (45, 58, 48, 61), (43, 61, 46, 63)):
        f.flat(lambda d, r=(x0, y0, x1, y1): d.rectangle(r), WHITE)
    # neck, hair down both sides, the face
    f.shape(lambda d: d.rectangle((25, 40, 38, 49)), SKIN)
    f.shape(lambda d: d.rounded_rectangle((11, 16, 52, 46), 6), BLUE_MID, shade=2)
    f.shape(lambda d: d.ellipse((15, 13, 48, 49)), SKIN, shade=3)
    # bangs under the helmet, jagged
    f.shape(lambda d: d.polygon([(13, 16), (50, 16), (49, 24), (45, 20), (42, 25), (38, 20), (34, 24),
                                 (30, 19), (26, 24), (22, 19), (18, 25), (15, 21), (14, 30)]), BLUE_MID, shade=1)
    # a shiner round her right eye (our left)
    f.flat(lambda d: d.ellipse((15, 25, 28, 36)), BLUE_DK)
    f.flat(lambda d: d.ellipse((16, 26, 27, 35)), BLUE_MID)
    # eyes, lashes flicking out; brows, hers raised
    for cx in (22, 41):
        f.flat(lambda d, cx=cx: d.ellipse((cx - 4, 28, cx + 3, 33)), WHITE)
        f.flat(lambda d, cx=cx: d.ellipse((cx - 2, 28, cx + 2, 33)), INK)
        f.dot(cx - 1, 29, WHITE)
    f.flat(lambda d: d.line((16, 28, 14, 26), fill=1), INK)
    f.flat(lambda d: d.line((47, 28, 49, 26), fill=1), INK)
    f.flat(lambda d: d.line((17, 25, 26, 25), fill=1), INK)
    f.flat(lambda d: d.line((37, 23, 41, 22, 46, 23), fill=1), INK)
    # nose, a lopsided smirk with the mouthguard showing at the high corner
    f.flat(lambda d: d.line((31, 33, 30, 37, 32, 37), fill=1), SKIN_DK)
    f.flat(lambda d: d.line((25, 42, 33, 42, 38, 40, 40, 38), fill=1), INK)
    f.flat(lambda d: d.rectangle((33, 41, 37, 42)), BLUE)
    f.flat(lambda d: d.line((33, 43, 37, 41), fill=1), INK)
    # the derby helmet: a dome, a black rim, a white jammer's star
    f.shape(lambda d: d.chord((10, 0, 53, 34), 180, 360), BLUE_MID, shade=3)
    f.flat(lambda d: d.rectangle((10, 15, 53, 17)), INK)
    star = [(31.5, 2), (34, 8), (40, 8), (35, 11), (37, 16), (31.5, 13), (26, 16), (28, 11), (23, 8), (29, 8)]
    f.shape(lambda d: d.polygon(star), WHITE, shade=1)
    return f.im


ART = {'dusty': dusty, 'jeff': jeff, 'kip': kip, 'bonnie': bonnie}


def rgb(word):
    return tuple(((word >> s) & 15) * 17 for s in (0, 4, 8))


def faces():
    """{driver: 64 rows of 64 palette indices}."""
    out = {}
    for name in DRIVERS:
        im = ART[name]()
        out[name] = [[im.getpixel((x, y)) for x in range(S)] for y in range(S)]
    return out


def sheet(path, scale=4):
    data = faces()
    im = Image.new('RGB', (S * 4 * scale + 3 * 8, S * scale), (40, 40, 40))
    for i, name in enumerate(DRIVERS):
        pal = FACE_PALETTES[LINE[name]]
        for y, row in enumerate(data[name]):
            for x, c in enumerate(row):
                x0 = i * (S * scale + 8) + x * scale
                im.paste(rgb(pal[c]), (x0, y * scale, x0 + scale, y * scale + scale))
    im.save(path)


if __name__ == '__main__':
    out = Path(__file__).resolve().parents[1] / 'build/faces.png'
    out.parent.mkdir(exist_ok=True)
    sheet(out)
    print(out)
