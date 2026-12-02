#!/usr/bin/env python3
"""Compare la route affichée par la ROM au rendu de référence (roadref.py).

Entrées : le journal de BlastEm instrumenté (BLASTEM_MD_LOG) et ses
captures (BLASTEM_DUMP_DIR), d'une ROM construite avec PROPS=0 (route
seule). La ROM écrit, à chaque image, la position de la table qu'elle
calcule (marqueurs 0x4000 | segment et 0x5000 | avancée). Cette table
part par DMA au VBlank suivant et s'affiche à l'image d'après : l'écart
entre l'image du marqueur et celle de la capture est mesuré sur les
premières captures (la meilleure correspondance), puis appliqué à toutes.

Pour chaque capture et chaque ligne de route (96 + L, L = 1 à 127) : bords
de la route (premier et dernier pixel qui n'est pas de l'herbe), dans la
ROM et dans la référence ; on compare le centre et la largeur, chacun à
TOLERANCE près (la ROM place la route au pixel près, avec la largeur de
ses tiles : comparer les deux bords compterait deux fois cet arrondi). Si
la route touche le bord de l'écran, seul le bord visible est comparé. Et
la version claire ou sombre de chaque ligne.

Usage : roadcheck.py md.log dossier_captures [dossier_rapport]
Sortie : le résumé ; dans dossier_rapport, les pires captures, la
référence, la ROM et leurs différences côte à côte (PNG).
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import roadref  # noqa: E402
import trackdef  # noqa: E402

X0, Y0 = 13, 11          # zone active dans une capture BlastEm (H40)
TOLERANCE = 1            # pixels
GRASS_RGB = (49, 174, 49)
DARK_RGB = {(119, 119, 119), (255, 0, 0)}     # bitume sombre, bordure rouge
LIGHT_RGB = {(146, 146, 146), (255, 255, 255)}


def read_ppm(path):
    data = open(path, "rb").read()
    parts = data.split(b"\n", 3)
    w, h = map(int, parts[1].split())
    return w, h, parts[3]


def capture_rows(path):
    """Les 224 lignes de la zone active, en triplets RVB."""
    w, h, px = read_ppm(path)
    rows = []
    for y in range(224):
        base = ((Y0 + y) * w + X0) * 3
        rows.append([tuple(px[base + 3 * x:base + 3 * x + 3]) for x in range(320)])
    return rows


def edges(row, is_grass):
    xs = [x for x, c in enumerate(row) if not is_grass(c)]
    return (xs[0], xs[-1]) if xs else None


def positions(log):
    """Image -> (segment, avancée) de la table calculée pendant cette image."""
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


def compare(track, rows, seg, frac):
    """Erreurs ligne par ligne : liste de (L, écart des bords, bande fausse)."""
    ref = roadref.render(track, seg, frac)
    out = []
    for L in range(1, roadref.LINES):
        y = roadref.HORIZON + L
        e_rom = edges(rows[y], lambda c: c == GRASS_RGB)
        e_ref = edges(ref[y], lambda c: c == roadref.GRASS)
        err = 0
        if (e_rom is None) != (e_ref is None):
            # route présente d'un côté seulement : l'écart est sa largeur
            e = e_rom or e_ref
            err = e[1] - e[0] + 1
        elif e_rom:
            inside = all(0 < v < 319 for v in e_rom + e_ref)
            if inside:
                # Centre et largeur, chacun : la ROM ne place la route qu'au
                # pixel près et sa largeur est fixée par les tiles ; comparer
                # les deux bords compterait deux fois cette quantification.
                dc = abs((e_rom[0] + e_rom[1]) - (e_ref[0] + e_ref[1])) / 2
                dw = abs((e_rom[1] - e_rom[0]) - (e_ref[1] - e_ref[0]))
                err = max(dc, dw)
            else:
                # Route coupée par le bord de l'écran : le bord visible seul.
                for a, b in zip(e_rom, e_ref):
                    if 0 < a < 319 and 0 < b < 319:
                        err = max(err, abs(a - b))
        band = False
        _, w, dark = roadref.line(track, seg, frac, L)
        if e_rom and e_ref and w >= 4:
            # pixel de bitume ou de bordure, à mi-chemin entre axe et bord
            x = (e_ref[0] + e_ref[1]) // 2 + int(w / 2)
            if 0 <= x < 320:
                c = rows[y][x]
                if (dark and c in LIGHT_RGB) or (not dark and c in DARK_RGB):
                    band = True
        out.append((L, err, band))
    return out, ref


def main():
    log, cap_dir = sys.argv[1], sys.argv[2]
    report = sys.argv[3] if len(sys.argv) > 3 else None
    here = os.path.dirname(os.path.abspath(__file__))
    track = trackdef.load(os.path.join(here, "..", "data", "track.txt"))
    pos = positions(log)
    caps = sorted((int(m.group(1)), os.path.join(cap_dir, n)) for n in os.listdir(cap_dir)
                  for m in [re.match(r"frame_(\d+)\.ppm$", n)] if m)
    caps = [(n, p) for n, p in caps if n > 30]        # après le démarrage
    if not caps:
        sys.exit("aucune capture")
    # Décalage entre l'image du marqueur et celle de la capture : celui où
    # les bandes claires et sombres coïncident (la position ne fait que les
    # déplacer : les bords seuls ne départagent pas), puis les bords.
    best = None
    for d in range(0, 6):
        score = (0, 0)
        for n, p in caps[:5]:
            if n - d not in pos:
                score = None
                break
            res, _ = compare(track, capture_rows(p), *pos[n - d])
            score = (score[0] + sum(b for _, _, b in res), score[1] + sum(e for _, e, _ in res))
        if score is not None and (best is None or score < best[1]):
            best = (d, score)
    d = best[0]
    results = []
    for n, p in caps:
        if n - d not in pos:
            continue
        seg, frac = pos[n - d]
        rows = capture_rows(p)
        res, ref = compare(track, rows, seg, frac)
        worst = max(e for _, e, _ in res)
        bad = [L for L, e, b in res if e > TOLERANCE]
        bands = [L for L, e, b in res if b]
        results.append((worst, n, seg, frac, bad, bands, rows, ref, res))
    results.sort(key=lambda r: (-r[0], -len(r[4])))
    failed = [r for r in results if r[4] or r[5]]
    print("captures : %d (table affichée %d image(s) après son calcul)" % (len(results), d))
    print("écart (centre ou largeur), max : %g px ; captures hors tolérance (%d px) : %d (%.0f %%)"
          % (results[0][0], TOLERANCE, len([r for r in results if r[4]]),
             100 * len([r for r in results if r[4]]) / len(results)))
    print("captures avec une bande claire/sombre fausse : %d" % len([r for r in results if r[5]]))
    # Par zone de l'écran : lignes hors tolérance et écart maximal
    zones = [("près  (lignes 160-223)", 64, 127), ("milieu (lignes 112-159)", 16, 63),
             ("loin   (lignes 97-111)", 1, 15)]
    for name, lo, hi in zones:
        errs = [e for r in results for L, e, b in r[8] if lo <= L <= hi]
        bad = [e for e in errs if e > TOLERANCE]
        print("  %s : %5.1f %% des lignes hors tolérance, écart max %g px"
              % (name, 100 * len(bad) / len(errs), max(errs)))
    for worst, n, seg, frac, bad, bands, _, _, _ in results[:5]:
        print("  image %5d, segment %4d + %3d : écart %4g px, %3d lignes hors tolérance%s%s"
              % (n, seg, frac, worst, len(bad),
                 " (L %d à %d)" % (min(bad), max(bad)) if bad else "",
                 ", %d bandes fausses" % len(bands) if bands else ""))
    if report:
        os.makedirs(report, exist_ok=True)
        pal = roadref.RGB
        for worst, n, seg, frac, bad, bands, rows, ref, _ in results[:3]:
            # référence | ROM | différence (rouge : pixel route/herbe différent)
            out = []
            for y in range(224):
                r_ref = [pal[c] for c in ref[y]]
                r_rom = rows[y]
                diff = [(255, 0, 0) if (a == roadref.GRASS) != (b == GRASS_RGB) else (40, 40, 40)
                        for a, b in zip(ref[y], r_rom)]
                out.append(r_ref + [(0, 0, 0)] * 4 + r_rom + [(0, 0, 0)] * 4 + diff)
            write_rgb_png(os.path.join(report, "image_%05d.png" % n), out)
    sys.exit(1 if failed else 0)


def write_rgb_png(path, rows):
    import struct
    import zlib
    h, w = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(v for c in row for v in c) for row in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    main()
