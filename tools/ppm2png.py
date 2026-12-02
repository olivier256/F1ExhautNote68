#!/usr/bin/env python3
"""Convertit une capture PPM (P6) de BlastEm en PNG, sans dépendance."""
import struct, sys, zlib

def lire_ppm(path):
    data = open(path, "rb").read()
    parts, pos = [], 0
    while len(parts) < 4:
        while data[pos:pos+1].isspace():
            pos += 1
        fin = pos
        while not data[fin:fin+1].isspace():
            fin += 1
        parts.append(data[pos:fin])
        pos = fin
    return int(parts[1]), int(parts[2]), data[pos+1:]

def ecrire_png(path, w, h, rgb):
    brut = b"".join(b"\x00" + rgb[y*w*3:(y+1)*w*3] for y in range(h))
    def bloc(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    png = b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += bloc(b"IDAT", zlib.compress(brut, 9)) + bloc(b"IEND", b"")
    open(path, "wb").write(png)

for src in sys.argv[1:]:
    w, h, rgb = lire_ppm(src)
    ecrire_png(src[:-4] + ".png", w, h, rgb)
