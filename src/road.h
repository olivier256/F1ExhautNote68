/* La route, vue d'une caméra basse : le plan A est une pile de lignes de
   route (une par largeur et par couleur, tools/road.py) ; à chaque ligne
   d'écran, une interruption choisit la rangée (défilement vertical) et le
   défilement horizontal place la route. Calcul ligne par ligne (méthode des
   jeux de l'époque, pages de Lou). Le plan B : la voiture du joueur. */
#ifndef ROAD_H
#define ROAD_H

#include "md.h"

#define ROAD_HORIZON 120
#define ROAD_LINES (224 - ROAD_HORIZON)
#define ROAD_INTERP 40          /* lignes L < 40 : courbure interpolée dans le segment */
#define ROAD_LMIN 2             /* lignes 120 + L, L < ROAD_LMIN : de l'herbe (tools/road.py) */
/* Constantes de tools/road.py (vérifiées par lui) */
#define ROAD_PL 64              /* bord gauche de chaque rangée du plan B */
#define ROAD_CX0 285            /* sous l'écran : x = c x 285 (16.16) */
#define ROAD_CDX0 690           /* dx = (c x 690) >> 8 */
#define ROAD_VS_DARK ((-120) & 0x3FF)          /* rangée sombre : L */
#define ROAD_VS_GRASS(L) ((104 - 120 - (L)) & 0x3FF)   /* rangée 104 : herbe */
#define ROAD_SEGMENT 256        /* longueur d'un segment, unités du monde */
#define ROAD_DRAW_DISTANCE 160  /* segments projetés */
#define ROAD_Z_MAX (ROAD_DRAW_DISTANCE * ROAD_SEGMENT)

/* Données produites à la compilation (tools/road.py, tools/track.py). */
extern const u16 road_first_tile, road_tile_count;
extern const u32 road_tiles[];
extern const u16 road_plane[];
extern const u16 road_zline[ROAD_LINES];  /* profondeur de chaque ligne, 0 au-delà de 160 segments */
/* Par ligne, quatre tables à la suite : demi-largeur de la route (pixels),
   bord droit de la rangée, défilement « tout bitume », poids e de la
   courbure (la pente reçoit (courbure << 13) >> e). */
extern const s16 road_geom[4 * ROAD_LINES];
extern const u16 track_count;
/* Par segment, sur track_count + 160 segments (le début du circuit recopié
   après sa fin) : courbure en 1/256 d'unité, et 1 pour les segments sombres. */
extern const s16 track_curve[];
extern const u16 track_dark[];   /* en mots : même pas que track_curve */
extern const u16 road_v16[];

/* Défilements verticaux des plans A (route) et B (voiture), lus par l'interruption de chaque
   ligne (src/crt0.s) : entrée 0 pour l'interruption de la ligne 59, puis
   une par ligne de route 120 + L (écrite à la ligne d'avant). road_update remplit
   un tampon pendant que l'autre s'affiche ; road_vs_ready est celui que la
   prochaine VBlank donnera aux interruptions. */
#define ROAD_VS_ENTRIES (ROAD_LINES + 4)    /* entrées de deux mots : plan A, plan B */
extern u16 *road_vs_ready;

/* Table de défilement horizontal (mode ligne par ligne) : pour chaque
   ligne d'écran, le mot du plan A (la route) puis celui du plan B (la voiture). */
extern u16 road_hscroll[224 * 2];

/* Décalage horizontal du centre de la route, par ligne (96 + i), en pixels :
   pour placer les objets. */
extern s16 road_shift[ROAD_LINES];

/* Position de la caméra sur le circuit : segment, et avancée dans le
   segment en unités du monde (0 à 255). */
typedef struct {
    u16 segment;
    u16 frac;
} RoadPos;

void road_init(void);                       /* tiles, plans A et B, palette */
void road_advance(RoadPos *p, u16 speed);   /* speed : unités par image */
void road_update(const RoadPos *p);         /* remplit road_hscroll et les défilements verticaux */
/* Le calcul ligne par ligne (src/road.c en C, src/road_asm.S) : vs pointe
   l'entrée de la ligne 0 dans la table des défilements verticaux (le mot
   du plan A de la ligne L est vs[2 L]). */
void road_lines(const RoadPos *p, u16 *vs);

/* La voiture du joueur, sur le plan B (tools/car.py) : le plan B est une
   grande carte des images de la voiture (3 bandes de 4), toutes en
   priorité basse, donc cachées sous la route (plan A, opaque) ; l'image
   montrée est en priorité haute : devant la route et les objets (sprites en
   priorité basse). Le défilement du plan B la place en bas de l'écran,
   lignes 152 à 223. Au-dessus de l'horizon, la fenêtre (le ciel). */
extern const u16 car_first_tile, car_tile_count, car_palette[16];
extern const u32 car_tiles[];
extern const u16 car_plane[];   /* plan B, priorité basse */
extern const u16 car_high[];    /* par image : 9 rangées de 32 entrées, priorité haute */
#define CAR_TOP 152
#define CAR_ROWS 9
#define CAR_COLS 32
#define CAR_PER_BAND 4
#define CAR_LOOKAHEAD 3         /* tools/car.py : LOOKAHEAD, STEER_DIV */
#define CAR_STEER_DIV 1536
extern u16 car_slot;            /* image choisie par car_update */
void car_update(const RoadPos *p); /* après road_update : image selon le virage qui vient */
/* Entrée du plan B de la rangée r de l'image slot. */
#define CAR_ENTRY(slot, r) ((((slot) / CAR_PER_BAND) * CAR_ROWS + (r)) * 128 + ((slot) % CAR_PER_BAND) * CAR_COLS)

#endif
