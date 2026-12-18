from pathlib import Path
import re
def columns(folder,offset,low):
 data=(folder/'racing.nes').read_bytes()
 labels={k:int(v,16) for v,k in re.findall('al (\\w+) \\.(\\w+)',(folder/'racing.labels').read_text())}
 prg=data[16:16+32768]
 chr=data[16+32768:]
 def ptr(s,i):
  p=prg[labels[s+'_lo']-32768+i]+prg[labels[s+'_hi']-32768+i]*256
  return prg[p-32768:p-32768+10]
 l=[ptr('ls',i+offset*low) for i in range(offset)]
 r=[ptr('rs',i+offset*low) for i in range(offset)]
 nt=[7,7,7,6,4,4,5,8 if low else 5,3,2]
 def col(x,y):
  buf=[]
  for j in ([] if low else [8,9])+list(reversed(range(8))):
   code=l[x][j]+r[y][j]
   assert code//128==nt[j]%2 or nt[j]==8 and code>=128,(x,y,j,code,nt[j])
   start=nt[j]*2048+16*(code%128)
   buf.extend(chr[start:start+16])
  return bytes(buf)
 return col
for low in (0,1):
 old=columns(Path('build/wall-check/rom'),66,low)
 new=columns(Path('build'),83,low)
 for a in range(66):
  for b in range(66):
   assert old(a,b)==new(a,b),(low,a,b)
 for a in range(83):
  for b in range(83):
   pair=new(a,b)
   assert all((i&240)==(j&240) for i,j in zip(pair,new(a,0)))
   assert all((i&15)==(j&15) for i,j in zip(pair,new(0,b)))
 for h in range(16,33):
  col=new(50+h,0)
  px=[(col[t+y]>>7)+2*(col[t+y+8]>>7) for t in range(0,len(col),16) for y in range(8)]
  top= (6 if h<20 else 8) if low else 16-2*((h+2)//4)
  end=(0 if low else 16)+2*h
  wall=[i for i,v in enumerate(px) if v!=1]
  assert wall==list(range(min(wall),max(wall)+1))
  assert 0<=top-min(wall)<=2 and 0<=max(wall)+1-end<=2,(h,top,end,wall)
 print('Low mode',low,'all 4356 ordinary pairs unchanged, 6889 combinations independent, 17 post heights continuous.')
