#!/usr/bin/env python3
"""La route de la ROM (src/road.c, road_update), recalculée en Python avec
les mêmes entiers : décalage et version (claire ou sombre) de chaque ligne,
puis l'image des lignes 96 à 223 tirée des tiles du plan B (road.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import road  # noqa: E402

LIGHT, DARK, GRASS = 160 - 256, 160 - 768, 160 - 512
ZLINE = [round(road.CAM_H * road.FOCAL / (L + 0.5)) for L in range(road.ROAD_LINES)]
ZLINE = [v if v + 255 < road.Z_MAX else 0 for v in ZLINE]
SHMAX = [512 - 160 - int(-(-road.half_width(L) // 1)) - 1 for L in range(road.ROAD_LINES)]


WSHIFT = road.wshift()
INTERP = 40                     # ROAD_INTERP de src/road.h


def shifts(track, seg, frac):
    """Décalage (pixels), sombre, borné, et pente ajoutée (16.16), pour L = 0 à 127."""
    sh, dark, clamped = [0] * road.ROAD_LINES, [None] * road.ROAD_LINES, [False] * road.ROAD_LINES
    added = [0] * road.ROAD_LINES
    nxt, k = 256 - frac, 0
    def curve_at(k, f):
        c = track.curve(seg + k)
        return c + (((track.curve(seg + k + 1) - c) * f) >> 8)
    pc = frac + (ZLINE[road.ROAD_LINES - 1] >> 1)
    c0 = curve_at(pc >> 8, pc & 255)
    x, dx = 0x8000 + (c0 << 7) + (c0 << 5), c0 + (c0 >> 2)
    cs = track.curve(seg) << 13
    for L in range(road.ROAD_LINES - 1, road.ROAD_LMIN - 1, -1):
        if ZLINE[L] >= nxt:
            while ZLINE[L] >= nxt:
                nxt += 256
                k += 1
            cs = track.curve(seg + k) << 13
        if L < INTERP:
            cs = curve_at(k, 256 - nxt + ZLINE[L]) << 13
        added[L] = cs >> WSHIFT[L]
        dx += added[L]
        x += dx
        s = ((x >> 16) + 0x8000 & 0xFFFF) - 0x8000
        m = SHMAX[L]
        if s > m or s < -m:
            s, clamped[L] = max(-m, min(m, s)), True
        sh[L], dark[L] = s, bool(track.dark(seg + k))
    return sh, dark, clamped, added


def render(track, seg, frac, sh=None, dark=None):
    """Couleurs (indices de palette) des lignes 96 + L, 320 pixels chacune."""
    if sh is None:
        sh, dark, _, _ = shifts(track, seg, frac)
    rows = []
    for L in range(road.ROAD_LINES):
        y = road.HORIZON + L
        if dark[L] is None:
            hs = GRASS
        else:
            hs = (DARK if dark[L] else LIGHT) + sh[L]
        row = []
        for x in range(320):
            p = (x - hs) & 1023
            dk = p >= 512
            row.append(road.pixel(p - (768 if dk else 256), y, dk))
        rows.append(row)
    return rows
