import fs from 'node:fs'
const cells = [...fs.readFileSync('rom/tables.inc','utf8').split('map1:\n')[1].matchAll(/\$([0-9A-F]{2})/g)].slice(0,512).map(m=>parseInt(m[1],16))
const sky='#0b1321',road='#26384b',rock='#78869a',ink='#edf4fc',dim='#b4c8da',mint='#53f2cb',gold='#ffb954'
let svg='<svg xmlns="http://www.w3.org/2000/svg" width="960" height="660" font-family="Arial">'
function box(x,y,w,h,c){svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>'}
function line(x1,y1,x2,y2,c,w){svg+='<line x1="'+x1+'" y1="'+y1+'" x2="'+x2+'" y2="'+y2+'" stroke="'+c+'" stroke-width="'+w+'"/>'}
function dot(x,y,r,c){svg+='<circle cx="'+x+'" cy="'+y+'" r="'+r+'" fill="'+c+'"/>'}
function tx(x,y,s,c=ink,n=18){svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+n+'">'+s+'</text>'}
box(0,0,960,660,sky)
tx(32,44,'Moonlight Mile    /    Why the gray wall ends at x = 80',ink,30)
tx(32,80,'Track seen from above',dim,20)
tx(556,80,'Corner detail   /   24×',dim,20)
const X=x=>32+(x-26)*80,Y=y=>102+(y-5)*80
box(32,102,480,480,road)
for(let y=5;y<=10;y++)for(let x=26;x<32;x++){
 let k=cells[32*y+x]
 if(!k)continue
 const v=[[0,0],[1,0],[1,1],[0,1]]
 if(k>2)v.splice([2,0,3,1][(k-3)>>1],1)
 svg+='<polygon points="'+v.map(([a,b])=>X(x+a)+','+Y(y+b)).join(' ')+'" fill="'+rock+'"/>'
}
for(let i=1;i<6;i++){line(32+80*i,102,32+80*i,582,sky,0.7);line(32,102+80*i,512,102+80*i,sky,0.7)}
const px=29+135/256,py=5+58/256
const u=y=>px+(y-py)/Math.tan(302*Math.PI/512), v=y=>px+(y-py)/Math.tan(305*Math.PI/512)
line(X(px),Y(py),X(u(7)),Y(7),gold,2)
line(X(px),Y(py),X(v(10.0361)),Y(10.0361),mint,2)
dot(X(px),Y(py),7,ink);tx(333,130,'Kart')
dot(X(u(7)),Y(7),4,gold);dot(X(v(10.0361)),Y(10.0361),5,mint)
tx(295,304,'Near wall',sky);tx(213,492,'Far wall',mint)
box(556,102,372,288,road)
box(742,246,186,144,rock)
const U=x=>742+(x-29)*1920
line(U(u(6.925)),102,U(u(7)),246,gold,4);dot(U(u(7)),246,7,gold)
line(U(v(6.925)),102,U(v(7.075)),390,mint,4)
dot(742,246,4,ink);tx(758,294,'Corner (29, 7)',sky)
tx(556,434,'Screen x = 76–79',gold,21)
tx(556,463,'The ray hits the gray face 1.84 cells away.')
tx(556,512,'Screen x = 80–83',mint,21)
tx(556,541,'The ray clears the corner and hits the')
tx(556,567,'diagonal barrier 5.03 cells away.')
tx(32,625,'NES   /   64 rays across 256 pixels     •     Each ray draws a strip four pixels wide.',dim,19)
fs.writeFileSync('corner.svg',svg+'</svg>')
