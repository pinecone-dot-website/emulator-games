#!/usr/bin/env python3
"""Headless Apple II smoke test: run a binary on a py65 6502, press keys, dump screens, peek RAM.

Setup (once, outside any repo):
  python3 -m venv ~/.cache/apple2-headless/venv && ~/.cache/apple2-headless/venv/bin/pip install py65
Usage:
  ~/.cache/apple2-headless/venv/bin/python headless-run.py game.bin out/ 20 L:30 I:20 --peek=0x06,0x07
  ... headless-run.py game.bin out/ 60 RIGHT:40 --labels=game.labels --peek=px,py --wav=out/a.wav

The binary is a raw image (default load and entry $6000; --load=, --entry=) or an AppleSingle
file from cc65's default apple2 output (load address taken from its ProDOS entry).
It is NOT an Apple II emulator: there are no ROMs, no disk, no DOS. Memory is a flat 64K of RAM
plus the $C0xx soft switches below. The program starts with SP=$FF and a return address on the
stack, so a top-level RTS ends the run cleanly. A BRK (opcode $00) stops the run. Jumping anywhere at or above $C100 (a ROM call
such as COUT $FDED) stops the run and names the address: stub or avoid ROM calls in code you
want to smoke-test, or use MAME (references/debugging.md) for the real machine.

Steps run in order. "N" runs N frames with no key down. "KEY:N" holds KEY for N frames: a single
character (case matters: j is not J), or LEFT RIGHT UP DOWN ESC RET SPACE TAB, or PB0 PB1 PB2
(the buttons; PB0 = open-apple on a IIe). Join with + to hold a button and a key: PB0+LEFT:10.
A held key sets the keyboard strobe at the start of the step and again every --repeat frames
(default 4, 0 = once), the way auto-repeat feeds a game that clears $C010 each read.
A frame is 17,030 CPU cycles (NTSC, 65 cycles x 262 lines). $C019 reads bit 7 = 0 during the
last 4,550 cycles of each frame (vertical blank, IIe polarity).

After every step: a PNG of the displayed page (hi-res or lo-res; 560x384, NTSC colors
approximated), the text page printed when text is showing, the peeked bytes, and the count of
speaker toggles in the step. --wav=FILE writes the speaker as a 44.1 kHz square wave.
"""
import os
import re
import struct
import sys
import zlib

from py65.devices.mpu6502 import MPU as MPU6502
from py65.devices.mpu65c02 import MPU as MPU65C02

CYCLES_PER_FRAME = 17030
VBL_START = 192 * 65
EXIT_PC = 0xFFF0
KEYNAMES = {"LEFT": 0x08, "RIGHT": 0x15, "UP": 0x0B, "DOWN": 0x0A, "ESC": 0x1B,
            "RET": 0x0D, "SPACE": 0x20, "TAB": 0x09}
HGR_COLORS = {"violet": (0xFF, 0x44, 0xFD), "green": (0x14, 0xF5, 0x3C),
              "blue": (0x14, 0xCF, 0xFD), "orange": (0xFF, 0x6A, 0x3C)}
LORES = [(0, 0, 0), (0xE3, 0x1E, 0x60), (0x60, 0x4E, 0xBD), (0xFF, 0x44, 0xFD),
         (0x00, 0xA3, 0x60), (0x9C, 0x9C, 0x9C), (0x14, 0xCF, 0xFD), (0xD0, 0xC3, 0xFF),
         (0x60, 0x72, 0x03), (0xFF, 0x6A, 0x3C), (0x9C, 0x9C, 0x9C), (0xFF, 0xA0, 0xD0),
         (0x14, 0xF5, 0x3C), (0xD0, 0xDD, 0x8D), (0x72, 0xFF, 0xD0), (0xFF, 0xFF, 0xFF)]


def hgr_row(y):
    return (y & 7) * 0x400 + ((y >> 3) & 7) * 0x80 + (y >> 6) * 0x28


def text_row(r):
    return (r & 7) * 0x80 + (r >> 3) * 0x28


class Apple2Memory:
    """64K RAM with the $C000-$C0FF soft switches."""

    def __init__(self, machine):
        self.ram = bytearray(0x10000)
        self.m = machine

    def __getitem__(self, a):
        if isinstance(a, slice):
            return [self[i] for i in range(*a.indices(0x10000))]
        if 0xC000 <= a <= 0xC0FF:
            return self.m.io(a, None)
        return self.ram[a]

    def __setitem__(self, a, v):
        if isinstance(a, slice):
            for i, x in zip(range(*a.indices(0x10000)), v):
                self[i] = x
            return
        if 0xC000 <= a <= 0xC0FF:
            self.m.io(a, v)
            return
        self.ram[a] = v & 0xFF

    def __len__(self):
        return 0x10000


class Machine:
    def __init__(self, cpu):
        self.mem = Apple2Memory(self)
        self.cpu = (MPU65C02 if cpu == "65c02" else MPU6502)(memory=self.mem)
        self.latch = 0          # last key, bit 7 = strobe
        self.key_down = False
        self.buttons = 0        # bit n = PBn held
        self.text, self.mixed, self.page2, self.hires = True, False, False, False
        self.dhgr = False
        self.toggles = []       # cycle stamps of speaker accesses
        self.warned = set()

    def io(self, a, v):
        lo = a & 0xFF
        if lo < 0x10:
            if v is None:
                return self.latch
            if lo in (0x0C, 0x0D):      # 80COL off/on (write)
                self.dhgr_note(lo == 0x0D)
            return None
        if lo == 0x10:
            self.latch &= 0x7F
            return (0x80 if self.key_down else 0) | self.latch
        if lo == 0x19:
            pos = self.cpu.processorCycles % CYCLES_PER_FRAME
            return 0x00 if pos >= VBL_START else 0x80
        if 0x30 <= lo <= 0x3F:
            self.toggles.append(self.cpu.processorCycles)
            return 0
        if 0x50 <= lo <= 0x57:
            sw = (lo - 0x50) >> 1
            on = lo & 1
            if sw == 0:
                self.text = bool(on)
            elif sw == 1:
                self.mixed = bool(on)
            elif sw == 2:
                self.page2 = bool(on)
            else:
                self.hires = bool(on)
            return 0
        if lo in (0x5E, 0x5F):
            self.dhgr_note(lo == 0x5E)
            return 0
        if 0x61 <= lo <= 0x63:
            return 0x80 if self.buttons & (1 << (lo - 0x61)) else 0
        if lo >= 0x80 and lo not in self.warned:
            self.warned.add(lo)
            print(f"note: touched ${a:04X} (language card or slot I/O, not emulated)")
        return 0 if v is None else None

    def dhgr_note(self, on):
        if on and not self.dhgr:
            print("note: 80-column / double hi-res switch set; rendering stays single-res")
        self.dhgr = on

    def run_frames(self, n, key, repeat, frame_no):
        for f in range(n):
            if key is not None and (f == 0 or (repeat and f % repeat == 0)):
                self.latch = key | 0x80
            end = (frame_no + f + 1) * CYCLES_PER_FRAME
            cpu = self.cpu
            ram = self.mem.ram
            while cpu.processorCycles < end:
                if ram[cpu.pc] == 0x00:
                    return f"stopped: BRK at ${cpu.pc:04X}"
                cpu.step()
                pc = cpu.pc
                if pc >= 0xC100:
                    if pc == EXIT_PC:
                        return "exit (RTS from the program)"
                    return f"stopped: jumped to ${pc:04X} (ROM is not emulated)"
        return None

    # --- rendering ---------------------------------------------------------------------------
    def render(self):
        """Return (rgb rows of 280x192, text lines to print)."""
        ram = self.mem.ram
        pix = [[(0, 0, 0)] * 280 for _ in range(192)]
        lines = []
        gfx_rows = 0 if self.text else (160 if self.mixed else 192)
        if gfx_rows and self.hires:
            base = 0x4000 if self.page2 else 0x2000
            for y in range(gfx_rows):
                a = base + hgr_row(y)
                bits, pal = [], []
                for c in range(40):
                    b = ram[a + c]
                    for i in range(7):
                        bits.append((b >> i) & 1)
                        pal.append(b >> 7)
                row = pix[y]
                for x in range(280):
                    left = bits[x - 1] if x else 0
                    right = bits[x + 1] if x < 279 else 0
                    if bits[x]:
                        if left or right:
                            row[x] = (255, 255, 255)
                        else:
                            row[x] = self.hcolor(x, pal[x])
                    elif left and right:
                        row[x] = self.hcolor(x - 1, pal[x - 1])
        elif gfx_rows:
            base = 0x800 if self.page2 else 0x400
            for y in range(gfx_rows // 4):
                for c in range(40):
                    b = ram[base + text_row(y >> 1) + c]
                    color = LORES[(b >> 4) if y & 1 else (b & 15)]
                    for yy in range(4):
                        for xx in range(7):
                            pix[y * 4 + yy][c * 7 + xx] = color
        if self.text or self.mixed:
            base = 0x800 if self.page2 else 0x400
            first = 0 if self.text else 20
            for r in range(first, 24):
                a = base + text_row(r)
                lines.append("".join(self.screen_char(ram[a + c]) for c in range(40)))
        return pix, lines

    @staticmethod
    def hcolor(x, pal):
        if pal:
            return HGR_COLORS["orange" if x & 1 else "blue"]
        return HGR_COLORS["green" if x & 1 else "violet"]

    @staticmethod
    def screen_char(c):
        if c >= 0xA0:
            ch = c & 0x7F
        elif c >= 0x80:
            ch = (c & 0x1F) + 0x40
        else:                           # inverse / flashing
            v = c & 0x3F
            ch = v + 0x40 if v < 0x20 else v
        return chr(ch) if 0x20 <= ch < 0x7F else "."


def write_png(path, pix):
    raw = bytearray()
    for row in pix:
        line = bytearray([0])
        for (r, g, b) in row:
            line += bytes((r, g, b, r, g, b))
        raw += line + line      # 2x vertical
    def chunk(t, d):
        c = t + d
        return struct.pack(">I", len(d)) + c + struct.pack(">I", zlib.crc32(c) & 0xFFFFFFFF)
    w, h = len(pix[0]) * 2, len(pix) * 2
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    data += chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b"")
    open(path, "wb").write(data)


def write_wav(path, toggles, total_cycles, clock=1_020_484):
    rate = 44100
    n = int(total_cycles / clock * rate)
    out = bytearray(n * 2)
    level, t = -1, 0
    for i in range(n):
        cyc = i * clock / rate
        while t < len(toggles) and toggles[t] <= cyc:
            level, t = -level, t + 1
        struct.pack_into("<h", out, i * 2, level * 8000)
    hdr = b"RIFF" + struct.pack("<I", 36 + len(out)) + b"WAVEfmt " + struct.pack(
        "<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", len(out))
    open(path, "wb").write(hdr + out)


def load(path, load_opt):
    data = open(path, "rb").read()
    if data[:4] == b"\x00\x05\x16\x00":         # AppleSingle
        count = struct.unpack(">H", data[24:26])[0]
        fork, addr = None, None
        for i in range(count):
            eid, off, ln = struct.unpack(">III", data[26 + i * 12:38 + i * 12])
            if eid == 1:
                fork = data[off:off + ln]
            elif eid == 11:                     # ProDOS file info: access, type, aux type
                addr = struct.unpack(">HHI", data[off:off + 8])[2] & 0xFFFF
        return fork, addr if load_opt is None else load_opt
    return data, 0x6000 if load_opt is None else load_opt


def parse_num(s):
    return int(s.replace("$", "0x"), 16) if re.match(r"^(0x|\$)", s, re.I) else int(s)


def main(argv):
    opts = dict(a[2:].split("=", 1) for a in argv if a.startswith("--"))
    pos = [a for a in argv if not a.startswith("--")]
    if len(pos) < 2:
        sys.exit(__doc__)
    path, outdir, *steps = pos
    labels = {}
    if "labels" in opts:
        for line in open(opts["labels"]):
            m = re.match(r"al ([0-9A-Fa-f]+) \.(\S+)", line)
            if m:
                labels[m.group(2)] = int(m.group(1), 16)
    peeks = []
    for p in filter(None, opts.get("peek", "").split(",")):
        if re.match(r"^(0x|\$)", p, re.I):
            peeks.append((p, parse_num(p)))
        elif p in labels:
            peeks.append((p, labels[p]))
        else:
            sys.exit(f"unknown symbol {p} (pass --labels=FILE from ld65 -Ln)")

    data, addr = load(path, parse_num(opts["load"]) if "load" in opts else None)
    entry = parse_num(opts["entry"]) if "entry" in opts else addr
    m = Machine(opts.get("cpu", "6502"))
    m.mem.ram[addr:addr + len(data)] = data
    cpu = m.cpu
    cpu.sp = 0xFF
    ret = EXIT_PC - 1                           # RTS adds 1
    m.mem.ram[0x1FF], m.mem.ram[0x1FE] = ret >> 8, ret & 0xFF
    cpu.sp = 0xFD
    cpu.pc = entry
    repeat = int(opts.get("repeat", "4"))
    os.makedirs(outdir, exist_ok=True)
    print(f"loaded {len(data)} bytes at ${addr:04X}, entry ${entry:04X}")

    frame = 0
    for idx, step in enumerate(steps or ["60"], 1):
        keys, n = step.rsplit(":", 1) if ":" in step else ("", step)
        n = int(n)
        key, m.buttons = None, 0
        for k in filter(None, keys.split("+")):
            if re.fullmatch(r"PB[0-2]", k):
                m.buttons |= 1 << int(k[2])
            elif k.upper() in KEYNAMES:
                key = KEYNAMES[k.upper()]
            elif len(k) == 1:
                key = ord(k)
            else:
                sys.exit(f"unknown key {k}")
        m.key_down = key is not None
        before = len(m.toggles)
        stop = m.run_frames(n, key, repeat, frame)
        frame += n
        m.key_down = False
        pix, lines = m.render()
        name = os.path.join(outdir, f"{idx:02d}-{re.sub(r'[^A-Za-z0-9]', '_', step)}.png")
        write_png(name, pix)
        vals = " ".join(f"{p}={m.mem.ram[a]:02x}" for p, a in peeks)
        mode = "text" if m.text else ("hgr" if m.hires else "gr") + ("+mixed" if m.mixed else "")
        mode += " page2" if m.page2 else " page1"
        print(f"{step:10} {vals}  [{mode}] spkr={len(m.toggles) - before}  -> {name}")
        i = 0
        while i < len(lines):           # collapse runs of identical rows
            j = i
            while j + 1 < len(lines) and lines[j + 1] == lines[i]:
                j += 1
            print("    |" + lines[i] + "|" + (f"  x{j - i + 1}" if j > i else ""))
            i = j + 1
        if stop:
            print(stop, f"(pc=${cpu.pc:04X} after frame {frame})")
            break
    if "wav" in opts:
        write_wav(opts["wav"], m.toggles, cpu.processorCycles)
        print(f"audio -> {opts['wav']}")


if __name__ == "__main__":
    main(sys.argv[1:])
