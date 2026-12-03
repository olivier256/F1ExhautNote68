#!/usr/bin/env python3
"""Vérifie la route affichée par la ROM (make check), sans intervention.

Entrées : le journal de BlastEm instrumenté (BLASTEM_MD_LOG) et ses
captures (BLASTEM_DUMP_DIR), d'une ROM construite avec PROPS=0 (route
seule). La ROM écrit, à chaque image, la position de la table qu'elle
calcule (marqueurs 0x4000 | segment et 0x5000 | avancée) ; la table
s'affiche une ou deux images plus tard : le décalage est celui qui
explique le mieux les premières captures.

Trois vérifications :
1. Exactitude : roadmodel.py refait le calcul de road_update (mêmes
   entiers, défilements horizontal et vertical) et dessine les lignes 120
   à 223 : la route (rangées du plan A, road.py), le sprite de test (devant
   la route) et la voiture (plan B en priorité haute, devant tout). Chaque
   pixel de la capture doit être identique ; au-dessus, le ciel uni.
2. Continuité (sur le modèle, donc la ROM) : pas de cassure du bord d'une
   ligne à l'autre. La courbure seconde du centre (|c(L-1) - 2 c(L) +
   c(L+1)|) reste sous KINK pixels plus la rotation due à la courbure de la
   ligne, sauf aux lignes bornées et aux lignes
   L < SMOOTH_FROM : près de l'horizon, une ligne couvre plus d'un segment
   et la projection exacte elle-même y tourne de plusieurs pixels par ligne.
4. Fluidité (sur le modèle, à chaque image du tour, pas seulement aux
   captures) : d'une image à la suivante, une ligne ne doit pas changer
   brusquement de vitesse. Pour chaque ligne visible, |x(t-1) - 2 x(t) +
   x(t+1)| (accélération à l'écran, pixels) reste sous FLUID.
3. Ressemblance avec la projection exacte (F1 Exhaust Note 32, roadref.py),
   pour information : écart du centre, ligne par ligne. La méthode ligne par
   ligne n'est pas une projection exacte : ces chiffres ne font pas échouer
   la vérification.

Usage : roadcheck.py md.log dossier_captures [dossier_rapport]
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car  # noqa: E402
import road  # noqa: E402
import roadmodel  # noqa: E402
import roadref  # noqa: E402
import trackdef  # noqa: E402

X0, Y0 = 13, 11          # zone active dans une capture BlastEm (H40)
KINK = 2                 # pixels
FLUID = 20               # pixels par image, par image
SMOOTH_FROM = min(L for L in range(1, road.ROAD_LINES) if road.zline(L - 1) - road.zline(L) < 256)
#                          (une ligne couvre moins d'un segment)
# Couleurs telles que BlastEm les affiche (vdp.c : levels) : palette 0 de
# src/road.c (indices 0 à 6), palette 2 de la voiture (16 + indice).
LEVELS = [0, 27, 49, 71, 87, 103, 119, 130, 146, 157, 174, 190, 206, 228, 255]
ROAD_PALETTE = [0x0EA6, 0x02A2, 0x0888, 0x0666, 0x0EEE, 0x000E, 0x0EA6, 0x0E0E]


def md_rgb(c):
    return (LEVELS[c & 15], LEVELS[c >> 4 & 15], LEVELS[c >> 8 & 15])


RGB = {i: md_rgb(c) for i, c in enumerate(ROAD_PALETTE)}
RGB.update({16 + i: md_rgb(c) for i, c in enumerate(car.PALETTE)})


def read_ppm(path):
    data = open(path, "rb").read()
    parts = data.split(b"\n", 3)
    w, h = map(int, parts[1].split())
    return w, h, parts[3]


def capture_rows(path):
    w, h, px = read_ppm(path)
    rows = []
    for y in range(224):
        base = ((Y0 + y) * w + X0) * 3
        rows.append([tuple(px[base + 3 * x:base + 3 * x + 3]) for x in range(320)])
    return rows


def positions(log):
    pos, seg = {}, None
    for line in open(log):
        if not line.startswith("MARK"):
            continue
        f = int(re.search(r" f=(\d+)", line).group(1))
        v = int(re.search(r"val=(\w+)", line).group(1), 16)
        if v & 0xF000 == 0x4000:
            seg = v & 0xFFF
        elif v & 0xF000 == 0x5000 and seg is not None:
            pos[f] = (seg, v & 0xFFF)
    return pos


def mismatches(rows, expected):
    """Pixels différents, par ligne de route (L = 0 à 103) ; captures en RVB,
    modèle en indices. Les lignes 0 à 119 (le ciel de la fenêtre) comptent
    avec la première ligne de route."""
    sky = sum(c != RGB[road.SKY_OPAQUE] for y in range(road.HORIZON) for c in rows[y])
    out = [sum(a != RGB[b] for a, b in zip(rows[road.HORIZON + L], expected[L])) for L in range(road.ROAD_LINES)]
    out[0] += sky
    return out


def main():
    log, cap_dir = sys.argv[1], sys.argv[2]
    report = sys.argv[3] if len(sys.argv) > 3 else None
    here = os.path.dirname(os.path.abspath(__file__))
    track = trackdef.load(os.path.join(here, "..", "data", "track.txt"))
    pos = positions(log)
    caps = sorted((int(m.group(1)), os.path.join(cap_dir, n)) for n in os.listdir(cap_dir)
                  for m in [re.match(r"frame_(\d+)\.ppm$", n)] if m)
    caps = [(n, p) for n, p in caps if n > 30]
    if not caps:
        sys.exit("aucune capture")
    best = None
    for d in range(0, 6):
        if any(n - d not in pos for n, _ in caps[:5]):
            continue
        score = sum(sum(mismatches(capture_rows(p), roadmodel.render(track, *pos[n - d]))) for n, p in caps[:5])
        if best is None or score < best[1]:
            best = (d, score)
    d = best[0]
    bad_caps, total_px, kinks, ratios, worst = [], 0, [], [], None
    for n, p in caps:
        if n - d not in pos:
            continue
        seg, frac = pos[n - d]
        rows = capture_rows(p)
        sh, dark, clamped, added = roadmodel.shifts(track, seg, frac)
        mm = mismatches(rows, roadmodel.render(track, seg, frac, sh, dark))
        if sum(mm):
            bad_caps.append((sum(mm), n, seg, frac))
            total_px += sum(mm)
            if worst is None or sum(mm) > worst[0]:
                worst = (sum(mm), n, rows, roadmodel.render(track, seg, frac, sh, dark))
        for L in range(SMOOTH_FROM, road.ROAD_LINES - 1):
            if not (clamped[L - 1] or clamped[L] or clamped[L + 1]):
                # La courbure fait tourner la route de added / 65 536 pixel
                # par ligne : au-delà, c'est une cassure.
                k = abs(sh[L - 1] - 2 * sh[L] + sh[L + 1])
                if k > KINK + abs(added[L - 1]) / 65536:   # = dx(L - 1) - dx(L)
                    kinks.append((n, L, k))
        # Projection exacte : écart du centre, ligne par ligne
        ref_lines = roadref.lines(track, seg, frac)
        for L in range(road.ROAD_LMIN, road.ROAD_LINES):
            if ref_lines[L] is not None and not clamped[L] and abs(ref_lines[L][0] - 160) < 160:
                ratios.append(abs(sh[L] - (ref_lines[L][0] - 160)))
    count = len([1 for n, _ in caps if n - d in pos])
    print("captures : %d (table affichée %d image(s) après son calcul)" % (count, d))
    print("1. exactitude : %d capture(s) avec des pixels différents du modèle (%d pixels)"
          % (len(bad_caps), total_px))
    for s, n, seg, frac in sorted(bad_caps, reverse=True)[:5]:
        print("   image %5d, segment %4d + %3d : %d pixels" % (n, seg, frac, s))
    print("2. continuité : %d cassure(s) de plus de %d px" % (len(kinks), KINK))
    for n, L, k in kinks[:5]:
        print("   image %5d, ligne %d : %d px" % (n, road.HORIZON + L, k))
    if ratios:
        ratios.sort()
        k = len(ratios)
        print("3. écart du centre à la projection exacte (pour information, %d lignes) : médian %.1f px,"
              " 90 %% : %.1f, 99 %% : %.1f, max %.1f" % (k, ratios[k // 2], ratios[9 * k // 10],
                                                      ratios[99 * k // 100], ratios[-1]))
    # 4. Fluidité : toutes les images du journal, dans l'ordre
    frames = sorted(pos)
    acc, hist = [], []
    for f in frames:
        sh, _, cl, _ = roadmodel.shifts(track, *pos[f])
        hist.append((f, sh, cl))
        if len(hist) == 3:
            (f0, a, ca), (f1, b, cb), (f2, c, cc) = hist
            hist.pop(0)
            if f2 - f0 != 2:
                continue
            for L in range(road.ROAD_LMIN, road.ROAD_LINES):
                if ca[L] or cb[L] or cc[L] or max(abs(a[L]), abs(b[L]), abs(c[L])) > 160 + road.half_width(L):
                    continue
                acc.append((abs(a[L] - 2 * b[L] + c[L]), f1, L))
    acc.sort(reverse=True)
    jerky = [v for v in acc if v[0] > FLUID]
    k = max(1, len(acc))
    print("4. fluidité : %d images ; accélération d'une ligne à l'écran : max %d px (image %d, ligne %d),"
          " 99 %% : %d, 99,9 %% : %d ; au-delà de %d px : %d"
          % (len(frames), acc[0][0], acc[0][1], road.HORIZON + acc[0][2], acc[k // 100][0], acc[k // 1000][0],
             FLUID, len(jerky)))
    if report and worst:
        os.makedirs(report, exist_ok=True)
        _, n, rows, exp = worst
        out = []
        for L in range(road.ROAD_LINES):
            r = rows[road.HORIZON + L]
            out.append([RGB[c] for c in exp[L]] + [(0, 0, 0)] * 4 + r + [(0, 0, 0)] * 4
                       + [(255, 0, 0) if RGB[a] != b else (40, 40, 40) for a, b in zip(exp[L], r)])
        roadref_png(os.path.join(report, "image_%05d.png" % n), out)
    sys.exit(1 if bad_caps or kinks or jerky else 0)


def roadref_png(path, rows):
    import struct
    import zlib
    h, w = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(v for c in row for v in c) for row in rows)

    def chunk(t, dd):
        return struct.pack(">I", len(dd)) + t + dd + struct.pack(">I", zlib.crc32(t + dd) & 0xFFFFFFFF)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    main()
