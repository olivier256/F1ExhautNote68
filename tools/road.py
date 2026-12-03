#!/usr/bin/env python3
"""La route vue d'une caméra basse (inspirée de F1 Exhaust Note arcade), pour
le plan B (128 x 32 cellules : 1 024 x 256 pixels), en C.

Projection : horizon en ligne 120, caméra à CAM_H unités au-dessus de la
route, focale FOCAL, demi-largeur de la route 768. La ligne 120 + L voit la
route à la distance z = CAM_H x FOCAL / (L + 0,5), et sa demi-largeur vaut
768 x (L + 0,5) / CAM_H pixels : près de 5 écrans de large en bas.

Le plan B est une pile de lignes de route, une par ligne d'écran L et par
couleur : la claire en rangée 120 + L, la sombre en rangée L ; la rangée 104
n'est que de l'herbe. Une interruption à chaque ligne (src/crt0.s) écrit le
défilement vertical de la ligne suivante : chaque ligne d'écran choisit sa
rangée (sa largeur et sa couleur ; plus tard, les bosses). Le défilement
horizontal place la route.

Chaque rangée fait le tour des 1 024 pixels : bord gauche (extérieur) en
PL = 64, bordure, bitume, bordure, bord droit en PR, herbe jusqu'au tour
suivant. Une route plus étroite que l'écran (demi-largeur <= 160) est
dessinée à sa vraie largeur (PR = PL + 2 w). Une route plus large ne montre
jamais ses deux bords à la fois : la rangée est resserrée (PR = PL + SPAN,
au moins 320 pixels de bitume et 320 d'herbe), et le moteur cale le
défilement sur le bord visible, ou sur le bitume si aucun ne l'est.

Sorties : tiles (dédupliquées, retournements compris), carte du plan B,
tables par ligne : profondeur, demi-largeur, bord droit, défilement « tout
bitume », poids de la courbure ; road_v16 (objets) ; et la voiture du
plan A (tools/car.py).

Usage : road.py sortie.c
"""
import sys

HORIZON = 120
LINES = 224 - HORIZON          # lignes de route : 120 à 223
ROAD_LINES = LINES
CAM_H, FOCAL, HALF_W = 110, 372, 768
FIRST_TILE = 16                 # les tiles 0 à 15 restent libres
D4_MAX = 3072                   # distance des objets : 48 segments (PROP_D4_MAX)
Z_MAX = 160 * 256               # 160 segments (DRAW_DISTANCE)
PL, SPAN = 64, 600              # bord gauche de chaque rangée ; largeur resserrée
DARK_ROW, GRASS_ROW = 0, 104    # rangée de la ligne L : claire 120 + L, sombre L

# Couleurs (palette 0) : voir palette dans src/road.c
SKY, GRASS, ASPHALT, ASPHALT_DARK, WHITE, RED, SKY_OPAQUE = 0, 1, 2, 3, 4, 5, 6


def zline(L):
    return round(CAM_H * FOCAL / (L + 0.5))


# Lignes L < ROAD_LMIN : de l'herbe. La ligne 121 (L = 1) couvrirait 43
# segments : un seul échantillon de courbure la ferait sauter d'une image à
# l'autre (jusqu'à 39 px) ; la route s'arrête donc à la ligne 122, à 64
# segments.
ROAD_LMIN = 2
assert zline(ROAD_LMIN) + 255 < Z_MAX


def half_width(L):
    """Demi-largeur de la route (pixels) à la ligne 120 + L."""
    return max(1, round(HALF_W * (L + 0.5) / CAM_H))


def rumble(L):
    return max(1, round(half_width(L) / 7))


def right_edge(L):
    w = half_width(L)
    return PL + 2 * w if w <= 160 else PL + SPAN


def row_of(L, dark):
    return DARK_ROW + L if dark else HORIZON + L


def row_pixels(R):
    """Les 1 024 pixels de la rangée R du plan B."""
    L, dark = None, False
    if HORIZON <= R < HORIZON + LINES:
        L = R - HORIZON
    elif DARK_ROW <= R < DARK_ROW + LINES:
        L, dark = R - DARK_ROW, True
    if L is None:
        return [GRASS] * 1024
    r, pr = rumble(L), right_edge(L)
    out = []
    for p in range(1024):
        if PL <= p < PL + r or pr - r <= p < pr:
            out.append(RED if dark else WHITE)
        elif PL + r <= p < pr - r:
            out.append(ASPHALT_DARK if dark else ASPHALT)
        else:
            out.append(GRASS)
    return out


def all_rows(_cache=[]):
    if not _cache:
        _cache.append([row_pixels(R) for R in range(256)])
    return _cache[0]


def build():
    rows = all_rows()
    tiles, index = [bytes(32)], {}
    plane = []

    def hflip(t):
        return bytes(((b & 15) << 4 | b >> 4) for r in range(8) for b in t[r * 4:r * 4 + 4][::-1])

    def vflip(t):
        return b"".join(t[r * 4:r * 4 + 4] for r in range(7, -1, -1))
    for cy in range(32):
        for cx in range(128):
            data = bytearray()
            for py in range(8):
                row = rows[cy * 8 + py]
                for px in range(0, 8, 2):
                    data.append(row[cx * 8 + px] << 4 | row[cx * 8 + px + 1])
            t = bytes(data)
            if t not in index:
                n = len(tiles)
                tiles.append(t)
                for f, v in ((t, 0), (hflip(t), 1 << 11), (vflip(t), 1 << 12), (vflip(hflip(t)), 3 << 11)):
                    index.setdefault(f, (n, v))
            n, fl = index[t]
            plane.append((FIRST_TILE + n - 1) | fl)
    return tiles[1:], plane


def F(L):
    """Décalage (16.16) d'un virage constant de courbure 1 (1/256 d'unité par
    segment) à la ligne 120 + L : X = c z² / (2 x 256³) unités, projeté par
    FOCAL / z, avec z = CAM_H x FOCAL / (L + 0,5)."""
    return 65536 * FOCAL * FOCAL * CAM_H / (2 * 256 ** 3) / (L + 0.5)


# Sous l'écran : x = c x F(LINES), dx = c x (F(LINES) - F(LINES + 1)) ; en C,
# (c x ROAD_CX0) et (c x ROAD_CDX0) >> 8 (src/road.h).
CX0 = round(F(LINES))
CDX0 = round(256 * (F(LINES) - F(LINES + 1)))


def wshift():
    """e par ligne : la pente reçoit (c << 13) >> e ; e choisi ligne par ligne
    pour que la pente cumulée suive c x (F(L) - F(L + 1))."""
    e_list, d = [0] * LINES, CDX0 / 256
    for L in range(LINES - 1, ROAD_LMIN - 1, -1):
        target = F(L) - F(L + 1)
        e = min(range(31), key=lambda e: abs(d + 2 ** (13 - e) - target))
        d += 2 ** (13 - e)
        e_list[L] = e
    return e_list


def ROW_CHECK():
    """Rangées : claire 120 + L, sombre L, herbe 104 (ROAD_VS_DARK, ROAD_VS_GRASS)."""
    return (row_of(0, False), row_of(0, True), GRASS_ROW) == (HORIZON, 0, 104)


def table(out, ctype, name, values, comment):
    out.write("\n/* %s */\nconst %s %s[%d] = { %s };\n" % (comment, ctype, name, len(values), ", ".join(map(str, values))))


def main():
    # Constantes recopiées dans src/road.h et src/road_asm.S
    assert (HORIZON, LINES, ROAD_LMIN, PL, CX0, CDX0) == (120, 104, 2, 64, 285, 690)
    assert ROW_CHECK()
    tiles, plane = build()
    out = open(sys.argv[1], "w")
    out.write("/* Produit par tools/road.py : ne pas modifier. */\n#include \"md.h\"\n\n")
    out.write("const u16 road_first_tile = %d;\nconst u16 road_tile_count = %d;\n" % (FIRST_TILE, len(tiles)))
    out.write("const u32 road_tiles[] = {\n")
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n")
    out.write("\n/* Plan B, 32 lignes de 128 cellules. */\nconst u16 road_plane_b[] = {\n")
    for i in range(0, len(plane), 16):
        out.write("    " + ", ".join("0x%04X" % v for v in plane[i:i + 16]) + ",\n")
    out.write("};\n")
    zl = [zline(L) if L >= ROAD_LMIN else 0 for L in range(LINES)]
    table(out, "u16", "road_zline", zl, "Profondeur (unités) de chaque ligne 120 + L ; 0 au-delà de 160 segments.")
    # Quatre tables par ligne, à la suite (src/road_asm.S les lit à 0, 208,
    # 416 et 624 octets d'un même pointeur) : demi-largeur de la route ;
    # bord droit de la rangée (le gauche est en PL) ; défilement quand aucun
    # bord n'est à l'écran (tout bitume) ; poids e de la courbure (la pente
    # reçoit (courbure << 13) >> e).
    geom = ([half_width(L) for L in range(LINES)] + [right_edge(L) for L in range(LINES)]
            + [-(PL + rumble(L)) for L in range(LINES)] + wshift())
    table(out, "s16", "road_geom", geom, "Demi-largeur, bord droit, défilement tout bitume, poids e : %d lignes chacun." % LINES)
    v16 = [16 * (LINES - 1)] + [min(16 * (LINES - 1), 16 * CAM_H * FOCAL // (4 * d)) for d in range(1, D4_MAX)]
    out.write("\n/* Hauteur sous l'horizon (1/16 de pixel) d'un point de la route à la\n"
              "   distance d4 (quarts d'unité) : 16 x CAM_H x FOCAL / (4 x d4). */\n")
    out.write("const u16 road_v16[%d] = {\n" % D4_MAX)
    for i in range(0, D4_MAX, 16):
        out.write("    " + ", ".join(str(v) for v in v16[i:i + 16]) + ",\n")
    out.write("};\n")
    import car
    n = car.emit(out, FIRST_TILE + len(tiles))
    print("%s : %d tiles de route, %d de voiture (%d octets de VRAM) ; lignes %d à 223, ROAD_LMIN %d"
          % (sys.argv[1], len(tiles), n, 32 * (len(tiles) + n), HORIZON, ROAD_LMIN))


if __name__ == "__main__":
    main()
