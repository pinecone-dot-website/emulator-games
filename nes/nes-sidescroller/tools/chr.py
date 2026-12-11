#!/usr/bin/env python3
"""Convert assets/tiles.txt (ASCII-art tiles) into an 8 KB CHR ROM image.

A tile is a line "tile $NN  optional description" followed by 8 rows of 8 characters:
  .  color 0 (transparent for sprites, backdrop for background)
  1 2 3  palette colors 1-3
Lines starting with # are comments. Tiles not listed stay blank.
"""
import re
import sys


def main(src, dst):
    out = bytearray(8192)
    lines = open(src).read().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].strip()
        i += 1
        if not line or line.startswith("#"):
            continue
        m = re.match(r"tile\s+\$([0-9A-Fa-f]{1,3})\b", line)
        if not m:
            sys.exit(f"{src}:{i}: expected 'tile $NN', got {line!r}")
        idx = int(m.group(1), 16)
        if idx >= 512:
            sys.exit(f"{src}:{i}: tile ${idx:X} is past the end of CHR (max $1FF)")
        for r in range(8):
            row = lines[i + r].strip() if i + r < len(lines) else ""
            if len(row) != 8 or any(c not in ".123" for c in row):
                sys.exit(f"{src}:{i + r + 1}: tile row must be 8 of . 1 2 3, got {row!r}")
            p0 = p1 = 0
            for c in row:
                v = 0 if c == "." else int(c)
                p0 = (p0 << 1) | (v & 1)
                p1 = (p1 << 1) | (v >> 1)
            out[idx * 16 + r] = p0
            out[idx * 16 + 8 + r] = p1
        i += 8
    open(dst, "wb").write(out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
