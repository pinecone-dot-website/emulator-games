"""Driver portraits for the select screen: 48x48, three colours (0 black, 1 white, 2 the
driver's kart colour), hand-placed pixel by pixel."""
S = 48
K, W, P = 0, 1, 2          # black, white, the kart's colour


def cowboy():
    """Dusty, the rhinestone cowboy: a pink hat with a rhinestone band, a handlebar
    moustache, a toothy grin, a studded suit and a bolo tie, and sparkles in the air."""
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

    return img


def jeff():
    """Jeff, a skeleton: a lime cap, big eye sockets with a glint, a toothy grin, his ribs
    showing through an open racing jacket."""
    img = [[K] * S for _ in range(S)]

    def span(y, x0, x1, c):
        for x in range(x0, x1 + 1):
            img[y][x] = c
            img[y][S - 1 - x] = c

    # the skull
    for y, x0 in ((10, 15), (11, 13), (12, 12), (13, 11)) + tuple((y, 10) for y in range(14, 24)) + \
            ((24, 11), (25, 12), (26, 13), (27, 14)):
        span(y, x0, 23, W)
    # cap: a dome in the kart colour and a brim across the brow, a button on top
    for y, x0 in ((3, 17), (4, 14), (5, 12), (6, 11), (7, 10), (8, 10), (9, 10), (10, 10), (11, 10)):
        span(y, x0, 23, P)
    span(2, 22, 23, P)
    span(12, 9, 23, P)                       # the brim, out toward us: deepest in the middle
    span(13, 10, 23, P)
    span(14, 13, 23, P)
    span(15, 16, 23, K)                      # its shadow
    for y in range(4, 12):                   # panel seams
        span(y, 17, 17, K)
    # eye sockets: big and round, a glint in each
    for y, x0, x1 in ((16, 15, 19), (17, 14, 20), (18, 14, 20), (19, 14, 20), (20, 14, 20), (21, 15, 19)):
        span(y, x0, x1, K)
    span(17, 18, 19, W)
    span(18, 19, 19, W)
    # nose: an upside-down heart
    span(23, 21, 23, K)
    span(24, 22, 23, K)
    span(25, 23, 23, K)
    # cheekbones
    span(22, 11, 12, K)
    span(23, 12, 12, K)
    # the grin: a row of teeth between the jaws
    span(27, 15, 23, K)
    for x in range(15, 24):
        span(28, x, x, K if x % 3 == 0 else W)
        span(29, x, x, K if x % 3 == 0 else W)
    span(30, 15, 23, K)
    span(31, 16, 23, W)                      # the jaw
    span(32, 18, 23, W)
    span(31, 15, 15, K)
    # neck bones
    for y in (34, 36):
        span(y, 21, 23, W)
    # racing jacket in the kart colour, open on his ribs
    for y, x0 in ((37, 13), (38, 9), (39, 6), (40, 4)) + tuple((y, 3) for y in range(41, 48)):
        span(y, x0, 23, P)
    for y in range(38, 48):
        inner = 17 + (y - 38) // 4           # the jacket's edge, opening downward
        span(y, inner, 23, K)
        span(y, inner - 1, inner - 1, W)     # a white piping on the edge
    for y in (40, 43, 46):                   # ribs, curving down from the breastbone
        span(y, 19, 23, W)
        span(y + 1, 18, 18, W)
    for y in range(38, 48):                  # the breastbone
        span(y, 23, 23, W)
    # a racing stripe on the jacket's shoulders
    for y in range(39, 48):
        span(y, 8, 9, W)
    # the cap's badge: a white J (not mirrored)
    for x, y in ((25, 6), (26, 6), (27, 6), (26, 7), (26, 8), (26, 9), (25, 9), (24, 9), (24, 8)):
        img[y][x] = W
    return img


def kip():
    """Kip, a chihuahua: an apple-domed head, enormous ears flaring out sideways, huge
    bulging eyes, a tiny pointed muzzle, and a little striped sweater."""
    img = [[K] * S for _ in range(S)]

    def span(y, x0, x1, c):
        for x in range(max(0, x0), x1 + 1):
            img[y][x] = c
            img[y][S - 1 - x] = c

    def tri(p0, p1, p2, c):
        """fill a triangle in the left half (mirrored)"""
        (ax, ay), (bx, by), (cx, cy) = p0, p1, p2
        for y in range(S):
            for x in range(24):
                px, py = x + 0.5, y + 0.5
                d1 = (px - bx) * (ay - by) - (ax - bx) * (py - by)
                d2 = (px - cx) * (by - cy) - (bx - cx) * (py - cy)
                d3 = (px - ax) * (cy - ay) - (cx - ax) * (py - ay)
                if not ((d1 < 0 or d2 < 0 or d3 < 0) and (d1 > 0 or d2 > 0 or d3 > 0)):
                    span(y, x, x, c)

    # ears: big triangles flaring out from the top of the head, white inside
    tri((0, 2), (14, 6), (11, 22), P)
    tri((4, 6), (11, 8), (10, 18), W)
    # the head, apple-domed, in the kart colour (his fur)
    for y, x0 in ((7, 18), (8, 15), (9, 13), (10, 12), (11, 11)) + tuple((y, 10) for y in range(12, 25)) + \
            ((25, 11), (26, 12), (27, 13), (28, 15), (29, 17)):
        span(y, x0, 23, P)
    span(9, 22, 23, W)                       # a pale blaze down the forehead
    span(10, 22, 23, W)
    span(11, 23, 23, W)
    # huge bulging eyes, set wide
    for y, x0, x1 in ((13, 13, 18), (14, 12, 19), (15, 11, 20), (16, 11, 20), (17, 11, 20), (18, 11, 20),
                      (19, 11, 20), (20, 12, 19), (21, 13, 18)):
        span(y, x0, x1, K)
    for y, x0, x1 in ((14, 13, 18), (15, 12, 19), (16, 12, 19), (17, 12, 19), (18, 12, 19), (19, 12, 19),
                      (20, 13, 18)):
        span(y, x0, x1, W)
    for y, x0, x1 in ((15, 15, 18), (16, 14, 19), (17, 14, 19), (18, 14, 19), (19, 15, 18)):
        span(y, x0, x1, K)                   # pupils, looking a little in
    span(16, 17, 17, W)                      # glints
    span(15, 13, 13, K)                      # worried brows
    span(12, 14, 17, K)
    # a tiny pointed muzzle: white, a black button nose, a small mouth, a tongue
    for y, x0 in ((21, 21), (22, 20), (23, 19), (24, 18), (25, 18), (26, 18), (27, 19), (28, 20), (29, 21)):
        span(y, x0, 23, W)
    span(22, 22, 23, K)
    span(23, 21, 23, K)
    span(24, 23, 23, K)
    span(26, 20, 21, K)                      # the mouth, a little w
    span(25, 20, 20, K)
    span(27, 22, 23, K)
    span(28, 23, 23, P)                      # tongue
    # a skinny neck and a white collar with black studs
    for y in (30, 31):
        span(y, 18, 23, P)
    span(32, 16, 23, W)
    span(33, 16, 23, W)
    for x in (17, 20, 23):
        span(32, x, x, K)
    # a little white sweater with black stripes, and his paws
    for y, x0 in ((34, 13), (35, 10), (36, 9)) + tuple((y, 8) for y in range(37, 48)):
        span(y, x0, 23, W)
    for y in (37, 38, 42, 43):
        span(y, 9, 23, K)
    span(34, 21, 23, W)
    for y in range(44, 48):                  # paws on the wheel, peeking up
        span(y, 14, 18, P)
    return img


def bonnie():
    """Bonnie Bruiser, a roller-derby queen: a derby helmet with a jammer's star, hair dyed in
    the kart colour with a ponytail swinging out to one side, a shiner, a smirk with a
    mouthguard, a jersey with a 7. Only partly mirrored: the ponytail, shiner, brow and smirk
    are hers alone."""
    img = [[K] * S for _ in range(S)]

    def span(y, x0, x1, c):
        for x in range(max(0, x0), x1 + 1):
            img[y][x] = c
            img[y][S - 1 - x] = c

    def px(x, y, c):
        img[y][x] = c

    # the ponytail (behind): a swoosh out to her left (our right), strands in black
    for y, x0, x1 in ((12, 34, 38), (13, 35, 41), (14, 36, 43), (15, 37, 44), (16, 38, 45), (17, 39, 46),
                      (18, 40, 46), (19, 41, 46), (20, 42, 46), (21, 43, 46), (22, 43, 45), (23, 44, 45),
                      (24, 45, 45)):
        for x in range(x0, x1 + 1):
            px(x, y, P)
    for y, x in ((14, 39), (15, 40), (16, 41), (17, 42), (18, 43), (19, 44), (16, 44), (17, 45)):
        px(x, y, K)
    # hair down both sides of her face
    for y, x0 in tuple((y, 9) for y in range(15, 27)) + ((27, 10), (28, 11)):
        span(y, x0, 11, P)
    # the face
    for y, x0 in ((17, 12), (18, 12)) + tuple((y, 12) for y in range(19, 26)) + ((26, 13), (27, 13), (28, 14),
                                                                                 (29, 15), (30, 16), (31, 18)):
        span(y, x0, 23, W)
    span(19, 12, 12, P)                      # hair over the edges of her face
    span(20, 12, 12, P)
    # bangs under the helmet, jagged
    span(15, 11, 23, P)
    span(16, 12, 23, P)
    for x in range(13, 24, 3):
        span(17, x, x + 1, P)
    # the helmet: a dome in the kart colour, a black rim, a white jammer's star
    for y, x0 in ((2, 18), (3, 15), (4, 13), (5, 12), (6, 11), (7, 10)) + tuple((y, 9) for y in range(8, 14)):
        span(y, x0, 23, P)
    span(14, 9, 23, K)
    for y, x0, x1 in ((4, 23, 23), (5, 22, 23), (6, 17, 23), (7, 18, 23), (8, 19, 23), (9, 20, 23),
                      (10, 19, 21), (11, 18, 20), (12, 18, 19)):
        span(y, x0, x1, W)
    # eyes with lashes flicking out
    for y in (20, 21, 22):
        span(y, 17, 18, K)
    span(19, 16, 16, K)
    span(18, 15, 15, K)
    span(21, 18, 18, W)                      # glints
    # a shiner round her right eye (our left): filled, in the kart colour
    for y, x0, x1 in ((18, 16, 19), (19, 15, 20), (20, 15, 20), (21, 15, 20), (22, 15, 20), (23, 16, 19)):
        for x in range(x0, x1 + 1):
            if img[y][x] == W:
                px(x, y, P)
    # brows: hers (our right) raised
    for x in range(29, 33):
        px(x, 17 if x < 31 else 16, K)
    for x in range(15, 19):
        px(x, 17, K)
    # nose
    span(24, 23, 23, K)
    # a lopsided smirk, the mouthguard showing at the high corner (our right)
    for x, y in ((20, 28), (21, 28), (22, 28), (23, 28), (24, 28), (25, 28), (26, 27), (27, 27), (28, 26)):
        px(x, y, K)
    for x in (24, 25, 26):
        px(x, 29, K)
    px(25, 28, P)
    px(26, 28, P)
    px(27, 28, K)
    # neck
    for y in (32, 33, 34):
        span(y, 20, 23, W)
    # her jersey in the kart colour, a white collar, a white 7
    for y, x0 in ((35, 12), (36, 8), (37, 6), (38, 5)) + tuple((y, 4) for y in range(39, 48)):
        span(y, x0, 23, P)
    span(35, 19, 23, W)
    span(36, 21, 23, W)
    span(36, 18, 18, W)
    for x in range(26, 33):                  # the 7, on her chest (our right)
        px(x, 39, W)
        px(x, 40, W)
    for i, y in enumerate(range(41, 47)):
        px(31 - i // 2, y, W)
        px(32 - i // 2, y, W)
    return img
