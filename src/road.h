/* La route : plan B dessiné une fois, défilement horizontal ligne par ligne,
   calculé ligne par ligne (méthode des jeux de l'époque, pages de Lou). Le
   plan A reste libre (voiture du joueur). */
#ifndef ROAD_H
#define ROAD_H

#include "md.h"

#define ROAD_HORIZON 96
#define ROAD_LINES (224 - ROAD_HORIZON)
#define ROAD_INTERP 40          /* lignes L < 40 : courbure interpolée dans le segment */
#define ROAD_LMIN 2             /* lignes 96 + L, L < ROAD_LMIN : au-delà de 160 segments */
#define ROAD_SEGMENT 256        /* longueur d'un segment, unités du monde */
#define ROAD_DRAW_DISTANCE 160  /* segments projetés */
#define ROAD_Z_MAX (ROAD_DRAW_DISTANCE * ROAD_SEGMENT)

/* Données produites à la compilation (tools/road.py, tools/track.py). */
extern const u16 road_first_tile, road_tile_count;
extern const u32 road_tiles[];
extern const u16 road_plane_b[];
extern const u16 road_zline[ROAD_LINES];  /* profondeur de chaque ligne, 0 au-delà de 160 segments */
extern const s16 road_shmax[ROAD_LINES];  /* décalage maximal du centre, pixels */
extern const u16 road_wshift[ROAD_LINES]; /* poids de la courbure : >> e */
extern const u16 track_count;
/* Par segment, sur track_count + 160 segments (le début du circuit recopié
   après sa fin) : courbure en 1/256 d'unité, et 1 pour les segments sombres. */
extern const s16 track_curve[];
extern const u16 track_dark[];   /* en mots : même pas que track_curve */
extern const u16 road_v16[];

/* Table de défilement horizontal (mode ligne par ligne) : pour chaque
   ligne d'écran, le mot du plan A (toujours 0) puis celui du plan B. */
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

void road_init(void);                       /* tiles, plan B, palette */
void road_advance(RoadPos *p, u16 speed);   /* speed : unités par image */
void road_update(const RoadPos *p);         /* remplit road_hscroll */

#endif
