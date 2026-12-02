/* Objets du bord de la route : tailles précalculées et tranches. */
#ifndef PROPS_H
#define PROPS_H

#include "md.h"
#include "road.h"

/* Un morceau d'une taille précalculée : une colonne de prop_col pixels,
   une rangée de 32 pixels, la taille du sprite (format de la table des
   sprites : largeur - 1 en bits 3-2, hauteur - 1 en bits 1-0, en cellules)
   et sa première tile, depuis le début des tiles des objets. */
typedef struct {
    u8 col, row, size;
    u16 tile;
} PropPiece;

/* Données produites par tools/props.py. */
extern const u16 prop_col, prop_size_count, prop_tile_count;
extern const u16 prop_palette[16];
extern const u8 prop_size_w[], prop_size_h[];
extern const u16 prop_step_k[];
extern const u8 prop_size_above[65], prop_size_nearest[65];
extern const u16 prop_piece_first[];
extern const PropPiece prop_pieces[];
extern const u32 prop_tiles[];

/* Produits par tools/track.py : les objets du circuit, par segment
   croissant, et la hauteur à l'écran (au-dessus de l'horizon, en 1/16 de
   pixel) d'un point de la route à la distance d4 (quarts d'unité). */
extern const u16 track_object_count;
extern const u16 track_object_seg[];
extern const s16 track_object_kx[];   /* écart latéral x 65536 / 10240 */
#define PROP_D4_MAX 3072                /* 48 segments */
extern const u16 road_v16[PROP_D4_MAX];

/* Table des sprites, préparée en RAM. */
#define SPRITES_MAX 80
extern u16 sprite_table[SPRITES_MAX * 4];
extern u16 sprite_count;

void props_init(u16 first_tile);        /* tiles et palette 1 */
void props_update(const RoadPos *p);    /* remplit sprite_table */

#endif
