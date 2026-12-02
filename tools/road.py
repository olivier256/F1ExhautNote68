#!/usr/bin/env python3
"""Route en perspective pour le plan B (128 x 32 cellules), en C.

Le plan contient deux routes droites et centrées, dessinées une fois pour
toutes : la version claire (pixels 0 à 511) et la sombre (512 à 1023). Le
défilement horizontal ligne par ligne choisit, pour chaque ligne d'écran,
la version (bande claire ou sombre) et le décalage (virages).

Projection (celle de F1 Exhaust Note 32) : horizon en ligne 96, caméra à
640 unités au-dessus de la route, focale 128, demi-largeur de la route
768. À la ligne y, la route est à la distance z = 640 x 128 / (y - 96) et
sa demi-largeur à l'écran vaut 768 x (y - 96) / 640 = 1,2 x (y - 96).

Sorties : tiles (dédupliquées, retournement horizontal compris), carte du
plan pour les lignes de cellules 12 à 27, table des distances par ligne, et
table inverse (ligne et échelle selon la distance) pour les objets.

Usage : road.py sortie.c
"""
import sys

HORIZON = 96
LINES = 224 - HORIZON          # lignes de route : 96 à 223
CAM_H, FOCAL, HALF_W = 640, 128, 768
FIRST_TILE = 16                 # les tiles 0 à 15 restent libres
ROAD_LINES = LINES
D4_MAX = 3072                   # distance des objets : 48 segments (PROP_D4_MAX)

# Couleurs (palette 0) : voir PALETTE dans src/road.c
SKY, GRASS, ASPHALT, ASPHALT_DARK, WHITE, RED = 0, 1, 2, 3, 4, 5


def pixel(u, y, dark):
    """Index de couleur au pixel u (écart au centre, en pixels) de la ligne y."""
    d = y - HORIZON
    if d <= 0:
        return SKY
    w = HALF_W * d / CAM_H      # demi-largeur de la route
    a = abs(u + 0.5)
    rumble = w / 7              # bordures
    line = max(0.5, w / 40)     # ligne centrale
    if a >= w:
        return GRASS
    if a >= w - rumble:
        return RED if dark else WHITE
    if not dark and a < line:
        return WHITE
    return ASPHALT_DARK if dark else ASPHALT


def build():
    rows = range(HORIZON // 8, 28)            # lignes de cellules 12 à 27
    tiles, index, plane = [bytes(32)], {bytes(32): (0, 0)}, []
    def flip(t):
        return bytes(((b & 15) << 4 | b >> 4) for r in range(8) for b in t[r * 4:r * 4 + 4][::-1])
    for row in rows:
        for col in range(128):
            dark = col >= 64
            u0 = (col & 63) * 8 - 256
            data = bytearray()
            for py in range(8):
                y = row * 8 + py
                for px in range(0, 8, 2):
                    data.append(pixel(u0 + px, y, dark) << 4 | pixel(u0 + px + 1, y, dark))
            t = bytes(data)
            if t not in index:
                index[t] = (len(tiles), 0)
                index[flip(t)] = (len(tiles), 1)
                tiles.append(t)
            n, hf = index[t]
            plane.append(0 if n == 0 else (FIRST_TILE + n - 1) | (hf << 11))
    return tiles[1:], plane


def main():
    tiles, plane = build()
    z4 = [0] + [CAM_H * FOCAL // 4 // d for d in range(1, LINES)]
    z4[0] = z4[1]
    out = open(sys.argv[1], "w")
    out.write("/* Produit par tools/road.py : ne pas modifier. */\n#include \"md.h\"\n\n")
    out.write("const u16 road_first_tile = %d;\nconst u16 road_tile_count = %d;\n" % (FIRST_TILE, len(tiles)))
    out.write("const u32 road_tiles[] = {\n")
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n\n/* Plan B, lignes de cellules 12 à 27 (128 entrées par ligne). */\n")
    out.write("const u16 road_plane[] = {\n")
    for i in range(0, len(plane), 16):
        out.write("    " + ", ".join("0x%04X" % v for v in plane[i:i + 16]) + ",\n")
    out.write("};\n\n/* Distance de la route par ligne d'écran (96 + i), en quarts d'unité. */\n")
    out.write("const u16 road_z4[%d] = {\n" % LINES)
    for i in range(0, LINES, 16):
        out.write("    " + ", ".join(str(v) for v in z4[i:i + 16]) + ",\n")
    out.write("};\n\n/* Hauteur au-dessus de l'horizon (1/16 de pixel) d'un point de la route\n   à la distance d4 (quarts d'unité) : 16 x 640 x 128 / (4 x d4). */\n")
    v16 = [16 * (ROAD_LINES - 1)] + [min(16 * (ROAD_LINES - 1), 16 * CAM_H * FOCAL // (4 * d)) for d in range(1, D4_MAX)]
    out.write("/* Projection d'un écart latéral : px x 16 = (écart en unités x road_kl[L]) >> 8,\n   L = ligne - 96 ; et inverses pour l'interpolation : 32768 / n. */\n")
    out.write("const u16 road_kl[%d] = { %s };\n" % (LINES, ", ".join(str(round(L * 256 * 16 / CAM_H)) for L in range(LINES))))
    out.write("const s16 road_recip[%d] = { 0, %s };\n" % (LINES + 1, ", ".join(str(min(32767, 32768 // n)) for n in range(1, LINES + 1))))
    out.write("const u16 road_v16[%d] = {\n" % D4_MAX)
    for i in range(0, D4_MAX, 16):
        out.write("    " + ", ".join(str(v) for v in v16[i:i + 16]) + ",\n")
    out.write("};\n")
    print("%s : %d tiles (%d octets de VRAM)" % (sys.argv[1], len(tiles), 32 * len(tiles)))


main()
