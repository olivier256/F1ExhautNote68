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

**La route**, parcourue à vitesse fixe sur le circuit de F1 Exhaust Note 32
(`data/track.txt`, 1 062 segments ; le dénivelé et les objets n'y sont pas
encore lus).

- Le plan B (128 × 32 cellules) contient deux routes droites et centrées,
  dessinées une fois pour toutes par `tools/road.py` : la version claire
  (pixels 0 à 511) et la sombre (512 à 1023). Retournement horizontal et
  grandes zones unies : 66 tiles en tout, 2 Ko de VRAM.
- Chaque ligne sous l'horizon (ligne 96) montre la route à une distance
  fixe. À chaque image, `road_update` choisit pour chaque ligne la version
  (bandes de 3 segments) et le décalage horizontal (virages : la pente
  cumule la courbure du segment vu, le décalage cumule la pente). La table
  de défilement (896 octets) part par DMA au VBlank suivant.
- Projection de F1 Exhaust Note 32 : caméra à 640 unités, focale 128,
  demi-largeur de route 768, soit 1,2 pixel de demi-largeur par ligne.

Mesures (NTSC, 1 200 images) : **26 900 cycles 68000 par image (21 %)**, dont
environ 2 300 pour le DMA. La boucle par ligne coûte encore ~190 cycles en
C ; en assembleur, elle descendrait vers 70 à 90 : première candidate,
quand le budget des sprites sera connu.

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
blastem/blastem -r U build/f1en68.bin   # avec la fenêtre, en NTSC
```

`make run` écrit dans `build/run/` le journal `md.log`, une capture toutes
les `DUMP_EVERY` images (PPM et PNG), et affiche un résumé :

```
travail 68000 par image : moyenne 26899 cycles, max 27203 (21.3 % d'une image), min 26698
DMA par image (max) : VRAM 896, CRAM 0, VSRAM 0, remplissage 0, copie 0 ; pendant l'affichage 0 octets
sprites (max) : 1 listés, 0 par ligne, 0 points par ligne ; lignes en surnombre : 0 (sprites), 0 (points)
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
| `tools/track.py`      | circuit vers C : courbure et bandes par segment        |
| `tools/checksum.py`   | taille de la ROM et somme de contrôle de l'en-tête     |
| `tools/mdlog.py`      | résumé du journal de mesures                           |
| `tools/ppm2png.py`    | captures PPM vers PNG, sans dépendance                 |
| `blastem/build.sh`    | BlastEm v1.0.0 officiel + patches, compilé             |
| `blastem/patches/`    | captures et mesures Mega Drive                         |

## Licence

À choisir pour le code du projet (F1 Exhaust Note 32 est sous MIT). Les patches de `blastem/patches/` modifient
BlastEm et relèvent de sa licence (GPL v3).
