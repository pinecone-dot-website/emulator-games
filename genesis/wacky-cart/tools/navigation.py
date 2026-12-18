#!/usr/bin/env python3
"""MAME controller-only checks, including loop timing and the recorded stereo mix."""
from array import array
from pathlib import Path
import re
import subprocess
import sys
import wave

here = Path(__file__).resolve().parents[1]
out = here/'build/navigation'
out.mkdir(exist_ok=True)
runner = here.parents[1]/'.agents/skills/genesis-development/scripts/mame-run.py'
plan = [
    ('title','1100'), ('choose','A:4'), ('driver','1100'), ('right','R:4'), ('release','12'),
    ('choose2','T:4'), ('picker','1100'), ('start','T:4'), ('grid','80'),
    ('pause','T:1'), ('countHeld','20'), ('countLong','315'), ('resume','T:4'), ('go','190'),
    ('driving','A:45'), ('pauseAtSpeed','AT:1'), ('stopped','16'), ('stoppedLong','310'),
    ('resume2','T:8'), ('moving','A:30'), ('options','T:8'), ('release2','16'),
    ('advance','C:15'), ('night','45'), ('options2','T:8'), ('release3','16'),
    ('back','B:10'), ('tracks','24'), ('back2','B:10'), ('drivers','24'),
    ('change','R:8'), ('release4','16'), ('confirm','A:8'), ('track2','20'),
    ('choose3','R:8'), ('release5','16'), ('race','T:8'), ('zigzag','60'),
    ('options3','T:8'), ('release6','16'), ('wrap','C:10'), ('sunday','45')
]
fields = 'state paused driver track_id song_id song_loops song_tick countdown spin lap speed racers'
peek = ','.join(n+':w' for n in fields.split())+',race_time:l,ticks:l'
cmd = [sys.executable, str(runner), 'genesis', 'build/wacky-cart.bin', 'build/navigation',
       *(step for _,step in plan), '--peek='+peek, '--sym=build/wacky-cart.sym',
       '--wav=build/navigation/mix.wav','--limit=150']
log = subprocess.check_output(cmd,cwd=here,text=True,timeout=180)
(out/'steps.log').write_text(log)
rows = [dict((k,int(v,16)) for k,v in re.findall(r'(\w+)=(\w+)',line)) for line in log.splitlines() if ' -> ' in line]
points = dict(zip([k for k,_ in plan],rows,strict=True))
for song,name in enumerate(('title','driver','picker'),3):
    r=points[name]
    assert r['song_id']==song and r['song_loops']>=1, (name,r)
print('PASS all three menu loops')
for before,after in [('countHeld','countLong'),('stopped','stoppedLong')]:
    assert points[before]['paused']==1 and points[before]==points[after], (before,points[before],points[after])
assert points['driving']['speed']>0 and points['moving']['race_time']>points['stopped']['race_time']
assert points['moving']['race_time']-points['stopped']['race_time']<50
print('PASS one-frame Start taps, five-second pauses and resume')
for k,state,driver,course,song in [('night',3,1,1,1),('tracks',2,1,1,5),('drivers',1,1,1,4),
                                   ('zigzag',3,2,2,2),('sunday',3,2,0,0)]:
    r=points[k]
    assert (r['state'],r['driver'],r['track_id'],r['song_id'])==(state,driver,course,song),(k,r)
    if state==3:
        assert r['lap']==1 and r['countdown'] and not r['race_time'] and not r['paused']
print('PASS next, picker, driver change, course selection and wrap')
with wave.open(str(out/'mix.wav')) as wav:
    assert wav.getnchannels()==2 and wav.getsampwidth()==2
    # A short excerpt for sound review, taken directly from the emulator.
    with wave.open(str(out/'title.wav'),'wb') as title:
        title.setparams(wav.getparams())
        title.writeframes(wav.readframes(13*wav.getframerate()))
    frame=0
    for name,step in plan:
        n=int(step.split(':')[-1])
        if name in ('title','driver','picker','countLong','stoppedLong','go'):
            wav.setpos(round((frame+40)*wav.getframerate()/60))
            data=array('h',wav.readframes(wav.getframerate()*2))
            # A muted YM2612 can still have a DC offset. Measure peak-to-peak.
            span=max(data)-min(data)
            if name.endswith('Long'):
                assert span<80,(name,span)
            else:
                assert span>500 and max(abs(a-b) for a,b in zip(data[::2],data[1::2]))>50,(name,span)
        frame+=n
print('PASS stereo FM output, silence on pause, audio after resume')
