from PIL import Image
S = 48
K, W, P = 0, 1, 2          # black, white, the car's colour (pink)
img = [[K] * S for _ in range(S)]


def span(y, x0, x1, c):
    """left-half columns x0..x1 (0..23), mirrored onto the right half"""
    for x in range(x0, x1 + 1):
        img[y][x] = c
        img[y][S - 1 - x] = c


# hat crown, a crease at the top
for y, x0 in ((3, 15), (4, 14), (5, 13), (6, 12), (7, 12), (8, 12), (9, 12), (10, 12), (11, 12), (12, 12)):
    span(y, x0, 23, P)
for y in (3, 4, 5):
    span(y, 23, 23, K)
span(6, 22, 22, K)
# rhinestone hat band
for x in range(12, 24):
    span(11, x, x, W if x % 2 == 0 else K)
span(12, 12, 23, K)
# brim, turned up at the ends
for y, x0, x1 in ((8, 1, 3), (9, 1, 5), (10, 2, 8), (11, 2, 11), (12, 3, 11), (13, 4, 23), (14, 6, 23), (15, 9, 23), (16, 13, 23)):
    span(y, x0, x1, P)
span(12, 3, 11, P)
# face
for y, x0 in ((17, 14), (18, 13)) + tuple((y, 12) for y in range(19, 28)) + ((28, 13), (29, 13), (30, 13), (31, 14), (32, 16), (33, 18)):
    span(y, x0, 23, W)
for y in range(17, 25):                      # sideburns
    span(y, 12 if y > 18 else 13 if y == 18 else 14, 13 if y > 18 else 14, K)
span(19, 16, 20, K)                          # eyebrows
span(18, 17, 18, K)
for y in (21, 22, 23):                       # eyes
    span(y, 18, 19, K)
span(21, 19, 19, W)                          # a glint
span(25, 23, 23, K)                          # nose
# handlebar moustache, curled up at the ends
span(26, 18, 23, K)
span(27, 14, 23, K)
span(28, 12, 20, K)
span(27, 12, 13, K)
span(26, 11, 12, K)
span(25, 10, 11, K)
span(24, 10, 10, K)
# a big toothy grin
span(29, 18, 23, K)
span(30, 18, 18, K)
span(30, 19, 23, W)
span(30, 21, 21, K)
span(31, 19, 23, K)
# chin line and neck
span(33, 17, 17, K)
span(34, 18, 23, K)
for y in (35, 36):
    span(y, 20, 23, W)
    span(y, 19, 19, K)
# the suit, a white shirt V, lapels, rhinestones
for y, x0 in ((37, 9), (36, 13), (38, 6), (39, 4)) + tuple((y, 3) for y in range(40, 48)):
    span(y, x0, 23, P)
for y in range(37, 48):
    vx = 19 + (y - 37) // 3
    span(y, min(vx, 23), 23, W)
    lap = 19 - (y - 36) // 2                 # lapel edge
    if lap >= 3:
        span(y, lap, lap, K)
    if min(vx, 23) - 1 >= 0:
        span(y, min(vx, 23) - 1, min(vx, 23) - 1, K)
for y in range(37, 48):
    for x in range(3, 23):
        if img[y][x] == P and (x + 2 * y) % 5 == 0 and x % 2 == 1:
            span(y, x, x, W)
# collar points
span(37, 16, 18, W)
span(38, 17, 18, W)
span(36, 17, 18, K)
# bolo tie: a pink stone on a black string
span(39, 23, 23, K)
span(40, 22, 22, K)
span(40, 23, 23, P)
span(41, 23, 23, K)
for y in range(42, 48):
    span(y, 23, 23, K)
for y in (35, 36):                           # the neck, over the suit's top row
    span(y, 20, 23, W)
    span(y, 19, 19, K)
# sparkles in the air: little four-point stars
for cx, cy in ((5, 5), (42, 4), (44, 25), (3, 27)):
    for d in (-2, -1, 0, 1, 2):
        img[cy][cx + d] = W
        img[cy + d][cx] = W
if __name__ == "__main__":
    pal = [(0, 0, 0), (255, 255, 255), (240, 80, 170)]
    im = Image.new("RGB", (S, S))
    for y, r in enumerate(img):
        for x, c in enumerate(r):
            im.putpixel((x, y), pal[c])
    im.resize((S * 8, S * 8), Image.NEAREST).save("/Users/eeaglstun/Documents/dev/OpenEmu-Silicon/_games/nes/nes-racing/build/art/cowboy2.png")
