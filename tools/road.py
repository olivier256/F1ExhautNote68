#!/usr/bin/env python3
"""Route en perspective pour le plan B (128 x 32 cellules), en C.

Plan B : la route claire, droite et centrée sur le pixel 256 (colonnes 0 à
63), la route sombre centrée sur 768 (colonnes 64 à 127), de l'herbe
autour. Le défilement d'une ligne choisit sa copie ; le plan A reste libre.

Projection (F1 Exhaust Note 32) : horizon en ligne 96, caméra à 640 unités
au-dessus de la route, focale 128, demi-largeur de la route 768. Le point
de la route à la distance z est à la ligne 96 + 640 x 128 / z, et sa
demi-largeur à l'écran vaut 768 x (ligne - 96) / 640.

Sorties : tiles (dédupliquées, retournement horizontal compris), carte du
plan B pour les lignes de cellules 12 à 27, et tables par ligne :
profondeur, décalage maximal, poids de la courbure ; et road_v16 (objets).

Usage : road.py sortie.c
"""
import sys

HORIZON = 96
LINES = 224 - HORIZON          # lignes de route : 96 à 223
CAM_H, FOCAL, HALF_W = 640, 128, 768
FIRST_TILE = 16                 # les tiles 0 à 15 restent libres
ROAD_LINES = LINES
ROAD_LMIN = 2                   # lignes L < 2 : au-delà de 160 segments (ROAD_LMIN de road.h)
D4_MAX = 3072                   # distance des objets : 48 segments (PROP_D4_MAX)
Z_MAX = 160 * 256               # 160 segments (DRAW_DISTANCE)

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
    """Plan B seul : route claire centrée sur le pixel 256 (colonnes 0 à 63),
    route sombre centrée sur 768 (colonnes 64 à 127), de l'herbe autour."""
    rows = range(HORIZON // 8, 28)            # lignes de cellules 12 à 27
    tiles, index = [bytes(32)], {bytes(32): (0, 0)}
    plane = []
    def flip(t):
        return bytes(((b & 15) << 4 | b >> 4) for r in range(8) for b in t[r * 4:r * 4 + 4][::-1])
    for row in rows:
        for col in range(128):
            dark = col >= 64
            u0 = col * 8 - (768 if dark else 256)   # écart au centre de sa route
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


def F(L):
    """Décalage (16.16) d'un virage constant de courbure 1 à la ligne 96 + L."""
    return 20480 / (L + 0.5)


def wshift():
    e_list, d = [0] * ROAD_LINES, F(128) - F(129)
    for L in range(ROAD_LINES - 1, ROAD_LMIN - 1, -1):
        target = F(L) - F(L + 1)
        e = min(range(31), key=lambda e: abs(d + 2 ** (13 - e) - target))
        d += 2 ** (13 - e)
        e_list[L] = e
    return e_list


def half_width(L):
    """Demi-largeur de la route (pixels) en bas de la ligne 96 + L."""
    return HALF_W * (L + 1) / CAM_H


def main():
    tiles, planes = build()
    out = open(sys.argv[1], "w")
    out.write("/* Produit par tools/road.py : ne pas modifier. */\n#include \"md.h\"\n\n")
    out.write("const u16 road_first_tile = %d;\nconst u16 road_tile_count = %d;\n" % (FIRST_TILE, len(tiles)))
    out.write("const u32 road_tiles[] = {\n")
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n")
    out.write("\n/* Plan B, lignes de cellules 12 à 27 (128 entrées par ligne). */\n")
    out.write("const u16 road_plane_b[] = {\n")
    for i in range(0, len(planes), 16):
        out.write("    " + ", ".join("0x%04X" % v for v in planes[i:i + 16]) + ",\n")
    out.write("};\n")
    # Profondeur de chaque ligne (milieu de la ligne 96 + L) : z = 640 x 128 /
    # (L + 0,5). Les lignes L < LMIN sont au-delà de 160 segments (herbe).
    z = [round(CAM_H * FOCAL / (L + 0.5)) for L in range(ROAD_LINES)]
    zline = [v if v + 255 < Z_MAX else 0 for v in z]
    assert all((v == 0) == (L < ROAD_LMIN) for L, v in enumerate(zline))
    out.write("\n/* Profondeur (unités du monde) du milieu de chaque ligne 96 + L ; 0 au-delà\n   de 160 segments. */\n")
    out.write("const u16 road_zline[%d] = { %s };\n" % (ROAD_LINES, ", ".join(map(str, zline))))
    # Décalage maximal : au-delà, l'autre copie de la route entrerait à l'écran.
    shmax = [512 - 160 - int(-(-half_width(L) // 1)) - 1 for L in range(ROAD_LINES)]
    assert min(shmax) == 197    # SAFE de src/road_asm.S
    out.write("\n/* Décalage maximal du centre (pixels) : l'autre copie reste hors de l'écran. */\n")
    out.write("const s16 road_shmax[%d] = { %s };\n" % (ROAD_LINES, ", ".join(map(str, shmax))))
    # Poids de la courbure par ligne : avec x(L) = c x F(L), F(L) = 20 480 /
    # (L + 0,5) (16.16 ; projection exacte d'un virage constant, voir
    # src/road.c), la pente doit valoir F(L) - F(L + 1). Chaque ligne ajoute
    # (c << 13) >> e : e choisi ligne par ligne pour que la pente cumulée
    # suive la cible (diffusion de l'erreur).
    out.write("\n/* Décalage e de chaque ligne : la pente reçoit (courbure << 13) >> e. */\n")
    out.write("const u16 road_wshift[%d] = { %s };\n" % (ROAD_LINES, ", ".join(map(str, wshift()))))
    out.write("\n/* Hauteur au-dessus de l'horizon (1/16 de pixel) d'un point de la route\n   à la distance d4 (quarts d'unité) : 16 x 640 x 128 / (4 x d4). */\n")
    v16 = [16 * (ROAD_LINES - 1)] + [min(16 * (ROAD_LINES - 1), 16 * CAM_H * FOCAL // (4 * d)) for d in range(1, D4_MAX)]
    out.write("const u16 road_v16[%d] = {\n" % D4_MAX)
    for i in range(0, D4_MAX, 16):
        out.write("    " + ", ".join(str(v) for v in v16[i:i + 16]) + ",\n")
    out.write("};\n")
    print("%s : %d tiles (%d octets de VRAM)" % (sys.argv[1], len(tiles), 32 * len(tiles)))


if __name__ == "__main__":
    main()
