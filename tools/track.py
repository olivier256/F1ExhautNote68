#!/usr/bin/env python3
"""Circuit (data/track.txt) vers C, pour la ROM. Lecture : tools/trackdef.py.

Sortie, un mot par segment, track_seg[] :
  bits 15 à 1 : courbure, en 1/256 d'unité du monde (signée) ;
  bit 0       : 1 pour les segments sombres (bandes de trackdef.RUMBLE).
Et les objets : segment, écart latéral (kx = écart x 65536 / 10240), type
(dans l'ordre de trackdef.TYPES, qui est celui de tools/props.py).

Usage : track.py data/track.txt sortie.c
"""
import sys

import trackdef

track = trackdef.load(sys.argv[1])
n = len(track)
out = open(sys.argv[2], "w")
out.write("/* Produit par tools/track.py depuis %s : ne pas modifier. */\n#include \"md.h\"\n\n" % sys.argv[1])
words = [c * 2 | track.dark(i) for i, c in enumerate(track.curve256)]
out.write("const u16 track_count = %d;\n\nconst s16 track_seg[%d] = {\n" % (n, n))
for i in range(0, n, 16):
    out.write("    " + ", ".join(str(v) for v in words[i:i + 16]) + ",\n")
out.write("};\n")
objects = track.objects
out.write("\n/* Objets, par segment croissant ; kx = écart x 65536 / 10240. */\n")
out.write("const u16 track_object_count = %d;\n" % len(objects))
out.write("const u16 track_object_seg[] = { %s };\n" % ", ".join(str(o[0]) for o in objects))
out.write("const s16 track_object_kx[] = { %s };\n" % ", ".join(str(round(o[1] * 65536 / 10240)) for o in objects))
out.write("const u8 track_object_type[] = { %s };\n" % ", ".join(str(o[2]) for o in objects))
print("%s : %d segments, %d objets" % (sys.argv[2], n, len(objects)))
