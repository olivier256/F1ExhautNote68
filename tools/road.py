#!/usr/bin/env python3
"""Route en perspective pour les plans A et B (128 x 32 cellules), en C.

Plan A : la route claire, droite et centrée sur le pixel 256 (pixels 0 à
511), puis du transparent (512 à 1023). Plan B : la route sombre, centrée
sur 256, puis de l'herbe. Chaque plan n'a qu'une copie de sa route tous
les 1 024 pixels : un décalage de plusieurs centaines de pixels n'en
montre jamais une deuxième. Une ligne claire montre le plan A (et le plan
B aligné dessous) ; une ligne sombre fait défiler A sur son transparent.

Projection (F1 Exhaust Note 32) : horizon en ligne 96, caméra à 640 unités
au-dessus de la route, focale 128, demi-largeur de la route 768. Le point
de la route à la distance z est à la ligne 96 + 640 x 128 / z, et sa
demi-largeur à l'écran vaut 768 x (ligne - 96) / 640.

Sorties : tiles (dédupliquées, retournement horizontal compris), cartes
des plans A et B pour les lignes de cellules 12 à 27, et tables par
distance z (0 à 40 960, 160 segments) : hauteur sous l'horizon en 1/128
de ligne, et facteur de projection d'un écart latéral.

Usage : road.py sortie.c
"""
import sys

HORIZON = 96
LINES = 224 - HORIZON          # lignes de route : 96 à 223
CAM_H, FOCAL, HALF_W = 640, 128, 768
FIRST_TILE = 16                 # les tiles 0 à 15 restent libres
ROAD_LINES = LINES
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
    rows = range(HORIZON // 8, 28)            # lignes de cellules 12 à 27
    tiles, index = [bytes(32)], {bytes(32): (0, 0)}
    planes = {"A": [], "B": []}
    def flip(t):
        return bytes(((b & 15) << 4 | b >> 4) for r in range(8) for b in t[r * 4:r * 4 + 4][::-1])
    for name, dark in (("A", False), ("B", True)):
        for row in rows:
            for col in range(128):
                u0 = col * 8 - 256              # écart au centre de la route
                data = bytearray()
                for py in range(8):
                    y = row * 8 + py
                    for px in range(0, 8, 2):
                        def c(u):
                            if col >= 64:       # au-delà de la route
                                return SKY if name == "A" or y <= HORIZON else GRASS
                            return pixel(u, y, dark)
                        data.append(c(u0 + px) << 4 | c(u0 + px + 1))
                t = bytes(data)
                if t not in index:
                    index[t] = (len(tiles), 0)
                    index[flip(t)] = (len(tiles), 1)
                    tiles.append(t)
                n, hf = index[t]
                planes[name].append(0 if n == 0 else (FIRST_TILE + n - 1) | (hf << 11))
    return tiles[1:], planes


def main():
    tiles, planes = build()
    out = open(sys.argv[1], "w")
    out.write("/* Produit par tools/road.py : ne pas modifier. */\n#include \"md.h\"\n\n")
    out.write("const u16 road_first_tile = %d;\nconst u16 road_tile_count = %d;\n" % (FIRST_TILE, len(tiles)))
    out.write("const u32 road_tiles[] = {\n")
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n")
    for name in ("A", "B"):
        out.write("\n/* Plan %s, lignes de cellules 12 à 27 (128 entrées par ligne). */\n" % name)
        out.write("const u16 road_plane_%s[] = {\n" % name.lower())
        plane = planes[name]
        for i in range(0, len(plane), 16):
            out.write("    " + ", ".join("0x%04X" % v for v in plane[i:i + 16]) + ",\n")
        out.write("};\n")
    # Tables par distance z : y128 = 128 x 640 x 128 / z (hauteur sous
    # l'horizon, 1/128 de ligne : vers l'horizon, le centre de la route bouge
    # de plusieurs pixels par 1/16 de ligne), arrondi vers le haut : (y128 +
    # 127) >> 7 donne alors exactement ceil(y) ; kz = 4 x 128 x 2^14 / z : un
    # écart latéral X (unités) se projette en (X x kz) >> 14 quarts de pixel.
    y16 = [65535] + [min(65535, -(-128 * CAM_H * FOCAL // z)) for z in range(1, Z_MAX + 1)]
    kz = [32767] + [min(32767, round(4 * FOCAL * 16384 / z)) for z in range(1, Z_MAX + 1)]
    for name, table in (("road_y128", y16), ("road_kz", kz)):
        out.write("\nconst u16 %s[%d] = {\n" % (name, Z_MAX + 1))
        for i in range(0, Z_MAX + 1, 16):
            out.write("    " + ", ".join(str(v) for v in table[i:i + 16]) + ",\n")
        out.write("};\n")
    out.write("\n/* Inverses des petits écarts de hauteur (dy128 de 3 à 255) : 65536 / dy. */\n")
    out.write("const u16 road_recip[256] = { %s };\n" % ", ".join(str(65536 // d if d >= 3 else 0) for d in range(256)))
    out.write("\n/* Hauteur au-dessus de l'horizon (1/16 de pixel) d'un point de la route\n   à la distance d4 (quarts d'unité) : 16 x 640 x 128 / (4 x d4). */\n")
    v16 = [16 * (ROAD_LINES - 1)] + [min(16 * (ROAD_LINES - 1), 16 * CAM_H * FOCAL // (4 * d)) for d in range(1, D4_MAX)]
    out.write("const u16 road_v16[%d] = {\n" % D4_MAX)
    for i in range(0, D4_MAX, 16):
        out.write("    " + ", ".join(str(v) for v in v16[i:i + 16]) + ",\n")
    out.write("};\n")
    print("%s : %d tiles (%d octets de VRAM)" % (sys.argv[1], len(tiles), 32 * len(tiles)))


main()
