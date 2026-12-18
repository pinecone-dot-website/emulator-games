import sys, subprocess
from pathlib import Path
base=Path('build/wall-check')
variant=sys.argv[1]
track=int(sys.argv[2])
poses=[
[(1.5,12.3,768),(2.6,6.8,808),(4.8,2.3,12),(6.6,7.7,193),(8.7,10,836),(10,5,710)],
[(29+135/256,5+58/256,338),(29.3,5.75,372),(28,6.5,85),(30,9.25,683),(14.6,6.4,700),(25,2,1010)],
[(2.5,12.3,768),(3.35,5,853),(5.5,2.35,130),(10,5.8,82),(12.75,6.6,870),(14,5.3,855)]][track]
rom=base/variant/'racing.nes'
sys.argv=['raceshots',str(rom),str(rom.with_suffix('.labels')),str(base/'tmp.png'),str(track)]
exec(Path('tools/raceshots.py').read_text().split('lf = ')[0])
lua=lua.split('  if r == 250')[0]+ '  local spots={'+','.join('{%d,%d,%d}'%(a*256,b*256,c) for a,b,c in poses)+'}\n'+f'''
  if r < 530 then return end
  local i = (r-530)//18+1
  local p = spots[i]
  if not p then emu.stop(0) return end
  wr({L["px_hi"]},p[1]//256); wr({L["px_lo"]},p[1]%256); wr({L["py_hi"]},p[2]//256); wr({L["py_lo"]},p[2]%256)
  wr({L["pa_hi"]},p[3]//256); wr({L["pa_lo"]},p[3]%256)
  if (r-530)%18==16 then shot(i) end
end, emu.eventType.endFrame)
'''
lua+=f"""
local count=0
emu.addMemoryCallback(function()
 for i=0,63 do
   local h=rd({L["rh"]}+i)
   local code=rd({L["rcode"]}+i)
   local edge=(h>=16 and ((i>0 and h-rd({L["rh"]}+i-1)>=6) or (i<63 and h-rd({L["rh"]}+i+1)>=6)))
   if edge then count=count+1 end
   if (edge and code~=50+h) or (not edge and code//2~=h) then print("BAD",i,h,code) emu.stop(1) end
 end
 if count>0 and f%50==0 then print("Corners",count) end
end,emu.callbackType.exec,{L["build_view"]},{L["build_view"]})
"""
out=base/variant
lf=out/f'shots{track}.lua'
lf.write_text(lua)
res=subprocess.run([MESEN,'--testRunner',str(lf.resolve()),str(Path(rom).resolve())],capture_output=True,text=True,timeout=50)
sheet=Image.new('RGB',(3*258,2*132))
assert res.returncode==0, res.stdout[-200:]
for line in res.stdout.splitlines():
 if line.startswith('PNG '):
  _,i,h=line.split()
  im=Image.open(io.BytesIO(bytes.fromhex(h))).convert('RGB')
  im.save(out/f't{track}-{i}.png')
  i=int(i)-1
  sheet.paste(im.crop((0,56,256,184)),((i%3)*258,(i//3)*132))
 else: print(line[:80])
sheet.resize((sheet.width*2,sheet.height*2),Image.NEAREST).save(out/f't{track}.png')
