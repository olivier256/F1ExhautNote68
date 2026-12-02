/* La route : plan B dessiné une fois, défilement horizontal ligne par ligne. */
#ifndef ROAD_H
#define ROAD_H

#include "md.h"

#define ROAD_HORIZON 96
#define ROAD_LINES (224 - ROAD_HORIZON)

/* Données produites à la compilation (tools/road.py, tools/track.py). */
extern const u16 road_first_tile, road_tile_count;
extern const u32 road_tiles[];
extern const u16 road_plane[];
extern const u16 road_z4[ROAD_LINES];
extern const u16 track_count;
extern const s16 track_seg[]; /* courbure (bits 15-1), segment sombre (bit 0) */
extern const u16 road_kl[ROAD_LINES];
extern const s16 road_recip[ROAD_LINES + 1];
extern const u16 road_v16[];

/* Table de défilement horizontal (mode ligne par ligne) : pour chaque
   ligne d'écran, le mot du plan A puis celui du plan B. */
extern u16 road_hscroll[224 * 2];

/* Décalage horizontal du centre de la route, par ligne (96 + i), en pixels :
   pour placer les objets. */
extern s16 road_shift[ROAD_LINES];

/* Position de la caméra sur le circuit : segment, et avancée dans le
   segment en quarts d'unité (0 à 63 ; un segment fait 256 unités). */
typedef struct {
    u16 segment;
    u16 frac;
} RoadPos;

void road_init(void);                       /* tiles, plan B, palette */
void road_advance(RoadPos *p, u16 speed4);  /* speed4 : quarts d'unité par image */
void road_update(const RoadPos *p);         /* remplit road_hscroll */

#endif
