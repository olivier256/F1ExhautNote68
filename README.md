# F1 Exhaust Note 68

Moteur de course pseudo-3D pour la Mega Drive d'origine, sans puce
additionnelle, dans l'esprit d'Out Run et de Super Monaco GP. Le défi :
des objets de bord de route qui grossissent sans à-coups, là où les
portages Mega Drive de l'époque se contentaient de quelques tailles.

La technique visée : des tailles précalculées en ROM, et entre deux tailles,
des tranches de 8 pixels resserrées (méthode de Miniplanets, voir
plutiedev.com/scaling-sprites). Le 68000 ne touche aucun pixel : il place
des sprites. Les tiles d'un même objet à une même taille sont partagées en
VRAM par toutes ses occurrences.

Le projet fait suite à F1 Exhaust Note 32 (32X), dont il reprend les idées
(circuit en segments, projection, planification sous budgets), pas le code.

## Aujourd'hui

**La route et ses palmiers**, parcourus à vitesse fixe sur le circuit de
F1 Exhaust Note 32 (`data/track.txt`, 1 062 segments ; le dénivelé et les
objets autres que les palmiers n'y sont pas encore lus ; palmiers ramenés à
900 unités du centre au lieu de 1 150, pour que leurs grandes tailles
restent à l'écran).

**La route.** Le plan B (128 × 32 cellules) contient deux routes droites et
centrées, dessinées une fois pour toutes par `tools/road.py` : la version
claire (pixels 0 à 511) et la sombre (512 à 1023), 66 tiles en tout. À
chaque image, `road_update` choisit pour chaque ligne sous l'horizon la
version (bandes de 3 segments) et le décalage horizontal (virages : la
pente cumule la courbure du segment vu, le décalage cumule la pente). La
table de défilement (896 octets) part par DMA au VBlank suivant.

**Les palmiers.** `tools/props.py` calcule le palmier à haute résolution et
le réduit en 12 tailles (64, 51, 41… 6 pixels de large, × 0,8 à chaque
taille), découpées en colonnes de `COL` pixels et rangées de 32. Toutes les
tailles tiennent en VRAM (415 tiles, 13 Ko), chargées au démarrage : aucun
transfert de tiles par image. Pour chaque palmier visible, `props_update`
trouve sa ligne et son échelle par une table (sans division), sa position
par le décalage de la route sur cette ligne, prend la plus petite taille au
moins aussi large que voulu, et resserre colonnes et rangées pour tomber
juste : les tranches. `SLICES=0` affiche la taille la plus proche telle
quelle, comme les portages de l'époque.

Mesures (NTSC, 3 600 images, cycles 68000 par image) :

| Variante                  | moyenne | max (part d'une image) | sprites/ligne (max) |
|---------------------------|--------:|-----------------------:|--------------------:|
| route seule               |  26 900 |          27 200 (21 %) |                   0 |
| tailles seules (`SLICES=0`) | 36 300 |          43 000 (34 %) |                   7 |
| tranches de 8 px          |  39 900 |          52 900 (41 %) |                  16 |
| tranches de 16 px (défaut) |  37 800 |          44 900 (35 %) |                   8 |
| tranches de 32 px         |  37 000 |          40 800 (32 %) |                   5 |

Aucune ligne au-delà des limites du VDP. Les tranches de 16 px coûtent
1 500 cycles de plus que les tailles seules en moyenne, et suppriment les
sauts de taille. La boucle de la route reste la première candidate à
l'assembleur (~190 cycles par ligne en C, 70 à 90 attendus).

## Construire et lancer

Prérequis : `python3`, et la chaîne de référence **binutils 2.45.1 + GCC
15.3.0**, cible `m68k-elf`, configurée comme suit (C seulement, sans libgcc) :

```
../gcc-15.3.0/configure --target=m68k-elf --with-cpu=68000 --disable-multilib \
  --enable-languages=c --without-headers --with-newlib --disable-nls \
  --disable-shared --disable-threads --disable-libssp --disable-libquadmath \
  --disable-libgomp --disable-libatomic --disable-decimal-float --disable-lto
make all-gcc && make install-gcc
```

La même chaîne donne la même ROM, octet pour octet, sur macOS et sur
Linux : condition pour comparer des mesures au cycle près.

Pour BlastEm : SDL2, GLEW et `pkg-config` (Homebrew sur macOS ;
`libsdl2-dev`, `libglew-dev`, `zlib1g-dev` sous Ubuntu).

```sh
blastem/build.sh   # une fois : BlastEm v1.0.0 + patches, dans blastem/src
make               # build/f1en68.bin
make run           # BlastEm sans affichage, NTSC, 120 images, mesures et captures
make run FRAMES=600 DUMP_EVERY=30
make clean && make COL=8 SLICES=1    # variantes des palmiers
blastem/blastem -r U build/f1en68.bin   # avec la fenêtre, en NTSC
```

`make run` écrit dans `build/run/` le journal `md.log`, une capture toutes
les `DUMP_EVERY` images (PPM et PNG), et affiche un résumé :

```
travail 68000 par image : moyenne 37776 cycles, max 44870 (35.1 % d'une image), min 33983
DMA par image (max) : VRAM 1048, CRAM 0, VSRAM 0, remplissage 0, copie 0 ; pendant l'affichage 0 octets
sprites (max) : 19 listés, 8 par ligne, 128 points par ligne ; lignes en surnombre : 0 (sprites), 0 (points)
```

## Le C pour 68000

- Types 16 bits par défaut (`u16`, `s16` de `src/md.h`) : le 68000 calcule
  en 16 bits deux fois plus vite qu'en 32 (`add.w` 4 cycles, `add.l` 8).
- Pas de multiplication ni de division 32 bits dans les boucles : elles
  passent par libgcc et coûtent des centaines de cycles. Tables d'inverses
  pour la projection.
- Assembleur seulement plus tard, là où les mesures le justifient.

## Les mesures (BlastEm instrumenté)

`blastem/patches/` modifie BlastEm v1.0.0 officiel en deux commits :

1. **Captures d'images** en mode sans affichage (`-b N`) :
   `BLASTEM_DUMP_DIR`, `BLASTEM_DUMP_EVERY`.
2. **Mesures Mega Drive**, activées par `BLASTEM_MD_LOG` (fichier, ou `-`
   pour stderr) :
   - `MARK` : chaque écriture du 68000 en `$A13000` (macro `MD_MARK(v)`)
     donne l'image, la ligne, le slot et le cycle 68000 absolu. Sur une
     console, `$A13000` est la zone /TIME de la cartouche, sans circuit
     ici : l'écriture n'a aucun effet ;
   - `FRAME` : une ligne par image, à la fin de l'affichage : octets de DMA
     par type (68000 vers VRAM, CRAM, VSRAM ; remplissage ; copie), dont
     ceux transférés pendant l'affichage ; et, d'après la table des sprites
     (liste chaînée), le nombre de sprites et de points demandés par ligne,
     et les lignes au-delà des limites du VDP (20 sprites et 320 points en
     H40). C'est la demande, pas ce que le VDP a pu afficher.

BlastEm est compilé avec le 68000 interprété (`NEW_CORE=1`), le cœur
qu'il utilise sur un Mac ARM : une ROM donne les mêmes mesures sur Linux
et sur macOS.

## Organisation

| Fichier               | Rôle                                                   |
|-----------------------|--------------------------------------------------------|
| `src/crt0.s`          | vecteurs, en-tête, TMSS, .data/.bss, VBlank vers `vint()` |
| `src/md.ld`           | carte mémoire : ROM en 000000, RAM en FF0000            |
| `src/md.h`            | types, ports du VDP, commandes, carte VRAM, `MD_MARK`   |
| `src/main.c`          | initialisation du VDP, boucle d'image                  |
| `src/road.c`, `road.h` | la route : plan B, défilement ligne par ligne         |
| `data/track.txt`      | le circuit (format de F1 Exhaust Note 32)              |
| `tools/road.py`       | route en perspective : tiles, plan B, distances (C)    |
| `src/props.c`, `props.h` | palmiers : tailles précalculées, tranches, sprites  |
| `tools/track.py`      | circuit vers C : courbure, bandes, objets              |
| `tools/props.py`      | palmier en 12 tailles, découpé en morceaux de sprites  |
| `tools/checksum.py`   | taille de la ROM et somme de contrôle de l'en-tête     |
| `tools/mdlog.py`      | résumé du journal de mesures                           |
| `tools/ppm2png.py`    | captures PPM vers PNG, sans dépendance                 |
| `blastem/build.sh`    | BlastEm v1.0.0 officiel + patches, compilé             |
| `blastem/patches/`    | captures et mesures Mega Drive                         |

## Licence

À choisir pour le code du projet (F1 Exhaust Note 32 est sous MIT). Les patches de `blastem/patches/` modifient
BlastEm et relèvent de sa licence (GPL v3).
