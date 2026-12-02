#!/usr/bin/env python3
"""Circuit (data/track.txt, format de F1 Exhaust Note 32) vers C.

Lignes 'road ENTREE TENUE SORTIE COURBE DENIVELE' : la courbure passe de 0
à COURBE pendant ENTREE segments (en p^2), reste à COURBE pendant TENUE,
puis revient à 0 pendant SORTIE (en cosinus). Le dénivelé est ignoré pour
l'instant.

Lignes 'object TYPE X PREMIER DERNIER PAS' : un objet tous les PAS
segments, à l'écart X du centre de la route. Types, dans l'ordre de
tools/props.py : tires, billboard, palm.

Sortie, un mot par segment, track_seg[] :
  bits 15 à 1 : courbure, en 1/16 d'unité du monde par segment² : ce que
                gagne, d'un segment au suivant, la pente latérale de la
                route (COURBE x CURVE_K x 16, signée) ;
  bit 0       : 1 pour les segments sombres (bandes de RUMBLE segments).

Usage : track.py data/track.txt sortie.c
"""
import math
import sys

CURVE_K = 8        # unités du monde par segment², pour une COURBE de 1
TYPES = ["tires", "billboard", "palm"]
RUMBLE = 3

curves, objects = [], []
for line in open(sys.argv[1]):
    f = line.split()
    if f and f[0] == "object":
        kind = TYPES.index(f[1])
        x, first, last, step = int(f[2]), int(f[3]), int(f[4]), int(f[5])
        objects += [(s, x, kind) for s in range(first, last + 1, step)]
    if not f or f[0] != "road":
        continue
    entree, tenue, sortie, courbe = int(f[1]), int(f[2]), int(f[3]), float(f[4])
    for i in range(entree):
        p = (i + 1) / entree
        curves.append(courbe * p * p)
    curves += [courbe] * tenue
    for i in range(sortie):
        p = (i + 1) / sortie
        curves.append(courbe * (1 + math.cos(math.pi * p)) / 2)

values = [max(-16384, min(16383, round(c * CURVE_K * 16))) * 2 for c in curves]
n = len(values)
out = open(sys.argv[2], "w")
out.write("/* Produit par tools/track.py depuis %s : ne pas modifier. */\n#include \"md.h\"\n\n" % sys.argv[1])
words = [v | ((i // RUMBLE) & 1) for i, v in enumerate(values)]
out.write("const u16 track_count = %d;\n\nconst s16 track_seg[%d] = {\n" % (n, n))
for i in range(0, n, 16):
    out.write("    " + ", ".join(str(v) for v in words[i:i + 16]) + ",\n")
out.write("};\n")
objects.sort()
out.write("\n/* Objets, par segment croissant ; kx = écart x 65536 / 10240. */\n")
out.write("const u16 track_object_count = %d;\n" % len(objects))
out.write("const u16 track_object_seg[] = { %s };\n" % ", ".join(str(o[0]) for o in objects))
out.write("const s16 track_object_kx[] = { %s };\n" % ", ".join(str(round(o[1] * 65536 / 10240)) for o in objects))
out.write("const u8 track_object_type[] = { %s };\n" % ", ".join(str(o[2]) for o in objects))
print("%s : %d segments, %d objets" % (sys.argv[2], n, len(objects)))
