import math
from PIL import Image
S = 48
def ell(u, v, cx, cy, rx, ry): return ((u-cx)/rx)**2 + ((v-cy)/ry)**2 <= 1
def cowboy(u, v):
    """-> (region, colour) colour 0 black 1 white 2 car"""
    # sparkles (rhinestone glints in the air)
    for sx, sy, r in ((0.1, 0.12, 0.06), (0.9, 0.08, 0.05), (0.92, 0.52, 0.045), (0.08, 0.58, 0.05)):
        if (abs(u-sx) < 0.012 and abs(v-sy) < r) or (abs(v-sy) < 0.012 and abs(u-sx) < r):
            return ("spark", 1)
    # suit: shoulders
    if v > 0.80 and abs(u-0.5) < 0.30 + (v-0.80)*1.6:
        # shirt V and bolo tie
        if abs(u-0.5) < (v-0.78)*0.55:
            if ell(u, v, 0.5, 0.88, 0.035, 0.035): return ("bolo", 2)
            if abs(u-0.5) < 0.008 and v > 0.9: return ("tie", 0)
            return ("shirt", 1)
        # rhinestones on the suit
        gx, gy = (u*14) % 1, (v*14) % 1
        if ((int(u*14) + int(v*14)) % 2 == 0) and abs(gx-0.5) < 0.22 and abs(gy-0.5) < 0.22:
            return ("suit", 1)
        return ("suit", 2)
    # neck
    if 0.7 < v <= 0.82 and abs(u-0.5) < 0.09: return ("neck", 1)
    # hat brim: upturned at the ends
    bu = (u-0.5)/0.47
    if abs(bu) < 1:
        bc = 0.37 - 0.13*bu*bu
        if abs(v-bc) < 0.045 + 0.02*(1-bu*bu): return ("brim", 2)
    # hat crown, with a band of rhinestones
    if 0.27 < u < 0.73 and 0.05 < v < 0.36 and ell(u, v, 0.5, 0.25, 0.25, 0.22):
        if abs(u-0.5) < 0.018 and v < 0.16: return ("crown", 0)       # the crease
        if 0.27 < v < 0.33:
            return ("band", 1 if int(u*24) % 2 == 0 else 0)
        return ("crown", 2)
    # face
    if ell(u, v, 0.5, 0.56, 0.21, 0.22):
        if (ell(u, v, 0.41, 0.5, 0.03, 0.04) or ell(u, v, 0.59, 0.5, 0.03, 0.04)): return ("eye", 0)
        if abs(v - (0.43 - 0.02*abs(u-0.5)/0.1)) < 0.012 and 0.35 < u < 0.47: return ("brow", 0)
        if abs(v - (0.43 - 0.02*abs(u-0.5)/0.1)) < 0.012 and 0.53 < u < 0.65: return ("brow", 0)
        # handlebar moustache
        if ell(u, v, 0.43, 0.64, 0.09, 0.035) or ell(u, v, 0.57, 0.64, 0.09, 0.035): return ("tache", 0)
        if ell(u, v, 0.32, 0.6, 0.03, 0.03) or ell(u, v, 0.68, 0.6, 0.03, 0.03): return ("tache", 0)
        # grin
        if ell(u, v, 0.5, 0.715, 0.075, 0.035) and v > 0.705:
            return ("mouth", 1 if v < 0.72 else 0)
        # sideburns
        if (u < 0.33 or u > 0.67) and 0.44 < v < 0.62: return ("burns", 0)
        return ("face", 1)
    if ell(u, v, 0.27, 0.55, 0.035, 0.06) or ell(u, v, 0.73, 0.55, 0.035, 0.06): return ("ear", 1)
    return ("bg", 0)
def render(fn, n=4):
    reg = [[None]*S for _ in range(S)]
    img = [[0]*S for _ in range(S)]
    for y in range(S):
        for x in range(S):
            votes = {}
            for sy in range(n):
                for sx in range(n):
                    r, c = fn((x+(sx+0.5)/n)/S, (y+(sy+0.5)/n)/S)
                    votes[(r, c)] = votes.get((r, c), 0) + 1
            (r, c) = max(votes, key=votes.get)
            reg[y][x], img[y][x] = r, c
    out = [row[:] for row in img]                 # black outline where regions meet (not bg)
    for y in range(S):
        for x in range(S):
            if reg[y][x] == "bg": continue
            for dx, dy in ((1,0),(0,1)):
                X, Y = x+dx, y+dy
                if X < S and Y < S and reg[Y][X] not in (reg[y][x],) and {reg[y][x], reg[Y][X]} not in ({"suit","shirt"},{"band","crown"},{"face","eye"},{"face","brow"},{"face","tache"},{"face","mouth"},{"face","burns"},{"spark","bg"}):
                    if reg[Y][X] == "bg" or img[y][x] != 0:
                        out[y][x] = 0
    return out
if __name__ == "__main__":
    pal = [(0,0,0),(255,255,255),(240,80,170)]
    im = Image.new("RGB", (S, S))
    for y, r in enumerate(render(cowboy)):
        for x, c in enumerate(r): im.putpixel((x, y), pal[c])
    im.resize((S*8, S*8), Image.NEAREST).save("/Users/eeaglstun/Documents/dev/OpenEmu-Silicon/_games/nes/nes-racing/build/art/cowboy.png")
