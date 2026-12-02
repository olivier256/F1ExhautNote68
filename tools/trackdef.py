"""Définition du circuit : lecture de data/track.txt (format de F1 Exhaust
Note 32), partagée par tools/track.py (données pour la ROM) et
tools/roadref.py (rendu de référence). Aucun calcul de projection ici.

Lignes 'road ENTREE TENUE SORTIE COURBE DENIVELE' : comme tools/track2c.c
de F1 Exhaust Note 32 : la courbure passe de 0 à COURBE pendant ENTREE
segments (p², p = n / ENTREE, n de 0 à ENTREE - 1), reste à COURBE pendant
TENUE, puis revient à 0 pendant SORTIE (en cosinus, p = n / SORTIE). Le
dénivelé est ignoré pour l'instant.

Lignes 'object TYPE X PREMIER DERNIER PAS' : un objet tous les PAS
segments, à l'écart X du centre de la route.

La courbure d'un segment est ce que gagne, d'un segment au suivant, le
glissement latéral de la route (project.c de F1EN32), en 1/256 d'unité
du monde : COURBE x 256, arrondi. La référence et la ROM lisent
exactement les mêmes valeurs.
"""
import math

SEGMENT_LENGTH = 256   # unités du monde
RUMBLE = 3             # segments par bande claire ou sombre
TYPES = ["tires", "billboard", "palm"]


class Track:
    def __init__(self, curve256, objects):
        self.curve256 = curve256        # courbure par segment, en 1/256 d'unité
        self.objects = objects          # (segment, x, type)

    def __len__(self):
        return len(self.curve256)

    def curve(self, s):
        """Courbure du segment s (le circuit boucle), en 1/256 d'unité."""
        return self.curve256[s % len(self.curve256)]

    def dark(self, s):
        return (s % len(self.curve256)) // RUMBLE & 1


def load(path):
    curves, objects = [], []
    for line in open(path):
        f = line.split()
        if f and f[0] == "object":
            kind = TYPES.index(f[1])
            x, first, last, step = int(f[2]), int(f[3]), int(f[4]), int(f[5])
            objects += [(s, x, kind) for s in range(first, last + 1, step)]
        if not f or f[0] != "road":
            continue
        entree, tenue, sortie, courbe = int(f[1]), int(f[2]), int(f[3]), float(f[4])
        for n in range(entree):
            p = n / entree
            curves.append(courbe * p * p)
        curves += [courbe] * tenue
        for n in range(sortie):
            p = n / sortie
            curves.append(courbe + (0 - courbe) * (-math.cos(p * math.pi) / 2 + 0.5))
    # lround de C : arrondi au plus loin de zéro
    curve256 = [int(math.copysign(math.floor(abs(c * 256) + 0.5), c)) for c in curves]
    objects.sort()
    return Track(curve256, objects)
