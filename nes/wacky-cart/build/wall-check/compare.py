from pathlib import Path
import io, os, subprocess,sys
from PIL import Image,ImageChops
out=Path("build/wall-check")
rom=out/sys.argv[1]/'racing.nes'
sys.argv=['raceshots',str(rom),str(rom.with_suffix('.labels')),str(out/'test.png'),'1','29.52734375,5.2265625,338']
exec(Path("tools/raceshots.py").read_text().split('lf = ')[0])
spots=[(x,58,a) for a,start in [(338,135)] for x in range(start,start+1)]
lua=lua.split('  if r == 250')[0]+ '  local spots={'+','.join('{%d,%d,%d}'%s for s in spots)+'}\n'+f'''
  if r < 310 then return end
  local i = (r-310)//12+1
  local p = spots[i]
  if not p then emu.stop(0) return end
  wr({L["px_hi"]},29); wr({L["px_lo"]},p[1]); wr({L["py_hi"]},5); wr({L["py_lo"]},p[2])
  wr({L["pa_hi"]},1); wr({L["pa_lo"]},p[3]-256)
  if r%12==9 then
    local t={{}}
    for j=0,63 do t[#t+1]=rd({L['rcode']}+j) end
    print('CODES '..i..' '..table.concat(t,' '))
    shot(i)
  end
end, emu.eventType.endFrame)
'''
out=Path("build/wall-check")
lua += f"""
emu.addMemoryCallback(function()
 local ray=rd({L["ray"]})
 if rf and f-rf>=341 and f-rf<346 and (ray==19 or ray==20) then print("RAY",ray,rd({L["dh"]})+rd({L["dl"]})/256,rd({L["dcell"]}),rd({L["dmi"]})) end
end,emu.callbackType.exec,{L["finish_ray"]},{L["finish_ray"]})
"""
(out/'test.lua').write_text(lua)
res=subprocess.run([MESEN,'--testRunner',str((out/'test.lua').resolve()),str(Path(rom).resolve())],capture_output=True,text=True,timeout=20)
target=Image.open('/var/folders/8g/_pqtzcvd1_991lwswz4n6mxr0000gn/T/codex-clipboard-NpwRaf.png').convert('RGB')
def norm(f):return [f.getpixel((x*f.width//256,y*f.width//256)) for y in range(104,184) for x in range(256)]
def colors(px):return [(0 if b>r else 1 if r>g else 2 if r>120 else 3) for r,g,b in px]
for line in res.stdout.splitlines():
 if line.startswith('PNG '):
  _,i,h=line.split()
  im=Image.open(io.BytesIO(bytes.fromhex(h))).convert('RGB')
  im.save(out/Path(rom).parent.name/('spot-'+i+'.png'))
  print(i,spots[int(i)-1],im.size,'wall pixels different',sum(a!=b for a,b in zip(colors(norm(target)),colors(norm(im)))))
 elif line.startswith('CODES '):print(line)
 else:print(line[:90])
