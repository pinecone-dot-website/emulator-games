#!/usr/bin/env python3
"""Pad a Genesis ROM to an even size and write the header checksum.

  python3 fix-checksum.py game.bin [--pad=131072]

The checksum is the 16-bit sum of every big-endian word from $200 to the end of the file,
stored at $18E. The console itself never checks it; some games and emulators warn when it is
wrong. --pad rounds the file up to a multiple of N bytes with $FF (flash carts like powers of 2).
The ROM-end field at $1A4 is updated to the padded size - 1.
"""
import struct
import sys


def main(argv):
    path = argv[0]
    pad = next((int(a.split("=", 1)[1], 0) for a in argv if a.startswith("--pad=")), 2)
    rom = bytearray(open(path, "rb").read())
    if len(rom) % pad:
        rom += b"\xff" * (pad - len(rom) % pad)
    if len(rom) < 0x200:
        sys.exit("ROM is shorter than its header")
    struct.pack_into(">I", rom, 0x1A4, len(rom) - 1)
    total = sum(struct.unpack_from(">%dH" % ((len(rom) - 0x200) // 2), rom, 0x200)) & 0xFFFF
    struct.pack_into(">H", rom, 0x18E, total)
    open(path, "wb").write(rom)
    print(f"{path}: {len(rom)} bytes, checksum ${total:04X}")


if __name__ == "__main__":
    main(sys.argv[1:])
