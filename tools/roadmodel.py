#!/usr/bin/env python3
"""La route de la ROM (src/road.c, road_update), recalculée en Python avec
les mêmes entiers : décalage du centre, couleur, défilements horizontal et
vertical de chaque ligne, puis l'image des lignes 120 à 223 tirée des
rangées du plan A (road.py)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import car  # noqa: E402
import road  # noqa: E402

LINES = road.ROAD_LINES
ZLINE = [road.zline(L) if L >= road.ROAD_LMIN else 0 for L in range(LINES)]
WSHIFT = road.wshift()
HW = [road.half_width(L) for L in range(LINES)]
PR = [road.right_edge(L) for L in range(LINES)]
KM = [-(road.PL + road.rumble(L)) for L in range(LINES)]
INTERP = 40                     # ROAD_INTERP de src/road.h
VS_DARK = -120 & 0x3FF


def s16(v):
    return ((v + 0x8000) & 0xFFFF) - 0x8000


def shifts(track, seg, frac):
    """Pour L = 0 à 103 : décalage du centre (pixels), sombre (None : herbe),
    borné (toujours faux : gardé pour roadcheck), pente ajoutée (16.16)."""
    sh, dark = [0] * LINES, [None] * LINES
    clamped, added = [False] * LINES, [0] * LINES
    nxt, k = 256 - frac, 0

    def curve_at(k, f):
        c = track.curve(seg + k)
        return c + (((track.curve(seg + k + 1) - c) * f) >> 8)
    pc = frac + (ZLINE[LINES - 1] >> 1)
    c0 = curve_at(pc >> 8, pc & 255)
    x, dx = 0x8000 + c0 * road.CX0, (c0 * road.CDX0) >> 8
    cs = track.curve(seg) << 13
    for L in range(LINES - 1, road.ROAD_LMIN - 1, -1):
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
        sh[L], dark[L] = s16(x >> 16), bool(track.dark(seg + k))
    return sh, dark, clamped, added


def scroll(L, sh, dark):
    """Défilements horizontal et vertical (10 bits) de la ligne 120 + L."""
    if dark is None:
        return 0, (104 - 120 - L) & 0x3FF
    X, w = 160 + sh, HW[L]
    a = X - w
    if a >= 0:
        hs = min(a, 320) - road.PL
    elif X + w <= 320:
        hs = max(X + w, 0) - PR[L]
    else:
        hs = KM[L]
    return hs & 0x3FF, VS_DARK if dark else 0


# Sprite de test de src/main.c (ROM sans objets) : 32 x 32, couleur 7,
# priorité basse : devant la route, derrière la voiture.
TEST_SPRITE, SPRITE_X, SPRITE_Y = True, 144, 170


def car_slot(track, seg):
    """Image de la voiture (src/road.c : car_update)."""
    return car.slot_for(track.curve(seg + car.LOOKAHEAD))


def render(track, seg, frac, sh=None, dark=None):
    """Couleurs des lignes 120 + L, 320 pixels chacune : indices de la
    palette 0 (route), 16 + indice de la palette 2 (voiture)."""
    if sh is None:
        sh, dark, _, _ = shifts(track, seg, frac)
    rows = road.all_rows()
    img = car.displayed(car_slot(track, seg))
    x0 = (320 - car.W) // 2
    out = []
    for L in range(LINES):
        hs, vs = scroll(L, sh[L], dark[L])
        row = rows[(road.HORIZON + L + vs) & 255]
        line = [row[(x - hs) & 1023] for x in range(320)]
        Y = road.HORIZON + L
        if TEST_SPRITE and SPRITE_Y <= Y < SPRITE_Y + 32:
            line[SPRITE_X:SPRITE_X + 32] = [7] * 32     # devant la route
        y = Y - car.TOP
        if y >= 0:
            for i, c in enumerate(img[y]):
                if c and 0 <= x0 + i < 320:
                    line[x0 + i] = c
        out.append(line)
    return out
