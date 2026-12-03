#!/usr/bin/env python3
"""Circuit (data/track.txt) vers C, pour la ROM. Lecture : tools/trackdef.py.

Sorties, par segment : track_curve[] (courbure en 1/256 d'unité du monde,
signée) et track_dark[] (1 pour les segments sombres, bandes de
trackdef.RUMBLE). Les deux tables continuent sur EXTRA segments au-delà de
la fin du circuit (les premiers, recopiés) : le moteur de route parcourt
160 segments sans tester le retour au début.
Et les objets : segment, écart latéral (kx = écart x 256 / CAM_H), type
(dans l'ordre de trackdef.TYPES, qui est celui de tools/props.py).

Usage : track.py data/track.txt sortie.c
"""
import sys

import road  # noqa: E402
import trackdef

track = trackdef.load(sys.argv[1])
n = len(track)
out = open(sys.argv[2], "w")
out.write("/* Produit par tools/track.py depuis %s : ne pas modifier. */\n#include \"md.h\"\n\n" % sys.argv[1])
EXTRA = 160
curve = [track.curve(i) for i in range(n + EXTRA)]
dark = [track.dark(i) for i in range(n + EXTRA)]
# road_update interpole entre deux segments voisins : écart sur 16 bits signés.
assert all(abs(curve[i + 1] - curve[i]) <= 32767 for i in range(n + EXTRA - 1))
out.write("const u16 track_count = %d;\n\nconst s16 track_curve[%d] = {\n" % (n, n + EXTRA))
for i in range(0, n + EXTRA, 16):
    out.write("    " + ", ".join(str(v) for v in curve[i:i + 16]) + ",\n")
out.write("};\n\nconst u16 track_dark[%d] = {\n" % (n + EXTRA))
for i in range(0, n + EXTRA, 32):
    out.write("    " + ", ".join(str(v) for v in dark[i:i + 32]) + ",\n")
out.write("};\n")
objects = track.objects
out.write("\n/* Objets, par segment croissant ; kx = écart x 256 / CAM_H (%d). */\n" % road.CAM_H)
out.write("const u16 track_object_count = %d;\n" % len(objects))
out.write("const u16 track_object_seg[] = { %s };\n" % ", ".join(str(o[0]) for o in objects))
out.write("const s16 track_object_kx[] = { %s };\n" % ", ".join(str(round(o[1] * 256 / road.CAM_H)) for o in objects))
out.write("const u8 track_object_type[] = { %s };\n" % ", ".join(str(o[2]) for o in objects))
print("%s : %d segments, %d objets" % (sys.argv[2], n, len(objects)))
