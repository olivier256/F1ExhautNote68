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

**La route et tous ses objets**, parcourus à vitesse fixe sur le circuit
de `data/track.txt` (format de F1 Exhaust Note 32 ; 1 088 segments, 175
objets : piles de pneus, panneaux, palmiers ; le dénivelé n'est pas encore
lu) : deux épingles (courbes −70 et 80), deux chicanes, des S, un double
virage, des courbes rapides. Écarts changés par rapport à F1EN32 :
palmiers à 900 unités du centre au lieu de 1 150 ; panneau de 1 024 × 512
au lieu de 1 536 × 768, pour que toutes ses tailles tiennent en VRAM.

**La route** (branche `final_lap`) : calculée ligne par ligne, comme les
jeux de l'époque (pages de Lou), dans `src/road.c`. Le plan B contient deux
routes droites : la claire centrée sur le pixel 256, la sombre sur 768, de
l'herbe autour ; le plan A reste libre pour la voiture du joueur. Chaque
ligne d'écran a une profondeur fixe (table) ; de bas en haut, le segment vu
à cette profondeur donne la courbure et la couleur de la ligne ; la
courbure, pondérée par ligne, s'ajoute à la pente, la pente au décalage,
et la ligne défile pour centrer sa route. Ni projection ni division : un
décalage et deux additions par ligne. Le poids de chaque ligne est choisi
pour retrouver la projection exacte de F1 Exhaust Note 32 dans les virages
modérés (sur l'ancien circuit : écart du centre médian 0 px, 1,3 px pour
90 % des lignes) ; dans les épingles, l'écart grandit (sur le circuit
actuel : 6,7 px pour 90 % des lignes, 23 px pour 99 %), sans cassure.
Dans les 38 lignes du haut, la courbure est interpolée entre le segment vu
et le suivant, et celle sous l'écran aussi : sans cela, un virage qui
entre à l'horizon ou change sous la voiture faisait sauter la route d'une
image à l'autre (jusqu'à 111 px d'accélération à l'écran ; 16 au plus
désormais, 17 pour la projection exacte).

**Les objets.** `tools/props.py` reprend les dessins de F1EN32 et calcule,
pour chaque type, des tailles de x 0,8 en x 0,8 depuis sa largeur en bas
de l'écran (au plus 160 px) jusqu'à 6 px : 11 pour les pneus, 16 pour le
panneau, 12 pour le palmier. Chaque taille est découpée en colonnes de
`COL` pixels et rangées de 32. Toutes tiennent en VRAM (1 192 tiles sur
1 262 libres), chargées au démarrage : aucun transfert de tiles par image.
Pour chaque objet visible, `props_update` trouve sa ligne et son échelle
par une table (sans division), sa position par le décalage de la route sur
cette ligne, prend la plus petite taille au moins aussi large que voulu, et
resserre colonnes et rangées pour tomber juste : les tranches. `SLICES=0`
affiche la taille la plus proche telle quelle, comme les portages de
l'époque. Un objet plus large que sa plus grande taille n'est pas affiché.

**La limite des sprites**, mesurée sur un tour complet (5 700 images, NTSC) :

| Variante | cycles 68000 moy. / max | sprites/image max | sprites/ligne max | images qui débordent |
|---|---:|---:|---:|---:|
| tailles seules (`SLICES=0`) | 56 000 / 76 300 (60 %) | 44 | 22 | 5 (0,1 %) |
| tranches de 8 px | 64 700 / 100 000 (78 %) | 77 | 50 | 897 (15,7 %) |
| tranches de 16 px (défaut) | 64 100 / 88 100 (69 %) | 47 | 26 | 5 (0,1 %) |
| tranches de 32 px | 57 800 / 75 300 (59 %) | 30 | 15 | 0 |

Une image « déborde » quand une ligne demande plus de 20 sprites ou 320
points : le VDP abandonne alors les sprites les plus lointains de la
ligne (des morceaux d'objets disparaissent). Les tranches de 8 px ne
tiennent pas ; celles de 32 px tiennent partout, coûtent moins de temps
que celles de 16, sans couture visible aux tailles affichées.

Où va le temps (défaut, moyenne sur un tour) : route ~39 600 cycles, objets
~21 700 (45 100 au pire), DMA ~2 900. La boucle de la route est la
première candidate à l'assembleur.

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
make run FRAMES=5700 DUMP_EVERY=0      # un tour complet
make clean && make COL=8 SLICES=1    # variantes des palmiers
blastem/blastem -r U build/f1en68.bin   # avec la fenêtre, en NTSC
```

`make run` écrit dans `build/run/` le journal `md.log`, une capture toutes
les `DUMP_EVERY` images (PPM et PNG), et affiche un résumé :

```
travail 68000 par image : moyenne 64122 cycles, max 88128 (68.8 % d'une image), min 47082
DMA par image (max) : VRAM 1172, CRAM 0, VSRAM 0, remplissage 0, copie 0 ; pendant l'affichage 0 octets
sprites (max) : 47 listés, 26 par ligne, 288 points par ligne ; lignes en surnombre : 4 (sprites), 0 (points)
```

## Vérifier la route : `make check`

`make check` construit la ROM sans objets (`PROPS=0`), la fait tourner un
tour (6 000 images) dans BlastEm sans affichage, et `tools/roadcheck.py`
examine chaque capture (une toutes les 30 images), à la position que la
ROM a écrite dans le journal :

1. **exactitude** : `tools/roadmodel.py` refait le calcul de `road_update`
   en Python, avec les mêmes entiers, et dessine les lignes à partir des
   tiles du plan B ; chaque pixel de la capture doit être identique ;
2. **continuité** : pas de cassure du bord d'une ligne à l'autre (courbure
   seconde du centre sous 2 px plus la rotation due à la courbure, hors
   lignes bornées et lignes de l'horizon plus longues qu'un segment) ;
3. pour information, l'écart du centre à la projection exacte de F1EN32
   (`tools/roadref.py`, en flottants) ;
4. **fluidité** : à chaque image du tour (pas seulement aux captures),
   l'accélération de chaque ligne à l'écran, |x(t-1) - 2 x(t) + x(t+1)|,
   reste sous 20 px.

La pire capture fautive va dans `build/check/rapport/` (modèle, ROM,
différences). `make check` reconstruit ensuite la ROM normale. État actuel
(198 captures, 5 986 images) : 0 pixel différent, 0 cassure ; écart à la
projection exacte médian 0,1 px, 90 % 6,7 px, 99 % 23 px ; accélération
d'une ligne : 16 px au plus, 1 px pour 99 % des lignes.

**Coût** (NTSC, un tour de 6 000 images, avec les objets) : route
**35 600 cycles par image** (36 800 au pire) en assembleur (`src/road_asm.S` ;
54 000 en C, `make ROAD_ASM=0`), contre 50 200 pour le portage de F1EN32 (branche
`main`). Objets 17 600 en moyenne (45 000 au pire), DMA et avancée
~3 000. Pire image : **84 000 cycles, 65,6 %**. La ROM passe de 256 à
128 Ko (plus de tables par distance).

L'assembleur calcule exactement la même table que le C : vérifié dans une
ROM de test qui appelle les deux à chaque image et compare `road_hscroll`
et `road_shift`, sur un tour entier (8 986 positions, 1 062 segments) :
aucun écart. (Comparer des captures de deux ROM à la même image ne marche
pas : selon sa durée de démarrage, une ROM peut avoir une image d'avance.)

**Attention** : jusqu'au patch 0003 de BlastEm, une image comptait double
en mode sans affichage. Les mesures « sur un tour » ci-dessus portent en
réalité sur un demi-tour ; elles seront refaites avec la nouvelle route.

## Le C pour 68000

- Types 16 bits par défaut (`u16`, `s16` de `src/md.h`) : le 68000 calcule
  en 16 bits deux fois plus vite qu'en 32 (`add.w` 4 cycles, `add.l` 8).
- Pas de multiplication ni de division 32 bits dans les boucles : elles
  passent par libgcc et coûtent des centaines de cycles. Tables d'inverses
  pour la projection.
- Assembleur seulement plus tard, là où les mesures le justifient.

## Les mesures (BlastEm instrumenté)

`blastem/patches/` modifie BlastEm v1.0.0 officiel en trois commits :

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
3. **Une image ne compte qu'une fois** sans affichage : sinon le compteur
   d'images avançait deux fois par image (`-b N` faisait N/2 images, et
   chaque capture était doublée).

BlastEm est compilé avec le 68000 interprété (`NEW_CORE=1`), le cœur
qu'il utilise sur un Mac ARM : une ROM donne les mêmes mesures sur Linux
et sur macOS.

## Organisation

| Fichier               | Rôle                                                   |
|-----------------------|--------------------------------------------------------|
| `src/crt0.s`          | vecteurs, en-tête, TMSS, .data/.bss, VBlank vers `vint()` |
| `src/md.ld`           | carte mémoire : ROM en 000000, RAM en FF0000            |
| `src/md.h`            | types, `muls16`/`mulu16`, VDP, carte VRAM, `MD_MARK`    |
| `src/main.c`          | initialisation du VDP, boucle d'image                  |
| `src/road.c`, `road.h` | la route, ligne par ligne, sur le plan B             |
| `src/road_asm.S`      | `road_update` en assembleur (même calcul que le C)      |
| `data/track.txt`      | le circuit (format de F1 Exhaust Note 32)              |
| `tools/road.py`       | route : tiles du plan B, tables par ligne (C)          |
| `src/props.c`, `props.h` | objets : tailles précalculées, tranches, sprites    |
| `tools/trackdef.py`   | lecture du circuit, partagée                           |
| `tools/track.py`      | circuit vers C : courbure, bandes, objets              |
| `tools/roadref.py`    | projection exacte de F1EN32, en flottants (référence)  |
| `tools/roadmodel.py`  | `road_update` refait en Python (`make check`)          |
| `tools/roadcheck.py`  | vérification des captures (`make check`)               |
| `tools/props.py`      | objets en tailles réduites, découpés en sprites        |
| `tools/checksum.py`   | taille de la ROM et somme de contrôle de l'en-tête     |
| `tools/mdlog.py`      | résumé du journal de mesures                           |
| `tools/ppm2png.py`    | captures PPM vers PNG, sans dépendance                 |
| `blastem/build.sh`    | BlastEm v1.0.0 officiel + patches, compilé             |
| `blastem/patches/`    | captures et mesures Mega Drive                         |

## Licence

À choisir pour le code du projet (F1 Exhaust Note 32 est sous MIT). Les patches de `blastem/patches/` modifient
BlastEm et relèvent de sa licence (GPL v3).
