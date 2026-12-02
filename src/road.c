/* La route.

   Le plan B (128 x 32 cellules) contient deux routes droites et centrées,
   dessinées une fois pour toutes par tools/road.py : la version claire en
   pixels 0 à 511, la sombre en 512 à 1023. Chaque ligne d'écran sous
   l'horizon montre la route à une distance fixe (road_z4). À chaque image,
   le moteur choisit pour chaque ligne :
   - la version, d'après le segment vu à cette distance (bit 0 de
     track_seg) ;
   - le décalage horizontal, d'après les virages : en remontant l'écran,
     la pente dx cumule la courbure du segment vu, et le décalage cumule
     dx (méthode classique des jeux pseudo-3D, sans multiplication).
   Pente et décalage sont en 1/65536 de pixel : le décalage en pixels est
   le mot haut (un swap). Aucune division, aucune multiplication. */
#include "road.h"

u16 road_hscroll[224 * 2];
s16 road_shift[ROAD_LINES];

#define ROAD_CENTER 256   /* centre de la route dans chaque version */
#define DARK_OFFSET 512   /* la version sombre, 512 pixels plus loin */
#define SHIFT_MAX 200     /* au-delà, on verrait la route voisine du plan */

static const u16 palette[6] = {
    0x0EA6, /* 0 : ciel (couleur de fond) */
    0x02A2, /* 1 : herbe */
    0x0888, /* 2 : bitume */
    0x0666, /* 3 : bitume sombre */
    0x0EEE, /* 4 : blanc */
    0x000E, /* 5 : rouge */
};

void road_init(void)
{
    u16 i;
    const u32 *t = road_tiles;
    VDP_CTRL32 = VDP_VRAM_WRITE(road_first_tile * 32);
    for (i = road_tile_count * 8; i; i--) {
        VDP_DATA32 = *t++;
    }
    VDP_CTRL32 = VDP_VRAM_WRITE(VRAM_PLANE_B + (ROAD_HORIZON / 8) * 256);
    for (i = 0; i < 16 * 128; i++) {
        VDP_DATA = road_plane[i];
    }
    VDP_CTRL32 = VDP_CRAM_WRITE(0);
    for (i = 0; i < 6; i++) {
        VDP_DATA = palette[i];
    }
    for (i = 0; i < 224 * 2; i++) {
        road_hscroll[i] = 0;
    }
}

void road_advance(RoadPos *p, u16 speed4)
{
    p->frac += speed4;
    while (p->frac >= 64) {
        p->frac -= 64;
        if (++p->segment == track_count) {
            p->segment = 0;
        }
    }
}

void road_update(const RoadPos *p)
{
    /* On remonte l'écran (distances croissantes) en suivant le segment vu :
       limit est la distance, en quarts d'unité depuis la caméra, où commence
       le segment suivant. Près du bas, un segment couvre beaucoup de
       lignes : on ne change de segment qu'en franchissant sa limite. */
    const u16 *z = road_z4 + ROAD_LINES - 1;
    u16 *h = road_hscroll + 223 * 2 + 1;  /* mot du plan B, ligne 223 */
    s16 *rs = road_shift + ROAD_LINES - 1;
    const s16 *end = track_seg + track_count;
    const s16 *t = track_seg + p->segment;
    u16 limit = 64 - p->frac;
    s32 dx = 0, x = 0;
    s16 e = *t, i;
    /* Mot de défilement d'une route centrée, dans la version du segment. */
    u16 base = (u16)(160 - ROAD_CENTER - ((e & 1) ? DARK_OFFSET : 0));
    for (i = ROAD_LINES; i--; ) {
        s16 sh;
        if (*z >= limit) {
            /* Vers l'horizon, une ligne peut sauter plusieurs segments. */
            u16 k = ((u16)(*z - limit) >> 6) + 1;
            limit += k << 6;
            t += k;
            if (t >= end) {
                t -= track_count;
            }
            e = *t;
            base = (u16)(160 - ROAD_CENTER - ((e & 1) ? DARK_OFFSET : 0));
        }
        z--;
        dx += e;
        x += dx;
        sh = (s16)(x >> 16);
        if ((u16)(sh + SHIFT_MAX) > 2 * SHIFT_MAX) {
            sh = sh < 0 ? -SHIFT_MAX : SHIFT_MAX;
        }
        *rs-- = sh;
        *h = (base + (u16)sh) & 0x3FF;
        h -= 2;
    }
}
