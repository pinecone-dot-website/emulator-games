import math,re
from PIL import Image
im=Image.open('/var/folders/8g/_pqtzcvd1_991lwswz4n6mxr0000gn/T/codex-clipboard-NpwRaf.png').convert('RGB')
hs=[(max(y for y in range(120,184) if im.getpixel((8*i,2*y))!=im.getpixel((0,362)))+1-120)//2 for i in range(64)]
src=open('build/tables.inc').read()
def table(name):
 return [int(s,16) for s in re.findall(r'\$([0-9A-F]{2})',src.split(name+':\n')[1].split(':')[0])]
def w(name):return [a+256*b for a,b in zip(table(name+'_lo'),table(name+'_hi'))]
dx,dy=w('invs'),w('invc')
offset=[(a+512)%1024-512 for a in w('col_off')]
c=table('col_cos')
ha,hb=table('ht_a'),table('ht_b')
def proj(i,d):
 p=d*c[i]//256
 return (ha[p//4] if p<1024 else hb[min(p//16,255)])//2
best=[]
for a in range(330,390):
 q=[a+t-256 for t in offset]
 for y in range(128):
  s=[dy[abs(qi)]*(511-y)//256 for qi in q[:20]]
  e=sum(abs(proj(i,d)-hs[i]) for i,d in enumerate(s))
  if e>14:continue
  for x in range(128,256):
   if (x*dx[q[19]]//256<s[19]) or x*dx[q[20]]//256>=dy[q[20]]*(511-y)//256:continue
   r=[proj(i,(x+512)*dx[q[i]]//256) for i in range(39,64)]
   f=sum(abs(r1-r2) for r1,r2 in zip(r,hs[39:]))
   best.append((e+f,x,y,a))
print(hs, sorted(best)[:30])
for e,x,y,a in sorted(best)[:3]:
 t=a*math.pi/512; u,v=-x/256,2-y/256
 print('spot',29+x/256,5+y/256,a,'corner screen x',128+222*(v*math.cos(t)-u*math.sin(t))/(v*math.sin(t)+u*math.cos(t)))
