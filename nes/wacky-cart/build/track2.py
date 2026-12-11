import math, sys
W,H=32,16
def carve(T, carve=0.85):
    segs=[(T[i],T[(i+1)%len(T)]) for i in range(len(T))]
    for (ax,ay),(bx,by) in segs:
        assert ax==bx or ay==by or abs(ax-bx)==abs(ay-by), ((ax,ay),(bx,by))
    g=[[1]*W for _ in range(H)]
    for y in range(1,H-1):
        for x in range(1,W-1):
            px,py=x+.5,y+.5; best=9
            for (ax,ay),(bx,by) in segs:
                dx,dy=bx-ax,by-ay; ln=math.hypot(dx,dy)
                t=max(0,min(1,((px-ax)*dx+(py-ay)*dy)/(ln*ln)))
                best=min(best,math.hypot(px-ax-t*dx,py-ay-t*dy))
            if best<=carve: g[y][x]=0
    L=sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in segs)
    return g,L
T=eval(sys.argv[1])
g,L=carve(T)
print("\n".join("".join("#" if c else "." for c in r) for r in g))
road=sum(1 for r in g for c in r if c==0)
print("length %.0f (must be < 128); road cells %d of %d" % (L, road, (W-2)*(H-2)))
