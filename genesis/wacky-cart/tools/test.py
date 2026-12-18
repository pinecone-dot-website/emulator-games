#!/usr/bin/env python3
"""MAME integration: menu inputs, driving bot, finish/restart, and hazard fixtures."""
import ast, json, os, re, subprocess, sys, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parents[1]
ROOT=HERE.parents[1]
syms={m[2]:int(m[1],16) for line in (HERE/'build/wacky-cart.sym').read_text().splitlines() if (m:=re.match(r'([0-9a-f]+) \w (\S+)$',line))}
source=ast.parse((ROOT/'nes/wacky-cart/tools/gfx.py').read_text())
node=next(n for n in source.body if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='LEVELS' for t in n.targets))
ns={};exec(compile(ast.Module(body=[node],type_ignores=[]),'tracks','exec'),ns)
LUA=r'''
local mem=manager.machine.devices[':maincpu'].spaces.program
local screen;for _,s in pairs(manager.machine.screens) do screen=s break end
local fields={}
for tag,p in pairs(manager.machine.ioport.ports) do
 if tag:find('ctrl1') then for name,f in pairs(p.fields) do local b=name:match('^P1 (%w+)$');if b then fields[b]=f end end end
end
local function press(btn)
 for _,f in pairs(fields) do f:clear_value() end
 for b in btn:gmatch('%S+') do fields[b]:set_value(1) end
end
local function word(name) return mem:read_u16(S[name]) end
local function signed(addr) local v=mem:read_u16(addr);return v>=32768 and v-65536 or v end
local function check(ok,msg) if not ok then error('FAIL '..msg) end;print('PASS '..msg) end
local function shot(name) screen:snapshot(name..'.png') end
local frame,phase,wp=0,0,1
local race_start,render_start=0,0
local max_progress=-999
local pause_x,pause_y,finish_time
emu.register_frame_done(function()
 local ok,err=pcall(function()
 frame=frame+1
 if frame==60 then check(word('state')==0,'title');shot('title');press('Start') end
 if frame==72 then press('') end
 if frame==90 then check(word('state')==1,'driver screen');press('Right') end
 if frame==102 then press('') end
 if frame==120 then check(word('driver')==1,'driver selection');shot('driver');press('Start') end
 if frame==132 then press('') end
 if frame==150 then check(word('state')==2,'track screen');press(TRACK==0 and '' or 'Right') end
 if frame==162 then press('') end
 if frame==180 and TRACK==2 then press('Right') end
 if frame==192 then press('') end
 if frame==210 then check(word('track_id')==TRACK,'track selection');shot('track');press('Start') end
 if frame==222 then press('') end
 if frame==260 then check(word('state')==3 and word('countdown')>0,'countdown');shot('countdown') end
 if frame<520 then return end
 if phase==0 then
  check(word('countdown')==0,'countdown completes');phase=1;race_start=frame;render_start=mem:read_u32(S.rendered);shot('race')
 end
 if phase==1 then
  if frame==640 then shot('corner') end
  if frame==1600 then check(word('song_id')==TRACK and word('song_loops')>0,'race soundtrack loop') end
  local x,y=signed(S.racers),signed(S.racers+2)
  local target=WP[wp];local dx=target[1]-x;local dy=target[2]-y
  if dx*dx+dy*dy<100*100 then wp=wp%#WP+1;target=WP[wp];dx=target[1]-x;dy=target[2]-y end
  local desired=math.atan(dy,dx)*128/math.pi
  local diff=(desired-word('heading')+128)%256-128
  local btn=''
  if diff>5 then btn='Right' elseif diff< -5 then btn='Left' end
  if math.abs(diff)<30 then btn=btn..' A' elseif signed(S.speed)>5 then btn=btn..' B' end
  press(btn)
  local progress=signed(S.racers+6);max_progress=math.max(max_progress,progress)
  if frame%1800==0 then print(string.format('BOT t=%d progress=%d wp=%d x=%d y=%d',frame,progress,wp,x,y)) end
  if word('state')==4 then
   check(max_progress>100,'three laps driven with controller inputs')
   local count=mem:read_u32(S.rendered)-render_start
   print(string.format('RATE %.1f rendered frames/sec',count*word('hz')/(frame-race_start)))
   phase=2;race_start=frame;press('')
  end
  if frame>22000 then error('FAIL bot did not finish, progress='..max_progress) end
 elseif phase==2 then
  local age=frame-race_start
  if age==10 then
   shot('finish')
   finish_time=mem:read_u32(S.race_time)
   check(finish_time>0 and mem:read_u32(S.best_time+4*TRACK)==finish_time,'best time stored')
  end
  if age==20 then press(({'Start','C','B'})[TRACK+1]) end
  if age==35 then press('') end
  if age==50 then
   check(mem:read_u32(S.best_time+4*TRACK)==finish_time,'best time retained')
   if TRACK==2 then
    check(word('state')==2 and word('track_id')==2,'results to picker')
    shot('picker');press('Start')
   else
    check(word('state')==3 and word('track_id')==TRACK*2 and word('countdown')>0,
          TRACK==0 and 'results retry' or 'results next')
   end
  end
  if age==65 then press('') end
  if age==110 then
   check(word('state')==3 and word('driver')==1 and word('lap')==1 and mem:read_u32(S.race_time)==0,'fresh grid, driver retained')
   shot('choice')
  end
  if age==120 then
   -- Controlled state fixtures exercise hazards without relying on the racing bot to hit oil.
   mem:write_u16(S.countdown,0);mem:write_u16(S.racers,OIL[1]);mem:write_u16(S.racers+2,OIL[2]);mem:write_u16(S.speed,10)
  end
  if frame==race_start+135 then check(word('spin')>0,'RAM fixture: oil spin');shot('oil');press('Start') end
  if frame==race_start+150 then press('');pause_x=word('racers');pause_y=mem:read_u16(S.racers+2) end
  if frame==race_start+180 then
   check(word('paused')==1 and word('racers')==pause_x and mem:read_u16(S.racers+2)==pause_y,'RAM fixture: pause during spin');shot('paused')
   press('Start')
  end
  if age==195 then press('') end
  if age==340 then
   check(word('spin')==0 and word('heading')==192 and word('paused')==0,'RAM fixture: two turns, original heading recovered')
   print('ALL PASS track '..TRACK);manager.machine:exit()
  end
 end
 end)
 if not ok then print(err);manager.machine:exit() end
end)
'''
def run(track,system):
    out=HERE/'build/test'/f'{system}-{track}';out.mkdir(parents=True,exist_ok=True)
    l=ns['LEVELS'][track]
    lua='local S={'+','.join(f'{n}={a}' for n,a in syms.items() if re.fullmatch(r'[a-zA-Z_]\w*',n))+'}\n'
    lua+='local TRACK='+str(track)+'\nlocal WP={'+','.join('{%d,%d}'%(x*256,y*256) for x,y in l['track'])+'}\n'
    grid=ns['LEVELS'][2 if track==1 else track]
    lua+='local OIL={%d,%d}\n'%tuple(round(v*256) for v in grid['oil'][0])
    with tempfile.TemporaryDirectory(prefix='wacky-test-') as work:
        script=Path(work)/'test.lua';script.write_text(lua+LUA)
        cmd=[os.environ.get('MAME','mame'),system,'-cart',str(HERE/'build/wacky-cart.bin'),'-video','none','-sound','none','-nothrottle','-skip_gameinfo','-seconds_to_run','420','-snapshot_directory',str(out),'-cfg_directory',work,'-nvram_directory',work,'-autoboot_script',str(script)]
        result=subprocess.run(cmd,capture_output=True,text=True,timeout=180)
        log=result.stdout+result.stderr;(out/'test.log').write_text(log)
        for line in log.splitlines():
            if any(s in line for s in ('PASS','FAIL','BOT ','RATE ','LUA ERROR')):print(line,flush=True)
        if result.returncode or 'ALL PASS' not in log:sys.exit('Test failed; see '+str(out/'test.log'))
if __name__=='__main__':
    for track in [int(a) for a in sys.argv[1:]] or range(3):run(track,os.environ.get('SYSTEM','genesis'))
