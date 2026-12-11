// Regression test: a look-ahead bot holds Right and jumps at pits and walls, using assets/level.txt
// to see ahead. Exits 1 if the hero dies or doesn't reach the end of the level.
//   NES_HEADLESS_MODULES=~/.cache/nes-headless/node_modules node tools/autoplay.mjs ROM LABELS LEVEL
import fs from 'fs';
import path from 'path';

const [rom, labelsFile, levelFile] = process.argv.slice(2);
const modules = process.env.NES_HEADLESS_MODULES || path.join(process.cwd(), 'node_modules');
const jsnes = await import(path.join(modules, 'jsnes/src/index.js'));

const L = {};
for (const line of fs.readFileSync(labelsFile, 'utf8').split('\n')) {
  const m = line.match(/^al ([0-9A-F]+) \.(\S+)/i);
  if (m) L[m[2]] = parseInt(m[1], 16);
}
const level = fs.readFileSync(levelFile, 'utf8').split('\n');
const width = Math.max(...level.map((r) => r.length));
const at = (c, r) => (level[r] || '')[c] || '.';
const floor = (c, r) => '#B='.includes(at(c, r));
const solid = (c, r) => '#B'.includes(at(c, r));
// The goal: the last column the hero can reach before the solid wall at the end.
let goal = width - 1;
while (goal > 0 && solid(goal, 25)) goal--;

const nes = new jsnes.NES({ onFrame() {}, onAudioSample() {} });
nes.loadROM(fs.readFileSync(rom).toString('binary'));
const m = nes.cpu.mem;
const C = jsnes.Controller;
let hold = 0, prevX = -1, maxCol = 0;
nes.buttonDown(1, C.BUTTON_RIGHT);
for (let f = 0; f < 60 * 120; f++) {
  nes.frame();
  if (f < 5) continue; // RAM is garbage until reset clears it
  const x = m[L.px_hi] * 256 + m[L.px_lo], y = m[L.py];
  if (prevX >= 0 && x < prevX - 50) {
    console.log(`FAIL: died at frame ${f} near column ${prevX >> 3}`);
    process.exit(1);
  }
  prevX = x;
  const col = (x + 6) >> 3;
  maxCol = Math.max(maxCol, col);
  if (col >= goal) {
    console.log(`PASS: reached column ${col} of ${width} in ${f} frames (${(f / 60).toFixed(1)} s)`);
    process.exit(0);
  }
  const feet = (y + 8) >> 3, top = y >> 3, bottom = (y + 7) >> 3;
  const pit = !floor(col + 1, feet) || !floor(col + 2, feet);
  const wall = [1, 2].some((d) => solid(col + d, top) || solid(col + d, bottom));
  if (m[L.on_ground] && !hold && (pit || wall)) hold = 22;
  if (hold > 0) {
    nes.buttonDown(1, C.BUTTON_A);
    if (--hold === 0) nes.buttonUp(1, C.BUTTON_A);
  }
}
console.log(`FAIL: timed out at column ${maxCol}, goal ${goal}`);
process.exit(1);
