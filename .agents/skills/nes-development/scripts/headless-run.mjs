// Headless NES smoke test with jsnes: run a ROM, hold buttons, dump frames as PNG, peek RAM,
// optionally record audio to a WAV.
//
// Setup (once, outside any repo):
//   mkdir -p ~/.cache/nes-headless && cd ~/.cache/nes-headless && npm init -y && npm install jsnes pngjs
// Usage:
//   NES_HEADLESS_MODULES=~/.cache/nes-headless/node_modules \
//   node headless-run.mjs game.nes out/ 30 RD:40 L:20 --peek=0x03,0x04
//   node headless-run.mjs game.nes out/ 30 R:60 --labels=game.labels --peek=px_lo,py --wav=out/a.wav
//
// Steps run in order. "N" runs N frames with no buttons held. "BUTTONS:N" holds the buttons for N
// frames. Button letters: U D L R A B S(elect) T(start). A PNG is saved after every step, and the
// peeked RAM bytes and OAM entry 0 are printed. --peek takes hex addresses (0x03 or $03) or, with
// --labels (an ld65 -Ln file), symbol names. --wav writes 16-bit mono 44.1 kHz audio of the whole
// run and prints the loudness of each step.
// jsnes is less accurate than Mesen. Use this to answer "does it boot, draw, respond to input and
// make sound", not to check timing.
import path from 'path';
import fs from 'fs';
import { createRequire } from 'module';

const modules = process.env.NES_HEADLESS_MODULES || path.join(process.cwd(), 'node_modules');
const jsnes = await import(path.join(modules, 'jsnes/src/index.js'));
const { PNG } = createRequire(import.meta.url)(path.join(modules, 'pngjs'));

const args = process.argv.slice(2);
const opt = (name) => args.find((a) => a.startsWith(`--${name}=`))?.slice(name.length + 3);
const [romPath, outDir, ...steps] = args.filter((a) => !a.startsWith('--'));
if (!romPath || !outDir) {
  console.error('usage: node headless-run.mjs ROM OUTDIR [steps...] [--peek=ADDR|NAME,...] [--labels=FILE] [--wav=FILE]');
  process.exit(2);
}
fs.mkdirSync(outDir, { recursive: true });

const labels = {};
if (opt('labels')) {
  for (const line of fs.readFileSync(opt('labels'), 'utf8').split('\n')) {
    const m = line.match(/^al ([0-9A-Fa-f]+) \.(\S+)/);
    if (m) labels[m[2]] = parseInt(m[1], 16);
  }
}
const peek = (opt('peek') || '').split(',').filter(Boolean).map((p) => {
  if (/^(0x|\$)[0-9a-f]+$/i.test(p)) return { name: p, addr: parseInt(p.replace('$', '0x'), 16) };
  if (!(p in labels)) { console.error(`unknown symbol ${p} (pass --labels=FILE)`); process.exit(2); }
  return { name: p, addr: labels[p] };
});

const C = jsnes.Controller;
const KEYS = { U: C.BUTTON_UP, D: C.BUTTON_DOWN, L: C.BUTTON_LEFT, R: C.BUTTON_RIGHT,
  A: C.BUTTON_A, B: C.BUTTON_B, S: C.BUTTON_SELECT, T: C.BUTTON_START };

const RATE = 44100;
const samples = [];
let frame = null;
const nes = new jsnes.NES({
  sampleRate: RATE,
  onFrame: (buf) => { frame = buf.slice(); },
  onAudioSample: (l, r) => { samples.push((l + r) / 2); },
});
nes.loadROM(fs.readFileSync(romPath).toString('binary'));

const hex = (n) => n.toString(16).padStart(2, '0');
function report(label, idx, from) {
  const mem = nes.cpu.mem;
  const peeks = peek.map((p) => `${p.name}=${hex(mem[p.addr])}`).join(' ');
  const oam0 = [0, 1, 2, 3].map((i) => hex(mem[0x200 + i])).join(' ');
  const file = path.join(outDir, `${String(idx).padStart(2, '0')}-${label.replace(/[^\w]/g, '_')}.png`);
  const png = new PNG({ width: 256, height: 240 });
  for (let i = 0; i < 256 * 240; i++) {
    const c = frame[i];
    png.data[i * 4] = c & 0xff;
    png.data[i * 4 + 1] = (c >> 8) & 0xff;
    png.data[i * 4 + 2] = (c >> 16) & 0xff;
    png.data[i * 4 + 3] = 255;
  }
  fs.writeFileSync(file, PNG.sync.write(png));
  let audio = '';
  if (opt('wav')) {
    const seg = samples.slice(from);
    const rms = Math.sqrt(seg.reduce((s, v) => s + v * v, 0) / Math.max(seg.length, 1));
    audio = `  rms=${rms.toFixed(3)}`;
  }
  console.log(`${label.padEnd(10)} ${peeks}  oam0=[${oam0}]${audio}  -> ${file}`);
}

(steps.length ? steps : ['60']).forEach((step, idx) => {
  const [btns, count] = step.includes(':') ? step.split(':') : ['', step];
  const held = [...btns].map((k) => KEYS[k.toUpperCase()]).filter((k) => k !== undefined);
  const from = samples.length;
  held.forEach((k) => nes.buttonDown(1, k));
  for (let i = 0; i < Number(count); i++) nes.frame();
  held.forEach((k) => nes.buttonUp(1, k));
  report(step, idx + 1, from);
});

if (opt('wav')) {
  const data = Buffer.alloc(samples.length * 2);
  samples.forEach((v, i) => data.writeInt16LE(Math.max(-1, Math.min(1, v)) * 32767 | 0, i * 2));
  const h = Buffer.alloc(44);
  h.write('RIFF', 0); h.writeUInt32LE(36 + data.length, 4); h.write('WAVE', 8);
  h.write('fmt ', 12); h.writeUInt32LE(16, 16); h.writeUInt16LE(1, 20); h.writeUInt16LE(1, 22);
  h.writeUInt32LE(RATE, 24); h.writeUInt32LE(RATE * 2, 28); h.writeUInt16LE(2, 32); h.writeUInt16LE(16, 34);
  h.write('data', 36); h.writeUInt32LE(data.length, 40);
  fs.writeFileSync(opt('wav'), Buffer.concat([h, data]));
  console.log(`audio: ${(samples.length / RATE).toFixed(1)} s -> ${opt('wav')}`);
}
