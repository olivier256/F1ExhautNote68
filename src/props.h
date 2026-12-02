/* Objets du bord de la route (pneus, panneaux, palmiers) : tailles
   précalculées et tranches. */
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

/* Un type d'objet : largeur affichée en 1/16 de pixel = (v16 x kw) >> 12 ;
   largeur maximale (plus grande taille précalculée, au-delà l'objet n'est
   pas affiché) ; début de ses entrées dans les tables de choix de taille,
   indexées par la largeur affichée en pixels. */
typedef struct {
    u16 kw, max_w, sel;
} PropType;

/* Données produites par tools/props.py. */
extern const u16 prop_tile_count;
extern const u16 prop_palette[16];
extern const PropType prop_types[];
extern const u8 prop_size_w[], prop_size_h[];
extern const u16 prop_step_k[];
extern const u8 prop_size_above[], prop_size_nearest[];
extern const u16 prop_piece_first[];
extern const PropPiece prop_pieces[];
extern const u32 prop_tiles[];

/* Produits par tools/track.py : les objets du circuit, par segment
   croissant, et la hauteur à l'écran (au-dessus de l'horizon, en 1/16 de
   pixel) d'un point de la route à la distance d4 (quarts d'unité). */
extern const u16 track_object_count;
extern const u16 track_object_seg[];
extern const s16 track_object_kx[];   /* écart latéral x 65536 / 10240 */
extern const u8 track_object_type[];
#define PROP_D4_MAX 3072                /* 48 segments */
/* road_v16[PROP_D4_MAX] : voir road.h */

/* Table des sprites, préparée en RAM. */
#define SPRITES_MAX 80
extern u16 sprite_table[SPRITES_MAX * 4];
extern u16 sprite_count;

void props_init(u16 first_tile);        /* tiles et palette 1 */
void props_update(const RoadPos *p);    /* remplit sprite_table */

#endif
