#!/usr/bin/env python3
"""Complète la ROM à un multiple de 128 Ko, écrit la fin de ROM (1A4) et la
somme de contrôle (18E) : somme des mots de 200 à la fin, sur 16 bits."""
import struct
import sys

path = sys.argv[1]
rom = bytearray(open(path, "rb").read())
size = max(0x20000, (len(rom) + 0x1FFFF) & ~0x1FFFF)
rom += b"\xFF" * (size - len(rom))
struct.pack_into(">I", rom, 0x1A4, size - 1)
total = sum(struct.unpack_from(">%dH" % ((size - 0x200) // 2), rom, 0x200)) & 0xFFFF
struct.pack_into(">H", rom, 0x18E, total)
open(path, "wb").write(rom)
print("%s : %d Ko, somme de contrôle %04X" % (path, size // 1024, total))
