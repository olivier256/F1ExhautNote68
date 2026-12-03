#!/usr/bin/env python3
"""Rendu de référence de la route, en flottants, indépendant du code C :
le modèle de race/project.c de F1 Exhaust Note 32, route plate.

- Caméra au point du circuit (segment, avancée en unités du monde, 0 à
  255), caméra, horizon et focale de tools/road.py, demi-largeur de la
  route 768.
- Virages : curveX = 0, curveDX = -(courbure du segment x avancée) / 256 ;
  puis pour chaque segment n (0 à 159) : curveX += curveDX ; curveDX +=
  courbure du segment. Le début du segment suivant, à z = (n + 1) x 256 -
  avancée, se projette en x = 160 + curveX / 256 x FOCAL / z et
  y = HORIZON + CAM_H x FOCAL / z (visible si z > 256).
- Chaque segment couvre, de bas en haut, les lignes entre la projection de
  son début et celle de sa fin qui ne sont pas déjà couvertes : de
  ceil(y lointain) à min(ceil(y proche), première ligne déjà couverte) ;
  centre interpolé linéairement entre les deux bords ; version claire ou
  sombre du segment.
- Lignes non couvertes (au-delà de 160 segments) : de l'herbe.
Le dessin d'une ligne (herbe, bordures, bitume, ligne centrale) reprend
les règles de tools/road.py, évaluées au centre de chaque pixel.

Usage : roadref.py SEGMENT AVANCEE sortie.png
  (AVANCEE en unités du monde, de 0 à 255)
"""
import math
import os
import struct
import sys
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import road  # noqa: E402
import trackdef  # noqa: E402

# La caméra de tools/road.py
HORIZON, LINES = road.HORIZON, road.LINES
CAM_H, FOCAL, HALF_W = road.CAM_H, road.FOCAL, road.HALF_W
SEG = trackdef.SEGMENT_LENGTH

# Couleurs : celles de la palette 0 de src/road.c, en RVB 8 bits
SKY, GRASS, ASPHALT, ASPHALT_DARK, WHITE, RED = range(6)
RGB = [(0x77, 0xAA, 0xFF), (0x33, 0xAA, 0x33), (0x99, 0x99, 0x99),
       (0x77, 0x77, 0x77), (0xFF, 0xFF, 0xFF), (0xFF, 0x00, 0x00)]


DRAW_DISTANCE, NEAR_Z = 160, 256


def lines(track, seg, frac):
    """Pour chaque ligne HORIZON + L : (centre de la route à
    l'écran en pixels, flottant ; version sombre), ou None si la ligne
    n'est pas couverte."""
    out = [None] * LINES
    clip = HORIZON + LINES                  # première ligne déjà couverte
    curve_x = 0.0
    curve_dx = -(track.curve(seg) * frac) / 256
    near = None
    s = seg
    for n in range(DRAW_DISTANCE):
        curve_x += curve_dx
        curve_dx += track.curve(s)
        z = (n + 1) * SEG - frac
        far = None
        if z > NEAR_Z:
            scale = FOCAL / z
            far = (160 + curve_x / 256 * scale, HORIZON + CAM_H * scale)
        if near and far:
            top = math.ceil(far[1])
            bottom = min(math.ceil(near[1]), clip)
            if top < bottom:
                for y in range(top, bottom):
                    t = (y - far[1]) / (near[1] - far[1])
                    out[y - HORIZON] = (far[0] + t * (near[0] - far[0]), track.dark(s))
                clip = top
        near = far
        s += 1
    return out


def line(track, seg, frac, L, _cache={}):
    """Ligne HORIZON + L : décalage du centre (pixels), demi-largeur, sombre."""
    key = (id(track), seg, frac)
    if key not in _cache:
        _cache.clear()
        _cache[key] = lines(track, seg, frac)
    v = _cache[key][L]
    if v is None:
        return None, HALF_W * L / CAM_H, False
    return v[0] - 160, HALF_W * L / CAM_H, v[1]


def color(u, w, dark):
    """Couleur au point u (écart à l'axe, pixels) d'une ligne de demi-largeur
    w : les règles de tools/road.py."""
    a = abs(u)
    if a >= w:
        return GRASS
    if a >= w - w / 7:
        return RED if dark else WHITE
    if not dark and a < max(0.5, w / 40):
        return WHITE
    return ASPHALT_DARK if dark else ASPHALT


def render(track, seg, frac):
    """Image 320 x 224 (indices de couleur), ligne par ligne."""
    rows = [[SKY] * 320 for _ in range(HORIZON + 1)]
    for L in range(1, LINES):
        shift, w, dark = line(track, seg, frac, L)
        if shift is None:
            rows.append([GRASS] * 320)
        else:
            rows.append([color(x + 0.5 - 160 - shift, w, dark) for x in range(320)])
    return rows


def write_png(path, rows, palette=RGB):
    h, w = len(rows), len(rows[0])
    raw = b"".join(b"\x00" + bytes(v for c in row for v in palette[c]) for row in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    open(path, "wb").write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                           + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    t = trackdef.load(os.path.join(here, "..", "data", "track.txt"))
    write_png(sys.argv[3], render(t, int(sys.argv[1]), int(sys.argv[2])))
