#!/usr/bin/env python3
"""La voiture du joueur, vue de dos, pour le plan B : un dessin original
(monoplace de F1 stylisée) rendu en 3D par ce script, à plusieurs angles de
lacet, puis découpé en tiles.

Modèle : boîtes et roues (prismes à 12 faces), en mètres ; x vers la droite,
y vers le haut, z vers l'avant ; essieu arrière en z = 0. Caméra derrière
et au-dessus, peinture du plus loin au plus proche, ombrage selon
l'orientation des faces. Image de W x H pixels (moitié de l'écran en
largeur, un tiers en hauteur), couleurs de la palette 2.

Plan B (128 x 32 cellules) : 3 bandes de 9 rangées de cellules, 4 images
collées par bande (256 pixels chacune). Toutes en priorité basse, sous la
route du plan A, sauf l'image montrée, en priorité haute : elle passe
devant la route et les objets (sprites en priorité basse), ses voisines
restent cachées sous la route.
Angles : 0, puis 4 vers la gauche ; les 4 vers la droite sont leurs
reflets (mêmes tiles, retournées).

Écrit par tools/road.py dans build/road_data.c. Seul : car.py image.png
(les angles, agrandis).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

W, H = 256, 72                  # pixels : 32 x 9 cellules (voiture droite : 160 de large)
CAR_W = 168                     # mesuré : la voiture droite fait alors 160 pixels
ANGLES = [0, 6, 12, 18, 24]     # degrés de lacet (vers la gauche ; reflets à droite)
SLOTS = 9                       # images dans le plan : 0, -6..-24, +6..+24

# Palette 2 (0BGR de la Mega Drive) ; 0 transparent
PALETTE = [0x000, 0x000, 0x222, 0x444, 0x666, 0xAAA, 0xEEE, 0x006, 0x00C, 0x22E,
           0x0CE, 0x08A, 0xC40, 0xE84, 0x08E, 0x000]
# Matières : couleurs du plus sombre au plus clair
MAT = {
    "tire": [1, 2, 3], "floor": [1, 2, 3], "body": [7, 8, 9], "wing": [4, 5, 6],
    "helmet": [11, 10, 10], "visor": [12, 13, 13], "light": [7, 9, 9], "plate": [7, 8, 9],
    "rim": [3, 4, 5], "white": [5, 6, 6], "orange": [11, 14, 14],
}


def box(x0, x1, y0, y1, z0, z1, mat, taper=None):
    """Boîte ; taper = (sx, sy) : face avant (z1) réduite en largeur, hauteur."""
    sx, sy = taper or (1, 1)
    cx, cy = (x0 + x1) / 2, y0
    def p(x, y, z):
        if z == z1:
            return (cx + (x - cx) * sx, cy + (y - cy) * sy, z)
        return (x, y, z)
    v = [p(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 2, 6, 4), (1, 5, 7, 3), (2, 3, 7, 6), (0, 4, 5, 1)]
    return [([v[i] for i in f], mat) for f in faces]


def wheel(cx, cy, cz, r, w, mat="tire"):
    n = 12
    polys = []
    ring = [(cy + r * math.cos(2 * math.pi * k / n), cz + r * math.sin(2 * math.pi * k / n)) for k in range(n)]
    xa, xb = cx - w / 2, cx + w / 2
    for k in range(n):
        (y0, z0), (y1, z1) = ring[k], ring[(k + 1) % n]
        polys.append(([(xa, y0, z0), (xb, y0, z0), (xb, y1, z1), (xa, y1, z1)], mat))
    polys.append(([(xa, y, z) for y, z in ring][::-1], mat))
    polys.append(([(xb, y, z) for y, z in ring], mat))
    rr = [(cy + r * 0.55 * math.cos(2 * math.pi * k / n), cz + r * 0.55 * math.sin(2 * math.pi * k / n)) for k in range(n)]
    off = 0.002
    polys.append(([(xa - off, y, z) for y, z in rr][::-1], "rim"))
    polys.append(([(xb + off, y, z) for y, z in rr], "rim"))
    return polys


def model():
    m = []
    for s in (-1, 1):
        m += wheel(s * 0.80, 0.33, 0.0, 0.33, 0.44)            # roues arrière
        m += wheel(s * 0.78, 0.30, 3.1, 0.30, 0.32)            # roues avant
        m += box(s * 0.55 - 0.02, s * 0.55 + 0.02, 0.40, 0.92, -0.60, 0.10, "plate")  # dérives
        m += box(s * 0.62, s * 0.22, 0.12, 0.45, 0.45, 2.10, "body", (1, 0.7))     # pontons
    m += box(-0.70, 0.70, 0.04, 0.12, -0.30, 3.80, "floor")     # fond plat
    m += box(-0.45, 0.45, 0.04, 0.26, -0.55, -0.20, "floor")    # diffuseur
    m += box(-0.20, 0.20, 0.12, 0.55, -0.40, 0.40, "floor")     # boîte de vitesses
    m += box(-0.22, 0.22, 0.12, 0.66, 0.30, 1.60, "body", (1.1, 1))     # capot moteur
    m += box(-0.15, 0.15, 0.66, 0.86, 0.70, 1.55, "body", (1, 0.7))     # prise d'air
    m += box(-0.25, 0.25, 0.12, 0.60, 1.60, 4.30, "body", (0.35, 0.55))  # monocoque, nez
    m += box(-0.12, 0.12, 0.58, 0.82, 1.70, 1.95, "helmet")    # casque
    m += box(-0.55, 0.55, 0.78, 0.85, -0.55, -0.05, "wing")    # aileron arrière
    m += box(-0.55, 0.55, 0.86, 0.91, -0.50, -0.25, "white")   # volet
    m += box(-0.05, 0.05, 0.30, 0.40, -0.58, -0.54, "light")   # feu arrière
    m += box(-0.85, 0.85, 0.04, 0.10, 4.05, 4.45, "wing")      # aileron avant
    return m


CAM_D, CAM_H, PITCH = 7, 1.3, math.radians(6)
LIGHT = (0.3, 0.8, -0.5)


def render(yaw_deg, f, ox, oy):
    """Image H x W (indices de palette) ; yaw > 0 : nez vers la gauche."""
    a = math.radians(yaw_deg)
    ca, sa = math.cos(a), math.sin(a)
    cp, sp = math.cos(PITCH), math.sin(PITCH)
    ln = math.sqrt(sum(c * c for c in LIGHT))
    L = [c / ln for c in LIGHT]
    polys = []
    for pts, mat in model():
        cam = []
        for x, y, z in pts:
            z -= 1.0                        # centre de rotation : 1 m devant l'essieu
            x, z = x * ca - z * sa, x * sa + z * ca
            z += 1.0
            # caméra derrière (z = -CAM_D) et au-dessus, inclinée vers le bas
            Y, Z = y - CAM_H, z + CAM_D
            Y, Z = Y * cp + Z * sp, -Y * sp + Z * cp
            cam.append((x, Y, Z))
        (x0, y0, z0), (x1, y1, z1), (x2, y2, z2) = cam[0], cam[1], cam[2]
        ux, uy, uz = x1 - x0, y1 - y0, z1 - z0
        vx, vy, vz = x2 - x0, y2 - y0, z2 - z0
        nx, ny, nz = uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx
        nl = math.sqrt(nx * nx + ny * ny + nz * nz) or 1
        # face tournée vers la caméra ?
        cx = sum(p[0] for p in cam) / len(cam)
        cy = sum(p[1] for p in cam) / len(cam)
        cz = sum(p[2] for p in cam) / len(cam)
        if nx * cx + ny * cy + nz * cz >= 0:
            continue
        shade = -(nx * L[0] + ny * L[1] + nz * L[2]) / nl
        ramp = MAT[mat]
        col = ramp[0] if shade < -0.1 else ramp[1] if shade < 0.45 else ramp[2]
        scr = [(ox + f * x / z, oy - f * y / z) for x, y, z in cam]
        polys.append((cz, scr, col, [1 / z for _, _, z in cam]))
    img = [[0] * W for _ in range(H)]
    zb = [[0.0] * W for _ in range(H)]          # 1 / z, le plus grand l'emporte
    for _, scr, col, iz in polys:
        for k in range(1, len(scr) - 1):
            tri = [(scr[0], iz[0]), (scr[k], iz[k]), (scr[k + 1], iz[k + 1])]
            (xa, ya), (xb, yb), (xc, yc) = [t[0] for t in tri]
            den = (yb - yc) * (xa - xc) + (xc - xb) * (ya - yc)
            if abs(den) < 1e-9:
                continue
            for py in range(max(0, int(min(ya, yb, yc))), min(H, int(max(ya, yb, yc)) + 1)):
                for px in range(max(0, int(min(xa, xb, xc))), min(W, int(max(xa, xb, xc)) + 1)):
                    X, Y = px + 0.5, py + 0.5
                    l1 = ((yb - yc) * (X - xc) + (xc - xb) * (Y - yc)) / den
                    l2 = ((yc - ya) * (X - xc) + (xa - xc) * (Y - yc)) / den
                    l3 = 1 - l1 - l2
                    if l1 < -1e-6 or l2 < -1e-6 or l3 < -1e-6:
                        continue
                    z = l1 * tri[0][1] + l2 * tri[1][1] + l3 * tri[2][1]
                    if z > zb[py][px]:
                        zb[py][px] = z
                        img[py][px] = col
    return img


def fit():
    """Focale et origine : voiture droite de CAR_W pixels de large, toutes
    les images dans la largeur W."""
    xs, ys, x0 = [], [], []
    for yaw in ANGLES:
        a = math.radians(yaw)
        for pts, _ in model():
            for x, y, z in pts:
                z -= 1.0
                x, z = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
                z += 1.0
                Y, Z = y - CAM_H, z + CAM_D
                Y, Z = Y * math.cos(PITCH) + Z * math.sin(PITCH), -Y * math.sin(PITCH) + Z * math.cos(PITCH)
                xs.append(x / Z)
                ys.append(Y / Z)
                if yaw == 0:
                    x0.append(x / Z)
    f = min(CAR_W / (max(x0) - min(x0)), (W - 2) / (2 * max(abs(v) for v in xs)))
    # Le haut de la voiture en ligne 1 ; le bas des roues peut sortir de
    # l'écran (comme sur la borne).
    return f, W / 2, 1 + f * max(ys)


def images():
    f, ox, oy = fit()
    return [render(a, f, ox, oy) for a in ANGLES]


PER_BAND = 1024 // W            # images collées : 4 par bande de 9 rangées


def slots():
    """(bande, colonne, angle, retournée) pour chaque image du plan."""
    order = [(0, False)] + [(k, False) for k in range(1, 5)] + [(k, True) for k in range(1, 5)]
    return [(i // PER_BAND, i % PER_BAND, k, flip) for i, (k, flip) in enumerate(order)]


# La voiture penche vers le virage qui vient (en attendant le pilote) : image
# selon la courbure du segment LOOKAHEAD devant la caméra, une image de plus
# tous les STEER_DIV (src/road.c : car_update).
LOOKAHEAD, STEER_DIV = 3, 1536
TOP = 224 - H                   # première ligne de la voiture (152)


def slot_for(curve):
    k = max(-4, min(4, int(curve / STEER_DIV)))    # vers zéro, comme en C
    return k + 4 if k > 0 else -k if k < 0 else 0


def displayed(slot, _cache={}):
    """Image affichée pour une case : indices 16 + couleur, 0 transparent."""
    if not _cache:
        imgs = images()
        for i, (_, _, k, flip) in enumerate(slots()):
            img = [row[::-1] if flip else row[:] for row in imgs[k]]
            _cache[i] = [[16 + c if c else 0 for c in row] for row in img]
    return _cache[slot]


def emit(out, first):
    """Écrit tiles, palette et plan B dans out ; renvoie le nombre de tiles."""
    imgs = images()
    tiles, index = [], {}

    def hflip(t):
        return bytes(((b & 15) << 4 | b >> 4) for r in range(8) for b in t[r * 4:r * 4 + 4][::-1])
    cellmaps = []
    for img in imgs:
        cm = []
        for cy in range(H // 8):
            row = []
            for cx in range(W // 8):
                t = bytes((img[cy * 8 + py][cx * 8 + px] << 4) | img[cy * 8 + py][cx * 8 + px + 1]
                          for py in range(8) for px in range(0, 8, 2))
                if not any(t):
                    row.append(0)
                    continue
                if t not in index:
                    index[t] = (len(tiles), 0)
                    index.setdefault(hflip(t), (len(tiles), 1 << 11))
                    tiles.append(t)
                n, fl = index[t]
                row.append((first + n) | fl | (2 << 13))    # palette 2
            cm.append(row)
        cellmaps.append(cm)
    plane = [0] * (128 * 32)
    for band, col, k, flip in slots():
        cm = cellmaps[k]
        for cy in range(H // 8):
            for cx in range(W // 8):
                v = cm[cy][W // 8 - 1 - cx] if flip else cm[cy][cx]
                if flip and v:
                    v ^= 1 << 11
                plane[(band * 9 + cy) * 128 + col * (W // 8) + cx] = v
    # Pour chaque image, ses 9 rangées de 32 entrées en priorité haute : le
    # moteur les copie dans le plan B (DMA) pour la montrer, puis remet
    # celles de car_plane (priorité basse) pour la cacher.
    high = []
    for band, col, _, _ in slots():
        for cy in range(H // 8):
            base = (band * 9 + cy) * 128 + col * (W // 8)
            high += [v | 0x8000 if v else 0 for v in plane[base:base + W // 8]]
    out.write("\n/* La voiture (tools/car.py) : tiles, palette 2, plan B. */\n")
    out.write("const u16 car_first_tile = %d;\nconst u16 car_tile_count = %d;\n" % (first, len(tiles)))
    out.write("const u16 car_palette[16] = { %s };\n" % ", ".join("0x%03X" % c for c in PALETTE))
    out.write("const u32 car_tiles[] = {\n")
    for t in tiles:
        out.write("    " + ", ".join("0x%08XUL" % int.from_bytes(t[i:i + 4], "big") for i in range(0, 32, 4)) + ",\n")
    out.write("};\n\n/* Plan B, 32 lignes de 128 cellules, tout en priorité basse. */\nconst u16 car_plane[] = {\n")
    for i in range(0, len(plane), 16):
        out.write("    " + ", ".join("0x%04X" % v for v in plane[i:i + 16]) + ",\n")
    out.write("};\n\n/* Par image : 9 rangées de 32 entrées, en priorité haute. */\nconst u16 car_high[] = {\n")
    for i in range(0, len(high), 16):
        out.write("    " + ", ".join("0x%04X" % v for v in high[i:i + 16]) + ",\n")
    out.write("};\n")
    return len(tiles)


def tile_count(_cache=[]):
    if not _cache:
        import io
        _cache.append(emit(io.StringIO(), 0))
    return _cache[0]


def main():
    """car.py image.png : les angles, agrandis 3 fois."""
    import roadcheck
    rgb = [((c & 15) * 17, (c >> 4 & 15) * 17, (c >> 8 & 15) * 17) for c in PALETTE]
    rgb[0] = (119, 174, 255)
    rows = []
    for img in images():
        for r in img:
            line = [rgb[c] for c in r for _ in range(3)]
            rows += [line] * 3
        rows.append([(0, 0, 0)] * W * 3)
    roadcheck.roadref_png(sys.argv[1], rows)
    print("%s : %d angles, %d tiles" % (sys.argv[1], SLOTS, tile_count()))


if __name__ == "__main__":
    main()
