#!/usr/bin/env python3
"""Circuit (data/track.txt, format de F1 Exhaust Note 32) vers C.

Lignes 'road ENTREE TENUE SORTIE COURBE DENIVELE' : la courbure passe de 0
à COURBE pendant ENTREE segments (en p^2), reste à COURBE pendant TENUE,
puis revient à 0 pendant SORTIE (en cosinus). Le dénivelé et les lignes
'object' sont ignorés pour l'instant.

Sortie, un mot par segment, track_seg[] :
  bits 15 à 1 : courbure x CURVE_SCALE (signée, paire) ;
  bit 0       : 1 pour les segments sombres (bandes de RUMBLE segments).
Le moteur ajoute le mot entier à la pente : le bit sombre y pèse 1/65536
de pixel par ligne, invisible, et évite une seconde lecture.

Usage : track.py data/track.txt sortie.c
"""
import math
import sys

CURVE_SCALE = 1024
RUMBLE = 3

curves = []
for line in open(sys.argv[1]):
    f = line.split()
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

values = [max(-16384, min(16383, round(c * CURVE_SCALE / 2))) * 2 for c in curves]
n = len(values)
out = open(sys.argv[2], "w")
out.write("/* Produit par tools/track.py depuis %s : ne pas modifier. */\n#include \"md.h\"\n\n" % sys.argv[1])
words = [v | ((i // RUMBLE) & 1) for i, v in enumerate(values)]
out.write("const u16 track_count = %d;\n\nconst s16 track_seg[%d] = {\n" % (n, n))
for i in range(0, n, 16):
    out.write("    " + ", ".join(str(v) for v in words[i:i + 16]) + ",\n")
out.write("};\n")
print("%s : %d segments" % (sys.argv[2], n))
