#!/usr/bin/env python3
"""Palmier du bord de la route, en tailles précalculées, pour le moteur
d'objets (src/props.c).

Le palmier (dessin de F1 Exhaust Note 32, tools/props.py) est calculé à
haute résolution (256 x 512), puis réduit en tailles successives : largeur
64 pixels, puis x 0,8 à chaque taille, jusqu'à moins de 6 pixels. Chaque
pixel réduit prend la couleur la plus fréquente de son bloc source ; un
bloc transparent à moitié ou plus reste transparent.

Chaque taille est découpée en morceaux de sprites : des colonnes de COL
pixels (8, 16, 24 ou 32), et dans chaque colonne des rangées de 32 pixels
de haut. Le moteur place les colonnes et les rangées à l'échelle voulue :
entre deux tailles, elles se rapprochent et se chevauchent (les tranches).

Usage : props.py COL sortie.c
"""
import math
import sys

COL = int(sys.argv[1])
assert COL in (8, 16, 24, 32)
MAX_W, RATIO, MIN_W = 64, 0.8, 6
SRC_W, SRC_H = 256, 512

# Palette 1 : celle de F1 Exhaust Note 32 (niveaux de 0 à 7 par composante)
PAL = [(7, 0, 7), (0, 0, 0), (2, 2, 2), (4, 4, 4), (6, 6, 6), (7, 7, 7), (7, 1, 1), (7, 6, 1),
       (1, 3, 7), (0, 1, 4), (2, 1, 0), (4, 2, 1), (6, 5, 3), (0, 2, 0), (1, 4, 1), (3, 6, 2)]
T, BLACK, DGREY, GREY, LGREY, WHITE, RED, YELLOW, BLUE, NAVY, DBROWN, BROWN, \
    SAND, DGREEN, GREEN, LGREEN = range(16)


def palm(f):
    """Le palmier de F1 Exhaust Note 32 (48 x 96), agrandi f fois."""
    w, h = int(48 * f), int(96 * f)
    img = [[T] * w for _ in range(h)]

    def put(x, y, c):
        if 0 <= y < h and 0 <= x < w:
            img[y][x] = c

    top_y = 30 * f

    def trunk_x(y):
        t = (h - 1 - y) / (h - 1 - top_y)
        return (20 + 6 * t * t) * f

    for y in range(int(top_y), h):
        t = (h - 1 - y) / (h - 1 - top_y)
        half = (3.5 - 1.5 * t) * f
        cx = trunk_x(y)
        for x in range(int(cx - half), int(math.ceil(cx + half)) + 1):
            if abs(x - cx) <= half:
                ring = (int(y / f) // 3) % 2 == 0
                rel = (x - (cx - half)) / (2 * half)
                c = SAND if rel < 0.35 else (BROWN if rel < 0.8 else DBROWN)
                if ring and c != DBROWN:
                    c = BROWN if c == SAND else DBROWN
                put(x, y, c)
    cx, cy = trunk_x(top_y), top_y
    fronds = [(-170, 23), (-140, 24), (-110, 18), (-75, 18), (-45, 24),
              (-12, 23), (-200, 20), (22, 19)]
    for angle, length in fronds:
        a = math.radians(angle)
        n = int(length * 3 * f)
        for i in range(n):
            s = i / n
            x = cx + math.cos(a) * s * length * f
            y = cy + (math.sin(a) * s * length + 17 * s * s) * f
            thick = (2.4 * (1 - s) + 0.6) * f
            k = -3 * f
            while k <= 3 * f:
                if abs(k * 0.5) <= thick:
                    c = GREEN if k < 0 else DGREEN
                    if k <= -2 * f:
                        c = LGREEN
                    put(int(round(x)), int(round(y + k * 0.5)), c)
                k += 0.5
            if i % int(4 * f) == 0 and 0.15 < s < 0.95:
                for d in range(1, int(4 * f)):
                    put(int(round(x)) + (1 if math.cos(a) > 0 else -1) * int(d / 2),
                        int(round(y + thick + d)), DGREEN)
    for ox, oy in ((-3, 3), (1, 4), (4, 2), (-1, 6)):
        for dy in range(int(3 * f)):
            for dx in range(int(3 * f)):
                ex, ey = int(dx / f), int(dy / f)
                if (ex, ey) not in ((0, 0), (2, 0), (0, 2), (2, 2)):
                    put(int(cx + ox * f) + dx, int(cy + oy * f) + dy,
                        BROWN if (ex, ey) == (1, 0) else DBROWN)
    return img


def reduce(src, w, h):
    sh, sw = len(src), len(src[0])
    out = [[T] * w for _ in range(h)]
    for y in range(h):
        y0, y1 = y * sh // h, max(y * sh // h + 1, (y + 1) * sh // h)
        for x in range(w):
            x0, x1 = x * sw // w, max(x * sw // w + 1, (x + 1) * sw // w)
            counts = [0] * 16
            for row in src[y0:y1]:
                for c in row[x0:x1]:
                    counts[c] += 1
            total = (y1 - y0) * (x1 - x0)
            if counts[T] * 2 >= total:
                continue
            counts[T] = -1
            out[y][x] = counts.index(max(counts))
    return out


def tile(img, x0, y0):
    data = bytearray()
    for y in range(y0, y0 + 8):
        for x in range(x0, x0 + 8, 2):
            def px(xx):
                return img[y][xx] if y < len(img) and xx < len(img[0]) else T
            data.append(px(x) << 4 | px(x + 1))
    return bytes(data)


def main():
    src = palm(SRC_W / 48)
    sizes, w = [], MAX_W
    while w >= MIN_W:
        sizes.append((w, 2 * w))
        w = int(round(w * RATIO))
    tiles, pieces, first = [], [], []
    for w, h in sizes:
        img = reduce(src, w, h)
        first.append(len(pieces))
        for c in range((w + COL - 1) // COL):
            cw = min(COL, w - c * COL)
            wc = (cw + 7) // 8
            for r in range((h + 31) // 32):
                rh = min(32, h - r * 32)
                hc = (rh + 7) // 8
                pieces.append((c, r, (wc - 1) << 2 | (hc - 1), len(tiles)))
                for cx in range(wc):
                    for cy in range(hc):
                        tiles.append(tile(img, c * COL + cx * 8, r * 32 + cy * 8))
    first.append(len(pieces))
    widths = [w for w, h in sizes]
    # Taille pour une largeur affichée tw (0 à 64) : avec les tranches, la plus
    # petite au moins aussi large ; sans, la plus proche.
    above = [max(k for k, wk in enumerate(widths) if wk >= max(tw, widths[-1])) for tw in range(65)]
    nearest = [min(range(len(widths)), key=lambda k: abs(widths[k] - tw)) for tw in range(65)]

    out = open(sys.argv[2], "w")
    out.write("/* Produit par tools/props.py (colonnes de %d pixels) : ne pas modifier. */\n" % COL)
    out.write("#include \"props.h\"\n\n")
    out.write("const u16 prop_col = %d;\nconst u16 prop_size_count = %d;\n" % (COL, len(sizes)))
    out.write("const u16 prop_palette[16] = { %s };\n" % ", ".join(
        "0x%04X" % (b << 9 | g << 5 | r << 1) for r, g, b in PAL))
    out.write("const u8 prop_size_w[] = { %s };\n" % ", ".join(str(w) for w, h in sizes))
    out.write("const u8 prop_size_h[] = { %s };\n" % ", ".join(str(h) for w, h in sizes))
    out.write("/* Pas d'une colonne pour la largeur affichée tw16 (1/16 px) : (tw16 x\n"
              "   prop_step_k[k]) >> 8 donne COL x tw / w_k en 1/256 de pixel. */\n")
    out.write("const u16 prop_step_k[] = { %s };\n" % ", ".join(
        str(round(COL * 4096 / w)) for w, h in sizes))
    out.write("const u8 prop_size_above[65] = { %s };\n" % ", ".join(map(str, above)))
    out.write("const u8 prop_size_nearest[65] = { %s };\n" % ", ".join(map(str, nearest)))
    out.write("const u16 prop_piece_first[] = { %s };\n" % ", ".join(map(str, first)))
    out.write("const PropPiece prop_pieces[] = {\n")
    for c, r, sz, t in pieces:
        out.write("    { %d, %d, 0x%X, %d },\n" % (c, r, sz, t))
    out.write("};\nconst u16 prop_tile_count = %d;\nconst u32 prop_tiles[] = {\n" % len(tiles))
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n")
    print("%s : %d tailles (%s px), %d morceaux, %d tiles (%d octets de VRAM)" % (
        sys.argv[2], len(sizes), "/".join(map(str, widths)), len(pieces), len(tiles), 32 * len(tiles)))


main()
