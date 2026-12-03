#!/usr/bin/env python3
"""Objets du bord de la route, en tailles précalculées, pour le moteur
d'objets (src/props.c). Les dessins sont ceux de F1 Exhaust Note 32
(tools/props.py), recopiés ici :
- pneus (32 x 32 dans F1EN32) et panneau (96 x 48) : dessinés à leur
  taille d'origine, agrandis sans lissage ;
- palmier : recalculé à haute résolution (256 x 512).
Chaque type a une taille dans le monde (TYPES) ; sa plus grande taille
précalculée est sa largeur à l'écran en bas de l'écran (ligne 223), au plus
MAX_W pixels ; puis x 0,8 à chaque taille, jusqu'à moins de 6 pixels.
Chaque pixel réduit prend la couleur la plus fréquente de son bloc source ;
un bloc transparent à moitié ou plus reste transparent.

L'ordre de TYPES est celui des numéros de type de tools/track.py.

Chaque taille est découpée en morceaux de sprites : des colonnes de COL
pixels (8, 16, 24 ou 32), et dans chaque colonne des rangées de 32 pixels
de haut. Le moteur place les colonnes et les rangées à l'échelle voulue :
entre deux tailles, elles se rapprochent et se chevauchent (les tranches).

Usage : props.py COL sortie.c
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import road  # noqa: E402

COL = int(sys.argv[1])
assert COL in (8, 16, 24, 32)
RATIO, MIN_W, MAX_W = 0.8, 6, 160
VRAM_END = 0xA800 // 32         # tiles 0 à 1343 (la table des sprites suit)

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


FONT5x7 = {
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
}


def canvas(w, h):
    img = [[T] * w for _ in range(h)]

    def put(x, y, c):
        if 0 <= y < h and 0 <= x < w:
            img[y][x] = c
    return img, put


def tires():
    """Pile de pneus, 32 x 32 (F1 Exhaust Note 32)."""
    w, h = 32, 32
    img, put = canvas(w, h)
    cx = 15.5
    for y in range(0, 8):
        for x in range(w):
            dx, dy = (x - cx) / 14.5, (y - 3.5) / 3.8
            if dx * dx + dy * dy <= 1:
                hx, hy = (x - cx) / 7.5, (y - 3.8) / 2.0
                if hx * hx + hy * hy <= 1:
                    c = BLACK
                else:
                    c = LGREY if (y <= 2 and x < cx) else (GREY if y <= 4 else DGREY)
                img[y][x] = c
    band = 6
    paints = [None, RED, None, WHITE]
    for x in range(1, w - 1):
        dx = (x - cx) / 14.5
        curve = int(round(3 * math.sqrt(max(0.0, 1 - dx * dx))))
        for t in range(4):
            top = 4 + curve + t * band
            for y in range(band):
                if y == band - 1 and x in (1, w - 2):
                    continue
                c = BLACK
                if y == 0:
                    c = DGREY
                elif y == 2 and x % 3 == 0 and 4 < x < w - 4:
                    c = DGREY
                if x <= 3 and c == BLACK:
                    c = DGREY
                paint = paints[t]
                if paint and y in (2, 3):
                    c = paint
                    if paint == WHITE and x >= w - 5:
                        c = LGREY
                put(x, top + y, c)
    return img


def billboard():
    """Panneau publicitaire « TURBO », 96 x 48 (F1 Exhaust Note 32)."""
    w, h = 96, 48
    img, put = canvas(w, h)
    panel_h = 36
    for px in (14, w - 18):
        for y in range(panel_h, h):
            for x in range(px, px + 4):
                put(x, y, GREY if x == px else DGREY)
    for y in range(panel_h):
        for x in range(w):
            edge = y in (0, panel_h - 1) or x in (0, w - 1)
            inner = y in (1, panel_h - 2) or x in (1, w - 2)
            c = LGREY if edge else (GREY if inner else BLUE)
            if not edge and not inner and y > panel_h - 9:
                c = NAVY
            img[y][x] = c
    for y in range(2, panel_h - 2):
        for x in range(w - 30 + y // 2, w - 18 + y // 2):
            if 2 <= x < w - 2:
                img[y][x] = YELLOW
    for i, ch in enumerate("TURBO"):
        for gy, row in enumerate(FONT5x7[ch]):
            for gx, bit in enumerate(row):
                if bit == "1":
                    for dy in range(2):
                        for dx in range(2):
                            x = 8 + i * 12 + gx * 2 + dx
                            y = 11 + gy * 2 + dy
                            put(x + 1, y + 1, NAVY)
                            put(x, y, WHITE)
    for x in range(8, 64):
        put(x, 28, RED)
        put(x, 29, RED)
    return img


def enlarge(img, f):
    """Agrandissement sans lissage, f entier."""
    return [[c for c in row for _ in range(f)] for row in img for _ in range(f)]


# Types : nom, image source, taille dans le monde (largeur, hauteur). La
# route a une demi-largeur de 768. Le panneau est ramené de 1536 x 768
# (F1EN32) à 1024 x 512, pour que sa plus grande taille tienne en VRAM.
TYPES = [
    ("tires", lambda: enlarge(tires(), 4), 256, 256),
    ("billboard", lambda: enlarge(billboard(), 4), 1024, 512),
    ("palm", lambda: palm(256 / 48), 320, 640),
]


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
    # Place libre après les tiles 0 à 15, la route et la voiture (road.py,
    # car.py) : si les objets n'y tiennent pas, leurs plus grandes tailles
    # sont réduites (x 0,9) jusqu'à ce qu'ils tiennent.
    import car
    budget = VRAM_END - road.FIRST_TILE - len(road.build()[0]) - car.tile_count()
    cap = MAX_W
    while True:
        res = generate(cap)
        if len(res[0]) <= budget:
            break
        cap = int(cap * 0.9)
    write(res, budget, cap)


def generate(cap):
    tiles, pieces, first, sizes = [], [], [], []
    types = []                           # (kw, maxw, sel, premier taille)
    above, nearest, log = [], [], []
    for name, source, ww, wh in TYPES:
        src = source()
        # Tailles de l'ancienne caméra (VRAM) : à revoir avec la caméra basse.
        maxw = min(cap, round(ww * 127 / 640))
        k0 = len(sizes)
        w = maxw
        while w >= MIN_W:
            sizes.append((w, max(1, round(w * wh / ww))))
            w = int(round(w * RATIO))
        widths = [sw for sw, sh in sizes[k0:]]
        types.append((round(ww * 4096 / road.CAM_H), maxw, len(above)))
        above += [k0 + max(k for k, wk in enumerate(widths) if wk >= max(tw, widths[-1])) for tw in range(maxw + 1)]
        nearest += [k0 + min(range(len(widths)), key=lambda k: abs(widths[k] - tw)) for tw in range(maxw + 1)]
        for w, h in sizes[k0:]:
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
        log.append("  %-9s : %d tailles (%s px)" % (name, len(widths), "/".join(map(str, widths))))
    first.append(len(pieces))
    return tiles, pieces, first, sizes, types, above, nearest, log


def write(res, budget, cap):
    tiles, pieces, first, sizes, types, above, nearest, log = res
    print("\n".join(log))
    if cap < MAX_W:
        print("  (plus grande taille ramenée à %d px pour tenir en VRAM)" % cap)

    out = open(sys.argv[2], "w")
    out.write("/* Produit par tools/props.py (colonnes de %d pixels) : ne pas modifier. */\n" % COL)
    out.write("#include \"props.h\"\n\n")
    out.write("const u16 prop_tile_count = %d;\n" % len(tiles))
    out.write("const u16 prop_palette[16] = { %s };\n" % ", ".join(
        "0x%04X" % (b << 9 | g << 5 | r << 1) for r, g, b in PAL))
    out.write("/* Par type (%s) : largeur affichée en 1/16 de pixel = (v16 x kw) >> 12 ;\n"
              "   largeur maximale (au-delà, l'objet n'est pas affiché) ; début de ses\n"
              "   tables de choix de taille. */\n" % ", ".join(t[0] for t in TYPES))
    out.write("const PropType prop_types[] = {\n")
    for kw, maxw, sel in types:
        out.write("    { %d, %d, %d },\n" % (kw, maxw, sel))
    out.write("};\n")
    out.write("const u8 prop_size_w[] = { %s };\n" % ", ".join(str(w) for w, h in sizes))
    out.write("const u8 prop_size_h[] = { %s };\n" % ", ".join(str(h) for w, h in sizes))
    out.write("/* Pas d'une colonne pour la largeur affichée tw16 (1/16 px) : (tw16 x\n"
              "   prop_step_k[k]) >> 8 donne COL x tw / w_k en 1/256 de pixel. */\n")
    out.write("const u16 prop_step_k[] = { %s };\n" % ", ".join(
        str(round(COL * 4096 / w)) for w, h in sizes))
    out.write("const u8 prop_size_above[] = { %s };\n" % ", ".join(map(str, above)))
    out.write("const u8 prop_size_nearest[] = { %s };\n" % ", ".join(map(str, nearest)))
    out.write("const u16 prop_piece_first[] = { %s };\n" % ", ".join(map(str, first)))
    out.write("const PropPiece prop_pieces[] = {\n")
    for c, r, sz, t in pieces:
        out.write("    { %d, %d, 0x%X, %d },\n" % (c, r, sz, t))
    out.write("};\nconst u32 prop_tiles[] = {\n")
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n")
    print("%s : %d tailles, %d morceaux, %d tiles (%d octets de VRAM sur %d)" % (
        sys.argv[2], len(sizes), len(pieces), len(tiles), 32 * len(tiles), 32 * budget))


main()
