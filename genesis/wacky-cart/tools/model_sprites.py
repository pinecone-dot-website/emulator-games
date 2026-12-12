#!/usr/bin/env python3
"""Render the shared kart.html models at 10 degrees into Genesis 4bpp sprites.

The shared model page is read-only. A generated page adds lighting and quantizes to
one Genesis CRAM palette per driver. Chrome is only needed for `make sprites`.
"""
import html
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from PIL import Image, ImageDraw

HERE=Path(__file__).resolve().parents[1]
MODEL=HERE.parents[1]/'shared/wacky-cart/kart.html'
CHROME=os.environ.get('CHROME','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
# Indices 0 transparent, 1 outline, 2 driver base, 3 white, then grey/colour ramps.
BASES={'dusty':(7,3,7),'jeff':(2,6,2),'kip':(7,4,1),'bonnie':(2,3,7)}
def palette(base):
    ramp=[]
    for scale in (.25,.40,.55,.70,.85):
        ramp.append(tuple(round(c*scale) for c in base))
    ramp.extend(tuple(round(c+(7-c)*f) for c in base) for f in (.3,.6,.8))
    return [(0,0,0),(0,0,0),base,(7,7,7),(1,1,1),(2,2,2),(3,3,3),(5,5,5)]+ramp
PALS={name:palette(base) for name,base in BASES.items()}
RGB={name:[[round(c*255/7) for c in rgb] for rgb in pal] for name,pal in PALS.items()}
CRAM={name:[(b<<9)|(g<<5)|(r<<1) for r,g,b in pal] for name,pal in PALS.items()}
page=MODEL.read_text()
def replace(old,new):
    global page
    if page.count(old)!=1:raise ValueError('Model export interface changed: '+old[:70])
    page=page.replace(old,new)
replace('let elevation = 10;', 'let elevation = 10;')
replace('const sprScene = new THREE.Scene();', '''const sprScene = new THREE.Scene();
sprScene.add(new THREE.AmbientLight(0xffffff, 1.0));
const spriteSun = new THREE.DirectionalLight(0xffffff, 2.4);
spriteSun.position.set(-3, 5, -4);
sprScene.add(spriteSun);
const GENESIS_PALETTES = '''+json.dumps(RGB)+''';
let genesisPalette = GENESIS_PALETTES.dusty;''')
replace('sprModel = build(name, false, document.getElementById("big").checked);','genesisPalette = GENESIS_PALETTES[name];\n  sprModel = build(name, true, document.getElementById("big").checked);')
a=page.index('function snap(');b=page.index('// Render the model',a)
page=page[:a]+'''function snap(r,g,b,colour) {
  let best=1, distance=Infinity;
  for(let i=1;i<16;i++) {
    const p=genesisPalette[i], d=(r-p[0])**2+(g-p[1])**2+(b-p[2])**2;
    if(d<distance) {best=i;distance=d;}
  }
  return best;
}

'''+page[b:]
replace('const votes = [0, 0, 0, 0];','const votes = new Array(16).fill(0);')
replace('for (let k = 2; k < 4; k++)','for (let k = 2; k < 16; k++)')
replace('const css = ["", "#000000", "#" + colour.toString(16).padStart(6, "0"), "#fcfcfc"];','const css = genesisPalette.map(p => `rgb(${p.join(",")})`);')
replace('const out = { elevation, big: true, views: ["rear", "rear34", "side", "front34", "front"], drivers: {} };','const out = { elevation, big: true, format: "genesis-4bpp", views: ["rear", "rear34", "side", "front34", "front"], drivers: {}, portraits: {} };')
replace('sizes.push(sp.px.map(r => r.join("")));','sizes.push(sp.px.map(r => r.map(c => c.toString(16)).join("")));')
# A sixth, closer size for the Genesis (48 px wide), streamed into VRAM at run time.
replace('views.push(sizes);','sizes.push(sprite(yaw, 6, DRIVERS[name].colour).px.map(r => r.map(c => c.toString(16)).join("")));\n      views.push(sizes);')
replace('out.drivers[name] = views;','out.drivers[name] = views;\n    out.portraits[name] = sprite(135, 8, DRIVERS[name].colour).px.map(r => r.map(c => c.toString(16)).join(""));')
(HERE/'build').mkdir(exist_ok=True)
render_page=HERE/'build/genesis-kart.html';render_page.write_text(page)
with tempfile.TemporaryDirectory(prefix='wacky-sprites-') as profile:
    result=subprocess.run([CHROME,'--headless=new','--use-angle=swiftshader','--enable-unsafe-swiftshader',
        '--no-first-run','--user-data-dir='+profile,'--virtual-time-budget=30000','--dump-dom',render_page.as_uri()+'?export=1'],
        capture_output=True,text=True,timeout=180)
    found=re.findall(r'<pre id="export">(\{.*?)</pre>',result.stdout,re.S)
    if not found:
        (HERE/'build/sprite-export.log').write_text(result.stderr)
        raise SystemExit('No model export. See build/sprite-export.log (Three.js loads from the model CDN).')
    data=json.loads(html.unescape(found[-1]))
assert data['elevation']==10
for name,views in data['drivers'].items():
    assert len(views)==5
    for view in views:
        assert len(view)==6
        for i,rows in enumerate(view):
            assert len(rows)==round((i+1)*8*.65)
            assert all(len(r)==(i+1)*8 and all(c in '0123456789abcdef' for c in r) for r in rows)
data['palettes']=CRAM
data['source']='shared/wacky-cart/kart.html'
(HERE/'art/kart-sprites.json').write_text(json.dumps(data,indent=2)+'\n')
# Review sheet uses precisely the 3-bit channel palette uploaded by the game.
sheet=Image.new('RGB',(960,464),(45,48,54));draw=ImageDraw.Draw(sheet)
for row,(name,views) in enumerate(data['drivers'].items()):
    draw.text((8,row*116+6),name.upper()+' / 10 DEG',fill='white')
    pal=RGB[name]
    for view,sets in enumerate(views):
        rows=sets[-1]
        im=Image.new('RGBA',(len(rows[0]),len(rows)))
        im.putdata([tuple(pal[int(c,16)])+(255 if c!='0' else 0,) for r in rows for c in r])
        big=im.resize((len(rows[0])*2,len(rows)*2),Image.Resampling.NEAREST)
        sheet.paste(big,(8+view*160,row*116+25),big)
    rows=data['portraits'][name];im=Image.new('RGBA',(64,len(rows)))
    im.putdata([tuple(pal[int(c,16)])+(255 if c!='0' else 0,) for r in rows for c in r])
    im=im.resize((128,len(rows)*2),Image.Resampling.NEAREST);sheet.paste(im,(820,row*116+22),im)
sheet.save(HERE/'art/driver-sheet.png')
print('Rendered 4 drivers x 5 views x 6 sizes + native 64px portraits; camera elevation 10 degrees')
