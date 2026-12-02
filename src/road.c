/* La route : la projection de race/project.c de F1 Exhaust Note 32 (route
   plate pour l'instant), portée sur 68000.

   Les plans A et B contiennent chacun une route droite et centrée,
   dessinée une fois pour toutes par tools/road.py : A la claire (puis du
   transparent), B la sombre (puis de l'herbe). Pour chaque ligne d'écran
   sous l'horizon, le moteur calcule le centre de la route et choisit la
   version : une ligne claire fait défiler A et B sur ce centre ; une ligne
   sombre fait défiler A sur son transparent et B sur ce centre.

   Projection, comme project.c : curveX = 0, curveDX = -(courbure x
   avancée) / 256 ; pour chaque segment n (0 à 159) : curveX += curveDX,
   curveDX += courbure. Le début du segment suivant, à z = (n + 1) x 256 -
   avancée, se projette en x = curveX / 256 x 128 / z (écart au centre de
   l'écran) et y = 96 + 640 x 128 / z. Chaque segment couvre les lignes
   entre ses deux bords qui ne le sont pas déjà (de bas en haut), avec le
   centre interpolé linéairement ; les lignes au-delà de 160 segments
   restent de l'herbe.

   Adaptations au 68000, à vérifier par make check :
   - les divisions par z sont des tables (road_y128, road_kz) ;
   - les produits sont des 16 x 16 (muls16), l'écart latéral réduit en
     unités du monde (et divisé par 4 au-delà de 32 767) ;
   - un bord n'est projeté (x) que s'il sert à couvrir des lignes : vers
     l'horizon, la plupart des segments tiennent dans une ligne déjà
     couverte ;
   - le centre est arrondi au pixel le plus proche. */
#include "road.h"

u16 road_hscroll[224 * 2];
s16 road_shift[ROAD_LINES];

#define ROAD_CENTER 256         /* centre de la route dans chaque plan */
#define HIDDEN (160 - 768)      /* défilement qui montre le pixel 768 : A transparent, B herbe */
#define S4_MAX (600 * 4)        /* écart borné à 600 pixels (copie suivante à 1 024) */

static const u16 palette[6] = {
    0x0EA6, /* 0 : ciel (couleur de fond) */
    0x02A2, /* 1 : herbe */
    0x0888, /* 2 : bitume */
    0x0666, /* 3 : bitume sombre */
    0x0EEE, /* 4 : blanc */
    0x000E, /* 5 : rouge */
};

static void plane_write(u16 vram, const u16 *map)
{
    u16 i;
    VDP_CTRL32 = VDP_VRAM_WRITE(vram + (ROAD_HORIZON / 8) * 256);
    for (i = 0; i < 16 * 128; i++) {
        VDP_DATA = map[i];
    }
}

void road_init(void)
{
    u16 i;
    const u32 *t = road_tiles;
    VDP_CTRL32 = VDP_VRAM_WRITE(road_first_tile * 32);
    for (i = road_tile_count * 8; i; i--) {
        VDP_DATA32 = *t++;
    }
    plane_write(VRAM_PLANE_A, road_plane_a);
    plane_write(VRAM_PLANE_B, road_plane_b);
    VDP_CTRL32 = VDP_CRAM_WRITE(0);
    for (i = 0; i < 6; i++) {
        VDP_DATA = palette[i];
    }
    for (i = 0; i < 224 * 2; i++) {
        road_hscroll[i] = 0;
    }
}

void road_advance(RoadPos *p, u16 speed)
{
    p->frac += speed;
    while (p->frac >= ROAD_SEGMENT) {
        p->frac -= ROAD_SEGMENT;
        if (++p->segment == track_count) {
            p->segment = 0;
        }
    }
}

/* Écart latéral curveX (1/256 d'unité) projeté à la distance z : quarts de
   pixel, borné. */
static s16 project(s32 curve_x, u16 z)
{
    s32 x = curve_x >> 8;       /* unités du monde */
    s32 s4;
    if (x >= -32768 && x <= 32767) {
        s4 = muls16((s16)x, (s16)road_kz[z]) >> 14;
    } else {
        s4 = muls16((s16)(x >> 2), (s16)road_kz[z]) >> 12;
    }
    if (s4 > S4_MAX) {
        return S4_MAX;
    }
    if (s4 < -S4_MAX) {
        return -S4_MAX;
    }
    return (s16)s4;
}

/* Lignes L = top à bottom - 1 (ligne d'écran 96 + L), entre le bord
   lointain (far_x4, far_y128) et le bord proche (near_x4, near_y128) :
   centre interpolé, version claire ou sombre. Hauteurs en 1/128 de ligne. */
static void cover(s16 top, s16 bottom, s16 far_x4, u16 far_y128, s16 near_x4, u16 near_y128,
                  u16 dark)
{
    u16 dy = near_y128 - far_y128;                 /* > 0 */
    s32 num = (s32)(s16)(near_x4 - far_x4) * 8192;     /* pente = num / dy : (Δx/4) / (dy/128) x 256 */
    s16 slope;                  /* 1/256 de pixel par ligne */
    s32 x;                      /* 1/256 de pixel */
    u16 *h = road_hscroll + (ROAD_HORIZON + top) * 2;
    s16 *rs = road_shift + top;
    s16 i;
    if (dy > 32767) {           /* diviseur sur 16 bits signés */
        dy >>= 1;
        num >>= 1;
    }
    if (num >= muls16(32767, (s16)dy)) {
        slope = 32767;
    } else if (num <= muls16(-32767, (s16)dy)) {
        slope = -32767;
    } else {
        slope = divs16(num, (s16)dy);
    }
    /* Centre à la ligne top : far + pente x (128 x top - far_y128) / 128. */
    x = ((s32)far_x4 << 6) + (muls16(slope, (s16)(top * 128 - far_y128)) >> 7);
    for (i = bottom - top; i; i--) {
        s16 sh = (s16)((x + 128) >> 8);     /* arrondi au pixel le plus proche */
        u16 v = (u16)(160 - ROAD_CENTER + sh) & 0x3FF;
        *rs++ = sh;
        h[0] = dark ? (u16)HIDDEN & 0x3FF : v;
        h[1] = v;
        h += 2;
        x += slope;
    }
}

void road_update(const RoadPos *p)
{
    const s16 *t = track_seg + p->segment, *end = track_seg + track_count;
    const u16 frac = p->frac;
    s32 curve_x = 0;
    s32 curve_dx = -(muls16(t[0] >> 1, (s16)frac) >> 8);
    s16 clip = ROAD_LINES;      /* lignes L >= clip déjà couvertes */
    s16 near_x4 = 0;
    u16 near_y128 = 0;
    u16 near_state = 0;         /* 0 : pas de bord proche visible ; 1 : bord
                                   proche visible, pas encore projeté ; 2 : projeté */
    s32 near_cx = 0;            /* curveX du bord proche */
    u16 z = ROAD_SEGMENT - frac;
    u16 n;
    for (n = 0; n < ROAD_DRAW_DISTANCE; n++, z += ROAD_SEGMENT) {
        const s16 e = *t;
        curve_x += curve_dx;
        curve_dx += e >> 1;
        if (z > ROAD_SEGMENT) {
            /* Début du segment suivant (bord lointain de celui-ci). Il n'est
               projeté que s'il couvre des lignes : vers l'horizon, la
               plupart des segments tiennent dans une ligne déjà couverte. */
            const u16 y128 = road_y128[z];
            const s16 top = (s16)((y128 + 127) >> 7);
            if (near_state && top < clip) {
                const s16 x4 = project(curve_x, z);
                if (near_state == 1) {
                    near_x4 = project(near_cx, z - ROAD_SEGMENT);
                }
                cover(top, clip, x4, y128, near_x4, near_y128, e & 1);
                clip = top;
                near_x4 = x4;
                near_state = 2;
            } else {
                near_state = 1;
            }
            near_y128 = y128;
            near_cx = curve_x;
        }
        if (++t == end) {
            t = track_seg;
        }
    }
    /* Au-delà de 160 segments : de l'herbe. */
    {
        u16 *h = road_hscroll + ROAD_HORIZON * 2;
        s16 i;
        for (i = 0; i < clip; i++) {
            road_shift[i] = 0;
            h[0] = (u16)HIDDEN & 0x3FF;
            h[1] = (u16)HIDDEN & 0x3FF;
            h += 2;
        }
    }
}
