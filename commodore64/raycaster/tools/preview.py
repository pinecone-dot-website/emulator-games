"""Record a short joystick tour from VirtualC64's actual VIC texture."""
import subprocess
import sys

from test import BUILD, RUNNER, screen

out = BUILD/'tour'
plan = ['220']
for buttons, n in [('U',44), ('L',7), ('R',14), ('L',7), ('U',52), ('F',10),
                   ('R',21), ('U',45), ('R',21), ('F',8), ('U',23), ('FL',7),
                   ('L',10), ('R',16)]:
    plan += [buttons+':3']*n
subprocess.run([RUNNER, sys.argv[1], 'pal', BUILD/'beacon.crt', out, *plan],
               check=True, stdout=subprocess.DEVNULL, timeout=45)
frames = [screen(out/f'{i}.ppm', 'pal').resize((640,400), 0) for i in range(len(plan))]
frames[0].save(BUILD/'tour.gif', save_all=True, append_images=frames[1:],
               duration=[750]+[60]*(len(plan)-1), loop=0)
print(BUILD/'tour.gif')
