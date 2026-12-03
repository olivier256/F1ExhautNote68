/* Objets du bord de la route : pneus, panneaux et palmiers, en tailles
   précalculées.

   Toutes les tailles des trois types tiennent en VRAM, chargées au démarrage :
   aucun transfert de tiles par image. À chaque image, pour chaque objet
   visible (du plus proche au plus lointain, pour qu'il passe devant) :
   - sa ligne d'écran et son échelle par la table road_v16 (pas de
     division) ; sa position horizontale par le décalage de la route sur
     cette ligne (road_shift) et son écart latéral ;
   - la taille précalculée : avec les tranches (PROP_SLICES = 1), la plus
     petite au moins aussi large que la largeur voulue, dont les colonnes
     et les rangées se rapprochent et se chevauchent pour tomber juste ;
     sans (PROP_SLICES = 0), la plus proche, affichée telle quelle, comme
     les portages Mega Drive de l'époque.
   Positions en 1/256 de pixel. */
#include "props.h"

#ifndef PROP_SLICES
#define PROP_SLICES 1
#endif
#ifndef PROP_COL
#define PROP_COL 16
#endif

#define PROP_PALETTE 1
#define FAR_SEGMENTS 48         /* au-delà, l'objet n'est pas affiché */
#define BEHIND_SEGMENTS 64      /* objets dépassés, que le curseur saute */

u16 sprite_table[SPRITES_MAX * 4];
u16 sprite_count;

static u16 tile_base;
static u16 cursor;              /* premier objet devant la caméra */

void props_init(u16 first_tile)
{
    u16 i;
    const u32 *t = prop_tiles;
    tile_base = first_tile;
    VDP_CTRL32 = VDP_VRAM_WRITE(first_tile * 32);
    for (i = prop_tile_count * 8; i; i--) {
        VDP_DATA32 = *t++;
    }
    VDP_CTRL32 = VDP_CRAM_WRITE(PROP_PALETTE * 32);
    for (i = 0; i < 16; i++) {
        VDP_DATA = prop_palette[i];
    }
    cursor = 0;
}

/* Distance en segments, de la caméra à l'objet, sur le circuit qui boucle. */
static u16 seg_ahead(u16 oseg, u16 cseg)
{
    return oseg >= cseg ? oseg - cseg : oseg + track_count - cseg;
}

static void prop_draw(u16 v16, s16 kx, const PropType *type)
{
    const u16 tw16 = (u16)(((u32)v16 * type->kw) >> 12); /* largeur voulue, 1/16 px */
    const u16 line = v16 >> 4;
    u16 k, step, wk, n;
    s32 left, top;
    const PropPiece *pc;
    s16 cx;
    if ((tw16 >> 4) > type->max_w) {
        return;                 /* plus grand que la plus grande taille */
    }
    cx = (s16)(160 + road_shift[line] + (s16)(((s32)kx * (s16)v16) >> 12));
#if PROP_SLICES
    k = prop_size_above[type->sel + (tw16 >> 4)];
    step = (u16)(((u32)tw16 * prop_step_k[k]) >> 8);
#else
    k = prop_size_nearest[type->sel + (tw16 >> 4)];
    step = PROP_COL * 256;
#endif
    wk = prop_size_w[k];
    /* Largeur et hauteur affichées : w_k et h_k à l'échelle step / COL. */
    left = ((s32)cx << 8) - (s32)(((u32)wk * step / PROP_COL) >> 1);
    top = ((s32)(ROAD_HORIZON + line) << 8) - (s32)((u32)prop_size_h[k] * step / PROP_COL);
    pc = prop_pieces + prop_piece_first[k];
    for (n = prop_piece_first[k + 1] - prop_piece_first[k]; n; n--, pc++) {
        /* Produits 16 x 16 -> 32 bits : une seule instruction mulu. */
        s16 x = (s16)((left + (s32)((u32)(u16)pc->col * step)) >> 8);
        s16 y = (s16)((top + (s32)((u32)(u16)pc->row * (u16)(step * (32 / PROP_COL)))) >> 8);
        u16 *e;
        if (x <= -32 || x >= 320 || y >= 224 || y <= -32) {
            continue;
        }
        if (sprite_count == SPRITES_MAX) {
            return;
        }
        e = sprite_table + sprite_count * 4;
        e[0] = (u16)(y + 128);
        e[1] = (u16)(pc->size << 8 | (sprite_count + 1));
        e[2] = (u16)(PROP_PALETTE << 13 | (tile_base + pc->tile));
        e[3] = (u16)(x + 128);
        sprite_count++;
    }
}

void props_update(const RoadPos *p)
{
    const u16 cseg = p->segment, count = track_object_count;
    u16 i, n;
    sprite_count = 0;
    while (seg_ahead(track_object_seg[cursor], cseg) >= track_count - BEHIND_SEGMENTS) {
        if (++cursor == count) {
            cursor = 0;
        }
    }
    for (i = cursor, n = count; n; n--) {
        u16 ds = seg_ahead(track_object_seg[i], cseg);
        s16 d4;
        if (ds >= FAR_SEGMENTS) {
            break;
        }
        d4 = (s16)(ds * 64 - (p->frac >> 2));   /* quarts d'unité */
        if (d4 > 0) {
            u16 v16 = road_v16[d4];
            if (v16 < (ROAD_LINES - 1) * 16) {
                prop_draw(v16, track_object_kx[i], prop_types + track_object_type[i]);
            }
        }
        if (++i == count) {
            i = 0;
        }
    }
    if (sprite_count == 0) {
        /* La table ne peut pas être vide : un sprite hors de l'écran. */
        sprite_table[0] = 0;
        sprite_table[1] = 0;
        sprite_table[2] = 0;
        sprite_table[3] = 1;
        sprite_count = 1;
    }
    sprite_table[(sprite_count - 1) * 4 + 1] &= 0xFF00; /* fin de la liste */
}
