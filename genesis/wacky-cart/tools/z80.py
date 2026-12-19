#!/usr/bin/env python3
"""The Z80 sound driver and its drum samples, assembled here so no Z80 toolchain is needed.

The Z80 owns the YM2612. It plays one 8-bit DAC sample stream from Z80 RAM, timed by
YM timer A (TA = 1019: 53267 / 5 = 10653 Hz NTSC), and applies FM register writes that
the 68000 queues in a ring buffer. The Z80 never touches the 68000 bus, so VDP DMA can
start at any time (a Z80 access to the 68k bus during a DMA start can corrupt VRAM), and
the 68000 never writes the YM, so a bus request cannot split the Z80's address/data pair.

Z80 RAM:
  $0000  driver
  $0200  samples, up to $1DFF
  $1E00  ring: 64 entries of (port 0/2, register, value, unused)
  $1F00  WR  ring write offset (68000 owned)
  $1F01  RD  ring read offset (Z80 owned)
  $1F02  TRIG  sample number + 1 to start (68000 sets, Z80 clears)
  $1F10  sample table: start (2 bytes), length (2 bytes), little-endian
  $1FF0  stack top
"""
import math
import random
import re

RING, WR, RD, TRIG, TABLE, STACK, SAMPLES = 0x1E00, 0x1F00, 0x1F01, 0x1F02, 0x1F10, 0x1FF0, 0x0200
RATE = 53267 / 5

SOURCE = f'''
        di
        ld sp,{STACK}
        ld hl,$4000
        ld (hl),$24       ; timer A = 1019 (high 8 bits, then low 2)
        inc hl
        ld (hl),$FE
        dec hl
        ld (hl),$25
        inc hl
        ld (hl),$03
        dec hl
        ld (hl),$27       ; load and enable timer A, reset its flag
        inc hl
        ld (hl),$15
        dec hl
        ld (hl),$2B       ; channel 6 is the DAC
        inc hl
        ld (hl),$80
        dec hl
        ld (hl),$2A
        inc hl
        ld (hl),$80
        exx
        ld de,0           ; DE' samples left, HL' next sample
        exx
loop:   ld a,($4000)
        rrca              ; timer A overflow -> carry
        jr nc,queue
        ld a,$27
        ld ($4000),a
        ld a,$15
        ld ($4001),a
        exx
        ld a,d
        or e
        jr z,idle
        ld a,$2A
        ld ($4000),a
        ld a,(hl)
        ld ($4001),a
        inc hl
        dec de
idle:   exx
queue:  ld hl,{RD}
        ld a,({WR})
        cp (hl)
        jr z,trig
        ld l,(hl)
        ld h,{RING >> 8}
busy:   ld a,($4000)
        rla
        jr c,busy
        ld a,(hl)
        inc l
        ld b,(hl)
        inc l
        ld c,(hl)
        inc l
        inc l
        or a
        jr nz,part2
        ld a,b
        ld ($4000),a
        ld a,c
        ld ($4001),a
        jr done
part2:  ld a,b
        ld ($4002),a
        ld a,c
        ld ($4003),a
done:   ld a,l
        ld ({RD}),a
        jp loop
trig:   ld a,({TRIG})
        or a
        jr z,again
        dec a
        add a,a
        add a,a
        add a,{TABLE & 255}
        ld l,a
        ld h,{TABLE >> 8}
        ld e,(hl)
        inc l
        ld d,(hl)
        inc l
        ld c,(hl)
        inc l
        ld b,(hl)
        push de
        push bc
        exx
        pop de
        pop hl
        exx
        xor a
        ld ({TRIG}),a
again:  jp loop
'''

# Opcodes used by the driver. n = byte, nn = word, e = relative jump.
OPS = {
    'di': [0xF3], 'exx': [0xD9], 'rrca': [0x0F], 'rla': [0x17], 'xor a': [0xAF], 'or a': [0xB7],
    'or e': [0xB3], 'dec a': [0x3D], 'add a,a': [0x87], 'inc hl': [0x23], 'dec hl': [0x2B],
    'dec de': [0x1B], 'inc l': [0x2C], 'cp (hl)': [0xBE], 'ld a,(hl)': [0x7E], 'ld l,(hl)': [0x6E],
    'ld b,(hl)': [0x46], 'ld c,(hl)': [0x4E], 'ld d,(hl)': [0x56], 'ld e,(hl)': [0x5E],
    'ld a,b': [0x78], 'ld a,c': [0x79], 'ld a,d': [0x7A], 'ld a,l': [0x7D], 'ld l,a': [0x6F],
    'push de': [0xD5], 'push bc': [0xC5], 'pop de': [0xD1], 'pop hl': [0xE1],
    'ld sp,nn': [0x31], 'ld hl,nn': [0x21], 'ld de,nn': [0x11], 'ld (hl),n': [0x36],
    'ld a,n': [0x3E], 'ld h,n': [0x26], 'add a,n': [0xC6], 'ld a,(nn)': [0x3A], 'ld (nn),a': [0x32],
    'jp nn': [0xC3], 'jr e': [0x18], 'jr nc,e': [0x30], 'jr c,e': [0x38], 'jr z,e': [0x28],
    'jr nz,e': [0x20],
}


def number(text, labels):
    text = text.strip()
    if text in labels:
        return labels[text]
    return int(text[1:], 16) if text.startswith('$') else int(text, 0)


def assemble(source):
    lines = []
    for raw in source.splitlines():
        line = raw.split(';')[0].strip()
        if not line:
            continue
        label = None
        if ':' in line.split()[0]:
            label, _, line = line.partition(':')
            line = line.strip()
        lines.append((label, line))

    def encode(line, labels, pc, check=True):
        op, _, args = line.partition(' ')
        args = args.replace(' ', '')
        # Try the literal form, then with an operand replaced by (nn), nn, n or e.
        tail = r'(?<=,)[^,()]+$|^[^,()]+$'
        shapes = [(args, None), (re.sub(r'\((?!hl\))[^)]+\)', '(nn)', args), '(nn)'),
                  (re.sub(tail, 'nn', args), 'nn'), (re.sub(tail, 'n', args), 'n'),
                  (re.sub(tail, 'e', args), 'e')]
        for shape, kind in shapes:
            key = f'{op} {shape}'.strip()
            if key not in OPS or (kind and shape == args):
                continue
            code = list(OPS[key])
            if kind == 'nn':
                v = number(args.split(',')[-1], labels)
                code += [v & 255, v >> 8]
            elif kind == '(nn)':
                v = number(re.search(r'\(([^)]+)\)', args).group(1), labels)
                code += [v & 255, v >> 8]
            elif kind == 'n':
                code += [number(args.split(',')[-1], labels) & 255]
            elif kind == 'e':
                offset = number(args.split(',')[-1], labels) - (pc + 2)
                assert not check or -128 <= offset < 128, (line, offset)
                code += [offset & 255]
            return code
        raise ValueError(f'cannot assemble: {line}')

    labels, pc = {}, 0
    for label, line in lines:                     # pass 1: sizes with placeholder labels
        if label:
            labels[label] = pc
        if line:
            pc += len(encode(line, {**{lab: 0 for lab, _ in lines if lab}, **labels}, pc, check=False))
    out = []
    for label, line in lines:                     # pass 2
        if line:
            out += encode(line, labels, len(out))
    return out


# ------------------------------------------------------------------ drum samples
def synth():
    rng = random.Random(1989)
    def render(n, fn):
        return [fn(i / RATE) for i in range(n)]

    def kick(t):
        f = 45 + 110 * math.exp(-t * 30)
        phase = 2 * math.pi * (45 * t + 110 * (1 - math.exp(-t * 30)) / 30)
        click = math.exp(-t * 600) * 0.6
        return math.sin(phase) * math.exp(-t * 14) + click * (rng.random() - .5)

    def snare(t):
        tone = math.sin(2 * math.pi * 185 * t) * math.exp(-t * 30) * 0.6
        noise = (rng.random() * 2 - 1) * math.exp(-t * 18)
        return tone + noise * 0.8

    hp = [0.0]
    def hat(t):
        x = rng.random() * 2 - 1
        y = x - hp[0]
        hp[0] = x
        return y * 0.55 * math.exp(-t * 55)

    def tom(t):
        phase = 2 * math.pi * (90 * t + 60 * (1 - math.exp(-t * 12)) / 12)
        return math.sin(phase) * math.exp(-t * 11) + (rng.random() - .5) * 0.15 * math.exp(-t * 40)

    sounds = {'kick': render(1700, kick), 'snare': render(2000, snare),
              'hat': render(600, hat), 'tom': render(1900, tom)}
    out = {}
    for name, s in sounds.items():
        peak = max(abs(v) for v in s)
        # Soft-clip for loudness, then 8-bit unsigned around $80.
        data = [max(1, min(255, 128 + round(118 * math.tanh(1.6 * v / peak) / math.tanh(1.6)))) for v in s]
        out[name] = data
    return out


DRUMS = ('kick', 'snare', 'hat', 'tom')   # sample numbers 1-4 (TRIG values)


def emit():
    code = assemble(SOURCE)
    assert len(code) < SAMPLES, len(code)
    samples = synth()
    blob, table, addr = [], [], SAMPLES
    for name in DRUMS:
        data = samples[name]
        table += [addr & 255, addr >> 8, len(data) & 255, len(data) >> 8]
        blob += data
        addr += len(data)
    assert addr <= RING, f'samples overflow Z80 RAM: ${addr:04X}'
    lines = ['/* Generated by tools/z80.py: Z80 driver and DAC drums. */']
    lines.append(f'#define Z80_RING 0x{RING:04X}\n#define Z80_WR 0x{WR:04X}\n#define Z80_RD 0x{RD:04X}\n#define Z80_TRIG 0x{TRIG:04X}')
    lines.append(f'#define Z80_TABLE 0x{TABLE:04X}\n#define Z80_SAMPLES 0x{SAMPLES:04X}')
    for i, name in enumerate(DRUMS):
        lines.append(f'#define DRUM_{name.upper()} {i + 1}')
    lines.append('static const u8 z80_driver[] = {' + ','.join(map(str, code)) + '};')
    lines.append('static const u8 z80_samples[] = {' + ','.join(map(str, blob)) + '};')
    lines.append('static const u8 z80_table[] = {' + ','.join(map(str, table)) + '};')
    return '\n'.join(lines) + '\n', len(code), addr - SAMPLES


if __name__ == '__main__':
    import sys
    text, code, data = emit()
    sys.stdout.write(text)
    print(f'/* driver {code} bytes, samples {data} bytes */')
